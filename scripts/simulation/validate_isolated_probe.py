"""Run an approved one-interval EV probe on independently reset CityLearn copies."""

import json
from dataclasses import asdict
from math import isclose

from hems_sim.controllers.intervention import Variant, authorize_dispatch
from hems_sim.controllers.mpc import Interval, Request, solve
from hems_sim.controllers.rule_based import CHARGER, CONNECTED, EV_SOC, OUTDOOR, TEMPERATURE
from hems_sim.diagnosis.probe_value import evaluate_probe
from hems_sim.simulation.benchmark_records import observation_view
from hems_sim.simulation.degradation import inject
from hems_sim.simulation.environment import ROOT, configuration, make_environment
from validate_mpc import MODEL


def branch(*, candidate, authority, derated=False, cancelled=False, variant=Variant.CORE,
           start=0, seed=2022, acknowledgement_scale=1.0):
    config = dict(configuration(), simulation_start_time_step=start, simulation_end_time_step=start + 19,
                  random_seed=seed)
    environment = make_environment(config)
    try:
        observation, _ = environment.reset(seed=config['random_seed'])
        names, = environment.action_names
        channels, = environment.observation_names
        space, = environment.action_space
        for _ in range(17):
            observation, _, done, truncated, _ = environment.step([[0.0] * len(names)])
            assert not done and not truncated
        public = observation_view(channels, observation[0])
        assert public[CONNECTED] == 1
        if cancelled:
            return dict(status='cancelled', opening=public, transitions=0)
        if candidate and not variant.allows_probe:
            return dict(status='probe_disabled_for_variant', opening=public, transitions=0)
        building, = environment.buildings
        charger, = building.electric_vehicle_chargers
        assert not building.power_outage
        if derated:
            inject(building, charger, 'ev_power', .5, 17)
        opening = public[EV_SOC] * MODEL.ev_kwh
        # This fixture tests an EV-only permission with a half-kWh synthetic
        # target increase. Use the pinned conservative charging model.
        cutoff = start + 17
        request = Request(cutoff, 1, 'isolated-probe-fixture', cutoff, MODEL,
                          public[TEMPERATURE], 0.0, opening,
                          (Interval(cutoff, public[OUTDOOR], 0.0, 0.0, 0.18, hvac_allowed=False,
                                    battery_allowed=False, ev_connected=True),),
                          (None, None), cutoff + 1 if candidate else None, opening + 0.5 if candidate else None)
        commands, reason = authorize_dispatch(request, solve(request), allowed_actions=authority)
        if reason:
            return dict(status='rejected', reason=reason, opening=public, transitions=0)
        # Evaluator fixture for an out-of-catalog delivery fault after
        # validation. The controller sees only the settled observations.
        assert 0 < acknowledgement_scale <= 1
        action = [commands[name] * acknowledgement_scale if name == CHARGER else commands[name] for name in names]
        assert space.contains(space.dtype.type(action))
        observed, _, done, truncated, _ = environment.step([action])
        assert not done and not truncated
        energy = float(charger.electricity_consumption[17])
        settled_public = observation_view(channels, observed[0])
        return dict(status='observed', opening=public, command=commands[CHARGER], transitions=1,
                    charger_energy_kwh=energy, settled_meter_kwh=settled_public['net_electricity_consumption'],
                    import_cost=0.18 * max(0, float(building.net_electricity_consumption[17])))
    finally:
        environment.close()


def main():
    charger_only = frozenset({CHARGER})
    passive = branch(candidate=False, authority=charger_only)
    probe = branch(candidate=True, authority=charger_only)
    denied = branch(candidate=True, authority=frozenset())
    cancelled = branch(candidate=True, authority=charger_only, cancelled=True)
    degraded_passive = branch(candidate=False, authority=charger_only, derated=True)
    degraded_probe = branch(candidate=True, authority=charger_only, derated=True)
    disabled = branch(candidate=True, authority=charger_only, variant=Variant.PASSIVE_ONLY)
    assert all(item['opening'] == passive['opening'] for item in
               (probe, denied, cancelled, degraded_passive, degraded_probe, disabled))
    assert passive['transitions'] == probe['transitions'] == 1
    assert denied['transitions'] == 0 and denied['reason'] == 'actuator_authority_denied'
    assert cancelled['transitions'] == 0
    assert disabled['transitions'] == 0 and disabled['status'] == 'probe_disabled_for_variant'
    assert passive['charger_energy_kwh'] == 0 and probe['charger_energy_kwh'] > 0
    assert isclose(probe['charger_energy_kwh'], probe['command'] * MODEL.ev_kw, abs_tol=1e-6)
    assert branch(candidate=True, authority=charger_only) == probe
    assert degraded_passive['charger_energy_kwh'] == passive['charger_energy_kwh']
    assert isclose(degraded_probe['charger_energy_kwh'], .5 * probe['charger_energy_kwh'], abs_tol=1e-6)
    nominal_delta = probe['settled_meter_kwh'] - passive['settled_meter_kwh']
    derated_delta = degraded_probe['settled_meter_kwh'] - degraded_passive['settled_meter_kwh']
    assert isclose(nominal_delta, probe['charger_energy_kwh'], abs_tol=1e-6)
    assert isclose(derated_delta, degraded_probe['charger_energy_kwh'], abs_tol=1e-6)
    # These response categories are supported on matched isolated
    # branches where all non-EV demand is held fixed.
    prior = (.5, .5)
    loss = ((0, 1), (1, 0))
    passive_value = evaluate_probe(prior, ((1,), (1,)), loss, cost=0, risk_cost=0, admissible=True)
    probe_value = evaluate_probe(prior, ((1, 0), (0, 1)), loss, cost=.1, risk_cost=.1, admissible=True)
    assert passive_value.status == 'prefer_passive' and probe_value.status == 'positive_value'
    report = dict(status='PASS', scope='independent fixed-prefix EV-only simulator fixture',
                  passive=passive, probe=probe, denied=denied, cancelled=cancelled, passive_only=disabled,
                  held_out_used=False,
                  degraded_passive=degraded_passive, degraded_probe=degraded_probe,
                  matched_meter_delta_kwh=dict(nominal=nominal_delta, derated=derated_delta),
                  matched_fixture_value=dict(passive=asdict(passive_value), active=asdict(probe_value)))
    (ROOT / 'reports/setup/isolated_probe_validation.json').write_text(
        json.dumps(report, indent=2, allow_nan=False) + '\n', encoding='utf-8')
    print('PASS matched one-interval EV probe, authority rejection and repeatability')


if __name__ == '__main__':
    main()
