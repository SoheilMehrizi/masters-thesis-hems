"""Inventory of the local, git-ignored raw outputs (outputs/) that feed the committed results.

Raw per-episode outputs are not in git (size) and are not uploaded anywhere. This script records, per top-level
folder of outputs/, the file count, total size and newest modification time, plus for the folders behind
committed results the result files they feed and the command that regenerates them. It reads no file contents.

    python scripts/setup/build_outputs_manifest.py
Writes reports/setup/outputs_manifest.json
"""
import json
import os
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUTPUTS = ROOT / 'outputs'
REPORT = ROOT / 'reports/setup/outputs_manifest.json'

# folder -> (committed results it feeds, regeneration command, freeze that governs it)
FEEDS = {
    'campaign': (['reports/experiments/campaign_v3_*', 'reports/experiments/heldout_v1_*'],
                 'python scripts/simulation/run_campaign.py (development and --split test, see report section 11)',
                 'protocol_freeze_v1'),
    'heldout_logs': (['reports/experiments/heldout_v1_*'], 'console logs of the held-out run', 'protocol_freeze_v1'),
    'jev_heldout': (['reports/experiments/jev_heldout_gpt-6-luna.json'],
                    'python scripts/simulation/run_jev_heldout.py --confirm-live', 'jev freeze (closed)'),
    'backbone_heldout': (['reports/experiments/backbone_heldout.json', 'reports/experiments/backbone_subset16.*'],
                         'python scripts/simulation/run_backbone_subset.py --confirm-live',
                         'backbone freeze v1 + backbone_amendment1 (closed)'),
    'handler_heldout': (['reports/experiments/handler_heldout.json'],
                        'python scripts/simulation/run_handler_heldout.py', 'handler freeze (closed)'),
    'comfort_handler': (['reports/experiments/handler_heldout.json'], 'development runs of the comfort handler', None),
    'filter_heldout': (['reports/experiments/filter_heldout.json', 'reports/experiments/filter_heldout.csv.gz'],
                       'python scripts/simulation/run_filter_heldout.py', 'filter_freeze_v1 (closed)'),
    'filter_heldout_v2': (['reports/experiments/filter_heldout_v2.json', 'reports/experiments/filter_heldout_v2.csv.gz'],
                          'python scripts/simulation/run_filter_heldout_v2.py', 'filter_freeze_v2'),
    'observation_filter': (['reports/experiments/observation_filter_dev.json'],
                           'python scripts/simulation/tune_observation_filter.py', None),
    'live_jev': (['reports/experiments/live_jev_*'], 'live Jev development runs', None),
    'live_h1': (['reports/experiments/live_h1_*'], 'live H1 coordination runs', None),
    'live_p87': (['reports/experiments/live_p87_gpt-6-luna.json'], 'live P8.7 runs', None),
    'live_pilot': (['reports/experiments/live_pilot_*'], 'live model pilot runs', None),
    'jev_traces': (['reports/experiments/jev_traces_*'], 'Jev trace collection', None),
}
SCRATCH = {'home_dispatch': 'per-run dispatch databases written by home_runtime; no committed result reads them'}


def folder_stats(path):
    count = size = 0
    newest = 0.0
    stack = [path]
    while stack:
        with os.scandir(stack.pop()) as entries:
            for entry in entries:
                if entry.is_dir(follow_symlinks=False):
                    stack.append(entry.path)
                elif entry.is_file(follow_symlinks=False):
                    st = entry.stat(follow_symlinks=False)
                    count, size, newest = count + 1, size + st.st_size, max(newest, st.st_mtime)
    return count, size, newest


def main():
    folders = {}
    for entry in sorted(OUTPUTS.iterdir()):
        if not entry.is_dir():
            continue
        count, size, newest = folder_stats(entry)
        row = dict(files=count, megabytes=round(size / 2**20, 1),
                   newest_utc=datetime.fromtimestamp(newest, timezone.utc).strftime('%Y-%m-%d') if count else None)
        if entry.name in FEEDS:
            feeds, command, freeze = FEEDS[entry.name]
            row.update(feeds=feeds, regenerate=command, freeze=freeze)
        if entry.name in SCRATCH:
            row.update(role='scratch', note=SCRATCH[entry.name])
        folders[entry.name] = row
    loose = sorted(p.name for p in OUTPUTS.iterdir() if p.is_file())
    manifest = dict(
        note=('outputs/ is git-ignored and kept only on the researcher machine; nothing is uploaded. Committed '
              'results in reports/experiments/ are the analysis inputs of the report and notebook. Rerunning a '
              'closed freeze needs that freeze\'s commit (see agent/agent.md freeze register and report section 11). '
              'Live (LLM) runs cost API credit and are not bit-reproducible.'),
        folders=folders, loose_files=loose)
    REPORT.write_text(json.dumps(manifest, indent=1) + '\n', encoding='utf-8')
    total = sum(r['files'] for r in folders.values())
    print(f'{len(folders)} folders, {total} files, {sum(r["megabytes"] for r in folders.values()):.0f} MB')


if __name__ == '__main__':
    main()
