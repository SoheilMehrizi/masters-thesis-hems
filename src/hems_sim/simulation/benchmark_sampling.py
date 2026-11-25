"""Deterministic candidate selection and split leakage checks."""

from collections import defaultdict
from random import Random


def sample_by_stratum(candidates, count, seed):
    if count < 1:
        raise ValueError('Count must be positive')
    strata = defaultdict(list)
    identities = set()
    for candidate in candidates:
        identity = candidate['id']
        if identity in identities:
            raise ValueError(f'Duplicate candidate: {identity}')
        identities.add(identity)
        strata[candidate['stratum']].append(candidate)
    rng = Random(seed)
    selected = []
    for stratum, population in sorted(strata.items()):
        if len(population) < count:
            raise ValueError(f'Insufficient coverage in {stratum}')
        selected.extend(rng.sample(sorted(population, key=lambda row: row['id']), count))
    return selected


def validate_splits(records, *, required_splits=('fit', 'calibration', 'development', 'test')):
    """Reject cross-split access to the same physical or semantic evidence."""
    used = {record['split'] for record in records}
    if used != set(required_splits):
        raise ValueError('Missing or unknown split')
    for index, record in enumerate(records):
        if record['access_start'] >= record['access_end']:
            raise ValueError('Expected a nonempty half-open access interval')
        if record.get('generalization') and record['split'] != 'test':
            raise ValueError('Generalization record outside test')
        for other in records[:index]:
            if record['split'] == other['split']:
                continue
            same_experiment = record['physical_group'] == other['physical_group']
            same_request = record['template_family'] == other['template_family']
            overlap = (record['series'] == other['series']
                       and max(record['access_start'], other['access_start'])
                       < min(record['access_end'], other['access_end']))
            if same_experiment or same_request or overlap:
                raise ValueError(f"Cross-split evidence overlap: {record['id']} and {other['id']}")


def split_roster(manifest):
    """Derive assignments from physical groups and enforce versioned reservations."""
    def unique(values, name):
        if not values or len(set(values)) != len(values):
            raise ValueError(f'Expected distinct {name}')

    groups = manifest['groups']
    unique([group['id'] for group in groups], 'physical groups')
    lookback, lead, transitions = (manifest[name] for name in ('lookback_rows', 'forecast_lead_rows', 'transitions'))
    if (any(type(value) is not int for value in (lookback, lead, transitions))
            or lookback < 0 or lead < 0 or transitions < 1):
        raise ValueError('Invalid history, forecast or transition row budget')
    seeds, slots = manifest['seeds'], manifest['paraphrase_slots']
    unique(seeds, 'seeds')
    unique(slots, 'paraphrase slots')
    reserved = set(manifest['reserved_scenarios'])
    if reserved != set(manifest['reservation_details']):
        raise ValueError('Every held-out reservation needs an exact recipe')
    rows = []
    for group in groups:
        start = group['start']
        if type(start) is not int:
            raise ValueError('Physical group starts must be integer rows')
        access_start = start - lookback
        access_end = start + transitions + lead + 1
        if not 0 <= access_start <= start < access_end <= 8760:
            raise ValueError('Invalid physical access window')
        scenario = group.get('scenario')
        if (scenario in reserved) != bool(group.get('generalization')):
            raise ValueError('Reserved scenario and generalization flag disagree')
        if scenario in reserved and group['split'] != 'test':
            raise ValueError('Reserved scenario outside test')
        if group['split'] in ('calibration', 'test'):
            for pilot in manifest['pilot_exposures']:
                if max(access_start, pilot['start']) < min(access_end, pilot['end_exclusive']):
                    raise ValueError('Evaluation window overlaps a pilot exposure')
        rows.extend(dict(group, id=f"{group['id']}:{seed}:{slot}", physical_group=group['id'], seed=seed,
                         paraphrase_slot=slot, series=manifest['series'], access_start=access_start,
                         access_end=access_end) for seed in seeds for slot in slots)
    if reserved != {row.get('scenario') for row in rows if row.get('generalization')}:
        raise ValueError('Missing test reservation')
    validate_splits(rows)
    return {row['id']: row for row in rows}


def split_access(roster, split, episode_id, row):
    """Check one requested row against the assigned split and physical window."""
    assignment = roster.get(episode_id)
    if (type(row) is not int or assignment is None or assignment['split'] != split
            or not assignment['access_start'] <= row < assignment['access_end']):
        raise ValueError('Evidence request falls outside its assigned split or window')
    return assignment
