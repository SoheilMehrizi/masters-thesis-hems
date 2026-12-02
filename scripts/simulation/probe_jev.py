"""Discover the Jev (typesafe/jev-1.14) response format: two calls to /v1/systemone.

1. The documented example (noul / choice / score questions).
2. One HEMS-style intervention choice (D5) built from a real decision payload shape.

The raw JSON replies are saved to reports/setup/jev_probe.json (the key is read
from .env and never printed or saved).

    .\\.venv\\Scripts\\python.exe scripts\\simulation\\probe_jev.py --confirm-live
"""
import argparse
from datetime import datetime, timezone
import json
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from hems_sim.paths import ROOT
from hems_sim.controllers.model_settings import load_project_model_key

URL = 'https://api.gapgpt.ir/v1/systemone'
MODEL = 'typesafe/jev-1.14'

EXAMPLE = {
    'model': MODEL,
    'state': {'text': 'The customer requests a refund for a duplicate payment.'},
    'questions': {
        'refund': {'type': 'noul', 'instructions': {'question': 'Is a refund requested?'}},
        'team': {'type': 'choice', 'instructions': ['Which team should handle this?'],
                 'criteria': {'billing': 'Payments and refunds', 'technical': 'Software errors'}},
        'urgency': {'type': 'score', 'instructions': 'How urgent is it?',
                    'criteria': ['Routine', 'Urgent', 'Emergency']},
    },
}

HEMS = {
    'model': MODEL,
    'state': {'text': json.dumps({
        'objective': 'Lexicographic: (1) unsupported_outcome, (2) ev_shortfall_kwh, (3) comfort_violation_degree_hours '
                     'outside the band (any in-band temperature scores 0), (4) energy_cost. Lower is better.',
        'contract': {'comfort_low_c': 22.5, 'comfort_high_c': 23.5, 'ev_target_soc': 0.8},
        'diagnosis': {'status': 'hypothesis', 'causes': ['ev_power']},
        'candidate_scores': {
            'battery_reserve': {'unsupported_outcome': 0, 'ev_shortfall_kwh': 0, 'comfort_violation_degree_hours': 0,
                                'energy_cost': 1.155},
            'comfort_center': {'unsupported_outcome': 0, 'ev_shortfall_kwh': 0, 'comfort_violation_degree_hours': 0,
                               'energy_cost': 1.205}},
    })},
    'questions': {
        'intervention': {
            'type': 'choice',
            'instructions': ['Choose the candidate that is best under the stated lexicographic objective.'],
            'criteria': {
                'battery_reserve': 'HVAC 0.053, battery 0.5, EV 1.0; predicted 22.51 C; scores 0/0/0/1.155',
                'comfort_center': 'HVAC 0.092, battery 0.5, EV 1.0; predicted 23.00 C; scores 0/0/0/1.205'}},
        'confident': {'type': 'noul', 'instructions': {'question': 'Is one candidate clearly better than the other?'}},
    },
}


def call(body, key):
    request = Request(URL, data=json.dumps(body).encode('utf-8'),
                      headers={'Content-Type': 'application/json', 'Accept': 'application/json',
                               'Authorization': f'Bearer {key}'})
    started = time.monotonic()
    try:
        with urlopen(request, timeout=60) as response:
            text = response.read(200_000).decode('utf-8', 'replace')
            status = response.status
    except HTTPError as error:
        status, text = error.code, error.read(2000).decode('utf-8', 'replace')
    except (URLError, OSError) as error:
        status, text = None, f'{type(error).__name__}: {error}'
    text = text.replace(key, '[REDACTED]')
    try:
        parsed = json.loads(text)
    except ValueError:
        parsed = None
    return dict(http_status=status, seconds=round(time.monotonic() - started, 2), json=parsed,
                raw=None if parsed is not None else text[:2000])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--confirm-live', action='store_true')
    args = parser.parse_args()
    if not args.confirm_live:
        raise SystemExit('Refusing to call the live model without --confirm-live')
    key = load_project_model_key()
    if not key:
        raise SystemExit('Set HEMS_LLM_API_KEY in the project .env file')
    receipt = dict(recorded_at_utc=datetime.now(timezone.utc).isoformat(), url=URL, model=MODEL,
                   example=dict(request=EXAMPLE, response=call(EXAMPLE, key)),
                   hems_d5=dict(request=HEMS, response=call(HEMS, key)))
    (ROOT / 'reports/setup/jev_probe.json').write_text(json.dumps(receipt, indent=2, ensure_ascii=False) + '\n',
                                                     encoding='utf-8')
    for name in ('example', 'hems_d5'):
        response = receipt[name]['response']
        print(name, 'HTTP', response['http_status'], f"{response['seconds']} s",
              'json' if response['json'] is not None else 'not json')


if __name__ == '__main__':
    main()
