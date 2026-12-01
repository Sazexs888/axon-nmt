"""Small, deterministic adaptation primitives used by the prototype."""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from typing import Iterable


@dataclass(frozen=True)
class BKTParameters:
    """Working assumptions of the prototype, not empirically fitted values.

    The only source of the values is ``data/seed_content.json -> models.bkt``
    (shared with the browser client). There are deliberately no defaults here:
    missing parameters must fail loudly instead of silently using a second copy.
    """

    slip: float
    guess: float
    learn: float
    p_init: float
    version: str

    @classmethod
    def from_dict(cls, data: dict) -> "BKTParameters":
        missing = [key for key in ("slip", "guess", "learn", "p_init", "version") if key not in data]
        if missing:
            raise KeyError("models.bkt: немає полів " + ", ".join(missing))
        return cls(
            slip=float(data["slip"]),
            guess=float(data["guess"]),
            learn=float(data["learn"]),
            p_init=float(data["p_init"]),
            version=str(data["version"]),
        )


def update_mastery(prior: float, correct: bool, params: BKTParameters) -> float:
    """Return posterior mastery after an answer and one learning transition."""
    p = min(1.0, max(0.0, prior))
    if correct:
        denominator = p * (1 - params.slip) + (1 - p) * params.guess
        posterior = p * (1 - params.slip) / denominator if denominator else p
    else:
        denominator = p * params.slip + (1 - p) * (1 - params.guess)
        posterior = p * params.slip / denominator if denominator else p
    return min(1.0, max(0.0, posterior + (1 - posterior) * params.learn))


def spread_to_prerequisites(
    failed_concept: str,
    concepts: Iterable[dict],
    mastery: dict[str, float],
    default_mastery: float,
    confidence: float = 1.0,
    decay: float = 0.68,
    threshold: float = 0.55,
    max_depth: int = 8,
) -> list[dict]:
    """Demonstration API helper: rank weak prerequisites as a soft signal, not diagnosis.

    This function is not used by the research recommender/evaluator. The research
    implementation is in ``backend.app.recommenders`` and has JS/Python parity tests.

    ``default_mastery`` is the model prior (``BKTParameters.p_init``) for topics
    without attempts. The graph must be acyclic (checked at content load); the path set below is an
    additional guard so a malformed graph can never cause an endless walk.
    """
    by_id = {concept["id"]: concept for concept in concepts}
    activation: dict[str, float] = defaultdict(float)
    frontier = [(failed_concept, 1.0, 0, frozenset({failed_concept}))]
    while frontier:
        current, signal, depth, path = frontier.pop(0)
        if depth >= max_depth or current not in by_id:
            continue
        for prerequisite in by_id[current].get("requires", []):
            if prerequisite in path or prerequisite not in by_id:
                continue
            next_signal = signal * decay
            activation[prerequisite] = max(activation[prerequisite], next_signal)
            frontier.append((prerequisite, next_signal, depth + 1, path | {prerequisite}))

    candidates = []
    for concept_id, graph_signal in activation.items():
        p_known = mastery.get(concept_id, default_mastery)
        if p_known < threshold:
            evidence = graph_signal * max(0.0, min(1.0, confidence))
            candidates.append({
                "concept_id": concept_id,
                "name": by_id[concept_id]["title"],
                "mastery": round(p_known, 4),
                "activation": round(evidence, 4),
                "reason": "Слабка передумова теми; перевір її коротким завданням.",
            })
    return sorted(candidates, key=lambda row: (-row["activation"], row["mastery"]))
