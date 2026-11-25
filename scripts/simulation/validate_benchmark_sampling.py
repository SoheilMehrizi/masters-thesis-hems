"""Produce review candidates and exercise grouped split rejection rules."""

import json
import re

from hems_sim.simulation.benchmark_sampling import sample_by_stratum, validate_splits
from hems_sim.simulation.environment import ROOT


def reconcile_reviews(candidates, reviews):
    by_id = {row['id']: row for row in candidates}
    disagreements = []
    reviewed = set()
    for row in reviews:
        item = by_id[row['id']]
        if row['request_en'] != item['request_en']:
            raise ValueError(f"Review text has changed: {row['id']}")
        if row['decision'] not in ('accept', 'needs_clarification', 'reject') or not row['reviewer'].strip():
            raise ValueError('Invalid human review record')
        expected = 'needs_clarification' if 'rejection_reason' in item else 'accept'
        if row['decision'] != expected or row.get('annotation') != item.get('expected_annotation'):
            disagreements.append(dict(review=row, expected=expected, fixture=item.get('expected_annotation')))
        reviewed.add(row['id'])
    return disagreements, sorted(set(by_id)-reviewed)


def main():
    fixture = json.loads((ROOT/'configs/simulation/preference_drift_v1.json').read_text())
    candidates = []
    for case in fixture['cases']:
        step = case['confirmation']['step']
        changes = case['changes']
        if 'occupied_band_c' in changes:
            low, high = changes['occupied_band_c']
            target = changes['temperature_target_c']
            acceptable = (f'Starting at simulation step {step}, aim for {target:g} °C and keep the home '
                          f'between {low:g} and {high:g} °C whenever occupied.')
            alternative = (f'Whenever we are home, the temperature must stay within {low:g}–{high:g} °C. '
                           f'Use {target:g} °C as the preferred target from simulation step {step} onward, '
                           'when the new band also starts.')
            expected_numbers = [(step, target, low, high), (low, high, target, step)]
            ambiguous = f'Starting at simulation step {step}, make it warmer when we are home.'
            reason = 'Missing confirmed target and occupied temperature band'
            annotation = dict(confirmed_at_step=step, occupied_only=True, hard_band_c=[low, high],
                              soft_target_c=target)
        else:
            deadline = changes['ev_departure_step']
            percent = fixture['initial_contract']['ev_target_soc'] * 100
            acceptable = (f'At simulation step {step}, update my request: have the car at least {percent:g}% '
                          f'charged by the start of simulation step {deadline}.')
            alternative = (f'The EV must already be at {percent:g}% charge or higher when simulation '
                           f'step {deadline} begins. Apply this update at simulation step {step}.')
            expected_numbers = [(step, percent, deadline), (percent, deadline, step)]
            ambiguous = f'At simulation step {step}, get the car ready earlier.'
            reason = 'Missing explicit deadline'
            annotation = dict(confirmed_at_step=step, hard_minimum_soc=percent/100,
                              deadline_step=deadline, boundary='start_of_interval')
        stratum = case['id']
        forms = [('direct', acceptable), ('reordered', alternative)]
        for (form, text), numbers in zip(forms, expected_numbers, strict=True):
            observed = tuple(float(value) for value in re.findall(r'\d+(?:\.\d+)?', text))
            assert observed == numbers, (stratum, form, observed, numbers)
            candidates.append(dict(id=f'{stratum}-{form}', stratum=stratum, request_en=text,
                                   contract_patch=changes, confirmation=case['confirmation'],
                                   expected_annotation=annotation, review='pending'))
        candidates.append(dict(id=f'{stratum}-ambiguous', stratum=stratum, request_en=ambiguous,
                               rejection_reason=reason, review='pending'))
    eligible = [row for row in candidates if 'contract_patch' in row]
    selected = sample_by_stratum(eligible, 1, 2022)
    assert sample_by_stratum(list(reversed(eligible)), 1, 2022) == selected
    assert len(selected) == len(fixture['cases'])
    # Synthetic intervals exercise the split validator without allocating any
    # real fixture to a held-out cohort.
    groups = [dict(id=split, split=split, physical_group=split, template_family=split, series='alameda',
                   access_start=i*100, access_end=i*100+90)
              for i, split in enumerate(('fit', 'calibration', 'development', 'test'))]
    validate_splits(groups)
    rejected = []
    for name, change in [('shared_window', {'access_start': 80}),
                         ('same_physical_group', {'physical_group': 'fit'}),
                         ('shared_paraphrase_family', {'template_family': 'fit'}),
                         ('generalization_in_training', {'generalization': True})]:
        index = 0 if name == 'generalization_in_training' else 3
        variants = [dict(record) for record in groups]
        variants[index].update(change)
        try:
            validate_splits(variants)
        except ValueError:
            rejected.append(name)
        else:
            raise AssertionError(f'Leaky split accepted: {name}')
    split = json.loads((ROOT/'configs/simulation/benchmark_split_candidate_v1.json').read_text())
    physical = [dict(group, physical_group=group['id'], series=split['series'],
                     access_start=group['start']-split['lookback_rows'],
                     access_end=group['start']+split['transitions']+split['forecast_lead_rows']+1)
                for group in split['groups']]
    assert all(0 <= row['access_start'] < row['access_end'] <= 8760 for row in physical)
    for row in physical:
        if row['split'] in ('calibration', 'test'):
            assert all(max(row['access_start'], pilot['start']) >= min(row['access_end'], pilot['end_exclusive'])
                       for pilot in split['pilot_exposures']), row['id']
    validate_splits(physical)
    # All records derived from a physical group inherit its assignment.
    derived = [dict(row, id=f"{row['id']}-{seed}-{paraphrase}")
               for row in physical for seed in (2022, 2023) for paraphrase in (1, 2)]
    validate_splits(derived)
    review_path = ROOT / 'configs/simulation/request_review_v1.json'
    review = json.loads(review_path.read_text(encoding='utf-8'))
    disagreement, unreviewed = reconcile_reviews(candidates, review['reviews'])
    sample = candidates[0]
    test_review = dict(id=sample['id'], request_en=sample['request_en'], reviewer='synthetic-check', decision='reject')
    differences, _ = reconcile_reviews(candidates, [test_review])
    assert len(differences) == 1 and differences[0]['review'] == test_review
    try:
        reconcile_reviews(candidates, [{**test_review, 'request_en': 'Changed wording'}])
    except ValueError:
        pass
    else:
        raise AssertionError('Accepted review for outdated wording')
    evidence = dict(seed=2022, selected=selected, request_review_candidates=candidates,
                    human_reviews=review['reviews'], disagreements=disagreement,
                    unreviewed_ids=unreviewed,
                    split_negative_checks=rejected, split_candidate=physical,
                    derived_assignments_checked=len(derived), development_split_status=split['status'])
    (ROOT / 'reports/setup/benchmark_sampling_validation.json').write_text(
        json.dumps(evidence, indent=2, allow_nan=False), encoding='utf-8')
    print('PASS seeded review slate and four split rejection checks')


if __name__ == '__main__':
    main()
