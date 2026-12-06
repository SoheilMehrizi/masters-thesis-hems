"""P8.7 summary: direct LLM home scheduling vs the LLM-orchestrated workflow, same live model.

Direct arm: outputs/live_p87/<model>/direct-home-v1/handover_cohort_v3 (run_live_p87.py).
Orchestrated arm (full) and diagnosis-free replanning: the live H1 runs of the SAME episodes
(outputs/live_h1/<model>/d1-explicit-routes-v2/handover_cohort_v3/hierarchical).
Every run is compacted and scored exactly as the campaign scores scripted runs
(run_campaign.compact + summarize_campaign.run_record, verified recovery from the handover
step, eps_T = 0); recoverability comes from the campaign's oracle witness for the episode.
Model usage (calls, tokens, provider seconds) and gate interventions are read from the raw runs.
Development windows only.

    python scripts/simulation/summarize_live_p87.py --model gpt-6-luna
Writes reports/experiments/live_p87_<slug>.csv and .json
"""
import argparse
import json
from pathlib import Path
import sys

import numpy as np
import pandas as pd

from hems_sim.paths import ROOT

sys.path.insert(0, str(Path(__file__).resolve().parent))
from run_campaign import compact  # noqa: E402
from summarize_campaign import REFERENCE, run_record  # noqa: E402

ARMS = {'direct_llm': 'outputs/live_p87/{slug}/direct-home-v1/handover_cohort_v3',
        'full': 'outputs/live_h1/{slug}/d1-explicit-routes-v2/handover_cohort_v3/hierarchical',
        'diagnosis_free': 'outputs/live_h1/{slug}/d1-explicit-routes-v2/handover_cohort_v3/hierarchical'}


def usage(raw):
    events = [e for d in raw['decisions'] for e in (d.get('model_events') or [])]
    tokens = [(e.get('input_tokens'), e.get('output_tokens')) for e in events]
    gate = [g for row in raw['rows'] for g in (row.get('gate') or [])] if raw['rows'] and 'gate' in raw['rows'][0] else []
    return dict(model_calls=len(events),
                accepted=sum(e.get('status') in ('chosen', 'accepted') for e in events),
                abstained=sum(e.get('status') in ('abstained',) for e in events),
                invalid=sum(e.get('status') in ('invalid_output', 'invalid_reply') for e in events),
                provider_failures=sum(e.get('status') == 'provider_failure' for e in events),
                input_tokens=sum(t[0] or 0 for t in tokens), output_tokens=sum(t[1] or 0 for t in tokens),
                provider_seconds=sum(e.get('elapsed_seconds') or e.get('latency_seconds') or 0. for e in events),
                gate_entries=len(gate))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--model', default='gpt-6-luna')
    args = parser.parse_args()
    slug = ''.join(c if c.isalnum() else '-' for c in args.model)
    cohort = {(e['condition'], e['building'], e['start'], e['seed'], e['scenario']): e
              for e in json.loads((ROOT / 'configs/simulation/handover_cohort_v3.json').read_text())['entries']}
    direct = {p.stem.rsplit('-', 1)[0] for p in (ROOT / ARMS['direct_llm'].format(slug=slug)).glob('*.json')}
    records = []
    for arm, folder in ARMS.items():
        for path in sorted((ROOT / folder.format(slug=slug)).glob(f'*-{arm}.json')):
            episode = path.stem[:-len(arm) - 1]
            if episode not in direct:
                continue  # compare on the episodes both arms ran
            start, seed, scenario = episode.split('-', 2)
            raw = json.loads(path.read_text(encoding='utf-8'))
            base = dict(study='handover_v3', split='development', start=int(start), seed=int(seed), scenario=scenario,
                        method=arm, tariff='tou', onset_step=16, condition='clean', variant='', building=REFERENCE)
            record = run_record(dict(compact(raw), **base, status='completed'), cohort)
            record.update(usage(raw))
            records.append(record)
    frame = pd.DataFrame(records)
    campaign = pd.read_csv(ROOT / 'reports/experiments/campaign_v3_runs.csv.gz', low_memory=False)
    campaign = campaign[(campaign.study == 'handover_v3') & (campaign.condition.fillna('clean') == 'clean')
                        & (campaign.building.fillna(REFERENCE) == REFERENCE)]
    oracle = (campaign[campaign.method == 'oracle_witness'].drop_duplicates(['start', 'seed', 'scenario'])
              .set_index(['start', 'seed', 'scenario'])[['restored', 'cohort']]
              .rename(columns={'restored': 'oracle_restored', 'cohort': 'campaign_cohort'}))
    frame = frame.join(oracle, on=['start', 'seed', 'scenario'])
    out = ROOT / 'reports/experiments' / f'live_p87_{slug}'
    frame.to_csv(out.with_suffix('.csv'), index=False)
    recoverable = frame[frame.campaign_cohort == 'reactive, recoverable']
    summary = dict(model=args.model, episodes=int(frame[frame.method == 'direct_llm'].shape[0]),
                   recoverable_episodes=int(recoverable[recoverable.method == 'direct_llm'].shape[0]), arms={})
    for arm, group in frame.groupby('method'):
        rec = recoverable[recoverable.method == arm]
        summary['arms'][arm] = dict(
            episodes=len(group), verified_recovery=float(rec.restored.mean()) if len(rec) else None,
            comfort_dh=float(group.comfort_dh.mean()), cost=float(group.cost.mean()),
            ev_shortfall_kwh=float(group.ev_shortfall_kwh.fillna(0).mean()),
            fallback_intervals=float(group.fallback_intervals.mean()),
            model_calls=float(group.model_calls.mean()), accepted_share=float(group.accepted.sum() / max(1, group.model_calls.sum())),
            invalid=int(group.invalid.sum()), abstained=int(group.abstained.sum()),
            provider_failures=int(group.provider_failures.sum()),
            tokens=float((group.input_tokens + group.output_tokens).mean()),
            provider_seconds=float(group.provider_seconds.mean()))
    # Paired recovery difference (orchestrated minus direct) on recoverable episodes, episode bootstrap.
    pivot = recoverable.pivot_table(index=['start', 'seed', 'scenario'], columns='method', values='restored')
    if {'full', 'direct_llm'} <= set(pivot.columns):
        diff = (pivot['full'] - pivot['direct_llm']).dropna().to_numpy()
        rng = np.random.default_rng(2026)
        boots = [rng.choice(diff, len(diff)).mean() for _ in range(10000)] if len(diff) else [np.nan]
        summary['full_minus_direct'] = dict(pairs=len(diff), estimate=float(diff.mean()) if len(diff) else None,
                                            ci95=[float(np.quantile(boots, .025)), float(np.quantile(boots, .975))])
    out.with_suffix('.json').write_text(json.dumps(summary, indent=1) + '\n', encoding='utf-8')
    print(json.dumps(summary, indent=1))


if __name__ == '__main__':
    main()
