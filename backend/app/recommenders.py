"""Deterministic research recommenders. Pure functions mirrored in app/recommenders.js."""
from __future__ import annotations

from collections import defaultdict
from datetime import timedelta
from typing import Iterable

ALLOWED_MODES = {"learn", "mistakes", "random20", "topicQuiz", "placement", "lesson", "diagnostic"}
WINDOW_MS = 30 * 24 * 60 * 60 * 1000
GRAPH_DECAY = 0.68
REVIEW_INTERVAL_DAYS = (3, 7, 14)


def mastery_review_status(attempts: list[dict], topic_id: str, mastery: dict, now_ms: int) -> dict:
    """Product-level mastered label and spaced review schedule (mirrors app/recommenders.js).

    Mastery needs p >= 0.8 after >= 3 observations, a trailing run of >= 3 correct
    answers and >= 60 % accuracy once five answers exist. Mastery starts a 3-day
    interval; only a correct answer given when the review is due advances to 7 and
    then 14 days. Extra answers before the due date do not change the schedule.
    """
    rows = sorted((a for a in attempts if a.get("topic") == topic_id and a.get("mode") in ALLOWED_MODES),
                  key=lambda a: (int(a.get("timestamp", 0)), str(a.get("id") or "")))
    not_mastered = {"mastered": False, "due": True, "dueAt": 0, "intervalDays": 0}
    if int(mastery.get("n", 0)) < 3 or float(mastery.get("p", 0)) < 0.8:
        return dict(not_mastered)
    correct_count = sum(row.get("correct") is True for row in rows)
    if len(rows) >= 5 and correct_count / len(rows) < 0.6:
        return dict(not_mastered)
    run_start = len(rows)
    while run_start > 0 and rows[run_start - 1].get("correct") is True:
        run_start -= 1
    run = rows[run_start:]
    if len(run) < 3:
        return dict(not_mastered)
    stage = 0
    due_at = int(run[2].get("timestamp", 0)) + REVIEW_INTERVAL_DAYS[0] * 86400000
    for row in run[3:]:
        at = int(row.get("timestamp", 0))
        if at < due_at:
            continue
        stage = min(stage + 1, len(REVIEW_INTERVAL_DAYS) - 1)
        due_at = at + REVIEW_INTERVAL_DAYS[stage] * 86400000
    return {"mastered": True, "due": int(now_ms) >= due_at, "dueAt": due_at, "intervalDays": REVIEW_INTERVAL_DAYS[stage]}


def bkt_update(prior: float, correct: bool, params: dict) -> float:
    p = min(1.0, max(0.0, float(prior)))
    slip, guess, learn = (float(params[k]) for k in ("slip", "guess", "learn"))
    if correct:
        den = p * (1 - slip) + (1 - p) * guess
        post = p * (1 - slip) / den if den else p
    else:
        den = p * slip + (1 - p) * (1 - guess)
        post = p * slip / den if den else p
    return min(1.0, max(0.0, post + (1 - post) * learn))


def predict_bkt(prior: float, params: dict) -> float:
    return prior * (1 - params["slip"]) + (1 - prior) * params["guess"]


def predict_skill_question(skill_ids: list[str], states: dict[str, float], params: dict) -> float:
    """Conjunctive probability: all tagged skills contribute independently."""
    if not skill_ids:
        raise ValueError("Математичне завдання має містити щонайменше одну навичку")
    probability = 1.0
    for skill_id in skill_ids:
        probability *= predict_bkt(states.get(skill_id, params["p_init"]), params)
    return probability


def update_skill_states(skill_ids: list[str], states: dict[str, float], correct: bool,
                        misconception_id: str | None, params: dict,
                        misconceptions: list[dict]) -> dict[str, float]:
    """Update only the implicated skill on a tagged error; otherwise update the row."""
    targets = list(dict.fromkeys(skill_ids))
    if not correct and misconception_id:
        misconception = next((row for row in misconceptions if row.get("id") == misconception_id), None)
        implicated = sorted(set(targets) & set(misconception.get("related_skills", []))) if misconception else []
        if implicated:
            targets = implicated[:1]
    updated = dict(states)
    for skill_id in targets:
        updated[skill_id] = bkt_update(updated.get(skill_id, params["p_init"]), correct, params)
    return updated


def skill_graph_activation(skills: list[dict], attempts: list[dict], now_ms: int,
                           misconceptions: list[dict] | None = None) -> dict[str, float]:
    """Spread recent skill-error signals upward across the skill prerequisite DAG."""
    by_id = {row["id"]: row for row in skills}
    wrong_counts: dict[str, int] = defaultdict(int)
    misconception_by_id = {row.get("id"): row for row in (misconceptions or [])}
    for attempt in attempts:
        age = now_ms - int(attempt.get("timestamp", 0))
        if attempt.get("mode") in ALLOWED_MODES and attempt.get("correct") is False and 0 <= age <= WINDOW_MS:
            question_skills = attempt.get("skills", [])
            misconception_id = attempt.get("misconceptionId") or attempt.get("misconception_id")
            implicated = sorted(set(question_skills) & set(misconception_by_id.get(misconception_id, {}).get("related_skills", [])))
            signal_skills = implicated[:1] if implicated else question_skills
            for skill_id in signal_skills:
                if skill_id in by_id:
                    wrong_counts[skill_id] += 1
    activation: dict[str, float] = defaultdict(float)
    for source, count in wrong_counts.items():
        frontier = [(source, min(1.0, count / 2), 0, frozenset({source}))]
        while frontier:
            node, value, depth, path = frontier.pop(0)
            if depth >= 8:
                continue
            for parent in by_id[node].get("requires", []):
                if parent not in by_id or parent in path:
                    continue
                propagated = value * GRAPH_DECAY
                activation[parent] = max(activation[parent], propagated)
                frontier.append((parent, propagated, depth + 1, path | {parent}))
    return dict(activation)


def recommend_skill_graph(skills: list[dict], topics: list[dict], attempts: list[dict],
                          params: dict, now_ms: int, misconceptions: list[dict], limit: int = 3) -> list[str]:
    """Research candidate operating on skill states, returning topic IDs for the UI."""
    by_skill = {row["id"]: row for row in skills}
    valid = [a for a in attempts if a.get("mode") in ALLOWED_MODES and a.get("topic", "").startswith("math.")]
    history = sorted(valid, key=lambda a: (int(a.get("timestamp", 0)), str(a.get("id", ""))))
    states: dict[str, float] = {}
    for attempt in history:
        skill_ids = [skill_id for skill_id in attempt.get("skills", []) if skill_id in by_skill]
        if not skill_ids:
            continue
        states = update_skill_states(skill_ids, states, bool(attempt.get("correct")),
                                     attempt.get("misconceptionId") or attempt.get("misconception_id"),
                                     params, misconceptions)
    activation = skill_graph_activation(skills, history, now_ms, misconceptions)
    topic_order = {topic["id"]: i for i, topic in enumerate(topics)}
    topic_skills: dict[str, list[str]] = defaultdict(list)
    for skill in skills:
        if skill.get("topic") in topic_order:
            topic_skills[skill["topic"]].append(skill["id"])
    scores = {}
    for topic_id, skill_ids in topic_skills.items():
        mean_mastery = sum(states.get(skill_id, params["p_init"]) for skill_id in skill_ids) / len(skill_ids)
        inherited = max((activation.get(skill_id, 0.0) for skill_id in skill_ids), default=0.0)
        scores[topic_id] = 0.75 * (1 - mean_mastery) + 0.25 * inherited
    ranked = []
    for topic_id, value in scores.items():
        skill_ids = topic_skills[topic_id]
        mean_mastery = sum(states.get(skill_id, params["p_init"]) for skill_id in skill_ids) / len(skill_ids)
        topic_rows = [a for a in history if a.get("topic") == topic_id]
        review = mastery_review_status(history, topic_id, {"p": mean_mastery, "n": len(topic_rows)}, now_ms)
        ranked.append((topic_id, value, review))
    active = sorted((row for row in ranked if not row[2]["mastered"]), key=lambda row: (-row[1], topic_order[row[0]]))
    due = sorted((row for row in ranked if row[2]["mastered"] and row[2]["due"]), key=lambda row: (row[2]["dueAt"], topic_order[row[0]]))
    later = sorted((row for row in ranked if row[2]["mastered"] and not row[2]["due"]), key=lambda row: (row[2]["dueAt"], topic_order[row[0]]))
    return [row[0] for row in active + due + later][:limit]


def graph_activation(topics: list[dict], attempts: list[dict], now_ms: int) -> dict[str, float]:
    recent_wrong = defaultdict(int)
    for a in attempts:
        age = now_ms - int(a.get("timestamp", 0))
        if a.get("correct") is False and 0 <= age <= WINDOW_MS:
            recent_wrong[a["topic"]] += 1
    return graph_activation_counts(topics, recent_wrong)


def graph_activation_counts(topics: list[dict], recent_wrong: dict[str, int]) -> dict[str, float]:
    by_id = {t["id"]: t for t in topics}
    activation: dict[str, float] = defaultdict(float)
    for child, count in recent_wrong.items():
        if child not in by_id:
            continue
        signal = min(1.0, count / 2)
        frontier = [(child, signal, 0, frozenset({child}))]
        while frontier:
            node, value, depth, path = frontier.pop(0)
            if depth >= 8:
                continue
            for parent in by_id[node].get("requires", []):
                if parent not in by_id or parent in path:
                    continue
                propagated = value * GRAPH_DECAY
                activation[parent] = max(activation[parent], propagated)
                frontier.append((parent, propagated, depth + 1, path | {parent}))
    return dict(activation)


def _topological_ids(topics: list[dict]) -> list[str]:
    ids = [t["id"] for t in topics]
    index = {topic_id: i for i, topic_id in enumerate(ids)}
    done: set[str] = set()
    out: list[str] = []
    while len(out) < len(ids):
        ready = [t for t in topics if t["id"] not in done and all(p in done or p not in index for p in t.get("requires", []))]
        if not ready:  # malformed cyclic graph: deterministic fallback, never hang
            ready = [t for t in topics if t["id"] not in done]
        ready.sort(key=lambda t: index[t["id"]])
        chosen = ready[0]["id"]
        done.add(chosen)
        out.append(chosen)
    return out


def rank_from_state(variant: str, topics: list[dict], seen: set[str], last_two: dict[str, list[bool]],
                    frequency: dict[str, tuple[int, int]], mastery: dict[str, float],
                    activation: dict[str, float], limit: int = 3,
                    review_history: list[dict] | None = None, now_ms: int = 0) -> list[str]:
    """Fast deterministic rank from prequential sufficient statistics."""
    topo = _topological_ids(topics)
    if variant == "fixed":
        eligible = [tid for tid in topo if last_two.get(tid, [])[-2:] != [True, True]]
        return (eligible + [tid for tid in topo if tid not in eligible])[:limit]
    if variant not in {"frequency", "bkt", "bkt_graph"}:
        raise ValueError(f"Невідомий варіант рекомендателя: {variant}")
    scores = {}
    ranked_topics = set(seen)
    if variant == "bkt_graph":
        # An activated unseen prerequisite is a hypothesis worth checking; unactivated
        # unseen topics still remain below observed topics.
        ranked_topics.update(tid for tid, signal in activation.items() if signal > 0)
    for tid in ranked_topics:
        if variant == "frequency":
            correct, n = frequency.get(tid, (0, 0))
            scores[tid] = 1 - (correct + 1) / (n + 2)
        else:
            weak = 1 - mastery.get(tid, 0.25)
            scores[tid] = weak if variant == "bkt" else 0.75 * weak + 0.25 * activation.get(tid, 0.0)
    activated = ranked_topics - seen
    history = review_history or []
    rows = []
    for tid in ranked_topics:
        relevant = [a for a in history if a.get("topic") == tid]
        review = mastery_review_status(history, tid, {"p": mastery.get(tid, 0.25), "n": len(relevant)}, now_ms)
        rows.append((tid, scores.get(tid, 0), review))
    active = sorted((row for row in rows if not row[2]["mastered"]), key=lambda row: (-row[1], topo.index(row[0])))
    due = sorted((row for row in rows if row[2]["mastered"] and row[2]["due"]), key=lambda row: (row[2]["dueAt"], topo.index(row[0])))
    later = sorted((row for row in rows if row[2]["mastered"] and not row[2]["due"]), key=lambda row: (row[2]["dueAt"], topo.index(row[0])))
    unseen = [tid for tid in topo if tid not in ranked_topics]
    return ([row[0] for row in active + due] + unseen + [row[0] for row in later])[:limit]


def recommend(variant: str, topics: list[dict], attempts: list[dict], params: dict,
              now_ms: int, limit: int = 3, skill_catalog: list[dict] | None = None,
              misconceptions: list[dict] | None = None) -> list[str]:
    """Rank topics using prior attempts; activated unseen prerequisites can surface in graph mode."""
    if variant == "bkt_skill_graph":
        if not skill_catalog:
            raise ValueError("bkt_skill_graph потребує skill_catalog")
        return recommend_skill_graph(skill_catalog, topics, attempts, params, now_ms, misconceptions or [], limit)
    if variant not in {"fixed", "frequency", "bkt", "bkt_graph"}:
        raise ValueError(f"Невідомий варіант рекомендателя: {variant}")
    valid = [a for a in attempts if a.get("mode") in ALLOWED_MODES and a.get("topic") in {t["id"] for t in topics}]
    ordered = sorted(valid, key=lambda a: (int(a.get("timestamp", 0)), str(a.get("id", ""))))
    seen = {a["topic"] for a in ordered}
    topo = _topological_ids(topics)
    if variant == "fixed":
        latest: dict[str, list[bool]] = defaultdict(list)
        for a in ordered:
            latest[a["topic"]].append(bool(a.get("correct")))
        eligible = [tid for tid in topo if latest[tid][-2:] != [True, True]]
        return (eligible + [tid for tid in topo if tid not in eligible])[:limit]

    mastery: dict[str, float] = {}
    counts: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    states: dict[str, float] = {}
    for a in ordered:
        tid = a["topic"]
        recent = [x for x in ordered if x["topic"] == tid and 0 <= now_ms - int(x.get("timestamp", 0)) <= WINDOW_MS]
        counts[tid] = [sum(bool(x.get("correct")) for x in recent), len(recent)]
        states[tid] = bkt_update(states.get(tid, params["p_init"]), bool(a.get("correct")), params)
    mastery = states
    activation = graph_activation(topics, ordered, now_ms) if variant == "bkt_graph" else {}
    ranked_topics = set(seen)
    if variant == "bkt_graph":
        ranked_topics.update(tid for tid, signal in activation.items() if signal > 0)
    score: dict[str, float] = {}
    for tid in ranked_topics:
        if variant == "frequency":
            good, n = counts[tid]
            p_correct = (good + 1) / (n + 2)
            score[tid] = 1 - p_correct
        else:
            weak = 1 - mastery.get(tid, params["p_init"])
            score[tid] = weak if variant == "bkt" else 0.75 * weak + 0.25 * activation.get(tid, 0.0)
    rows = []
    for tid in ranked_topics:
        topic_attempts = [a for a in ordered if a.get("topic") == tid]
        review = mastery_review_status(ordered, tid, {"p": mastery.get(tid, params["p_init"]), "n": len(topic_attempts)}, now_ms)
        rows.append((tid, score.get(tid, 0), review))
    active = sorted((row for row in rows if not row[2]["mastered"]), key=lambda row: (-row[1], topo.index(row[0])))
    due = sorted((row for row in rows if row[2]["mastered"] and row[2]["due"]), key=lambda row: (row[2]["dueAt"], topo.index(row[0])))
    later = sorted((row for row in rows if row[2]["mastered"] and not row[2]["due"]), key=lambda row: (row[2]["dueAt"], topo.index(row[0])))
    unseen = [tid for tid in topo if tid not in ranked_topics]
    return ([row[0] for row in active + due] + unseen + [row[0] for row in later])[:limit]


def prior_bkt_predictions(attempts: list[dict], params: dict) -> dict[str, float]:
    """Prequential predictions, keyed by attempt id; updates state only after each target."""
    states: dict[tuple[str, str], float] = {}
    out = {}
    for a in sorted(attempts, key=lambda x: (str(x["participant_id"]), int(x["timestamp"]), str(x.get("id", "")))):
        if a.get("mode") not in ALLOWED_MODES:
            continue
        key = (a["participant_id"], a["topic"])
        prior = states.get(key, params["p_init"])
        out[str(a["id"])] = predict_bkt(prior, params)
        states[key] = bkt_update(prior, bool(a["correct"]), params)
    return out
