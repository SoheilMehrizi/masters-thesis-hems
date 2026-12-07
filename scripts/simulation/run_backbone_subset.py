"""P8.11 amendment 1: Claude + Gemini on a 16-episode subset (configs/simulation/backbone_amendment1.json).

Researcher instruction 2026-12-07: "run on Claude and Gemini only for 16 episodes, i don't have enough
budget". The frozen runner (run_backbone_heldout.py, unchanged) is executed with two restrictions, both
fixed in the amendment before any further run:
  * run_backbones = the amendment's backbones;
  * episodes = the first entry of every (window, seed) pair in the frozen cohort order (8 test windows x
    seeds 2024/2025 = 16 episodes); the derived list must equal the amendment's list.
Runs already saved under outputs/backbone_heldout/<backbone>/ are resumed (reused) as before.

    python scripts/simulation/run_backbone_subset.py --confirm-live
Then scripts/simulation/analyze_backbone_subset.py
"""
import json
import sys

from hems_sim.paths import ROOT

sys.path.insert(0, str(ROOT / 'scripts/simulation'))
import run_backbone_heldout as frozen  # noqa: E402

AMENDMENT = ROOT / 'configs/simulation/backbone_amendment1.json'
SUBSET = ROOT / 'outputs/backbone_heldout/cohort_subset16.json'


def episode_name(entry):
    return f"{entry['start']}-{entry['seed']}-{entry['scenario']}"


def first_per_window_seed(entries):
    """First entry of each (start, seed) pair, in the frozen cohort order."""
    chosen, seen = [], set()
    for entry in entries:
        if (entry['start'], entry['seed']) not in seen:
            seen.add((entry['start'], entry['seed']))
            chosen.append(entry)
    return chosen


def load_amendment():
    from hems_sim.experiments.protocol_freeze import file_digest
    amendment = json.loads(AMENDMENT.read_text(encoding='utf-8'))
    if amendment.get('status') != 'frozen' or not (amendment.get('approval') or {}).get('reviewer'):
        raise SystemExit('Backbone amendment is not approved')
    for relative, expected in amendment['frozen_files'].items():
        if file_digest(relative) != expected:
            raise SystemExit(f'Amendment frozen file changed: {relative}')
    return amendment


def subset_cohort(amendment):
    cohort = json.loads(frozen.COHORT.read_text(encoding='utf-8'))
    entries = first_per_window_seed(cohort['entries'])
    if [episode_name(e) for e in entries] != amendment['episodes']:
        raise SystemExit('Derived subset differs from the amendment episode list')
    return dict(cohort, entries=entries, subset_rule=amendment['subset_rule'])


def main():
    amendment = load_amendment()
    original = frozen.load_backbone_freeze

    def amended():
        manifest = original()  # validates the v1 freeze, its files and the 64-episode cohort hash
        assert set(amendment['run_backbones']) <= set(manifest['design']['run_backbones'])
        manifest['design']['run_backbones'] = list(amendment['run_backbones'])
        manifest['freeze_id'] = f"{manifest['freeze_id']}+{amendment['amendment_id']}"
        SUBSET.write_text(json.dumps(subset_cohort(amendment), indent=1) + '\n', encoding='utf-8')
        frozen.COHORT = SUBSET  # read by the runner only after validation
        return manifest

    frozen.load_backbone_freeze = amended
    frozen.main()


if __name__ == '__main__':
    main()
