"""Small, dependency-free statistics used by reproducible research artifacts."""
from __future__ import annotations

import random
import math


def average_ranks(values: list[float]) -> list[float]:
    order = sorted(range(len(values)), key=values.__getitem__)
    ranks = [0.0] * len(values)
    start = 0
    while start < len(order):
        end = start + 1
        while end < len(order) and values[order[end]] == values[order[start]]:
            end += 1
        rank = (start + 1 + end) / 2
        for index in order[start:end]:
            ranks[index] = rank
        start = end
    return ranks


def pearson(x: list[float], y: list[float]) -> float | None:
    if len(x) != len(y) or len(x) < 2:
        return None
    mx, my = sum(x) / len(x), sum(y) / len(y)
    dx, dy = [v - mx for v in x], [v - my for v in y]
    denom = math.sqrt(sum(v * v for v in dx) * sum(v * v for v in dy))
    return sum(a * b for a, b in zip(dx, dy)) / denom if denom else None


def spearman(x: list[float], y: list[float]) -> float | None:
    if len(x) != len(y) or len(x) < 2:
        return None
    return pearson(average_ranks(x), average_ranks(y))


def bootstrap_spearman_ci(x: list[float], y: list[float], seed: int = 29001,
                          iterations: int = 10000) -> tuple[float | None, float | None]:
    if len(x) != len(y) or len(x) < 2:
        return None, None
    rng = random.Random(seed)
    values = []
    for _ in range(iterations):
        indices = [rng.randrange(len(x)) for _ in x]
        estimate = spearman([x[i] for i in indices], [y[i] for i in indices])
        if estimate is not None:
            values.append(estimate)
    if not values:
        return None, None
    values.sort()
    return values[math.floor(.025 * (len(values) - 1))], values[math.ceil(.975 * (len(values) - 1))]


def pvalue_level(percent: float) -> str:
    if percent >= 70:
        return "низький"
    if percent >= 40:
        return "середній"
    return "високий"
