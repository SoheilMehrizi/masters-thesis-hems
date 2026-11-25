"""Check the development MILP and execute a causal, EV-only CityLearn pilot."""

import json
from dataclasses import asdict, replace
from math import isclose

import numpy as np
import scipy

from hems_sim.controllers.mpc import Dispatch, Interval, Model, Plan, Request, solve
from hems_sim.controllers.mpc_validation import first_command, validate_plan
from hems_sim.controllers.rule_based import ACTION_NAMES, CHARGER, CONNECTED, EV_SOC, HVAC, STORAGE, TEMPERATURE, OUTDOOR
from hems_sim.simulation.benchmark_records import observation_view
from hems_sim.simulation.environment import ROOT, configuration, make_environment
from hems_sim.simulation.plan_delivery import ChargePlan, validate_charge


MODEL = Model('development-linear-v1', 0.92, 1.0, 1.0, 7.029416561126709, 3.1479172706604004,
              1.61, 9.9, 0.94, 0.94, 7.2, 40.0, 0.85)


def check_formulation():
    model = replace(MODEL, retention=0.9, ev_efficiency=1.0)
    cheap = Interval(10, 23.0, 0, 0, 0.2, hvac_allowed=False, battery_allowed=False, ev_connected=True)
    dear = replace(cheap, step=11, import_price=0.5)
    request = Request(10, 1, 'declared-fixture', 10, model, 23.0, 0, 10.0,
                      (cheap, dear), ((22.5, 23.5),) * 3, 12, 15.0)
    plan = solve(request)
    assert not validate_plan(request, plan)
    assert isclose(plan.rows[0].ev_kw, 5.0) and abs(plan.rows[1].ev_kw) < 1e-6
    assert isclose(plan.cost, 1.0)

    wrong_grid = replace(plan.rows[0], import_kw=0.0)
    assert validate_plan(request, replace(plan, rows=(wrong_grid, plan.rows[1]))) == 'power imbalance'
    stale_commands, stale_reason = first_command(replace(request, preference_version=2), plan)
    assert not any(stale_commands.values()) and stale_reason == 'stale request'
    # An outage in declared charger availability makes the deadline infeasible.
    unavailable = replace(request, intervals=tuple(replace(row, ev_connected=False) for row in request.intervals))
    assert solve(unavailable).status == 'infeasible'
    assert solve(replace(request, ev_deadline=13)).status == 'needs_lookahead'
    violated = replace(request, temperature_c=22.0)
    conflict_plan = solve(violated)
    assert conflict_plan.status == 'current_violation'
    assert conflict_plan.future_compliance_feasible is False
    assert not any(first_command(violated, conflict_plan)[0].values())
    restoration = replace(violated, intervals=(replace(cheap, hvac_allowed=True), dear))
    restored = solve(restoration)
    assert restored.status == 'current_violation' and restored.future_compliance_feasible is True
    assert not restored.rows
    try:
        replace(request, forecast_issue_step=11)
    except ValueError:
        pass
    else:
        raise AssertionError('Accepted a future forecast')

    # Heating and cooling exercise both directions of the signed command.
    for outdoor, key, sign in ((13.0, 'heating_kw', 1), (33.0, 'cooling_kw', -1)):
        row = replace(cheap, outdoor_c=outdoor, hvac_allowed=True, ev_connected=False)
        thermal = replace(request, intervals=(row,), comfort=request.comfort[:2],
                          ev_deadline=None, ev_target_kwh=None)
        plan = solve(thermal)
        assert not validate_plan(thermal, plan)
        assert isclose(getattr(plan.rows[0], key), 0.5)
        assert first_command(thermal, plan)[0][HVAC] * sign > 0
        assert solve(replace(thermal, intervals=(replace(row, hvac_allowed=False),))).status == 'infeasible'

    # Lossy battery shifts cheap energy to a costly fixed load.
    battery_rows = (replace(cheap, ev_connected=False, battery_allowed=True),
                    replace(dear, ev_connected=False, battery_allowed=True, fixed_load_kw=1.0))
    battery = replace(request, intervals=battery_rows, ev_deadline=None, ev_target_kwh=None)
    plan = solve(battery)
    assert not validate_plan(battery, plan)
    expected_charge = 1 / (model.battery_charge_efficiency * model.battery_discharge_efficiency)
    assert isclose(plan.rows[0].charge_kw, expected_charge) and isclose(plan.rows[1].discharge_kw, 1.0)
    assert isclose(plan.cost, expected_charge * 0.2)
    pv = replace(battery, intervals=(replace(cheap, ev_connected=False, pv_kw=2.0),),
                 comfort=battery.comfort[:2])
    plan = solve(pv)
    assert not validate_plan(pv, plan)
    assert isclose(plan.rows[0].export_kw, 2.0) and plan.cost == 0
    wide = replace(pv, intervals=(replace(cheap, hvac_allowed=True, ev_connected=False),), comfort=(None, None),
                   model=replace(model, heating_c_per_kwh=1e308))
    overflow = Plan('proposed', wide, (Dispatch(10, 2, 0, 0, 0, 0, 2, 0, float('inf'), 0, 10),), .4)
    assert first_command(wide, overflow) == (dict.fromkeys(ACTION_NAMES, 0.0), 'nonfinite dispatch prediction')
    return ['tariff dispatch', 'separate heating/cooling', 'lossy storage', 'zero-credit PV export',
            'strict infeasibility', 'current violation', 'deadline lookahead', 'forecast issue time',
            'stale-plan fallback', 'tampered dispatch', 'nonfinite predicted state']


def pilot(start, *, scheduler=None, seed=2022, include_accounting=False):
    handover, deadline = start + 17, start + 31
    cfg = dict(configuration(), simulation_start_time_step=start, simulation_end_time_step=deadline + 1,
               random_seed=seed)
    env = make_environment(cfg)
    try:
        assert env.seconds_per_time_step == 3600
        observations, _ = env.reset(seed=seed)
        building, = env.buildings
        charger, = building.electric_vehicle_chargers
        vehicle, = env.electric_vehicles
        names, = env.action_names
        channels, = env.observation_names
        space, = env.action_space
        rows = []
        for step in range(start, deadline + 1):
            local = step - start
            commands = dict.fromkeys(ACTION_NAMES, 0.0)
            public = observation_view(channels, observations[0])
            predicted = None
            scheduling = None
            if handover <= step < deadline:
                # Persistence forecast from the most recent completed interval.
                # The EV-only contract declares continuous connection until step 31.
                fixed_kw = float(building.energy_simulation.non_shiftable_load[local - 1])
                pv_kw = -float(building.solar_generation[local - 1])
                connected = public[CONNECTED] == 1.0
                assert connected
                hour_label = int(public['hour'])
                forecasts = tuple(Interval(
                    target, public[OUTDOOR], fixed_kw, pv_kw,
                    0.35 if 16 <= (hour_label + target - step) % 24 < 21 else 0.18,
                    hvac_allowed=False, battery_allowed=False, ev_connected=connected,
                ) for target in range(step, deadline))
                request = Request(step, 1, 'persistence-v1 / declared connection / published tariff',
                                  step, MODEL, public[TEMPERATURE], 0.0,
                                  public[EV_SOC] * MODEL.ev_kwh, forecasts,
                                  (None,) * (len(forecasts) + 1), deadline, 32.0)
                if scheduler is None:
                    plan = solve(request)
                    commands, fallback = first_command(request, plan)
                    assert not fallback, fallback
                    predicted = plan.rows[0]
                else:
                    decision = scheduler(request)
                    commands = decision.commands
                    if not decision.fallback_reason and decision.plan.rows:
                        predicted = decision.plan.rows[0]
                    scheduling = dict(status=decision.plan.status, fallback_reason=decision.fallback_reason,
                                      model=decision.model, latency_seconds=decision.latency_seconds,
                                      input_tokens=decision.input_tokens, output_tokens=decision.output_tokens)
                assert commands[HVAC] == commands[STORAGE] == 0
            live_connection = charger.connected_electric_vehicle is vehicle
            charge = ChargePlan(1, step, step, commands[CHARGER])
            assert validate_charge(charge, step=step, preference_version=1, plan_version=step,
                                   connected=live_connection)[1] == 'accepted'
            actions = np.asarray([commands[name] for name in names], dtype=space.dtype)
            assert space.contains(actions)
            observations, _, done, truncated, _ = env.step([actions.tolist()])
            assert not truncated and bool(done) == (step == deadline)
            if handover <= step < deadline:
                actual_ev = float(vehicle.battery.soc[local]) * MODEL.ev_kwh
                actual_charge = float(charger.electricity_consumption[local])
                assert 0 <= actual_charge <= MODEL.ev_kw + 1e-5
                rows.append(dict(step=step, command=commands, planned=asdict(predicted) if predicted else None,
                                 actual_ev_kwh=actual_ev, actual_meter_kwh=float(building.net_electricity_consumption[local]),
                                 actual_temperature_c=float(building.energy_simulation.indoor_dry_bulb_temperature[local + 1])))
                if include_accounting:
                    rows[-1].update(actual_charge_kwh=actual_charge, price=forecasts[0].import_price,
                                    opening_ev_kwh=request.ev_energy_kwh)
                if scheduling is not None:
                    rows[-1]['scheduling'] = scheduling
        assert len(rows) == 14
        if scheduler is None:
            assert rows[-1]['actual_ev_kwh'] >= 32.0
        return rows
    finally:
        env.close()


def joint_pilot():
    """Apply one validated heating/storage dispatch to a nominal winter fixture."""
    cfg = dict(configuration(), simulation_start_time_step=0, simulation_end_time_step=16, random_seed=2022)
    env = make_environment(cfg)
    try:
        observations, _ = env.reset(seed=cfg['random_seed'])
        building, = env.buildings
        names, = env.action_names
        channels, = env.observation_names
        space, = env.action_space
        for _ in range(14):
            observations, _, done, truncated, _ = env.step([[0.0] * len(names)])
            assert not done and not truncated

        current = observation_view(channels, observations[0])
        measured_load = float(building.energy_simulation.non_shiftable_load[13])
        measured_pv = -float(building.solar_generation[13])
        first = Interval(14, current[OUTDOOR], measured_load, measured_pv, 0.18)
        second = replace(first, step=15, import_price=0.35, pv_kw=0.0)
        request = Request(14, 1, 'persistence-v1 / assumed zero PV in second hour / published tariff',
                          14, MODEL, current[TEMPERATURE],
                          current['electrical_storage_soc'] * MODEL.battery_kwh, 0.0, (first, second),
                          (None, (22.5, 23.5), (22.5, 23.5)))
        plan = solve(request)
        commands, fallback = first_command(request, plan)
        assert not fallback and commands[HVAC] > 0 and commands[STORAGE] > 0 and commands[CHARGER] == 0, (
            commands, fallback, plan.rows)
        actions = np.asarray([commands[name] for name in names], dtype=space.dtype)
        assert space.contains(actions)
        observations, _, done, truncated, _ = env.step([actions.tolist()])
        assert not done and not truncated
        after = observation_view(channels, observations[0])
        storage_kwh = after['electrical_storage_soc'] * MODEL.battery_kwh
        heat_kwh = float(building.heating_device.electricity_consumption[14])
        terminal_kwh = float(building.electrical_storage.energy_balance[14])
        assert 0 < heat_kwh <= MODEL.heating_kw and 0 < terminal_kwh <= MODEL.battery_kw + 1e-5
        return dict(step=14, temperature_c=after[TEMPERATURE], battery_kwh=storage_kwh, heating_kwh=heat_kwh,
                    battery_terminal_kwh=terminal_kwh, planned=asdict(plan.rows[0]), commands=commands)
    finally:
        env.close()


def main():
    checks = check_formulation()
    rows = pilot(0)
    assert rows == pilot(0)
    joint = joint_pilot()
    report = dict(status='PASS', scipy=scipy.__version__, model=asdict(MODEL), checks=checks,
                  joint_pilot=joint,
                  pilot='winter EV-only declared session', exact_replay=True, transitions=2 * 32,
                  deadline_soc=rows[-1]['actual_ev_kwh'] / MODEL.ev_kwh,
                  max_ev_state_error_kwh=max(abs(r['actual_ev_kwh'] - r['planned']['ev_kwh']) for r in rows),
                  max_temperature_error_c=max(abs(r['actual_temperature_c'] - r['planned']['temperature_c'])
                                              for r in rows),
                  rows=rows)
    (ROOT / 'reports/setup/mpc_development_validation.json').write_text(
        json.dumps(report, indent=2, allow_nan=False) + '\n', encoding='utf-8')
    print(f"PASS {len(checks)} formulation checks and exact closed-loop replay, SOC {report['deadline_soc']:.4f}")


if __name__ == '__main__':
    main()
