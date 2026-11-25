"""Bounded English and Persian interpretation for the isolated EV fixture."""

import re


PATTERNS = (
    r'(?:add|charge(?: the ev)?(?: by)?)\s+(\d+(?:\.\d+)?)\s*kwh',
    r'(?:افزایش شارژ خودرو|شارژ خودرو)\s+(\d+(?:\.\d+)?)\s*کیلووات[‌\s-]*ساعت',
)


def preview(text):
    """Preview an editable gain and require explicit confirmation before execution."""
    normalized = text.strip().casefold().replace('٫', '.').rstrip('.،!')
    for pattern in PATTERNS:
        match = re.fullmatch(pattern, normalized)
        if match:
            target = float(match[1])
            if .1 <= target <= 1:
                return {'status': 'draft', 'ev_gain_kwh': target, 'deadline_step': 18,
                        'requires_relaxation_consent': target < .5}
    return {'status': 'clarification_required', 'reason': 'specify_one_ev_gain_between_0.1_and_1_kwh'}
