"""Integration test for FastAPI, PostgreSQL and the real bounded simulator worker."""

import json
import os
import socket
from threading import Thread
from tempfile import TemporaryDirectory
from pathlib import Path
from time import monotonic, sleep
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from unittest.mock import patch
from uuid import uuid4

from psycopg import connect, sql
from psycopg.conninfo import make_conninfo
from psycopg.errors import InsufficientPrivilege, RaiseException
import uvicorn

from hems_sim.platform.api import create_app
from hems_sim.controllers.model_protocol import ModelReply, ProviderError
from hems_sim.platform.queue import PostgresQueue
from hems_sim.platform.worker import work_once
from hems_sim.paths import ROOT


def exercise_browser(port, token, process_job, executable):
    from playwright.sync_api import sync_playwright

    with sync_playwright() as automation:
        browser = automation.chromium.launch(executable_path=executable, headless=True)
        try:
            page = browser.new_page(viewport={'width': 1280, 'height': 820})
            page.goto(f'http://127.0.0.1:{port}/dashboard/')
            page.get_by_role('heading', name='HEMS Experiment Lab').wait_for()
            page.get_by_label('Runtime access token').fill(token)
            page.get_by_role('button', name='Load causal graph').click()
            page.get_by_label('Variable', exact=True).select_option('ev_delivery')
            page.get_by_label('Optional EV request').fill('more charge')
            page.get_by_role('button', name='Interpret request').click()
            page.get_by_text('Specify one gain', exact=False).wait_for()
            assert page.get_by_role('button', name='Queue experiment').is_disabled()
            page.get_by_label('Optional EV request').fill('add 0.6 kWh')
            page.get_by_role('button', name='Interpret request').click()
            page.get_by_label('EV gain (kWh)').fill('0.7')
            page.get_by_label('Workflow variant').select_option('single_action')
            page.get_by_label('Confirm this gain at simulation hour 18').check()
            page.get_by_label('Pause for approval before simulation').check()
            page.get_by_role('button', name='Queue experiment').click()
            page.get_by_text('queued', exact=True).wait_for(timeout=10000)
            assert process_job()
            page.get_by_text('awaiting approval', exact=True).wait_for(timeout=10000)
            page.get_by_role('button', name='Approve isolated simulation').click()
            page.get_by_text('queued', exact=True).wait_for(timeout=10000)
            assert process_job()
            page.get_by_text('verified', exact=True).wait_for(timeout=15000)
            receipt = queue_run(page, port, token)
            assert receipt['manifest']['preference']['ev_gain_kwh'] == .7
            assert receipt['manifest']['variant'] == 'single_action'
            event, = [row for row in receipt['result']['coordination']['events'] if row['point'] == 'D5']
            assert event['eligible_choices'] == ['charge']
            assert receipt['result']['validated_dispatch']['evidence_id'] == receipt['result']['evidence_id']
            page.get_by_text('House and Twin', exact=True).click()
            page.get_by_text('Measurement timeline', exact=True).click()
            page.get_by_label('Measurement', exact=True).select_option('solar_generation')
            page.get_by_text('Unavailable', exact=True).first.wait_for()
            run_id = page.locator('code').text_content()
            page.reload()
            page.get_by_label('Runtime access token').fill(token)
            page.get_by_label('Saved run ID').fill(run_id)
            page.get_by_role('button', name='Load saved run').click()
            page.get_by_text('verified', exact=True).wait_for(timeout=10000)
            page.get_by_role('button', name='فارسی').click()
            assert page.locator('html').get_attribute('dir') == 'rtl'
            page.set_viewport_size({'width': 390, 'height': 844})
            page.get_by_label('توقف برای تأیید پیش از شبیه‌سازی').uncheck()
            page.get_by_label('درخواست اختیاری خودرو').fill('افزایش شارژ خودرو ۰٫۴ کیلووات‌ساعت')
            page.get_by_role('button', name='تفسیر درخواست').click()
            page.get_by_label('تأیید افزایش شارژ در ساعت ۱۸ شبیه‌سازی').check()
            assert page.get_by_role('button', name='افزودن آزمایش به صف').is_disabled()
            page.get_by_label('درخواست اختیاری خودرو').fill('افزایش شارژ خودرو ۰٫۶ کیلووات‌ساعت')
            page.get_by_role('button', name='تفسیر درخواست').click()
            page.get_by_label('تأیید افزایش شارژ در ساعت ۱۸ شبیه‌سازی').check()
            page.get_by_label('شرط آزمون').select_option('revoked')
            page.get_by_role('button', name='افزودن آزمایش به صف').click()
            page.get_by_text('در صف', exact=True).wait_for(timeout=10000)
            assert process_job()
            page.get_by_text('بازگشت ایمن', exact=True).wait_for(timeout=15000)
            rejected = queue_run(page, port, token)
            assert rejected['manifest']['preference']['ev_gain_kwh'] == .6
            assert rejected['result']['delivery_attempts'] == 0
            page.get_by_label('شرط آزمون').select_option('none')
            page.get_by_role('button', name='افزودن آزمایش به صف').click()
            page.get_by_text('در صف', exact=True).wait_for(timeout=10000)
            assert process_job()
            page.get_by_text('تأیید شد', exact=True).wait_for(timeout=15000)
            assert queue_run(page, port, token)['result']['verified_ev_fixture']
            assert page.locator('html').evaluate('(element) => element.scrollWidth <= innerWidth')
            print('PASS English and Persian verified workflows, clarification, approval, replay and authority rejection')
        finally:
            browser.close()


def queue_run(page, port, token):
    run_id = page.locator('code').text_content()
    request = Request(f'http://127.0.0.1:{port}/runs/{run_id}', headers={'Authorization': f'Bearer {token}'})
    with urlopen(request, timeout=10) as response:
        return json.load(response)


def main():
    admin_dsn = os.environ['HEMS_PLATFORM_DSN']
    PostgresQueue(admin_dsn).migrate()
    role = 'hems_test_' + uuid4().hex[:10]
    password = uuid4().hex
    evaluator_schema = role + '_evaluator'
    with connect(admin_dsn) as db:
        db.execute(sql.SQL('CREATE ROLE {} LOGIN PASSWORD {}').format(sql.Identifier(role), sql.Literal(password)))
        db.execute(sql.SQL('CREATE SCHEMA {}').format(sql.Identifier(evaluator_schema)))
        db.execute(sql.SQL('CREATE TABLE {}.truth (value text)').format(sql.Identifier(evaluator_schema)))
        db.execute(sql.SQL('GRANT USAGE ON SCHEMA hems_runtime TO {}').format(sql.Identifier(role)))
        db.execute(sql.SQL('GRANT SELECT, INSERT, UPDATE ON hems_runtime.runs TO {}').format(sql.Identifier(role)))
    runtime_dsn = make_conninfo(admin_dsn, user=role, password=password)
    queue = PostgresQueue(runtime_dsn)
    checkpoint = TemporaryDirectory(dir=ROOT / '.build-tmp')

    def process_job():
        return work_once(PostgresQueue(runtime_dsn), checkpoint_path=Path(checkpoint.name) / 'runs.sqlite')

    try:
        with connect(runtime_dsn) as db:
            db.execute(sql.SQL('SELECT value FROM {}.truth').format(sql.Identifier(evaluator_schema)))
    except InsufficientPrivilege:
        pass
    else:
        raise AssertionError('Runtime role could read evaluator truth')
    token = uuid4().hex
    sock = socket.socket()
    sock.bind(('127.0.0.1', 0))
    port = sock.getsockname()[1]
    web = ROOT / 'platform/web/dist'
    server = uvicorn.Server(uvicorn.Config(create_app(queue, token, web if web.is_dir() else None), log_level='warning'))
    thread = Thread(target=server.run, kwargs={'sockets': [sock]}, daemon=True)
    thread.start()

    def call(path, *, data=None, authenticated=True, key=None):
        headers = {'Content-Type': 'application/json'}
        if authenticated:
            headers['Authorization'] = f'Bearer {token}'
        if key:
            headers['Idempotency-Key'] = key
        request = Request(f'http://127.0.0.1:{port}' + path,
                          data=None if data is None else json.dumps(data).encode(), headers=headers)
        try:
            with urlopen(request, timeout=10) as response:
                return response.status, json.loads(response.read())
        except HTTPError as error:
            return error.code, json.loads(error.read())

    try:
        deadline = monotonic() + 10
        while not server.started and thread.is_alive() and monotonic() < deadline:
            sleep(.02)
        assert server.started, 'API failed to start'
        assert call('/health')[0] == 200
        status, graph = call('/causal-graph')
        assert status == 200 and any(node['id'] == 'ev_delivery' for node in graph['nodes'])
        assert all(node['access'] != 'evaluator_only' for node in graph['nodes'])
        if web.is_dir():
            with urlopen(f'http://127.0.0.1:{port}/dashboard/', timeout=10) as response:
                assert b'HEMS Experiment Lab' in response.read()
        key = uuid4().hex
        assert call('/runs', data={}, key=key, authenticated=False)[0] == 401
        code, detail = call('/runs', data={'api_key': 'DUMMY_MUST_REDACT'}, key=key)
        assert code == 422 and 'DUMMY_MUST_REDACT' not in json.dumps(detail)
        assert call('/runs', data={'preference': {'ev_gain_kwh': .4, 'confirmed': True}}, key=key)[0] == 422
        assert call('/runs', data={'preference': {'ev_gain_kwh': .7, 'confirmed': 1}}, key=key)[0] == 422
        assert call('/runs', data={'variant': 'single_action', 'condition': 'disagree'}, key=key)[0] == 422
        assert call('/runs', data={'provider': 'gapgpt', 'condition': 'timeout'}, key=key)[0] == 422
        assert call('/preferences/preview', data={'text': 'more charge'})[1]['status'] == 'clarification_required'
        assert call('/model-profiles/gapgpt/check', data={}, authenticated=False)[0] == 401
        code, profiles = call('/model-profiles')
        assert code == 200 and profiles['gapgpt']['model'] == 'gapgpt-qwen-3.6'
        provider_module = 'hems_sim.platform.model_profiles'
        with patch(provider_module + '.endpoint', return_value=lambda *_: ModelReply('{"ready":true}', 'fixture')):
            assert call('/model-profiles/gapgpt/check', data={})[1] == {'status': 'ready'}
        with patch(provider_module + '.endpoint', side_effect=ProviderError('DUMMY_MUST_REDACT')):
            assert call('/model-profiles/gapgpt/check', data={})[1] == {'status': 'unavailable'}
        status, queued = call('/runs', data={}, key=key)
        assert status == 202 and queued['state'] == 'queued'
        assert call('/runs', data={}, key=key)[1]['id'] == queued['id']
        assert call('/runs', data={'topology': 'centralized'}, key=key)[0] == 409
        try:
            with connect(runtime_dsn) as db:
                db.execute("UPDATE hems_runtime.runs SET manifest='{}' WHERE id=%s", (queued['id'],))
        except RaiseException:
            pass
        else:
            raise AssertionError('Database allowed an immutable manifest to change')
        assert process_job()
        _, finished = call('/runs/' + queued['id'])
        assert finished['state'] == 'completed' and finished['result']['verified_ev_fixture']
        assert call('/comparisons?condition=none')[1]['cohorts'] == [
            {'topology': 'hierarchical', 'submitted': 1, 'completed': 1, 'failed': 0, 'cancelled': 0,
             'pending': 0, 'verified': 1, 'fallback': 0}]
        _, live = call('/runs', data={'provider': 'gapgpt'}, key=uuid4().hex)
        assert live['manifest']['provider_profile']['version'] == profiles['gapgpt']['version']
        with patch('hems_sim.platform.worker.endpoint', side_effect=ProviderError('DUMMY_MUST_REDACT')):
            assert process_job()
        live_result = call('/runs/' + live['id'])[1]['result']
        assert live_result == {'status': 'fallback', 'reason': 'provider_unavailable', 'delivery_attempts': 0}

        def structured_provider(_system, body):
            request = json.loads(body)
            choice = {'D1': 'replan', 'D5': 'charge'}[request['point']]
            return ModelReply(json.dumps({'request_id': request['request_id'], 'choice': choice}), 'fixture', 8, 4)

        _, live = call('/runs', data={'provider': 'gapgpt'}, key=uuid4().hex)
        with patch('hems_sim.platform.worker.endpoint', return_value=structured_provider):
            assert process_job()
        live_result = call('/runs/' + live['id'])[1]['result']
        assert live_result['mode'] == 'live_citylearn_ev' and live_result['verified_ev_fixture']
        assert live_result['usage']['input_tokens'] == 16
        _, cancelled = call('/runs', data={}, key=uuid4().hex)
        assert call('/runs/' + cancelled['id'] + '/cancel', data={})[1]['state'] == 'cancelled'
        assert queue.claim() is None
        _, retry = call('/runs', data={}, key=uuid4().hex)
        first = queue.claim()
        with connect(admin_dsn) as db:
            db.execute("UPDATE hems_runtime.runs SET lease_until=now()-interval '1 second' WHERE id=%s", (retry['id'],))
        second = PostgresQueue(runtime_dsn).claim()
        assert second['id'] == first['id'] and second['attempt'] != first['attempt']
        assert not queue.finish(first['id'], first['attempt'], success=True, result={'stale': True})
        assert queue.finish(second['id'], second['attempt'], success=False, result={'error_type': 'fixture'})
        _, started = call('/runs', data={}, key=uuid4().hex)
        inflight = queue.claim()
        assert call('/runs/' + started['id'] + '/cancel', data={})[1]['state'] == 'cancelled'
        assert not queue.finish(inflight['id'], inflight['attempt'], success=True, result={'late': True})
        print('PASS separate roles, immutable jobs, restart leases, cancellation and a verified CityLearn result')
        browser = os.environ.get('HEMS_PLATFORM_BROWSER')
        if browser:
            assert web.is_dir(), 'Build the React dashboard before browser validation'
            exercise_browser(port, token, process_job, browser)
    finally:
        server.should_exit = True
        thread.join(timeout=10)
        sock.close()
        checkpoint.cleanup()


if __name__ == '__main__':
    main()
