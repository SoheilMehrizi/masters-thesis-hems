"""Isolated multi-device development runs using the existing rule baseline.

Only allowlisted observations leave this adapter. Recipe truth is never included
in observations or controller input. These runs are not recovery benchmarks.
"""
import json
from uuid import uuid4

from hems_sim.paths import ROOT
from hems_sim.experiments.runs import SIMULATION_RUN_LOCK
from hems_sim.experiments.rule_based import run_rule_based
from hems_sim.simulation.environment import configuration
from hems_sim.simulation.degradation import inject
from hems_sim.simulation.benchmark_records import observation_view
from hems_sim.simulation.forecast_error import ForecastBias, OnlineForecast

# Recipes already exercised in validate_degradation.py; no severity tuning.
RECIPES = {
    'healthy_winter': ('winter', None, None, None),
    'healthy_summer': ('summer', None, None, None),
    'pv_overforecast': ('summer', None, None, None),
    'temperature_warm_bias': ('summer', None, None, None),
    'fixed_load_underforecast': ('summer', None, None, None),
    'occupied_temperature_update': ('winter', None, None, None),
    'earlier_ev_deadline': ('winter', None, None, None),
    'heating_capacity': ('winter', 'heating', 16, .5),
    'cooling_capacity': ('summer', 'cooling', 16, .5),
    'ev_power': ('winter', 'ev_power', 17, .5),
    'pv_output': ('summer', 'pv_output', 16, .5),
    'battery_discharge': ('winter', 'battery_discharge', 24, .25),
    'battery_capacity': ('winter', 'battery_capacity', 2, .5),
    'battery_efficiency': ('winter', 'battery_efficiency', 2, .8),
}


def run_development(scenario):
    season, mechanism, onset, factor = RECIPES[scenario]
    config = configuration()
    fixture = json.loads((ROOT / 'configs/simulation/healthy_reference_v1.json').read_text())
    case = next(item for item in fixture['cases'] if item['id'] == 'healthy-' + season)
    start = case['start']
    config.update(simulation_start_time_step=start,
                  simulation_end_time_step=start + fixture['transitions'], random_seed=fixture['seed'])
    preferences = json.loads((ROOT / 'configs/simulation/preference_drift_v1.json').read_text())
    contract = preferences['initial_contract']
    event = next((case for case in preferences['cases'] if case['id'] == scenario.replace('_', '-')), None)
    contract['ev_departure_step'] += start

    forecast_fixture = json.loads((ROOT / 'configs/simulation/forecast_error_v1.json').read_text())
    forecast_case = next((case for case in forecast_fixture['cases']
                          if case['id'] == scenario.replace('_', '-')), None)
    bias = None if forecast_case is None else ForecastBias(
        forecast_case['channel'], start + forecast_fixture['first_perturbed_issue_offset'],
        start + forecast_fixture['end_perturbed_issue_offset_exclusive'],
        forecast_case['scale'], forecast_case['offset'])
    forecast = OnlineForecast(start, forecast_fixture['horizon_steps'], bias)
    forecasts = []

    def before_step(step, building, charger):
        if step > 0:
            previous = step - 1
            forecasts.append(forecast.issue(
                start + step, float(building.weather.outdoor_dry_bulb_temperature[previous]),
                -float(building.solar_generation[previous]),
                float(building.energy_simulation.non_shiftable_load[previous])))
        if mechanism is not None and step == onset:
            inject(building, charger, mechanism, factor, step)

    with SIMULATION_RUN_LOCK:
        result, trace = run_rule_based(config, uuid4().hex, contract, event, before_step=before_step)
    channels = trace['observation_names']
    opening = observation_view(channels, trace['initial_observation'][0])
    observations = [{'step': start, 'readings': opening}]
    observations.extend({'step': row['step'] + 1, 'readings': observation_view(channels, row['observation'][0])}
                        for row in trace['rows'])
    return {'status': 'completed', 'method': result.method_id,
            'scope': 'Multi-device rule-based development run; recovery not scored',
            'opening': opening, 'opening_step': start, 'settled': observations[-1]['readings'],
            'observations': observations, 'forecasts': forecasts,
            'forecast_usage': 'Issued from completed intervals; rule baseline does not consume forecasts',
            'metrics': {'import_kwh': sum(max(0., row['net_kwh']) for row in trace['rows']),
                        'export_kwh': sum(max(0., -row['net_kwh']) for row in trace['rows']),
                        'ev_charge_kwh': sum(row['ev_kwh'] for row in trace['rows']),
                        'transitions': len(trace['rows'])},
            'predictions': [], 'observed_recovery': None,
            'preference_contract': contract, 'preference_update': event,
            'coordination': {'events': []},
            'reason': 'development_execution_completed'}
