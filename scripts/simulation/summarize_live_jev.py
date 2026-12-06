"""P7.9 / H5 step 4 summary: Jev delegation vs LLM-only on the same live development episodes.

Arms (same 40 handover episodes, clean, reference house, hierarchical, D1+D5, gpt-6-luna):
  llm_only : live H1 'full' runs (outputs/live_h1/<llm>/<prompt>/handover_cohort_v3/hierarchical)
  jev_D5   : Jev answers D5 (frozen gate: accept all), LLM at D1   (run_live_jev.py --jev-point D5)
  jev_D1   : Jev Replace at D1, LLM at D5                          (run_live_jev.py --jev-point D1)
Runs are scored as the campaign scores them (compact + run_record, eps_T = 0); recoverability
from the campaign oracle. Non-inferiority (H5, development estimate): lower 95% bound of the
paired recovery difference (Jev arm minus LLM-only, episode bootstrap) above -5 points. Cost is
reported as LLM calls and tokens and Jev calls and tokens per episode; no price conversion.

    python scripts/simulation/summarize_live_jev.py
Writes reports/experiments/live_jev_dev.json and .csv
"""
import json
from pathlib import Path
import sys

import numpy as np
import pandas as pd

from hems_sim.paths import ROOT

sys.path.insert(0, str(Path(__file__).resolve().parent))
from run_campaign import compact  # noqa: E402
from summarize_campaign import REFERENCE, run_record  # noqa: E402

LLM = 'gpt-6-luna'
BASE = f'outputs/{{kind}}/{LLM}/d1-explicit-routes-v2/handover_cohort_v3/{{variant}}'
ARMS = {'llm_only': ('live_h1', 'hierarchical', ()), 'jev_D5': ('live_jev', 'jev-D5', ('D5',)),
        'jev_D1': ('live_jev', 'jev-D1', ('D1',))}
MARGIN = -.05


def usage(raw, jev_points):
    events = raw['coordination']['events']
    out = dict(llm_calls=0, llm_tokens=0, jev_calls=0, jev_tokens=0, provider_seconds=0., invalid=0)
    for e in events:
        side = 'jev' if e['point'] in jev_points else 'llm'
        out[f'{side}_calls'] += 1
        out[f'{side}_tokens'] += (e.get('input_tokens') or 0) + (e.get('output_tokens') or 0)
        out['provider_seconds'] += e.get('elapsed_seconds') or 0.
        out['invalid'] += e.get('status') not in ('chosen',)
    return out


def main():
    cohort = {(e['condition'], e['building'], e['start'], e['seed'], e['scenario']): e
              for e in json.loads((ROOT / 'configs/simulation/handover_cohort_v3.json').read_text())['entries']}
    records = []
    for arm, (kind, variant, points) in ARMS.items():
        for path in sorted((ROOT / BASE.format(kind=kind, variant=variant)).glob('*-full.json')):
            start, seed, scenario = path.stem[:-len('-full')].split('-', 2)
            raw = json.loads(path.read_text(encoding='utf-8'))
            base = dict(study='handover_v3', split='development', start=int(start), seed=int(seed), scenario=scenario,
                        method='full', tariff='tou', onset_step=16, condition='clean', variant='', building=REFERENCE)
            record = run_record(dict(compact(raw), **base, status='completed'), cohort)
            record.update(usage(raw, points), arm=arm)
            records.append(record)
    frame = pd.DataFrame(records)
    campaign = pd.read_csv(ROOT / 'reports/experiments/campaign_v3_runs.csv.gz', low_memory=False)
    campaign = campaign[(campaign.study == 'handover_v3') & (campaign.condition.fillna('clean') == 'clean')
                        & (campaign.building.fillna(REFERENCE) == REFERENCE) & (campaign.method == 'oracle_witness')]
    oracle = campaign.drop_duplicates(['start', 'seed', 'scenario']).set_index(['start', 'seed', 'scenario'])['cohort']
    frame = frame.join(oracle.rename('campaign_cohort'), on=['start', 'seed', 'scenario'])
    frame.to_csv(ROOT / 'reports/experiments/live_jev_dev.csv', index=False)
    recoverable = frame[frame.campaign_cohort == 'reactive, recoverable']
    pivot = recoverable.pivot_table(index=['start', 'seed', 'scenario'], columns='arm', values='restored')
    summary = dict(llm=LLM, jev='typesafe/jev-1.14', margin_points=MARGIN * 100, arms={}, contrasts={})
    for arm, group in frame.groupby('arm'):
        rec = recoverable[recoverable.arm == arm]
        summary['arms'][arm] = dict(
            episodes=len(group), recoverable=len(rec), verified_recovery=float(rec.restored.mean()),
            comfort_dh=float(group.comfort_dh.mean()), cost=float(group.cost.mean()),
            fallback_intervals=float(group.fallback_intervals.mean()),
            llm_calls=float(group.llm_calls.mean()), llm_tokens=float(group.llm_tokens.mean()),
            jev_calls=float(group.jev_calls.mean()), jev_tokens=float(group.jev_tokens.mean()),
            provider_seconds=float(group.provider_seconds.mean()), invalid_replies=int(group.invalid.sum()))
    rng = np.random.default_rng(2026)
    for arm in ('jev_D5', 'jev_D1'):
        if {arm, 'llm_only'} <= set(pivot.columns):
            diff = (pivot[arm] - pivot['llm_only']).dropna().to_numpy()
            boots = np.array([rng.choice(diff, len(diff)).mean() for _ in range(10000)])
            low, high = np.quantile(boots, [.025, .975])
            llm_saved = summary['arms']['llm_only']['llm_tokens'] - summary['arms'][arm]['llm_tokens']
            summary['contrasts'][f'{arm}_minus_llm_only'] = dict(
                pairs=len(diff), estimate=float(diff.mean()), ci95=[float(low), float(high)],
                non_inferior_recovery=bool(low > MARGIN),
                llm_tokens_saved_per_episode=float(llm_saved),
                lower_llm_cost=bool(llm_saved > 0))
    (ROOT / 'reports/experiments/live_jev_dev.json').write_text(json.dumps(summary, indent=1) + '\n', encoding='utf-8')
    print(json.dumps(summary, indent=1))


if __name__ == '__main__':
    main()
