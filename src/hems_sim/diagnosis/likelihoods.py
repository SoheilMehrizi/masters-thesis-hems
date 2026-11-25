"""Small numerical building blocks for versioned diagnostic likelihoods."""

from math import exp, fsum, isclose, isfinite, lgamma, log, log1p, pi


def smoothed_prior(group_counts, base_mass, strength):
    """Normalize regime counts with an explicitly supplied base distribution."""
    if (not group_counts or len(group_counts) != len(base_mass)
            or not all(type(count) is int and count >= 0 for count in group_counts)
            or not all(isfinite(value) and value > 0 for value in base_mass)
            or not isclose(fsum(base_mass), 1.0, rel_tol=0, abs_tol=1e-12)
            or not isfinite(strength) or strength <= 0):
        raise ValueError('Invalid grouped counts, base distribution or prior strength')
    total = sum(group_counts) + strength
    return tuple((count + strength * weight) / total
                 for count, weight in zip(group_counts, base_mass, strict=True))


def student_t_log_density(value, *, location, scale, degrees):
    """Log density in the supplied physical unit."""
    if not all(isfinite(x) for x in (value, location, scale, degrees)) or scale <= 0 or degrees <= 0:
        raise ValueError('Invalid Student t parameters or residual')
    z = (value - location) / scale
    return (lgamma((degrees + 1) / 2) - lgamma(degrees / 2) - 0.5 * log(degrees * pi) - log(scale)
            - ((degrees + 1) / 2) * log1p(z * z / degrees))


def relative_weights(log_scores):
    """Convert to linear weights when no finite likelihood would round to zero."""
    if not log_scores or any(value is not None and not isfinite(value) for value in log_scores):
        raise ValueError('Expected finite log densities or explicit structural zeros')
    finite = [value for value in log_scores if value is not None]
    if not finite:
        return tuple(0.0 for _ in log_scores)
    largest = max(finite)
    weights = tuple(0.0 if value is None else exp(value - largest) for value in log_scores)
    if any(value is not None and weight == 0 for value, weight in zip(log_scores, weights, strict=True)):
        raise ValueError('Finite likelihood underflows in linear space. Use log weights.')
    return weights
