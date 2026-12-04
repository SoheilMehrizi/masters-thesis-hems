"""Metrics added by researcher decision 2026-12-03 (pure functions, hand-checked tests).

* time_to_supported_diagnosis: hours from fault onset until the diagnoser first emits
  exactly the true cause set (status 'hypothesis'); None if never (censored).
* expected_calibration_error: reliability of the top-hypothesis probability, equal-width
  bins on [0, 1], weighted absolute gap between mean confidence and accuracy.
* gate_interventions: hours in which the independent safety gate rejected the proposed
  action and a validated fallback ran; injected scenario faults are excluded.
* inference_cost: calls, tokens and model latency of one episode's model events.
"""
from math import isfinite

SCENARIO_FALLBACKS = frozenset({'no_delivery', 'stale_plan_rejected'})
# Fallbacks caused by the model consultation itself (route choice, abstention,
# provider or reply failure) are workflow outcomes, not safety-gate rejections.
CONSULTATION_FALLBACKS = frozenset({'model_kept_schedule', 'abstained', 'provider_unavailable', 'invalid_output',
                                    'call_budget_exhausted', 'peer_disagreement'})


def time_to_supported_diagnosis(decisions, truth, onset):
    """decisions: iterable of dicts with 'local', 'status', 'causes'. Hours counted from onset (1 = first hour)."""
    if not truth:
        raise ValueError('A non-empty true cause set is required')
    target = tuple(sorted(truth))
    for decision in sorted(decisions, key=lambda d: d['local']):
        if decision['local'] >= onset and decision.get('status') == 'hypothesis' \
                and tuple(sorted(decision.get('causes') or ())) == target:
            return decision['local'] - onset + 1
    return None


def expected_calibration_error(confidences, correct, bins=10):
    pairs = list(zip(confidences, correct))
    if not pairs or bins < 1:
        raise ValueError('Need at least one prediction and one bin')
    if any(not isfinite(c) or not 0 <= c <= 1 for c, _ in pairs):
        raise ValueError('Confidences must lie in [0, 1]')
    total, ece = len(pairs), 0.
    for b in range(bins):
        low, high = b / bins, (b + 1) / bins
        members = [(c, k) for c, k in pairs if (low <= c < high) or (b == bins - 1 and c == 1.)]
        if members:
            confidence = sum(c for c, _ in members) / len(members)
            accuracy = sum(bool(k) for _, k in members) / len(members)
            ece += len(members) / total * abs(accuracy - confidence)
    return ece


GATE_CATEGORIES = ('model_fallback', 'planner_infeasible', 'rejected_selection', 'blocked_physical',
                   'blocked_service', 'flagged_service', 'scenario')


def gate_outcomes(decisions, first_scored=14):
    """Per-category counts from the runtime's 'gate' tags (records from 2026-12-04 on).

    rejected_selection: the gate refused the chosen candidate, the best-effort fallback ran.
    blocked_physical: the action was replaced by hold. flagged_service: predicted comfort/EV
    shortfall, dispatched unchanged as best effort. planner_infeasible: no admissible candidate.
    model_fallback: the model's route, abstention or failure. scenario: injected delivery fault.
    Returns None for older records without tags.
    """
    counts = dict.fromkeys(GATE_CATEGORIES, 0)
    tagged = False
    for decision in decisions:
        if 'gate' not in decision or decision['gate'] is None:
            continue
        tagged = True
        if decision['local'] < first_scored:
            continue
        for category in {tag.split(':')[0] for tag in decision['gate']}:
            counts[category] += 1
    return counts if tagged else None


def gate_interventions(decisions, first_scored=14):
    """Count gate rejections per reason over scored hours; scenario-injected fallbacks excluded."""
    counts = {}
    for decision in decisions:
        reason = decision.get('fallback')
        if (decision['local'] >= first_scored and reason and str(reason) not in SCENARIO_FALLBACKS
                and str(reason) not in CONSULTATION_FALLBACKS):
            counts[str(reason)] = counts.get(str(reason), 0) + 1
    return counts


def inference_cost(events):
    """events: workflow model events (dicts). Missing token counts are reported, not imputed."""
    events = list(events)
    missing = sum(1 for e in events if e.get('input_tokens') is None or e.get('output_tokens') is None)
    return dict(calls=len(events), input_tokens=sum(e.get('input_tokens') or 0 for e in events),
                output_tokens=sum(e.get('output_tokens') or 0 for e in events),
                model_seconds=sum(e.get('elapsed_seconds') or 0. for e in events), events_missing_usage=missing)
