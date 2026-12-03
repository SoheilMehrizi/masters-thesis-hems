"""Summarize every live-model receipt into one comparison (no API calls).

Reads reports/setup/live_home_pilot_v2.json and live_pilot_*.json (including _repN
repeats) and pairs each live episode with its scripted run. Per model it reports:
calls, reply status shares, safety-gate fallbacks, agreement with the Twin's top
choice, cost / comfort differences vs scripted, inference cost per episode
(calls, input/output tokens, model latency) and, for Jev, its confidence on
agreeing vs disagreeing hours. Repeatability: agreement between repeats of the same
episode. Writes reports/setup/live_models_summary.json.
"""
from collections import defaultdict
import json
from statistics import mean, median

from hems_sim.controllers.agent_workflow import WORKFLOW_PROMPT_VERSION
from hems_sim.paths import ROOT

SCENARIO_FALLBACKS = {'no_delivery', 'stale_plan_rejected'}


def load(path):
    return json.loads((ROOT / path).read_text(encoding='utf-8'))


def selections(run):
    return {d['local_step']: d.get('selection') for d in run['decisions'] if d.get('scored', d['local_step'] >= 14)}


def main():
    receipts = sorted((ROOT / 'reports/setup').glob('live_pilot_*.json'))
    receipts = [p for p in receipts if not p.name.endswith('_quota_run.json')]
    default = ROOT / 'reports/setup/live_home_pilot_v2.json'
    if default.exists():
        receipts.insert(0, default)
    models = defaultdict(lambda: defaultdict(list))
    repeats = defaultdict(lambda: defaultdict(list))
    for path in receipts:
        receipt = json.loads(path.read_text(encoding='utf-8'))
        model, tag = receipt['model'], receipt.get('tag')
        # Receipts from before the D1 two-route prompt (2026-12-03) are reported
        # separately, never pooled with the current workflow.
        version = receipt.get('workflow_prompt_version', 'd1-single-route-v1')
        if version != WORKFLOW_PROMPT_VERSION:
            model = f'{model} [{version}]'
        stats = models[model]
        stats['receipts'].append(path.name)
        stats['calls'].append(receipt['calls_made'])
        jev = {r['request_id']: r for r in receipt.get('jev_decisions') or []}
        for pair in receipt['pairs']:
            live, scripted = pair.get('live', {}), pair.get('scripted', {})
            if live.get('status') != 'completed' or scripted.get('status') != 'completed':
                stats['failed_pairs'].append(f"{pair['start']}-{pair['scenario']}")
                continue
            live_run, scripted_run = load(live['path']), load(scripted['path'])
            events = live_run['coordination']['events']
            for event in events:
                stats['status'].append(event['status'])
                stats['latency'].append(event['elapsed_seconds'])
                stats['input_tokens'].append(event.get('input_tokens') or 0)
                stats['output_tokens'].append(event.get('output_tokens') or 0)
                stats['by_point'].append(f"{event.get('point')}:{event['status']}"
                                         + (f":{event.get('choice')}" if event.get('point') == 'D1' else ''))
                if event['status'] != 'chosen':
                    stats['non_chosen'].append({k: event.get(k) for k in (
                        'point', 'status', 'error_type', 'error_detail', 'reply_fenced', 'reply_excerpt')})
            stats['episode_calls'].append(len(events))
            stats['episode_tokens'].append(sum((e.get('input_tokens') or 0) + (e.get('output_tokens') or 0)
                                               for e in events))
            mine, theirs = selections(live_run), selections(scripted_run)
            hours = sorted(set(mine) & set(theirs))
            agree = [mine[h] == theirs[h] for h in hours]
            stats['agree'].extend(agree)
            stats['gate_fallbacks'].append(sum(1 for d in live_run['decisions'] if d.get('fallback')
                                               and str(d['fallback']) not in SCENARIO_FALLBACKS))
            metrics, base = live_run['metrics'], scripted_run['metrics']
            cost = 'energy_cost_terminal_adjusted' if 'energy_cost_terminal_adjusted' in metrics else 'energy_cost'
            stats['cost_diff'].append(metrics[cost] - base[cost])
            stats['comfort_diff'].append(metrics['comfort_degree_hours'] - base['comfort_degree_hours'])
            stats['violations'].append(metrics['physical_violation_intervals'] + metrics['authority_violation_intervals'])
            for decision in live_run['decisions']:
                for event in decision.get('model_events') or []:
                    record = jev.get(event.get('request_id'))
                    if record and event.get('point') == 'D5' and decision['local_step'] in theirs:
                        key = 'jev_conf_agree' if mine.get(decision['local_step']) == theirs[
                            decision['local_step']] else 'jev_conf_disagree'
                        stats[key].append(record.get('confidence'))
            repeats[model][(pair['start'], pair['scenario'])].append(mine)

    summary = {}
    for model, s in models.items():
        n = len(s['status']) or 1
        share = lambda status: sum(x == status for x in s['status']) / n  # noqa: E731
        summary[model] = dict(
            receipts=s['receipts'], calls=sum(s['calls']), episodes=len(s['cost_diff']),
            failed_pairs=s['failed_pairs'],
            chosen=share('chosen'), abstained=share('abstained'), invalid=share('invalid_output'),
            provider_unavailable=share('provider_unavailable'),
            agreement=mean(s['agree']) if s['agree'] else None,
            mean_cost_diff=mean(s['cost_diff']) if s['cost_diff'] else None,
            mean_comfort_diff=mean(s['comfort_diff']) if s['comfort_diff'] else None,
            violations=sum(s['violations']), gate_fallbacks=sum(s['gate_fallbacks']),
            calls_per_episode=mean(s['episode_calls']) if s['episode_calls'] else None,
            tokens_per_episode=mean(s['episode_tokens']) if s['episode_tokens'] else None,
            input_tokens=sum(s['input_tokens']), output_tokens=sum(s['output_tokens']),
            latency_median_s=median(s['latency']) if s['latency'] else None,
            latency_mean_s=mean(s['latency']) if s['latency'] else None,
            latency_max_s=max(s['latency']) if s['latency'] else None,
            jev_confidence_agree=mean([c for c in s['jev_conf_agree'] if c is not None]) if s['jev_conf_agree'] else None,
            jev_confidence_disagree=mean([c for c in s['jev_conf_disagree'] if c is not None])
            if s['jev_conf_disagree'] else None,
            events_by_point={k: s['by_point'].count(k) for k in sorted(set(s['by_point']))},
            non_chosen_examples=s['non_chosen'][:20])
        runs_by_episode = [v for v in repeats[model].values() if len(v) > 1]
        if runs_by_episode:
            consistent = []
            for runs in runs_by_episode:
                for hour in set.intersection(*(set(r) for r in runs)):
                    consistent.append(len({r[hour] for r in runs}) == 1)
            summary[model]['repeat_consistency'] = mean(consistent)
            summary[model]['repeated_episodes'] = len(runs_by_episode)
    (ROOT / 'reports/setup/live_models_summary.json').write_text(json.dumps(summary, indent=2) + '\n')
    columns = ('calls', 'episodes', 'chosen', 'invalid', 'provider_unavailable', 'agreement', 'mean_cost_diff',
               'mean_comfort_diff', 'violations', 'tokens_per_episode', 'latency_median_s', 'repeat_consistency')
    print('model'.ljust(28) + ''.join(c[:12].rjust(13) for c in columns))
    for model, row in summary.items():
        cells = []
        for c in columns:
            v = row.get(c)
            cells.append(('-' if v is None else f'{v:.3f}' if isinstance(v, float) else str(v)).rjust(13))
        print(model[:27].ljust(28) + ''.join(cells))


if __name__ == '__main__':
    main()
