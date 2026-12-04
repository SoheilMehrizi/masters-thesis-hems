"""Score live-LLM H1 runs exactly as the campaign scores scripted runs, and pair them.

Each live run in outputs/live_h1/<model>/<prompt>/handover_cohort_v3/<variant>/ is compacted
as run_campaign.compact() does and scored with summarize_campaign.run_record() (P8.12 verified
recovery from the handover step). Recoverability comes from the campaign's oracle witness for
the same reference-house clean episode (study handover_v3); the scripted-model run of the same
episode and arm is attached for a live-versus-scripted comparison. Development windows only.

    python scripts/simulation/summarize_live_h1.py reports/setup/live_h1_gpt-6-luna_hierarchical.json
    python scripts/simulation/summarize_live_h1.py outputs/live_h1/gpt-6-luna/<prompt>/handover_cohort_v3/hierarchical --model gpt-6-luna
The folder form scores the run files present when no receipt was written (an interrupted study).
Writes reports/experiments/live_h1_<model-slug>_<variant>.csv
"""
import argparse
import json
from pathlib import Path
import sys

import pandas as pd

from hems_sim.paths import ROOT

sys.path.insert(0, str(Path(__file__).resolve().parent))
from run_campaign import compact  # noqa: E402
from summarize_campaign import REFERENCE, run_record  # noqa: E402

KEY = ['start', 'seed', 'scenario', 'method']


def receipt_from_folder(folder, model):
    runs = []
    for path in sorted(folder.glob('*.json')):
        arm = 'diagnosis_free' if path.stem.endswith('diagnosis_free') else 'full'
        start, seed, rest = path.stem.split('-', 2)
        runs.append(dict(start=int(start), seed=int(seed), scenario=rest[:-len(arm) - 1], arm=arm, status='completed',
                         path=path.relative_to(ROOT).as_posix()))
    return dict(model=model, topology=folder.name.split('-')[0], with_d2='-d2' in folder.name, runs=runs)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('receipt', help='reports/setup/live_h1_<model>_<variant>.json, or a run folder')
    parser.add_argument('--model', help='model ID (folder form only)')
    parser.add_argument('--campaign', default='reports/experiments/campaign_v3_runs.csv.gz')
    args = parser.parse_args()
    source = (ROOT / args.receipt).resolve()
    receipt = (receipt_from_folder(source, args.model) if source.is_dir()
               else json.loads(source.read_text(encoding='utf-8')))
    cohort = {(e['condition'], e['building'], e['start'], e['seed'], e['scenario']): e
              for e in json.loads((ROOT / 'configs/simulation/handover_cohort_v3.json').read_text())['entries']}
    records = []
    for item in receipt['runs']:
        base = dict(study='handover_v3', split='development', start=item['start'], seed=item['seed'],
                    scenario=item['scenario'], method=item['arm'], tariff='tou', onset_step=16,
                    condition='clean', variant='', building=REFERENCE)
        if item['status'] != 'completed':
            record = run_record(dict(base, status='failed', error=item.get('error')), cohort)
        else:
            raw = json.loads((ROOT / item['path']).read_text(encoding='utf-8'))
            run = dict(compact(raw), **base, status='completed')
            record = run_record(run, cohort)
        record.update(calls=item.get('calls'), resumed=bool(item.get('resumed')))
        records.append(record)
    live = pd.DataFrame(records)
    campaign = pd.read_csv(ROOT / args.campaign, low_memory=False)
    campaign = campaign[(campaign.study == 'handover_v3') & (campaign.condition == 'clean')
                        & (campaign.building == REFERENCE)]
    oracle = (campaign[campaign.method == 'oracle_witness'].drop_duplicates(['start', 'seed', 'scenario'])
              .set_index(['start', 'seed', 'scenario'])['restored'].rename('oracle_restored'))
    scripted = (campaign[campaign.method.isin(['full', 'diagnosis_free'])]
                .set_index(KEY)[['restored', 'comfort_dh', 'cost', 'ev_shortfall_kwh', 'cohort']]
                .add_prefix('scripted_'))
    live = live.join(oracle, on=['start', 'seed', 'scenario']).join(scripted, on=KEY)
    live['cohort'] = live['scripted_cohort']
    live['model'] = receipt['model']
    live['variant'] = receipt['topology'] + ('-d2' if receipt.get('with_d2') else '')
    slug = ''.join(c if c.isalnum() else '-' for c in receipt['model'])
    out = ROOT / 'reports/experiments' / f"live_h1_{slug}_{live['variant'].iloc[0]}.csv"
    live.to_csv(out, index=False)
    print(len(live), 'live runs;', int((live.status != 'completed').sum()), 'not completed ->', out.relative_to(ROOT))


if __name__ == '__main__':
    main()
