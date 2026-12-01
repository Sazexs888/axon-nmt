"""FastAPI demo API. State is intentionally in-memory for the research prototype."""
from __future__ import annotations

import os

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from .content import all_topics, load_content, validate_content
from .engine import BKTParameters, spread_to_prerequisites, update_mastery
from .irt import estimate_ability, probability_correct
from .irt_api import AbilityInput

CONTENT = load_content()
_problems = validate_content(CONTENT)
if _problems:
    raise RuntimeError("Контент не пройшов перевірку:\n- " + "\n- ".join(_problems))

SUBJECTS = CONTENT["subjects"]
TOPICS = {topic["id"]: topic for topic in all_topics(CONTENT)}
BKT = BKTParameters.from_dict(CONTENT["models"]["bkt"])
MASTERY: dict[str, dict[str, float]] = {}
ATTEMPTS: dict[str, list[dict]] = {}

app = FastAPI(
    title="Вектор API",
    description="Демонстраційний API адаптивної підготовки до НМТ. Стан зберігається в пам'яті.",
    version="0.2.0",
)

# Only local development origins by default; override with a comma-separated list.
_origins = os.getenv("VEKTOR_CORS_ORIGINS", "http://localhost:8080,http://127.0.0.1:8080")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[origin.strip() for origin in _origins.split(",") if origin.strip()],
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)


class AttemptInput(BaseModel):
    user_id: str = Field(min_length=1, max_length=80)
    question_id: str = Field(min_length=1, max_length=80)
    concept_id: str
    correct: bool
    seconds: int = Field(default=0, ge=0, le=3600)
    error_type: str | None = None
    classifier_confidence: float = Field(default=0.0, ge=0.0, le=1.0)


class AttemptResult(BaseModel):
    p_known: float
    model_version: str
    prerequisite_candidates: list[dict]
    recommendation: str
    notice: str


@app.get("/api/health")
def health() -> dict:
    return {
        "status": "ok",
        "prototype": True,
        "content_version": CONTENT.get("content_version"),
        "bkt_version": BKT.version,
    }


@app.get("/api/content")
def get_content() -> dict:
    """Full seed content (the same file the static client reads)."""
    return CONTENT


@app.get("/api/subjects")
def get_subjects() -> list[dict]:
    return SUBJECTS


@app.get("/api/progress/{user_id}")
def get_progress(user_id: str) -> dict:
    return {
        "user_id": user_id,
        "model_version": BKT.version,
        "mastery": MASTERY.get(user_id, {}),
        "attempts": ATTEMPTS.get(user_id, []),
    }


@app.get("/api/irt/probability")
def get_item_probability(theta: float, a: float, b: float) -> dict:
    """Calculate 2PL probability for already calibrated item parameters."""
    if a <= 0:
        raise HTTPException(status_code=422, detail="a must be positive")
    return {
        "probability_correct": probability_correct(theta, a, b),
        "notice": "Лише для каліброваних параметрів; у прототипі калібрування ще немає.",
    }


@app.post("/api/irt/estimate")
def estimate_user_ability(payload: AbilityInput) -> dict:
    """Estimate subject ability from responses to calibrated items."""
    return estimate_ability(
        [response.model_dump() for response in payload.responses],
        prior_mean=payload.prior_mean,
        prior_sd=payload.prior_sd,
    )


@app.post("/api/attempt", response_model=AttemptResult)
def record_attempt(payload: AttemptInput) -> AttemptResult:
    if payload.concept_id not in TOPICS:
        raise HTTPException(status_code=404, detail="Unknown concept_id")

    user_state = MASTERY.setdefault(payload.user_id, {})
    prior = user_state.get(payload.concept_id, BKT.p_init)
    updated = update_mastery(prior, payload.correct, BKT)
    user_state[payload.concept_id] = updated
    ATTEMPTS.setdefault(payload.user_id, []).insert(0, payload.model_dump())
    ATTEMPTS[payload.user_id] = ATTEMPTS[payload.user_id][:200]

    candidates = spread_to_prerequisites(
        payload.concept_id,
        TOPICS.values(),
        user_state,
        BKT.p_init,
        confidence=payload.classifier_confidence if payload.error_type else 1.0,
    ) if not payload.correct else []
    recommendation = (
        f"Можливо, варто перевірити тему «{candidates[0]['name']}» коротким завданням."
        if candidates
        else "Продовжуй практику або перечитай пояснення цієї теми."
    )
    return AttemptResult(
        p_known=round(updated, 4),
        model_version=BKT.version,
        prerequisite_candidates=candidates,
        recommendation=recommendation,
        notice="Оцінка ймовірнісна: це підказка, а не остаточний діагноз.",
    )
