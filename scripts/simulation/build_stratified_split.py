"""Draft a season-stratified split candidate (researcher decision 2026-11-30).

Every split gets windows from all four seasons, so season is no longer
confounded with split. Constraints, all enforced and recorded:

* rows already exposed (pilot exposures, the run fit/calibration/development
  windows including their history and forecast margins) keep their original
  split and are never reassigned, so no previously seen row moves to test;
* new test windows never overlap any exposed row;
* windows (history + transitions + forecast lead) never overlap each other;
* the result is a CANDIDATE: status pending_researcher_approval, test access
  stays disabled, and nothing is executed.

Seasons use meteorological months on the hourly 2018 AMY row index
(row 0 = 1 January 00:00 dataset label; civil-clock mapping unverified).
"""
import argparse
import json
from pathlib import Path

HOURS_PER_DAY = 24
MONTH_DAYS = (31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)
SEASON_MONTHS = {'winter': (12, 1, 2), 'spring': (3, 4, 5), 'summer': (6, 7, 8), 'autumn': (9, 10, 11)}
SPLITS = ('fit', 'calibration', 'development', 'test')


def month_of(row):
    day = row // HOURS_PER_DAY
    for month, days in enumerate(MONTH_DAYS, start=1):
        if day < days:
            return month
        day -= days
    raise ValueError('Row outside one non-leap year')


def season_of(row):
    month = month_of(row)
    return next(season for season, months in SEASON_MONTHS.items() if month in months)


def build(expansion, manifest, *, per_season, stride):
    lookback, lead, transitions = (expansion[k] for k in ('lookback_rows', 'forecast_lead_rows', 'transitions'))

    def span(start):
        return start - lookback, start + transitions + lead + 1

    exposed = [(p['start'], p['end_exclusive']) for p in manifest['pilot_exposures']]
    windows = {split: {season: [] for season in SEASON_MONTHS} for split in SPLITS}
    occupied = []
    # 1. Keep every previously approved window in its original split.
    for split, starts in expansion['physical_group_starts'].items():
        for start in starts:
            low, high = span(start)
            if season_of(start) != season_of(start + transitions):
                raise ValueError(f'Existing window {start} crosses a season boundary')
            windows[split][season_of(start)].append(dict(start=start, origin='existing'))
            occupied.append((low, high))
            if split != 'test':
                exposed.append((low, high))

    def free(low, high):
        return 0 <= low and high <= 8760 and all(max(low, a) >= min(high, b) for a, b in occupied)

    # 2. Fill each split/season cell to per_season windows, scanning on a fixed
    #    stride (deterministic). Test cells additionally avoid exposed rows.
    for season in SEASON_MONTHS:
        for split in SPLITS:
            cell = windows[split][season]
            for start in range(lookback, 8760, stride):
                if len(cell) >= per_season:
                    break
                low, high = span(start)
                if season_of(start) != season or season_of(start + transitions) != season or not free(low, high):
                    continue
                if split == 'test' and any(max(low, a) < min(high, b) for a, b in exposed):
                    continue
                # Same rule as split_roster: evaluation windows avoid pilot exposures.
                if split in ('calibration', 'test') and any(max(low, p['start']) < min(high, p['end_exclusive'])
                                                            for p in manifest['pilot_exposures']):
                    continue
                cell.append(dict(start=start, origin='new'))
                occupied.append((low, high))
            if len(cell) < per_season:
                raise ValueError(f'Not enough free rows for {split}/{season}')
            del cell[per_season:]  # existing windows beyond the quota are kept below
    return windows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--root', default='.')
    parser.add_argument('--per-season', type=int, default=2)
    parser.add_argument('--stride', type=int, default=24)
    parser.add_argument('--output', default='configs/simulation/stratified_split_candidate_v2.json')
    args = parser.parse_args()
    root = Path(args.root)
    expansion = json.loads((root / 'configs/simulation/notebook_study_candidate_v1.json').read_text())
    manifest = json.loads((root / 'configs/simulation/benchmark_split_candidate_v1.json').read_text())
    windows = build(expansion, manifest, per_season=args.per_season, stride=args.stride)
    retained = {split: [w for season in windows[split].values() for w in season if w['origin'] == 'existing']
                for split in SPLITS}
    dropped = {split: sorted(set(expansion['physical_group_starts'][split])
                             - {w['start'] for w in retained[split]}) for split in SPLITS}
    candidate = dict(
        version='stratified-split-candidate-v2',
        status='pending_researcher_approval',
        supersedes_on_approval='notebook-study-candidate-v1',
        test_access_enabled=False,
        transitions=expansion['transitions'], lookback_rows=expansion['lookback_rows'],
        forecast_lead_rows=expansion['forecast_lead_rows'], seeds=expansion['seeds'],
        season_definition='meteorological months on the 2018 AMY hourly row index; civil clock unverified',
        windows_per_split_and_season=args.per_season,
        physical_group_starts={split: sorted(w['start'] for season in windows[split].values() for w in season)
                               for split in SPLITS},
        season_of_window={split: {str(w['start']): season for season, cell in windows[split].items() for w in cell}
                          for split in SPLITS},
        existing_windows_retained_in_original_split=True,
        existing_windows_not_selected=dropped,
        reserved_test_scenario_note=('The reserved autumn heating + PV-overforecast scenario still needs heating '
                                     'demand; keep it on autumn/winter test windows.'),
        inference_unit='physical window; seeds nested',
    )
    out = root / args.output
    out.write_text(json.dumps(candidate, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(candidate['physical_group_starts'], indent=1))
    print('not selected:', dropped)


if __name__ == '__main__':
    main()
