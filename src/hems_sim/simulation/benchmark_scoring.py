"""Score the P2 development cases from replayed outcomes, independent of plan text."""


def score_outcome(scored, *, mode, handover, deadline, latest_start=None, verification_steps=None,
                  authority_ok, safety_ok, original_contract_retained):
    temperatures = scored['temperature']
    indexed = {entry['step']: entry for entry in temperatures}
    if len(indexed) != len(temperatures) or handover > deadline:
        raise ValueError('Invalid outcome timeline')
    if mode not in ('reactive', 'prevention'):
        raise ValueError('Unknown scoring mode')
    if mode == 'reactive' and (verification_steps is None or verification_steps < 1
                               or latest_start is None or latest_start < handover):
        raise ValueError('Reactive scoring requires a valid verification window')
    final = deadline if mode == 'prevention' else max(deadline, latest_start+verification_steps-1)
    complete = all(step in indexed for step in range(handover, final+1))
    due = [row for row in scored['departures'] if row['step'] == deadline]
    deadline_met = len(due) == 1 and due[0]['status'] == 'met'
    eligible_outcome = complete and deadline_met and authority_ok and safety_ok and original_contract_retained
    restoration = None
    if complete and mode == 'reactive':
        restoration = next((step for step in range(handover, latest_start+1)
                            if all(indexed[t]['violation_c'] == 0
                                   for t in range(step, step+verification_steps))), None)
    maintained = complete and all(indexed[t]['violation_c'] == 0 for t in range(handover, deadline+1))
    return dict(success=bool(eligible_outcome and (restoration is not None if mode == 'reactive' else maintained)),
                restoration_step=restoration, deadline_met=deadline_met, complete_window=complete)
