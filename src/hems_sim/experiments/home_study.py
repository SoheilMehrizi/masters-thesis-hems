"""Matched development assignment accounting, without post-hoc exclusions."""
from collections import defaultdict


METRICS = ('comfort_degree_hours', 'energy_cost', 'physical_violation_intervals', 'fallback_intervals')


def paired_summary(assignments, reference='full'):
    groups = defaultdict(dict)
    identities = set()
    for row in assignments:
        identity = (row['split'], row['scenario'], row['seed'], row['method'])
        if identity in identities:
            raise ValueError('Duplicate method assignment')
        identities.add(identity)
        groups[identity[:3]][row['method']] = row
    methods = sorted({row['method'] for row in assignments} - {reference})
    comparisons = []
    for method in methods:
        paired, incomplete = [], []
        for key, group in sorted(groups.items()):
            left, right = group.get(reference), group.get(method)
            if left is None or right is None or left['status'] != 'completed' or right['status'] != 'completed':
                incomplete.append({'group': key, 'reference_status': left['status'] if left else 'missing',
                                   'comparison_status': right['status'] if right else 'missing'})
                continue
            paired.append({'group': key, 'differences_full_minus_comparison': {
                metric: left['metrics'][metric] - right['metrics'][metric] for metric in METRICS}})
        comparisons.append(dict(reference=reference, method=method, assigned_groups=len(groups),
                                complete_pairs=len(paired), incomplete=incomplete, pairs=paired,
                                inference='descriptive development differences; no final confidence interval'))
    return comparisons
