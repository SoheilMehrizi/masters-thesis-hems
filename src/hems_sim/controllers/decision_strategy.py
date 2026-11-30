"""Bounded point-specific replacements and calibrated fallback."""

from dataclasses import dataclass
from enum import Enum
from math import isfinite

from .model_protocol import ProviderError


class Mode(str, Enum):
    LLM_ONLY = 'llm_only'
    REPLACE = 'replace'
    CASCADE = 'cascade'


@dataclass(frozen=True)
class RankedChoice:
    choice: str | None
    confidence: float
    model_id: str


@dataclass(frozen=True)
class Gate:
    point: str
    model_id: str
    version: str
    minimum_confidence: float

    def __post_init__(self):
        if (self.point not in ('D1', 'D2', 'D5')
                or not all(isinstance(value, str) and value.strip() for value in (self.model_id, self.version))
                or type(self.minimum_confidence) not in (int, float)
                or not isfinite(self.minimum_confidence) or not 0 <= self.minimum_confidence <= 1):
            raise ValueError('Invalid point-specific gate')


@dataclass(frozen=True)
class StrategyDecision:
    point: str
    mode: Mode
    eligible: tuple[str, ...]
    choice: str | None
    source: str
    deferred: bool
    replacement_status: str
    gate_version: str | None


def evaluate_choice(mode, *, point, eligible, llm, replacement=None, gate=None):
    """Resolve one decision with a typed trace for comparison and calibration."""
    if not isinstance(mode, Mode) or point not in ('D1', 'D2', 'D5'):
        raise ValueError('Unsupported strategy or point')
    eligible = tuple(eligible)
    if len(set(eligible)) != len(eligible) or not all(isinstance(value, str) and value for value in eligible):
        raise ValueError('Eligible choices must be distinct IDs')

    def completed(choice, source, *, deferred=False, status='not_requested'):
        return StrategyDecision(point, mode, eligible, choice if choice in eligible else None, source, deferred,
                                status, gate.version if mode is Mode.CASCADE else None)

    def call_llm():
        try:
            return llm()
        except (ProviderError, TimeoutError, OSError):
            return None

    if mode is Mode.LLM_ONLY:
        return completed(call_llm(), 'llm')
    if mode is Mode.CASCADE and (gate is None or gate.point != point):
        raise ValueError('A matching calibrated point gate is required')
    try:
        result = replacement() if replacement is not None else None
    except (ProviderError, TimeoutError, OSError):
        result = None
        unavailable = True
    else:
        unavailable = replacement is None
    valid = (isinstance(result, RankedChoice) and result.choice in eligible
             and isinstance(result.model_id, str) and result.model_id.strip()
             and type(result.confidence) in (int, float) and isfinite(result.confidence)
             and 0 <= result.confidence <= 1)
    if mode is Mode.REPLACE:
        status = 'accepted' if valid else 'unavailable' if unavailable else 'abstained' if result is None else 'invalid'
        return completed(result.choice if valid else None, 'replacement', status=status)
    if valid and result.model_id == gate.model_id and result.confidence >= gate.minimum_confidence:
        return completed(result.choice, 'replacement', status='accepted')
    if valid:
        status = 'version_mismatch' if result.model_id != gate.model_id else 'below_threshold'
    else:
        status = 'unavailable' if unavailable else 'abstained' if result is None else 'invalid'
    return completed(call_llm(), 'llm', deferred=True, status=status)


def choose(mode, **options):
    """Return the selected ID, source, and whether Cascade deferred."""
    result = evaluate_choice(mode, **options)
    return result.choice, result.source, result.deferred
