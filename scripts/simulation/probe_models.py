"""Connectivity and protocol check for every model in model_registry.json.

At most two minimal calls per model: the 'responses' protocol first, then 'chat'
if that fails. Records HTTP-level status, latency, token usage and whether the
reply parsed as the workflow's JSON choice. The API key is never printed.

    .\\.venv\\Scripts\\python.exe scripts\\simulation\\probe_models.py --confirm-live
"""
import argparse
from datetime import datetime, timezone
import json
import time

from hems_sim.paths import ROOT
from hems_sim.controllers.chat_endpoint import ChatEndpoint
from hems_sim.controllers.model_settings import load_project_model_key

SYSTEM = 'Reply with JSON only: {"request_id": "<the request_id you were given>", "choice": "<one of the choices>"}.'
MESSAGE = json.dumps({'request_id': 'probe-1', 'choices': ['alpha', 'beta'],
                      'instruction': 'Choose alpha.'})


def try_model(model, protocol, base_url, key):
    endpoint = ChatEndpoint(base_url, model, api_key=key, protocol=protocol)
    started = time.monotonic()
    try:
        reply = endpoint(SYSTEM, MESSAGE)
    except Exception as error:  # recorded, never raised
        return dict(protocol=protocol, ok=False, seconds=round(time.monotonic() - started, 2),
                    error=(type(error).__name__ + ': ' + str(error)).replace(key, '[REDACTED]')[:500])
    text = getattr(reply, 'text', None) or getattr(reply, 'content', None) or str(reply)
    try:
        body = text.strip()
        if body.startswith('```'):
            body = body.strip('`').split('\n', 1)[1] if '\n' in body else body
        parsed = json.loads(body[body.index('{'):body.rindex('}') + 1])
        valid = parsed.get('request_id') == 'probe-1' and parsed.get('choice') in ('alpha', 'beta')
    except Exception:
        valid = False
    return dict(protocol=protocol, ok=True, seconds=round(time.monotonic() - started, 2), valid_choice=valid,
                input_tokens=getattr(reply, 'input_tokens', None), output_tokens=getattr(reply, 'output_tokens', None),
                reply_excerpt=text[:200].replace(key, '[REDACTED]'))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--confirm-live', action='store_true')
    parser.add_argument('--models', help='comma-separated model IDs to probe (default: all chat models)')
    args = parser.parse_args()
    if not args.confirm_live:
        raise SystemExit('Refusing to call live models without --confirm-live')
    key = load_project_model_key()
    if not key:
        raise SystemExit('Set HEMS_LLM_API_KEY in the project .env file')
    registry = json.loads((ROOT / 'configs/simulation/model_registry.json').read_text(encoding='utf-8'))
    wanted = set(args.models.split(',')) if args.models else None
    path = ROOT / 'reports/setup/model_connectivity.json'
    previous = {m['model']: m for m in json.loads(path.read_text())['models']} if path.exists() and wanted else {}
    results = []
    for entry in registry['models']:
        if entry.get('excluded') or entry.get('endpoint') == '/v1/systemone':
            continue  # excluded, or Jev (checked by probe_jev.py)
        if wanted is not None and entry['id'] not in wanted:
            if entry['id'] in previous:
                results.append(previous[entry['id']])
            continue
        attempts = [try_model(entry['id'], 'responses', registry['base_url'], key)]
        if not (attempts[0]['ok'] and attempts[0].get('valid_choice')):
            attempts.append(try_model(entry['id'], 'chat', registry['base_url'], key))
        usable = next((a['protocol'] for a in attempts if a['ok'] and a.get('valid_choice')), None)
        results.append(dict(model=entry['id'], usable_protocol=usable, attempts=attempts))
        print(entry['id'], '->', usable or 'NOT USABLE', flush=True)
    receipt = dict(recorded_at_utc=datetime.now(timezone.utc).isoformat(), base_url=registry['base_url'],
                   models=results, calls=sum(len(r['attempts']) for r in results))
    (ROOT / 'reports/setup/model_connectivity.json').write_text(json.dumps(receipt, indent=2) + '\n',
                                                               encoding='utf-8')


if __name__ == '__main__':
    main()
