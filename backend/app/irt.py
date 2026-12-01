"""2PL IRT helpers. Item parameters must be calibrated before production use."""
from __future__ import annotations

import math
from collections.abc import Sequence


def logistic(value: float) -> float:
    """Numerically stable logistic function."""
    if value >= 0:
        z = math.exp(-value)
        return 1.0 / (1.0 + z)
    z = math.exp(value)
    return z / (1.0 + z)


def probability_correct(theta: float, discrimination: float, difficulty: float) -> float:
    """2PL probability: P(correct) = logistic(a * (theta - b))."""
    if discrimination <= 0:
        raise ValueError("discrimination must be positive")
    return logistic(discrimination * (theta - difficulty))


def fisher_information(theta: float, discrimination: float, difficulty: float) -> float:
    """Information contributed by one calibrated binary item at theta."""
    p = probability_correct(theta, discrimination, difficulty)
    return discrimination**2 * p * (1 - p)


def estimate_ability(
    responses: Sequence[dict],
    prior_mean: float = 0.0,
    prior_sd: float = 1.0,
    max_iterations: int = 40,
    tolerance: float = 1e-5,
) -> dict:
    """Estimate theta with a normal-prior penalized Newton update.

    Each response requires calibrated `a`, `b`, and boolean `correct` fields.
    The prior regularizes short tests; the returned information warns when the
    estimate is weakly supported by the available items.
    """
    if prior_sd <= 0:
        raise ValueError("prior_sd must be positive")
    if not responses:
        return {"theta": prior_mean, "information": 0.0, "items": 0, "converged": True}
    for response in responses:
        if response.get("a", 0) <= 0:
            raise ValueError("every item must have a positive calibrated a parameter")

    theta = prior_mean
    prior_precision = 1.0 / prior_sd**2
    converged = False
    for _ in range(max_iterations):
        score = -(theta - prior_mean) * prior_precision
        curvature = -prior_precision
        for response in responses:
            a, b = float(response["a"]), float(response["b"])
            y = 1.0 if response["correct"] else 0.0
            p = probability_correct(theta, a, b)
            score += a * (y - p)
            curvature -= a**2 * p * (1 - p)
        step = score / curvature
        theta -= step
        theta = min(4.0, max(-4.0, theta))
        if abs(step) < tolerance:
            converged = True
            break

    information = sum(
        fisher_information(theta, float(item["a"]), float(item["b"]))
        for item in responses
    )
    return {
        "theta": round(theta, 6),
        "information": round(information, 6),
        "items": len(responses),
        "converged": converged,
    }
