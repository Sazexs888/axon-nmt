#!/usr/bin/env python3
"""Synthetic-only simulation of adaptive prerequisite-skill diagnosis (stdlib)."""
from __future__ import annotations

import argparse
import json
import math
import random
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BANNER = "ІМІТАЦІЙНЕ МОДЕЛЮВАННЯ — НЕ ДАНІ УЧНІВ"

# The same immutable question bank is reused for thousands of synthetic
# learners. Building this index inside every learner run dominated the
# protocol-v3 runtime without changing any sampled choices.
_QUESTION_SKILL_CACHE: dict[int, dict[str, list[dict]]] = {}


def questions_by_skill(questions: list[dict]) -> dict[str, list[dict]]:
    cache_key = id(questions)
    cached = _QUESTION_SKILL_CACHE.get(cache_key)
    if cached is not None:
        return cached
    index: dict[str, list[dict]] = defaultdict(list)
    for question in questions:
        for skill_id in question["skills"]:
            index[skill_id].append(question)
    _QUESTION_SKILL_CACHE[cache_key] = index
    return index


def entropy(p: float) -> float:
    if p <= 0 or p >= 1:
        return 0.0
    return -p * math.log2(p) - (1 - p) * math.log2(1 - p)


def posterior(p: float, correct: bool, params: dict) -> float:
    if correct:
        denominator = p * (1 - params["slip"]) + (1 - p) * params["guess"]
        return p * (1 - params["slip"]) / denominator if denominator else p
    denominator = p * params["slip"] + (1 - p) * (1 - params["guess"])
    return p * params["slip"] / denominator if denominator else p


def update(p: float, correct: bool, params: dict) -> float:
    observed = posterior(p, correct, params)
    return min(1.0, max(0.0, observed + (1 - observed) * params["learn"]))


def topo(skills: list[dict]) -> list[str]:
    remaining = {row["id"]: set(row.get("requires", [])) for row in skills}
    order = []
    while remaining:
        ready = sorted(skill_id for skill_id, parents in remaining.items() if not (parents & remaining.keys()))
        if not ready:
            raise ValueError("Граф навичок містить цикл")
        for skill_id in ready:
            order.append(skill_id)
            remaining.pop(skill_id)
    return order


def descendants_weights(skills: list[dict]) -> dict[str, int]:
    children: dict[str, list[str]] = defaultdict(list)
    for row in skills:
        for parent in row.get("requires", []):
            children[parent].append(row["id"])
    result = {}
    for row in skills:
        found, queue = set(), list(children[row["id"]])
        while queue:
            child = queue.pop()
            if child not in found:
                found.add(child)
                queue.extend(children[child])
        result[row["id"]] = 1 + len(found)
    return result


def make_questions(content: dict) -> list[dict]:
    math = next(subject for subject in content["subjects"] if subject["id"] == "math")
    rows = [q for q in math["questions"] if q.get("type") == "single_choice" and "diagnostic" in q.get("purposes", [])]
    rows += [q for q in content["generated_questions"] if q.get("type") == "single_choice" and "diagnostic" in q.get("purposes", [])]
    overrides = content.get("math_question_skill_overrides", {})
    for row in rows:
        if not row.get("skills"):
            row["skills"] = overrides.get(row["id"], [])
    return [row for row in rows if row.get("skills")]


def prepare_content() -> tuple[dict, list[dict], list[dict]]:
    content = json.loads((ROOT / "data/seed_content.json").read_text(encoding="utf-8"))
    generated = json.loads((ROOT / "data/generated/math_items.json").read_text(encoding="utf-8"))
    content["generated_questions"] = generated["questions"]
    content["misconceptions"] = generated.get("misconceptions", [])
    skills = content["math_skills"]
    return content, skills, make_questions(content)


def true_states(skills: list[dict], rng: random.Random, q_leak: float, root_count: int,
                prior_mastery: float = 0.7, prior_mastery_child: float = 0.85,
                gap_candidates: list[str] | None = None) -> tuple[dict[str, bool], set[str]]:
    roots = [row["id"] for row in skills if not row.get("requires")]
    if gap_candidates is None:
        forced_gaps = set(rng.sample(roots, min(root_count, len(roots))))
    else:
        candidates = [sid for sid in gap_candidates if sid in {row["id"] for row in skills}]
        forced_gaps = set(rng.sample(candidates, min(root_count, len(candidates))))
    states: dict[str, bool] = {}
    for skill_id in topo(skills):
        row = next(item for item in skills if item["id"] == skill_id)
        parents = row.get("requires", [])
        if not parents:
            states[skill_id] = skill_id not in forced_gaps and rng.random() < prior_mastery
        elif all(states[parent] for parent in parents):
            states[skill_id] = rng.random() < prior_mastery_child
        else:
            states[skill_id] = rng.random() < q_leak
    if gap_candidates is None:
        # A zero configured gap budget means the protocol has no labelled
        # target gaps, even if a random prior draw leaves a root unmastered.
        return states, ({skill_id for skill_id in roots if not states[skill_id]} if root_count else set())
    for skill_id in forced_gaps:
        states[skill_id] = False
    return states, {skill_id for skill_id in forced_gaps if not states[skill_id]}


def estimate_population_mastery_prior(skills: list[dict], config: dict) -> float:
    """Estimate mean skill mastery on a separate, reproducible synthetic sample."""
    rng = random.Random(config["prior_mastery_seed"])
    mastered = 0
    total = 0
    for _ in range(config["mastery_prior_sample"]):
        root_count = rng.randint(config["root_gaps_min"], config["root_gaps_max"])
        truth, _ = true_states(skills, rng, config["q_leak"], root_count,
                               config["prior_mastery"], config["prior_mastery_child"])
        mastered += sum(truth.values())
        total += len(truth)
    return mastered / total if total else 0.5


def expected_gain(question: dict, states: dict[str, float], weights: dict[str, int], params: dict) -> float:
    total = 0.0
    for skill_id in question["skills"]:
        p = states[skill_id]
        correct_prob = p * (1 - params["slip"]) + (1 - p) * params["guess"]
        next_entropy = correct_prob * entropy(posterior(p, True, params)) + (1 - correct_prob) * entropy(posterior(p, False, params))
        total += weights[skill_id] * (entropy(p) - next_entropy)
    return total


def probability_correct(skill_ids: list[str], states: dict[str, float | bool], params: dict) -> float:
    """Q-matrix conjunction model: each required skill contributes one factor."""
    probability = 1.0
    for skill_id in skill_ids:
        p = float(states[skill_id])
        probability *= p * (1 - params["slip"]) + (1 - p) * params["guess"]
    return probability


def matched_bkt_calibration(seed: int, learner_count: int, attempts: int, params: dict) -> tuple[float, float]:
    """Held-out Brier check on a single-skill process generated by the same BKT model."""
    rng = random.Random(seed)
    train_count = max(1, math.floor(learner_count * 0.7))
    train_labels: list[int] = []
    test_labels: list[int] = []
    test_probabilities: list[float] = []
    for learner in range(learner_count):
        mastered = rng.random() < params["p_init"]
        state = params["p_init"]
        for _ in range(attempts):
            probability = state * (1 - params["slip"]) + (1 - state) * params["guess"]
            correct = int(rng.random() < (1 - params["slip"] if mastered else params["guess"]))
            if learner < train_count:
                train_labels.append(correct)
            else:
                test_labels.append(correct)
                test_probabilities.append(probability)
            state = update(state, bool(correct), params)
            if not mastered and rng.random() < params["learn"]:
                mastered = True
    base_rate = sum(train_labels) / len(train_labels)
    brier = sum((p - y) ** 2 for p, y in zip(test_probabilities, test_labels)) / len(test_labels)
    base_brier = sum((base_rate - y) ** 2 for y in test_labels) / len(test_labels)
    return brier, base_brier


def choose(strategy: str, questions: list[dict], skills: list[dict], states: dict[str, float],
           params: dict, weights: dict[str, int], order_index: dict[str, int], used: set[str], rng: random.Random,
           roots: set[str] | None = None, ordered_questions: list[dict] | None = None) -> dict:
    candidates = [q for q in questions if q["id"] not in used]
    if not candidates:
        raise ValueError("Пул запитань завершився")
    if strategy == "random":
        return rng.choice(candidates)
    if strategy == "oracle":
        root_questions = [q for q in candidates if roots and set(q["skills"]) & roots]
        return min(root_questions or candidates, key=lambda q: q["id"])
    if strategy == "topological":
        # The ordering is invariant during a diagnostic run.  Precomputing it
        # once avoids rescanning the full Q-matrix for every question.
        pool = ordered_questions or sorted(questions, key=lambda q: (min(order_index[s] for s in q["skills"]), q["id"]))
        return next(q for q in pool if q["id"] not in used)
    if strategy == "information_gain":
        return min(candidates, key=lambda q: (-expected_gain(q, states, weights, params), q["id"]))
    if strategy == "information_gain_graph":
        return min(candidates, key=lambda q: (-expected_gain(q, states, weights, params), q["id"]))
    raise ValueError(f"Невідома стратегія: {strategy}")


def propagate_graph_states(skills: list[dict], states: dict[str, float], q_leak: float) -> dict[str, float]:
    """Return derived graph-adjusted probabilities without mutating own BKT states."""
    effective: dict[str, float] = {}
    for skill_id in topo(skills):
        row = next(item for item in skills if item["id"] == skill_id)
        parents = row.get("requires", [])
        parent_factor = math.prod(q_leak + (1 - q_leak) * effective[parent] for parent in parents)
        effective[skill_id] = states[skill_id] * parent_factor
    return effective


def rank_skill_ids(states: dict[str, float], roots: set[str], top_k: int = 3) -> list[str]:
    """Rank low-mastery skills first; roots are only a scoring subset."""
    return sorted(states, key=lambda skill_id: (states[skill_id], skill_id))[:top_k]


def answer_question(question: dict, truth: dict[str, bool], params: dict, rng: random.Random,
                    misconception_match: float, misconceptions: list[dict]) -> tuple[bool, str | None]:
    correct = rng.random() < probability_correct(question["skills"], truth, params)
    if correct:
        return True, None
    tags = question.get("choice_misconceptions", [])
    possible = []
    for tag in tags:
        misconception = next((m for m in misconceptions if m["id"] == tag), None)
        if misconception and set(question["skills"]) & set(misconception.get("related_skills", [])):
            possible.append(tag)
    misconception = rng.choice(possible) if possible and rng.random() < misconception_match else None
    return False, misconception


def classify_run(strategy: str, learner_seed: int, skills: list[dict], questions: list[dict],
                 base_params: dict, config: dict, graph_error: float = 0.0,
                 param_offset: float = 0.0, misconception_match: float = 0.8,
                 p_init_offset: float = 0.0, rank_graph_own_state: bool | None = None) -> dict:
    if rank_graph_own_state is None:
        rank_graph_own_state = config.get("graph_ranking", {}).get("use_own_state_for_top_k", True)
    rng = random.Random(learner_seed)
    truth, roots = true_states(skills, rng, config["q_leak"], rng.randint(config["root_gaps_min"], config["root_gaps_max"]),
                               config["prior_mastery"], config["prior_mastery_child"])
    true_params = {key: base_params[key] for key in ("slip", "guess", "learn")}
    for key in true_params:
        true_params[key] = min(0.8, max(0.01, true_params[key] + param_offset))
    assumed = dict(base_params)
    assumed["p_init"] = min(0.99, max(0.01, base_params["p_init"] + p_init_offset))
    if graph_error:
        # Corrupt only the graph used for information weighting/ordering; the hidden truth stays unchanged.
        rng_graph = random.Random(learner_seed + 65537)
        altered = [dict(row, requires=list(row.get("requires", []))) for row in skills]
        edges = [(row["id"], parent) for row in altered for parent in row["requires"]]
        for child, parent in edges:
            if rng_graph.random() < graph_error:
                next(row for row in altered if row["id"] == child)["requires"].remove(parent)
        absent = [(row["id"], other["id"]) for row in altered for other in altered if row["id"] != other["id"] and other["id"] not in row["requires"]]
        for child, parent in rng_graph.sample(absent, min(round(len(edges) * graph_error), len(absent))):
            next(row for row in altered if row["id"] == child)["requires"].append(parent)
        try:
            weights = descendants_weights(altered)
            order = topo(altered)
        except ValueError:
            weights = descendants_weights(skills)
            order = topo(skills)
    else:
        weights = descendants_weights(skills)
        order = topo(skills)
    order_index = {skill_id: i for i, skill_id in enumerate(order)}
    states = {row["id"]: assumed["p_init"] for row in skills}
    used, asked_by_skill = set(), defaultdict(int)
    misconception_updates = 0
    first_hit = None
    first_root_probe = None
    snapshots: dict[str, dict] = {}
    ordered_questions = (sorted(questions, key=lambda q: (min(order_index[s] for s in q["skills"]), q["id"]))
                         if strategy == "topological" else None)
    max_questions = config["diagnostic_max_questions"]
    for index in range(1, max_questions + 1):
        selection_states = propagate_graph_states(skills, states, config["q_leak"]) if strategy == "information_gain_graph" else states
        question = choose(strategy, questions, skills, selection_states, assumed, weights, order_index, used, rng, roots, ordered_questions)
        used.add(question["id"])
        if first_root_probe is None and roots.intersection(question["skills"]):
            first_root_probe = index
        correct, observed_misconception = answer_question(question, truth, true_params, rng, misconception_match, config.get("misconceptions", []))
        targets = question["skills"]
        if not correct and observed_misconception:
            misconception_updates += 1
            misconception = next((m for m in config.get("misconceptions", []) if m["id"] == observed_misconception), None)
            implicated = sorted(set(targets) & set(misconception.get("related_skills", []))) if misconception else []
            if implicated:
                targets = implicated[:1]
        for skill_id in targets:
            states[skill_id] = update(states[skill_id], correct, assumed)
            asked_by_skill[skill_id] += 1
        ranked_states = propagate_graph_states(skills, states, config["q_leak"]) if strategy == "information_gain_graph" and not rank_graph_own_state else states
        ranked = (sorted(roots) + [sid for sid in sorted(states) if sid not in roots])[:3] if strategy == "oracle" else rank_skill_ids(ranked_states, roots)
        if first_hit is None and roots.intersection(ranked):
            first_hit = index
        if index in (8, 15):
            ranked_states_now = propagate_graph_states(skills, states, config["q_leak"]) if strategy == "information_gain_graph" and not rank_graph_own_state else states
            ranked_now = (sorted(roots) + [sid for sid in sorted(states) if sid not in roots])[:3] if strategy == "oracle" else rank_skill_ids(ranked_states_now, roots)
            all_gaps = {sid for sid, mastered in truth.items() if not mastered}
            accuracy = sum((states[sid] >= 0.5) == truth[sid] for sid in states) / len(states)
            snapshots[str(index)] = {
                "classification_accuracy": accuracy,
                "precision_at_3": len(roots & set(ranked_now)) / len(ranked_now),
                "recall_at_3": len(roots & set(ranked_now)) / len(roots) if roots else None,
                "any_gap_precision_at_3": len(all_gaps & set(ranked_now)) / len(ranked_now),
                "any_gap_recall_at_3": len(all_gaps & set(ranked_now)) / len(all_gaps) if all_gaps else None,
            }
    final_states = propagate_graph_states(skills, states, config["q_leak"]) if strategy == "information_gain_graph" and not rank_graph_own_state else states
    final_top = (sorted(roots) + [sid for sid in sorted(states) if sid not in roots])[:3] if strategy == "oracle" else rank_skill_ids(final_states, roots)
    all_gaps = {sid for sid, mastered in truth.items() if not mastered}
    return {
        "precision_at_3": len(roots & set(final_top)) / len(final_top),
        "recall_at_3": len(roots & set(final_top)) / len(roots) if roots else None,
        "any_gap_precision_at_3": len(all_gaps & set(final_top)) / len(final_top),
        "any_gap_recall_at_3": len(all_gaps & set(final_top)) / len(all_gaps) if all_gaps else None,
        "questions_to_first_root_hit": first_hit if first_hit is not None else max_questions + 1,
        "questions_to_first_root_probe": first_root_probe if first_root_probe is not None else max_questions + 1,
        "snapshots": snapshots,
        "n_roots": len(roots),
        "n_questions": max_questions,
        "misconception_updates": misconception_updates,
    }


def percentile(values: list[float], p: float) -> float:
    ordered = sorted(values)
    if not ordered:
        return float("nan")
    position = (len(ordered) - 1) * p
    low, high = math.floor(position), math.ceil(position)
    return ordered[low] + (ordered[high] - ordered[low]) * (position - low)


def bootstrap_seed_ci(seed_means: list[float], rng: random.Random, iterations: int) -> tuple[float | None, float | None]:
    if len(seed_means) < 2:
        return None, None
    samples = [sum(rng.choice(seed_means) for _ in seed_means) / len(seed_means) for _ in range(iterations)]
    return percentile(samples, 0.025), percentile(samples, 0.975)


def metric_with_ci(row: dict, metric: str, digits: int = 3) -> str:
    value, ci = row.get(metric), row.get(f"{metric}_ci95")
    if value is None or not ci or ci.get("low") is None or ci.get("high") is None:
        return "н/д"
    return f"{value:.{digits}f} [{ci['low']:.{digits}f}; {ci['high']:.{digits}f}]"


def write_svg(path: Path, title: str, labels: list[str], series: list[tuple[str, list[float]]], ymax: float, ylabel: str) -> None:
    width, height, left, right, top, bottom = 760, 420, 76, 24, 62, 100
    plot_w, plot_h = width - left - right, height - top - bottom
    colors = ["#7557d9", "#158f82", "#d57b30", "#3478bd", "#b94d75", "#626978", "#a18a21"]
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
             '<rect width="100%" height="100%" fill="#fff"/>',
             f'<text x="{left}" y="28" font-family="sans-serif" font-size="15" fill="#9b2636">{BANNER}</text>',
             f'<text x="{left}" y="52" font-family="sans-serif" font-weight="bold" font-size="19">{title}</text>']
    for tick in range(6):
        val = ymax * tick / 5
        y = top + plot_h - plot_h * tick / 5
        parts.append(f'<line x1="{left}" y1="{y:.1f}" x2="{width-right}" y2="{y:.1f}" stroke="#ddd"/>')
        parts.append(f'<text x="{left-9}" y="{y+4:.1f}" text-anchor="end" font-family="sans-serif" font-size="11">{val:.2f}</text>')
    for i, label in enumerate(labels):
        x = left + (plot_w * i / max(1, len(labels) - 1))
        parts.append(f'<text x="{x:.1f}" y="{top+plot_h+22}" text-anchor="middle" font-family="sans-serif" font-size="10">{label}</text>')
    for idx, (name, values) in enumerate(series):
        color = colors[idx % len(colors)]
        coords = []
        for i, value in enumerate(values):
            x = left + (plot_w * i / max(1, len(values) - 1))
            y = top + plot_h - plot_h * max(0, min(ymax, value)) / ymax if ymax else top + plot_h
            coords.append(f'{x:.1f},{y:.1f}')
            parts.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3.5" fill="{color}"/>')
        parts.append(f'<polyline points="{" ".join(coords)}" fill="none" stroke="{color}" stroke-width="2"/>')
        lx = left + 12 + (idx % 3) * 210
        ly = height - 43 + (idx // 3) * 17
        parts.append(f'<line x1="{lx}" y1="{ly-4}" x2="{lx+22}" y2="{ly-4}" stroke="{color}" stroke-width="3"/>')
        parts.append(f'<text x="{lx+28}" y="{ly}" font-family="sans-serif" font-size="11">{name}</text>')
    parts.append(f'<text transform="translate(18 {top+plot_h/2}) rotate(-90)" text-anchor="middle" font-family="sans-serif" font-size="12">{ylabel}</text>')
    parts.append('</svg>')
    path.write_text('\n'.join(parts) + '\n', encoding='utf-8', newline='\n')


def auc(labels: list[int], scores: list[float]) -> float | None:
    positive, negative = sum(labels), len(labels) - sum(labels)
    if not positive or not negative:
        return None
    ranked = sorted(zip(scores, labels))
    rank_sum, start = 0.0, 0
    while start < len(ranked):
        end = start + 1
        while end < len(ranked) and ranked[end][0] == ranked[start][0]:
            end += 1
        average_rank = ((start + 1) + end) / 2
        rank_sum += average_rank * sum(label for _, label in ranked[start:end])
        start = end
    return (rank_sum - positive * (positive + 1) / 2) / (positive * negative)


def corrupt_graph(skills: list[dict], rate: float, seed: int) -> list[dict]:
    altered = [dict(row, requires=list(row.get("requires", []))) for row in skills]
    if rate <= 0:
        return altered
    rng = random.Random(seed)
    edges = [(row["id"], parent) for row in altered for parent in row["requires"]]
    for child, parent in edges:
        if rng.random() < rate:
            next(row for row in altered if row["id"] == child)["requires"].remove(parent)
    possible = [(row["id"], other["id"]) for row in altered for other in altered
                if row["id"] != other["id"] and other["id"] not in row["requires"]]
    for child, parent in rng.sample(possible, min(round(len(edges) * rate), len(possible))):
        next(row for row in altered if row["id"] == child)["requires"].append(parent)
    try:
        topo(altered)
        return altered
    except ValueError:
        return skills


# Graph-ranking constants. Protocol v3.1 used exactly these values; scripts/research_graph_sensitivity.py
# overrides them for the MAN sensitivity study (λ, graph weight, misconception labelling) without touching v3.1.
GRAPH_DECAY = 0.68
GRAPH_WEIGHT = 0.25
TOPIC_STATE_WEIGHT = 0.75
# False = protocol v3.1: a wrong answer gets a random eligible misconception tag. True = the tag names a skill the
# synthetic learner really lacks (an upper bound for well-written distractors).
MISCONCEPTION_TRUTHFUL = False


def skill_activation(skills: list[dict], errors: dict[str, int], graph: list[dict]) -> dict[str, float]:
    by_id = {row["id"]: row for row in graph}
    activation: dict[str, float] = defaultdict(float)
    for source, count in errors.items():
        queue = [(source, min(1.0, count / 2), 0, frozenset({source}))]
        while queue:
            node, signal, depth, path = queue.pop(0)
            if depth >= 8 or node not in by_id:
                continue
            for parent in by_id[node].get("requires", []):
                if parent in path:
                    continue
                value = signal * GRAPH_DECAY
                activation[parent] = max(activation[parent], value)
                queue.append((parent, value, depth + 1, path | {parent}))
    return activation


def recommend_skill(variant: str, skills: list[dict], states: dict[str, float],
                    history: dict[str, list[bool]], errors: dict[str, int], graph: list[dict],
                    topo_order: list[str], rng: random.Random, last_skill: str | None,
                    fixed_order: list[str] | None = None) -> str:
    if variant == "random":
        return rng.choice([row["id"] for row in skills])
    if variant == "fixed":
        used = {sid for sid, observations in history.items() if observations}
        order = fixed_order or topo_order
        return next((sid for sid in order if sid not in used), order[0])
    if variant == "recent":
        return last_skill if last_skill else topo_order[0]
    if variant == "frequency":
        return max((row["id"] for row in skills), key=lambda sid: (
            (sum(not correct for correct in history[sid]) + 1) / (len(history[sid]) + 2), sid))
    activation = skill_activation(skills, errors, graph) if variant in ("bkt_graph", "bkt_skill_graph") else {}
    if variant == "bkt_graph":
        topic_groups: dict[str, list[str]] = defaultdict(list)
        for skill in skills:
            topic_groups[skill["topic"]].append(skill["id"])
        topic_scores = {topic: TOPIC_STATE_WEIGHT * (1 - sum(states[sid] for sid in ids) / len(ids))
                        + GRAPH_WEIGHT * max((activation.get(sid, 0) for sid in ids), default=0)
                        for topic, ids in topic_groups.items()}
        target_topic = max(topic_scores, key=lambda topic: (topic_scores[topic], topic))
        return min(topic_groups[target_topic], key=lambda sid: (states[sid], sid))
    return max((row["id"] for row in skills), key=lambda sid: (1 - states[sid] + GRAPH_WEIGHT * activation.get(sid, 0), sid))


def rank_skills(variant: str, skills: list[dict], states: dict[str, float],
                history: dict[str, list[bool]], errors: dict[str, int], graph: list[dict],
                topo_order: list[str], rng: random.Random, recent_order: list[str],
                fixed_order: list[str] | None = None) -> list[str]:
    ids = [row["id"] for row in skills]
    if variant == "random":
        return rng.sample(ids, len(ids))
    if variant == "fixed":
        return (fixed_order or topo_order)[:]
    if variant == "recent":
        latest = list(dict.fromkeys(reversed(recent_order)))
        return latest + [sid for sid in topo_order if sid not in latest]
    if variant == "frequency":
        return sorted(ids, key=lambda sid: (-(sum(not value for value in history[sid]) + 1) / (len(history[sid]) + 2), sid))
    activation = skill_activation(skills, errors, graph) if variant in ("bkt_graph", "bkt_skill_graph") else {}
    if variant == "bkt_graph":
        topic_groups: dict[str, list[str]] = defaultdict(list)
        for skill in skills:
            topic_groups[skill["topic"]].append(skill["id"])
        topic_score = {topic: TOPIC_STATE_WEIGHT * (1 - sum(states[sid] for sid in members) / len(members))
                       + GRAPH_WEIGHT * max((activation.get(sid, 0.0) for sid in members), default=0.0)
                       for topic, members in topic_groups.items()}
        return sorted(ids, key=lambda sid: (-topic_score[next(row["topic"] for row in skills if row["id"] == sid)], states[sid], sid))
    return sorted(ids, key=lambda sid: (-(1 - states[sid] + GRAPH_WEIGHT * activation.get(sid, 0.0)), sid))


def learning_run(variant: str, participant_seed: int, skills: list[dict], questions: list[dict],
                 params: dict, config: dict, follow: float, graph_error: float = 0.0,
                 param_offset: float = 0.0, misconception_match: float = 0.8,
                 p_init_offset: float = 0.0, truth_questions: list[dict] | None = None,
                 gap_candidates: list[str] | None = None,
                 fixed_order: list[str] | None = None) -> dict:
    rng = random.Random(participant_seed)
    truth, roots = true_states(skills, rng, config["q_leak"], rng.randint(config["root_gaps_min"], config["root_gaps_max"]),
                               config["prior_mastery"], config["prior_mastery_child"], gap_candidates)
    true_params = {key: min(0.8, max(0.01, params[key] + param_offset)) for key in ("slip", "guess", "learn")}
    assumed = dict(params)
    assumed["p_init"] = min(0.99, max(0.01, params["p_init"] + p_init_offset))
    graph = corrupt_graph(skills, graph_error, participant_seed + 991)
    order = topo(graph)
    states = {row["id"]: assumed["p_init"] for row in skills}
    history: dict[str, list[bool]] = defaultdict(list)
    errors: dict[str, int] = defaultdict(int)
    recent_order: list[str] = []
    # `questions` is the Q-matrix visible to the model. When supplied, the
    # paired `truth_questions` Q-matrix generates observations for the same item
    # IDs, so a label error affects inference but not the synthetic learner.
    truth_by_id = {q["id"]: q for q in (truth_questions or questions)}
    micro_rows = config.get("misconceptions", [])
    misconception_updates = 0
    q_by_skill = questions_by_skill(questions)
    checkpoint_truth = {}
    labels, probabilities = [], []
    root_hit = None
    ranked = []
    root_precision_sum = 0.0
    first_root_mastered = 0
    steps = config["learning_tasks"]
    checkpoints = set(config["learning_checkpoints"])
    checkpoint_truth[0] = (sum(truth[sid] for sid in roots) / len(roots)) if roots else 1.0
    def root_mastery_fraction():
        return (sum(truth[sid] for sid in roots) / len(roots)) if roots else 1.0
    for task_index in range(1, steps + 1):
        recommendations = rank_skills(variant, skills, states, history, errors, graph, order, rng, recent_order, fixed_order)[:3]
        ranked = recommendations
        root_precision_sum += len(roots.intersection(recommendations)) / max(1, len(recommendations))
        if root_hit is None and roots.intersection(recommendations):
            root_hit = task_index
        recommended = recommendations[0]
        chosen_skill = recommended if rng.random() < follow else rng.choice([row["id"] for row in skills])
        current = chosen_skill
        question = rng.choice(q_by_skill[chosen_skill])
        truth_question = truth_by_id.get(question["id"], question)
        probability = probability_correct(question["skills"], states, assumed)
        correct = rng.random() < probability_correct(truth_question["skills"], truth, true_params)
        labels.append(int(correct)); probabilities.append(probability)
        targets = question["skills"]
        misconception = None
        if not correct:
            eligible = []
            tags = question.get("choice_misconceptions", [])
            for tag in tags:
                item = next((row for row in micro_rows if row["id"] == tag), None)
                if item and set(targets) & set(item.get("related_skills", [])):
                    eligible.append(item)
            if eligible and rng.random() < misconception_match:
                unknown = {sid for sid in targets if not truth[sid]}
                if MISCONCEPTION_TRUTHFUL and unknown:
                    eligible = [item for item in eligible if unknown & set(item.get("related_skills", []))] or eligible
                misconception = rng.choice(eligible)
                misconception_updates += 1
                implicated = sorted(set(targets) & set(misconception.get("related_skills", [])))
                if MISCONCEPTION_TRUTHFUL and unknown & set(implicated):
                    implicated = sorted(unknown & set(implicated))
                if implicated:
                    targets = implicated[:1]
        for sid in targets:
            states[sid] = update(states[sid], correct, assumed)
            history[sid].append(correct)
            recent_order.append(sid)
            if not correct:
                errors[sid] += 1
        # One practice exposure can change the true learner state only for the assigned skill.
        if not truth[chosen_skill] and rng.random() < true_params["learn"]:
            truth[chosen_skill] = True
            if chosen_skill in roots and first_root_mastered == 0:
                first_root_mastered = task_index
        if task_index in checkpoints:
            checkpoint_truth[task_index] = (sum(truth[sid] for sid in roots) / len(roots)) if roots else 1.0
    for checkpoint in config["learning_checkpoints"]:
        checkpoint_truth.setdefault(checkpoint, root_mastery_fraction())
    split = max(1, math.floor(len(labels) * 0.7))
    test_labels, test_probabilities = labels[split:], probabilities[split:]
    base_rate = sum(labels[:split]) / split
    brier = sum((p - y) ** 2 for p, y in zip(test_probabilities, test_labels)) / len(test_labels)
    base_brier = sum((base_rate - y) ** 2 for y in test_labels) / len(test_labels)
    probabilistic = variant in {"bkt", "bkt_graph", "bkt_skill_graph"}
    any_gaps = {sid for sid, mastered in truth.items() if not mastered}
    return {"mastery_by_tasks": checkpoint_truth,
            "root_precision_at_3_mean": root_precision_sum / max(1, steps),
            "precision_at_3": len(roots & set(ranked)) / len(ranked),
            "recall_at_3": len(roots & set(ranked)) / len(roots) if roots else None,
            "any_gap_precision_at_3": len(any_gaps & set(ranked)) / len(ranked),
            "any_gap_recall_at_3": len(any_gaps & set(ranked)) / len(any_gaps) if any_gaps else None,
            "questions_to_first_root_hit": root_hit if root_hit is not None else steps + 1,
            "tasks_to_first_root_mastery": first_root_mastered if first_root_mastered else steps + 1,
            "brier": brier if probabilistic else None,
            "constant_base_rate_brier": base_brier if probabilistic else None,
            "auc_roc": auc(test_labels, test_probabilities) if probabilistic else None,
            "root_count": len(roots),
            "misconception_updates": misconception_updates}


def run(config_path: Path, out_dir: Path) -> dict:
    config = json.loads(config_path.read_text(encoding="utf-8"))
    content, skills, questions = prepare_content()
    params = dict(content["models"]["bkt"])
    config["misconceptions"] = content.get("misconceptions", [])
    population_prior = estimate_population_mastery_prior(skills, config)
    configured_prior = config["baseline_p_init"]
    if abs(population_prior - configured_prior) > 1e-8:
        raise ValueError(f"baseline_p_init in config ({configured_prior}) does not match separate-seed estimate ({population_prior:.8f})")
    params["p_init"] = configured_prior
    config["calibrated_p_init"] = configured_prior
    misconception_match_default = config["misconception_match_probability"]
    strategies = config["diagnostic_strategies"]
    conditions = [("baseline", 0.0, 0.0, misconception_match_default, 0.0)]
    for offset in config["parameter_offsets"]:
        conditions += [(f"parameters_{offset:+.2f}", 0.0, offset, misconception_match_default, 0.0)]
    for offset in config["p_init_offsets"]:
        conditions += [(f"p_init_{offset:+.2f}", 0.0, 0.0, misconception_match_default, offset)]
    for rate in config["graph_edge_error_rates"]:
        conditions += [(f"graph_errors_{rate:.0%}", rate, 0.0, misconception_match_default, 0.0)]
    conditions.append(("without_misconceptions", 0.0, 0.0, 0.0, 0.0))
    results = []
    for condition, edge_error, offset, misconception_match, p_init_offset in conditions:
        by_strategy: dict[str, list[dict]] = {strategy: [] for strategy in strategies}
        by_seed: dict[str, list[list[dict]]] = {strategy: [] for strategy in strategies}
        for seed in range(config["seed_start"], config["seed_start"] + config["seed_count"]):
            for strategy in strategies:
                seed_rows = [classify_run(
                    strategy, seed * 1000003 + learner * 97, skills, questions, params, config,
                    edge_error, offset, misconception_match, p_init_offset,
                    rank_graph_own_state=config.get("graph_ranking", {}).get("use_own_state_for_top_k", True),
                ) for learner in range(config["learners_per_seed"])]
                by_strategy[strategy].extend(seed_rows)
                by_seed[strategy].append(seed_rows)
        for strategy in strategies:
            measures = ["precision_at_3", "recall_at_3", "any_gap_precision_at_3", "any_gap_recall_at_3", "questions_to_first_root_hit", "questions_to_first_root_probe"]
            summary = {"condition": condition, "strategy": strategy, "learners": len(by_strategy[strategy]), "seeds": config["seed_count"]}
            ci_rng = random.Random(20261107)
            for measure in measures:
                seed_means = [sum(row[measure] for row in seed_rows) / len(seed_rows) for seed_rows in by_seed[strategy]]
                summary[measure] = sum(seed_means) / len(seed_means)
                summary[f"{measure}_ci95"] = dict(zip(("low", "high"), bootstrap_seed_ci(seed_means, ci_rng, config["bootstrap_iterations"])))
            for question_count in (8, 15):
                for metric in ("classification_accuracy", "precision_at_3", "recall_at_3", "any_gap_precision_at_3", "any_gap_recall_at_3"):
                    seed_means = [sum(row["snapshots"][str(question_count)][metric] for row in seed_rows) / len(seed_rows)
                                  for seed_rows in by_seed[strategy]]
                    summary[f"{metric}_after_{question_count}"] = sum(seed_means) / len(seed_means)
                    low, high = bootstrap_seed_ci(seed_means, ci_rng, config["bootstrap_iterations"])
                    summary[f"{metric}_after_{question_count}_ci95"] = {"low": low, "high": high}
            results.append(summary)
    learning_conditions = [("baseline", 0.0, 0.0, misconception_match_default, 0.6, 0.0)]
    learning_conditions += [(f"parameters_{offset:+.2f}", 0.0, offset, misconception_match_default, 0.6, 0.0) for offset in config["parameter_offsets"]]
    learning_conditions += [(f"p_init_{offset:+.2f}", 0.0, 0.0, misconception_match_default, 0.6, offset) for offset in config["p_init_offsets"]]
    learning_conditions += [(f"graph_errors_{rate:.0%}", rate, 0.0, misconception_match_default, 0.6, 0.0) for rate in config["graph_edge_error_rates"]]
    learning_conditions.append(("without_misconceptions", 0.0, 0.0, 0.0, 0.6, 0.0))
    learning_conditions += [(f"follow_{rate:.1f}", 0.0, 0.0, misconception_match_default, rate, 0.0) for rate in config["follow_rates"]]
    learning_results = []
    variants = config["recommendation_variants"]
    checkpoints = config["learning_checkpoints"]
    for condition, edge_error, offset, misconception_match, follow, p_init_offset in learning_conditions:
        by_seed: dict[str, list[list[dict]]] = {variant: [] for variant in variants}
        for seed in range(config["seed_start"], config["seed_start"] + config["seed_count"]):
            for variant in variants:
                seed_rows = [learning_run(
                    variant, seed * 1000003 + learner * 97, skills, questions, params, config,
                    follow, edge_error, offset, misconception_match, p_init_offset,
                ) for learner in range(config["learners_per_seed"])]
                by_seed[variant].append(seed_rows)
        for variant in variants:
            flattened = [row for seed_rows in by_seed[variant] for row in seed_rows]
            row = {"condition": condition, "follow": follow, "variant": variant,
                   "learners": len(flattened), "seeds": config["seed_count"]}
            ci_rng = random.Random(20261107)
            for metric in ("root_precision_at_3_mean", "precision_at_3", "recall_at_3", "any_gap_precision_at_3", "any_gap_recall_at_3", "questions_to_first_root_hit", "tasks_to_first_root_mastery", "brier", "constant_base_rate_brier", "auc_roc"):
                seed_means = []
                for seed_rows in by_seed[variant]:
                    values = [item[metric] for item in seed_rows if item[metric] is not None]
                    if values:
                        seed_means.append(sum(values) / len(values))
                row[metric] = sum(seed_means) / len(seed_means) if seed_means else None
                low, high = bootstrap_seed_ci(seed_means, ci_rng, config["bootstrap_iterations"])
                row[f"{metric}_ci95"] = {"low": low, "high": high}
            row["mastery_by_tasks"] = {}
            for checkpoint in checkpoints:
                seed_means = [sum(item["mastery_by_tasks"][checkpoint] for item in seed_rows) / len(seed_rows)
                              for seed_rows in by_seed[variant]]
                low, high = bootstrap_seed_ci(seed_means, ci_rng, config["bootstrap_iterations"])
                row["mastery_by_tasks"][str(checkpoint)] = {"mean": sum(seed_means) / len(seed_means), "ci95": {"low": low, "high": high}}
            learning_results.append(row)
    output = {"banner": BANNER, "synthetic": True, "config": {k: v for k, v in config.items() if k != "misconceptions"},
              "content_version": content["content_version"], "skills": len(skills), "diagnostic_questions": len(questions),
              "diagnostic_results": results, "learning_results": learning_results,
              "limitation": "Синтетична генеративна модель навмисно спрощена; метрики описують лише поведінку за наведеними припущеннями й не є результатами учнів або оцінкою причинного ефекту."}
    out_dir.mkdir(parents=True, exist_ok=True)
    # newline="\n": protocol outputs must be byte-identical on Windows and Linux (task 65: CRLF broke the SHA test).
    (out_dir / "results.json").write_text(json.dumps(output, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    rows = [f"# {BANNER}", "", "Це симуляція, а не дані учнів і не результат пілоту.", "", f"Версія контенту: `{content['content_version']}`; навичок: {len(skills)}; діагностичних питань: {len(questions)}; калібрований `p_init`: {population_prior:.4f}.", "Метрики root gaps рахуються лише для кореневих навичок; any-gap метрики — для всіх неосвоєних навичок.", "", "| Сценарій | Стратегія | Точність, 8 (95% CI) | Точність, 15 (95% CI) | Root P@3, 8 | Root P@3, 15 | Root R@3, 8 | Root R@3, 15 | Any-gap P@3, 8 | Any-gap P@3, 15 | Any-gap R@3, 8 | Any-gap R@3, 15 |", "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for result in results:
        rows.append(f"| {result['condition']} | {result['strategy']} | {metric_with_ci(result, 'classification_accuracy_after_8')} | {metric_with_ci(result, 'classification_accuracy_after_15')} | {metric_with_ci(result, 'precision_at_3_after_8')} | {metric_with_ci(result, 'precision_at_3_after_15')} | {metric_with_ci(result, 'recall_at_3_after_8')} | {metric_with_ci(result, 'recall_at_3_after_15')} | {metric_with_ci(result, 'any_gap_precision_at_3_after_8')} | {metric_with_ci(result, 'any_gap_precision_at_3_after_15')} | {metric_with_ci(result, 'any_gap_recall_at_3_after_8')} | {metric_with_ci(result, 'any_gap_recall_at_3_after_15')} |")
    rows += ["", "## Імітація циклу навчання", "", "У таблиці нижче показано середню частку початкових кореневих прогалин, які реально стали освоєними; Precision@3 усереднено за всіма 30 кроками. Для fixed/random/recent метрики ймовірнісного прогнозу не визначені.", "", "| Сценарій | Варіант | Follow | Кореневі прогалини освоєні після 15 | після 30 | Середній root Precision@3 за 30 кроків | Brier | Base-rate Brier | ROC-AUC | Вправ до першого кореневого освоєння |", "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for result in learning_results:
        mastery15 = result["mastery_by_tasks"]["15"]; mastery30 = result["mastery_by_tasks"]["30"]
        mastery15_text = f"{mastery15['mean']:.3f} [{mastery15['ci95']['low']:.3f}; {mastery15['ci95']['high']:.3f}]"
        mastery30_text = f"{mastery30['mean']:.3f} [{mastery30['ci95']['low']:.3f}; {mastery30['ci95']['high']:.3f}]"
        rows.append(f"| {result['condition']} | {result['variant']} | {result['follow']:.1f} | {mastery15_text} | {mastery30_text} | {metric_with_ci(result, 'root_precision_at_3_mean')} | {metric_with_ci(result, 'brier')} | {metric_with_ci(result, 'constant_base_rate_brier')} | {metric_with_ci(result, 'auc_roc')} | {metric_with_ci(result, 'tasks_to_first_root_mastery',2)} |")
    rows += ["", "## Що змінено в методиці після першого прогону", "",
             "- Підключено каталог типових хибних уявлень із файлу генератора; сценарій без цих міток тепер вимикає саме цей канал, а не працює з порожнім каталогом.",
             "- Метрики рекомендацій у навчальному циклі рахуються за top-3 кожного алгоритму, а не за спільним BKT-сортуванням.",
             "- Brier і ROC-AUC не рахуються для fixed/random/recent; додано контрольний прогноз частоти правильних відповідей у навчальній частині.",
             "- Недосяжний критерій 80% за невизначене число питань замінено точністю класифікації та precision/recall після 8 і 15 питань; додано oracle і графову IG-стратегію.",
             "- Після другого перегляду: приховані стани генеруються з prior mastery 0.70/0.85, а baseline `p_init` калібрується на окремому seed; додані сценарії p_init ±0.20. Метрики показують і root gaps, і будь-які незасвоєні навички.",
             "- Усунуто накопичувальну зміну власних BKT станів у graph IG: похідні `p_eff` обчислюються з нуля для кожного запиту й не мутують `p_own`.",
             "", "## Чому інформаційний виграш може поступатися випадковому", "",
             "Кореневі пробіли генеруються серед навичок без передумов, а звичайний information_gain обчислює ентропію за незалежними апостеріорними ймовірностями, хоча приховані стани формуються по DAG. Graph-варіант передає posterior за графом після відповіді, але його ціль вибору питання лишається наближенням. Одна відповідь також оновлює всі навички Q-рядка спільною міткою. Тому IG не гарантує оптимум для root top-3; результати зіставляються з random та oracle без підгонки.",
             "Oracle навмисно знає множину кореневих пробілів і є верхньою межею лише для root пошуку, а не реалістичним методом. Перший звіт етапу 14 не слід інтерпретувати як висновок про перевагу random або шкоду графа: там `p_init` не відповідав популяції та graph adjustment накопичувався in-place.",
             "", "## Обмеження імітації", "", output["limitation"], "", "Непотрапляння в top-3 за ліміт відповідей записується як ліміт + 1, а не вилучається. Довірчі інтервали — bootstrap за seed, а не за окремими учнями. BKT окремо перевірено на matched single-skill процесі; багатонавичковий адаптивний Q-рядок додатково порівнюється з base-rate."]
    (out_dir / "report.md").write_text("\n".join(rows) + "\n", encoding="utf-8", newline="\n")
    chart_dir = out_dir / "figures"
    chart_dir.mkdir(exist_ok=True)
    baseline_diag = [row for row in results if row["condition"] == "baseline"]
    strategy_names = ["information_gain", "topological", "random"]
    by_strategy = {row["strategy"]: row for row in baseline_diag}
    write_svg(chart_dir / "answers_to_root_detection.svg", "Синтетика: відповіді до першого виявлення кореневого пробілу",
              strategy_names, [("Відповідей (допоміжна метрика)", [by_strategy[name]["questions_to_first_root_hit"] for name in strategy_names])], 16, "кількість відповідей")
    graph_rows = [row for row in results if row["strategy"] == "information_gain" and (row["condition"] == "baseline" or row["condition"].startswith("graph_errors_"))]
    graph_rows.sort(key=lambda row: 0 if row["condition"] == "baseline" else float(row["condition"].replace("graph_errors_", "").strip("%")) / 100)
    graph_labels = ["0%" if row["condition"] == "baseline" else row["condition"].replace("graph_errors_", "") for row in graph_rows]
    write_svg(chart_dir / "precision_by_graph_error.svg", "Precision@3 за рівнем помилок у графі (інформаційний вибір)",
              graph_labels, [("Precision@3", [row["precision_at_3"] for row in graph_rows])], 1, "precision@3")
    baseline_learning = [row for row in learning_results if row["condition"] == "baseline"]
    mastery_series = [(row["variant"], [row["mastery_by_tasks"][str(point)]["mean"] for point in checkpoints]) for row in baseline_learning]
    write_svg(chart_dir / "mastery_by_practice_count.svg", "Синтетика: частка кореневих прогалин, фактично освоєних після вправ",
              [str(point) for point in checkpoints], mastery_series, 1, "частка освоєних кореневих прогалин")
    write_svg(chart_dir / "classification_accuracy.svg", "Точність класифікації навичок",
              strategy_names, [("Точність класифікації, 8 відповідей", [by_strategy[name]["classification_accuracy_after_8"] for name in strategy_names]), ("Точність класифікації, 15 відповідей", [by_strategy[name]["classification_accuracy_after_15"] for name in strategy_names])], 1, "частка правильно класифікованих навичок")
    with (out_dir / "figures.md").open("w", encoding="utf-8", newline="\n") as stream:
        stream.write(f"# {BANNER}\n\n")
        for figure in ("answers_to_root_detection.svg", "precision_by_graph_error.svg", "mastery_by_practice_count.svg", "classification_accuracy.svg"):
            stream.write(f"![{figure}](figures/{figure})\n\n")
    return output


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    output = run(args.config, args.out)
    print(BANNER)
    print(f"Діагностика: {len(output['diagnostic_results'])} зведень; навчання: {len(output['learning_results'])} зведень; на комбінацію — {output['config']['seed_count'] * output['config']['learners_per_seed']} синтетичних учнів")
    print(f"Звіт: {args.out / 'report.md'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
