"""Map an observed proportion-correct to cautious relative BKT item parameters.

This is a research heuristic, not an IRT calibration procedure.
"""
from __future__ import annotations

import math


def _clip(value: float, low: float, high: float) -> float:
    return min(high, max(low, value))


def _logit(value: float) -> float:
    return math.log(value / (1.0 - value))


def item_params_from_pvalue(p_value: float, center_p: float, guess: float = 0.20,
                            slip: float = 0.10, strength: float = 0.5) -> dict[str, float]:
    """Return monotone guess_i/slip_i proxy; p_value and center_p are proportions."""
    if not 0 < p_value < 1 or not 0 < center_p < 1:
        raise ValueError("p_value та center_p мають бути частками строго між 0 і 1")
    if not 0 < guess < 0.8 or not 0 < slip < 0.8 or strength < 0:
        raise ValueError("Некоректні базові параметри або strength")
    p = _clip(p_value, 0.05, 0.95)
    center = _clip(center_p, 0.05, 0.95)
    difficulty = _logit(center) - _logit(p)
    return {
        "guess": _clip(guess * math.exp(-strength * difficulty), 0.02, 0.45),
        "slip": _clip(slip * math.exp(strength * difficulty), 0.02, 0.45),
        "relative_difficulty": difficulty,
    }
