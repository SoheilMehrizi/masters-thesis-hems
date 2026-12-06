"""Freeze Jev confidence gates from replay-labelled traces on stratified_split_v2 (P7.9, 2026-12-06).

Same acceptance rule as calibrate_jev_gates.py (summarize() is reused): for each decision point
the lowest confidence threshold whose ACCEPTED answers on fit traces number at least
--min-accepted with accepted error at most --max-error; the threshold must then meet the same
limits on the independent calibration traces. Differences from the v1 script, which validated
against the retired benchmark_split_candidate_v1 roster (one window per split):
  * traces must come from fit / calibration windows of stratified_split_v2, inside the window;
  * a point that cannot meet the limits gets NO gate (status 'no_gate': Jev always defers to the
    LLM there), as approved 2026-12-06, instead of aborting the whole freeze;
  * a split without traces of some case is reported, not fatal (case coverage is disclosed).

    .\\.venv\\Scripts\\python.exe scripts\\simulation\\calibrate_jev_gates_v2.py reports\\experiments\\jev_traces_labeled.json configs\\simulation\\jev_gates_v1.json --model typesafe/jev-1.14 --max-error 0.10 --min-accepted 30
"""
import argparse
from collections import defaultdict
from hashlib import sha256
import json
from math import inf, isfinite
from pathlib import Path
import sys

from hems_sim.paths import ROOT

sys.path.insert(0, str(ROOT / 'scripts/simulation'))
from calibrate_jev_gates import CASES, POINTS, summarize  # noqa: E402

SPLIT_PATH = ROOT / 'configs/simulation/stratified_split_v2.json'


def freeze(rows, split, *, model, max_error, min_accepted):
    if not 0 <= max_error < 1 or min_accepted < 1:
        raise ValueError('Invalid acceptance limits')
    starts = split['physical_group_starts']
    groups, seen, provenance = defaultdict(list), set(), {}
    for row in rows:
        name, point, case = row['split'], row['point'], row['case']
        if name not in ('fit', 'calibration') or point not in POINTS or case not in CASES:
            raise ValueError('Only fit and calibration traces for D1, D2 and D5 are eligible')
        start = int(row['episode_id'].split(':')[1])
        if start not in starts[name] or not start <= row['decision_row'] < start + split['transitions']:
            raise ValueError('Trace outside its assigned split window')
        identity = (row['episode_id'], row['decision_row'], point)
        candidates, accepted, choice, confidence = (row[k] for k in ('candidates', 'accepted_choices', 'choice',
                                                                    'confidence'))
        if (identity in seen or row['model'] != model or not set(accepted) <= set(candidates)
                or (choice is not None and choice not in candidates)
                or type(confidence) not in (int, float) or not isfinite(confidence) or not 0 <= confidence <= 1):
            raise ValueError(f'Invalid decision, model or label: {identity}')
        for kind in ('trace_id', 'label_id'):
            if provenance.setdefault((kind, row[kind]), name) != name:
                raise ValueError('Trace or label provenance reused across fit and calibration')
        seen.add(identity)
        groups[point, name].append(row)
    gates = {}
    for point in POINTS:
        fit, calibration = groups[point, 'fit'], groups[point, 'calibration']

        def qualifies(result):
            return result['accepted'] >= min_accepted and result['accepted_error'] <= max_error

        thresholds = sorted({row['confidence'] for row in fit if row['choice'] is not None})
        threshold = next((value for value in thresholds if qualifies(summarize(fit, value))), inf)
        gate = dict(case_coverage={n: sorted({r['case'] for r in g}) for n, g in (('fit', fit), ('calibration', calibration))},
                    unconditional={n: summarize(g, 0.) if g else None for n, g in (('fit', fit), ('calibration', calibration))})
        if not isfinite(threshold):
            gate.update(status='no_gate', reason='no fit threshold meets the limits')
        else:
            fit_stats = summarize(fit, threshold)
            calibration_stats = summarize(calibration, threshold) if calibration else None
            ok = calibration_stats is not None and calibration_stats['accepted'] > 0 and qualifies(calibration_stats)
            gate.update(status='gate' if ok else 'no_gate',
                        reason=None if ok else 'threshold failed the independent calibration rule',
                        minimum_confidence=threshold if ok else None, candidate_threshold=threshold,
                        fit=fit_stats, calibration=calibration_stats,
                        by_case={n: {c: summarize([r for r in g if r['case'] == c], threshold)
                                     for c in sorted(CASES) if any(r['case'] == c for r in g)}
                                 for n, g in (('fit', fit), ('calibration', calibration))})
        gates[point] = gate
    return gates


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('traces', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--model', required=True)
    parser.add_argument('--max-error', type=float, required=True)
    parser.add_argument('--min-accepted', type=int, required=True)
    args = parser.parse_args()
    trace_bytes, split_bytes = args.traces.read_bytes(), SPLIT_PATH.read_bytes()
    artifact = {'schema': 'hems-jev-gate-v2', 'model': args.model, 'max_error': args.max_error,
                'min_accepted': args.min_accepted, 'labels': 'replay, zero lexicographic regret, H = 3 h',
                'trace_sha256': sha256(trace_bytes).hexdigest(), 'split_sha256': sha256(split_bytes).hexdigest(),
                'gates': freeze(json.loads(trace_bytes), json.loads(split_bytes), model=args.model,
                                max_error=args.max_error, min_accepted=args.min_accepted)}
    artifact['version'] = sha256(json.dumps(artifact, sort_keys=True).encode()).hexdigest()
    with args.output.open('x', encoding='utf-8') as stream:
        stream.write(json.dumps(artifact, indent=2, sort_keys=True) + '\n')
    print(json.dumps({p: {k: g.get(k) for k in ('status', 'minimum_confidence', 'candidate_threshold')}
                      for p, g in artifact['gates'].items()}, indent=1))


if __name__ == '__main__':
    main()
