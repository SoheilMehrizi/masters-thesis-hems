"""Freeze point gates from labeled Jev decision traces on assigned development splits."""

import argparse
from collections import defaultdict
from hashlib import sha256
import json
from math import inf, isfinite
from pathlib import Path

from hems_sim.paths import ROOT
from hems_sim.simulation.benchmark_sampling import split_access, split_roster, validate_splits


POINTS = ('D1', 'D2', 'D5')
CASES = {'routine', 'error_recovery', 'ambiguous'}
SPLIT_PATH = ROOT / 'configs/simulation/benchmark_split_candidate_v1.json'


def summarize(rows, threshold):
    accepted = [row for row in rows if row['choice'] is not None and row['confidence'] >= threshold]
    errors = sum(row['choice'] not in row['accepted_choices'] for row in accepted)
    return {'samples': len(rows), 'accepted': len(accepted), 'errors': errors,
            'coverage': len(accepted) / len(rows), 'accepted_error': errors / len(accepted) if accepted else None}


def freeze(rows, roster, *, model, max_error, min_accepted, transitions):
    if (not isinstance(model, str) or not model.strip()
            or type(max_error) not in (int, float) or not 0 <= max_error < 1
            or type(min_accepted) is not int or min_accepted < 1
            or type(transitions) is not int or transitions < 1):
        raise ValueError('Specify a model, valid accepted error limit and positive support requirement')
    validate_splits(list(roster.values()))
    groups = defaultdict(list)
    seen = set()
    provenance_splits = {}
    for row in rows:
        split, point, case = (row[key] for key in ('split', 'point', 'case'))
        if split not in ('fit', 'calibration') or point not in POINTS or case not in CASES:
            raise ValueError('Only fit and calibration traces for D1, D2 and D5 are eligible')
        assignment = split_access(roster, split, row['episode_id'], row['decision_row'])
        if not assignment['start'] <= row['decision_row'] < assignment['start'] + transitions:
            raise ValueError('Decision outside the episode transition window')
        identity = (row['episode_id'], row['decision_row'], point)
        confidence = row['confidence']
        provenance = (row['trace_id'], row['label_id'])
        candidates, accepted, choice = (row[key] for key in ('candidates', 'accepted_choices', 'choice'))
        if (identity in seen or row['model'] != model or not all(isinstance(item, str) and item for item in provenance)
                or not isinstance(candidates, list) or not candidates or not isinstance(accepted, list)
                or not all(isinstance(item, str) and item for item in [*candidates, *accepted])
                or len(candidates) != len(set(candidates)) or not set(accepted) <= set(candidates)
                or len(accepted) != len(set(accepted))
                or (choice is not None and choice not in candidates)
                or type(confidence) not in (int, float) or not isfinite(confidence) or not 0 <= confidence <= 1):
            raise ValueError('Invalid decision, model, label or provenance')
        for kind, identifier in zip(('trace', 'label'), provenance, strict=True):
            previous = provenance_splits.setdefault((kind, identifier), split)
            if previous != split:
                raise ValueError('Trace or label provenance reused across fit and calibration')
        seen.add(identity)
        groups[point, split].append(row)
    gates = {}
    for point in POINTS:
        fit, calibration = groups[point, 'fit'], groups[point, 'calibration']
        if any({row['case'] for row in group} != CASES for group in (fit, calibration)):
            raise ValueError(f'{point} requires routine, ambiguous and error-recovery traces in both splits')

        def qualifies(result):
            return result['accepted'] >= min_accepted and result['accepted_error'] <= max_error

        thresholds = sorted({row['confidence'] for row in fit if row['choice'] is not None})
        threshold = next((value for value in thresholds if qualifies(summarize(fit, value))), inf)
        fit_stats, calibration_stats = summarize(fit, threshold), summarize(calibration, threshold)
        if not isfinite(threshold) or not qualifies(calibration_stats):
            raise ValueError(f'{point} failed its independent calibration acceptance rule')
        gates[point] = {'minimum_confidence': threshold, 'fit': fit_stats, 'calibration': calibration_stats,
                       'by_case': {split: {case: summarize([row for row in group if row['case'] == case], threshold)
                                           for case in sorted(CASES)}
                                   for split, group in (('fit', fit), ('calibration', calibration))}}
    return gates


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('traces', type=Path, help='JSON array of labeled decision traces')
    parser.add_argument('output', type=Path, help='New artifact path')
    parser.add_argument('--model', required=True)
    parser.add_argument('--max-error', type=float, required=True)
    parser.add_argument('--min-accepted', type=int, required=True)
    args = parser.parse_args()
    trace_bytes, split_bytes = args.traces.read_bytes(), SPLIT_PATH.read_bytes()
    split = json.loads(split_bytes)
    artifact = {'schema': 'hems-jev-gate-v1', 'model': args.model, 'max_error': args.max_error,
                'min_accepted': args.min_accepted, 'trace_sha256': sha256(trace_bytes).hexdigest(),
                'split_sha256': sha256(split_bytes).hexdigest(),
                'gates': freeze(json.loads(trace_bytes), split_roster(split), model=args.model,
                                max_error=args.max_error, min_accepted=args.min_accepted,
                                transitions=split['transitions'])}
    artifact['version'] = sha256(json.dumps(artifact, sort_keys=True).encode()).hexdigest()
    with args.output.open('x', encoding='utf-8') as stream:
        stream.write(json.dumps(artifact, indent=2, sort_keys=True) + '\n')


if __name__ == '__main__':
    main()
