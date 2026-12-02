"""Pack campaign run records into one gzip JSON-lines file.

    python scripts/simulation/pack_campaign.py outputs/campaign/campaign_v2 reports/experiments/houses_runs.jsonl.gz --study houses
"""
import argparse
import gzip
import json
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('source')
    parser.add_argument('target')
    parser.add_argument('--study', help='keep only this study')
    args = parser.parse_args()
    files = sorted(Path(args.source).glob('*.json'))
    kept = failed = 0
    with gzip.open(args.target, 'wt', encoding='utf-8') as handle:
        for path in files:
            text = path.read_text(encoding='utf-8').strip()
            record = json.loads(text)
            if args.study and record.get('study') != args.study:
                continue
            kept += 1
            failed += record.get('status') != 'completed'
            handle.write(text + '\n')
    print(f'{kept} runs packed ({failed} not completed) -> {args.target}')


if __name__ == '__main__':
    main()
