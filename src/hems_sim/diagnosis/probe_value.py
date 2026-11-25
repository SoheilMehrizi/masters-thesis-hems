"""Evaluate a proposed discrete evidence test without dispatching it."""

from dataclasses import dataclass
from math import fsum, isclose, isfinite


@dataclass(frozen=True)
class ProbeValue:
    status: str
    passive_loss: float | None = None
    expected_loss: float | None = None
    net_value: float | None = None


def evaluate_probe(prior, likelihoods, decision_losses, *, cost, risk_cost, admissible):
    """Compute expected reduction of decision loss for a finite test.

    Rows of likelihoods represent outcomes conditional on one hypothesis.
    Rows of decision_losses represent permissible downstream decisions.
    """
    if not admissible:
        return ProbeValue('inadmissible')
    if likelihoods is None:
        return ProbeValue('unsupported_evidence_model')

    def normalized(row):
        return (bool(row) and all(isfinite(value) and 0 <= value <= 1 for value in row)
                and isclose(fsum(row), 1, rel_tol=0, abs_tol=1e-12))

    if (not normalized(prior) or len(likelihoods) != len(prior)
            or not all(normalized(row) for row in likelihoods) or not decision_losses
            or any(len(row) != len(prior) or not all(isfinite(v) and v >= 0 for v in row)
                   for row in decision_losses)
            or not all(isfinite(value) and value >= 0 for value in (cost, risk_cost))):
        raise ValueError('Invalid probability, loss or burden model')

    def loss(mass):
        return min(fsum(p * value for p, value in zip(mass, decision, strict=True))
                   for decision in decision_losses)

    passive = loss(prior)
    try:
        expected = fsum(loss(tuple(p * weight for p, weight in zip(prior, column, strict=True)))
                        for column in zip(*likelihoods, strict=True))
    except ValueError:
        raise ValueError('Expected the same test outcomes for all hypotheses') from None
    value = passive - expected - cost - risk_cost
    return ProbeValue('positive_value' if value > 0 else 'prefer_passive', passive, expected, value)
