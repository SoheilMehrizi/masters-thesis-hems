"""Project confirmed fixture preferences onto an existing simulator trace."""


def contract_at(initial, event, step):
    """A confirmed update applies at the start of its specified interval."""
    if event is None:
        return dict(initial)
    confirmation = event['confirmation']
    changes = event['changes']
    if (confirmation['supersedes'] != initial['version']
            or confirmation['version'] != initial['version'] + 1):
        raise ValueError('Confirmation must supersede the active contract version')
    if not changes or set(changes) - (initial.keys() - {'version'}):
        raise ValueError('Confirmation changes unknown or reserved contract fields')
    if step < confirmation['step']:
        return dict(initial)
    return {**initial, **changes, 'version': confirmation['version']}


def score_trace(trace, initial, event=None):
    """Evaluate the active band at interval start and EV SOC at the deadline."""
    rows = trace['rows']
    if event is not None and not rows[0]['step'] <= event['confirmation']['step'] <= rows[-1]['step']:
        raise ValueError('Confirmation falls outside the controlled window')
    temperature_index = trace['observation_names'].index('indoor_dry_bulb_temperature')
    observations = trace['initial_observation']
    temperature, departures = [], []
    for index, row in enumerate(rows):
        step = row['step']
        contract = contract_at(initial, event, step)
        low, high = contract['occupied_band_c']
        value = observations[0][temperature_index]
        temperature.append(dict(step=step, version=contract['version'], occupied=row['occupied'],
                                temperature_c=value, violation_c=max(low-value, value-high, 0.)
                                if row['occupied'] else 0.))
        if step == contract['ev_departure_step']:
            previous = rows[index-1] if index else None
            soc = previous['ev_soc_after'] if previous is not None else None
            target = contract['ev_target_soc']
            departures.append(dict(step=step, version=contract['version'], soc=soc, target=target,
                                   status='unassessable' if soc is None else 'met' if soc >= target else 'missed'))
        observations = row['observation']
    return dict(temperature=temperature, departures=departures)
