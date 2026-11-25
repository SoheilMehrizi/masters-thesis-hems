"""Check the agentic EV scheduling adaptation on synthetic and CityLearn cases."""

import json
from dataclasses import asdict, replace
from unittest.mock import patch

from hems_sim.controllers.direct_llm import ModelReply, ProviderError
from hems_sim.controllers.makroum import METHOD_ID, SPECIALIST, orchestrate, validate_window
from hems_sim.controllers.rule_based import CHARGER
from hems_sim.simulation.environment import ROOT
from validate_direct_llm import fixture
from validate_mpc import MODEL, pilot


def scripted(prompt, message):
    payload = json.loads(message)
    if prompt == SPECIALIST:
        assert set(payload) == {'contract', 'windows'}
        assert all(set(row) == {'start', 'powers_kw', 'tariff_cost'} for row in payload['windows'])
        chosen = min(payload['windows'], key=lambda row: (row['tariff_cost'], row['start']))
        result = {'start': chosen['start']}
    else:
        assert set(payload) == {'allowed_actions', 'context', 'request'}
        assert set(payload['context']) <= {'get_prices', 'get_contract', 'recommended_window', 'committed'}
        result = {'action': payload['allowed_actions'][0]}
    return ModelReply(json.dumps(result), 'scripted-fixture', 20, 8)


def check():
    request = fixture()
    decision, window, events = orchestrate(request, scripted)
    assert not decision.fallback_reason and decision.commands[CHARGER] == 5 / 7.2
    assert window.start == 10 and window.powers_kw == (5.0,) and decision.plan.cost == 1.0
    assert events == ('get_prices', 'get_contract', 'delegate', 'price_windows', 'ev_specialist', 'commit', 'finish')
    assert (decision.input_tokens, decision.output_tokens) == (120, 48)

    def unexpected_call(*_):
        raise AssertionError('The request should be resolved before calling a model')

    fulfilled = replace(request, ev_energy_kwh=15)
    idle, no_window, no_events = orchestrate(fulfilled, unexpected_call)
    assert not idle.fallback_reason and not any(idle.commands.values()) and no_window is None and not no_events
    assert orchestrate(replace(request, ev_deadline=13), unexpected_call)[0].plan.status == 'needs_lookahead'
    assert orchestrate(replace(request, ev_deadline=None, ev_target_kwh=None), unexpected_call)[0].plan.status == 'unsupported'
    assert orchestrate(replace(request, ev_deadline=10), unexpected_call)[0].plan.status == 'current_violation'

    # The cheap interval is too late and cannot count toward this deadline.
    first, second = request.intervals
    early = replace(request, intervals=(replace(first, import_price=0.5), replace(second, import_price=0.1)),
                    ev_deadline=11, ev_target_kwh=16)
    _, early_window, _ = orchestrate(early, scripted)
    assert early_window.start == 10
    assert orchestrate(replace(early, ev_target_kwh=18), scripted)[0].plan.status == 'infeasible'
    assert validate_window(replace(request, intervals=(replace(first, ev_connected=False), second)),
                           window).plan.status == 'rejected'
    for changed in (replace(request, preference_version=2), replace(request, ev_deadline=11),
                    replace(request, ev_target_kwh=14)):
        stale = validate_window(changed, window)
        assert stale.plan.status == 'stale_window' and not any(stale.commands.values())

    def unapproved(_prompt, _message):
        return ModelReply('{"action":"commit"}', 'scripted-fixture')

    def unknown_window(prompt, message):
        return ModelReply('{"start":99}', 'scripted-fixture') if prompt == SPECIALIST else scripted(prompt, message)

    def provider_error(*_):
        raise ProviderError('Synthetic transport failure')

    for provider, status in ((unapproved, 'invalid_output'), (unknown_window, 'invalid_output'),
                             (provider_error, 'provider_failure')):
        outcome, chosen, _ = orchestrate(request, provider)
        assert outcome.plan.status == status and not any(outcome.commands.values()) and chosen is None
    return ['cost-ranked window', 'typed tool sequence', 'usage aggregation', 'already satisfied',
            'insufficient horizon', 'missing deadline', 'deadline already missed', 'deadline before cheap slot',
            'insufficient contiguous time', 'lost live availability', 'stale commitment', 'premature commit', 'invalid selection',
            'failed provider']


def main():
    checks = check()
    selected, events = None, ()
    calls = 0

    def schedule(request):
        nonlocal selected, events, calls
        if calls == 0:
            calls += 1
            decision, selected, events = orchestrate(request, scripted)
            assert selected is not None and not decision.fallback_reason
            return decision
        return validate_window(request, selected)

    with patch('validate_mpc.solve', side_effect=AssertionError('Agentic scheduler invoked MILP')):
        rows = pilot(0, scheduler=schedule)
    assert calls == 1 and all(not row['scheduling']['fallback_reason'] for row in rows)
    assert sum(row['scheduling']['model'] is not None for row in rows) == 1
    soc = rows[-1]['actual_ev_kwh'] / MODEL.ev_kwh
    assert soc >= 0.8
    report = dict(method=METHOD_ID, status='PASS', model='scripted-fixture', checks=checks, tool_events=events,
                  committed_window=asdict(selected), simulator_intervals=32, validated_intervals=len(rows),
                  deadline_soc=soc, rows=rows)
    (ROOT / 'reports/setup/makroum_development_validation.json').write_text(
        json.dumps(report, indent=2, allow_nan=False) + '\n', encoding='utf-8')
    print(f'PASS {len(checks)} checks, {len(rows)} validated decisions, deadline SOC {soc:.4f}')


if __name__ == '__main__':
    main()
