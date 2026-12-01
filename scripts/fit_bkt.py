#!/usr/bin/env python3
"""Fit two-state Bayesian Knowledge Tracing parameters with Baum–Welch.

The module is deliberately stdlib-only and deterministic.  It is usable from
the pilot analyser and as a small standalone recovery experiment.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import json
import math
import os
import random
import statistics
from collections import defaultdict
from pathlib import Path
from typing import Iterable
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    # Lets `py scripts/fit_bkt.py` and its worker processes import `scripts.*`.
    sys.path.insert(0, str(ROOT))

EPS = 1e-12
PARAMS = ("p_init", "learn", "slip", "guess")


def _clip(p: float, lo: float = EPS, hi: float = 1 - EPS) -> float:
    return min(hi, max(lo, float(p)))


def project(params: dict[str, float]) -> dict[str, float]:
    """Project parameters to the identifiable BKT region."""
    out = {key: _clip(params[key]) for key in PARAMS}
    out["slip"] = min(0.299999, out["slip"])
    out["guess"] = min(0.299999, out["guess"])
    if out["slip"] + out["guess"] >= 0.999:
        scale = 0.999 / (out["slip"] + out["guess"])
        out["slip"] *= scale
        out["guess"] *= scale
    return out


def _emission(state: int, correct: bool, p: dict[str, float]) -> float:
    if state:
        return 1 - p["slip"] if correct else p["slip"]
    return p["guess"] if correct else 1 - p["guess"]


def _forward_backward(sequence: list[bool], p: dict[str, float]) -> tuple[float, list[list[float]], list[list[float]]]:
    """Return scaled log-likelihood, gamma and xi for one sequence."""
    n = len(sequence)
    if not n:
        return 0.0, [], []
    alpha = [[0.0, 0.0] for _ in range(n)]
    scales: list[float] = []
    alpha[0] = [
        (1 - p["p_init"]) * _emission(0, sequence[0], p),
        p["p_init"] * _emission(1, sequence[0], p),
    ]
    scales.append(sum(alpha[0]) or EPS)
    alpha[0] = [x / scales[0] for x in alpha[0]]
    for t in range(1, n):
        # Unknown can stay unknown or learn; known stays known (forget=0).
        prior0 = alpha[t - 1][0] * (1 - p["learn"])
        prior1 = alpha[t - 1][1] + alpha[t - 1][0] * p["learn"]
        alpha[t] = [prior0 * _emission(0, sequence[t], p), prior1 * _emission(1, sequence[t], p)]
        scales.append(sum(alpha[t]) or EPS)
        alpha[t] = [x / scales[t] for x in alpha[t]]
    beta = [[0.0, 0.0] for _ in range(n)]
    beta[-1] = [1.0, 1.0]
    for t in range(n - 2, -1, -1):
        for state in (0, 1):
            stay0 = (1 - p["learn"]) * _emission(0, sequence[t + 1], p) * beta[t + 1][0]
            to1 = (p["learn"] if state == 0 else 1.0) * _emission(1, sequence[t + 1], p) * beta[t + 1][1]
            beta[t][state] = (stay0 if state == 0 else 0.0) + to1
        norm = scales[t + 1] or EPS
        beta[t] = [x / norm for x in beta[t]]
    gamma = []
    for t in range(n):
        total = sum(alpha[t][s] * beta[t][s] for s in (0, 1)) or EPS
        gamma.append([alpha[t][s] * beta[t][s] / total for s in (0, 1)])
    xi = []
    for t in range(n - 1):
        values = [
            alpha[t][0] * (1 - p["learn"]) * _emission(0, sequence[t + 1], p) * beta[t + 1][0],
            alpha[t][0] * p["learn"] * _emission(1, sequence[t + 1], p) * beta[t + 1][1],
            alpha[t][1] * _emission(1, sequence[t + 1], p) * beta[t + 1][1],
        ]
        total = sum(values) or EPS
        xi.append([value / total for value in values])  # 00, 01, 11
    return sum(math.log(max(EPS, scale)) for scale in scales), gamma, xi


def sequence_log_likelihood(sequences: Iterable[list[bool]], params: dict[str, float]) -> float:
    p = project(params)
    return sum(_forward_backward(seq, p)[0] for seq in sequences if seq)


def fit_em(sequences: list[list[bool]], initial: dict[str, float] | None = None,
           seed: int = 1, starts: int = 5, max_iter: int = 200,
           tol: float = 1e-6) -> dict:
    """Fit BKT by multi-start Baum–Welch and return the best train LL."""
    sequences = [list(map(bool, seq)) for seq in sequences if seq]
    if not sequences:
        raise ValueError("Потрібна хоча б одна непорожня послідовність")
    base = project(initial or {"p_init": .5, "learn": .2, "slip": .1, "guess": .2})
    rng = random.Random(seed)
    starts_list = [base]
    for _ in range(max(0, starts - 1)):
        starts_list.append(project({"p_init": rng.uniform(.1, .9), "learn": rng.uniform(.02, .7),
                                    "slip": rng.uniform(.01, .25), "guess": rng.uniform(.01, .25)}))
    candidates = []
    for start in starts_list:
        params = dict(start)
        trajectory: list[float] = []
        for iteration in range(max_iter):
            old_params = dict(params)
            stats = {"init": 0.0, "known": 0.0, "unknown": 0.0, "wrong_known": 0.0,
                     "right_unknown": 0.0, "unknown_stay": 0.0, "learn": 0.0}
            ll = 0.0
            for seq in sequences:
                sequence_ll, gamma, xi = _forward_backward(seq, params)
                ll += sequence_ll
                stats["init"] += gamma[0][1]
                for t, correct in enumerate(seq):
                    stats["known"] += gamma[t][1]
                    stats["unknown"] += gamma[t][0]
                    if correct:
                        stats["known"] -= 0
                        stats["right_unknown"] += gamma[t][0]
                    else:
                        stats["wrong_known"] += gamma[t][1]
                for x00, x01, _x11 in xi:
                    stats["unknown_stay"] += x00
                    stats["learn"] += x01
            trajectory.append(ll)
            count = len(sequences)
            params = project({"p_init": stats["init"] / count,
                              "learn": stats["learn"] / max(EPS, stats["learn"] + stats["unknown_stay"]),
                              "slip": stats["wrong_known"] / max(EPS, stats["known"]),
                              "guess": stats["right_unknown"] / max(EPS, stats["unknown"])})
            new_ll = sequence_log_likelihood(sequences, params)
            if new_ll + 1e-9 < ll:
                # A constrained projection can leave the unconstrained EM
                # region. Keep the last valid iterate; never report a fake LL.
                params = old_params
                trajectory.append(ll)
                break
            if abs(new_ll - ll) < tol:
                trajectory.append(new_ll)
                break
        final_ll = sequence_log_likelihood(sequences, params)
        candidates.append((final_ll, params, trajectory))
    best_ll, best_params, trajectory = max(candidates, key=lambda row: (row[0], tuple(-row[1][k] for k in PARAMS)))
    return {"parameters": best_params, "log_likelihood": best_ll,
            "iterations": len(trajectory), "ll_trajectory": trajectory,
            "starts": starts, "n_sequences": len(sequences), "n_observations": sum(map(len, sequences)),
            "method": "Baum–Welch EM, forget=0"}


def rows_to_sequences(rows: Iterable[dict], key_fields: tuple[str, ...] = ("participant_id", "topic")) -> list[list[bool]]:
    grouped: dict[tuple, list[dict]] = defaultdict(list)
    for row in rows:
        grouped[tuple(row.get(key, "") for key in key_fields)].append(row)
    return [[bool(row.get("correct")) for row in sorted(values, key=lambda x: (int(x.get("timestamp", 0)), str(x.get("id", ""))))]
            for values in grouped.values() if values]


def _select_shrink_k(rows: list[dict], base: dict[str, float], min_attempts: int,
                     candidates: tuple[float, ...], seed: int) -> tuple[float, dict]:
    """Select shrinkage weight on a chronological inner validation split."""
    by_subject: dict[str, list[dict]] = defaultdict(list)
    for row in rows:
        by_subject[str(row.get("subject", "unknown"))].append(row)
    totals = {k: 0.0 for k in candidates}
    n_validation = 0
    for subject, subject_rows in sorted(by_subject.items()):
        by_participant: dict[str, list[dict]] = defaultdict(list)
        for row in subject_rows:
            by_participant[str(row.get("participant_id", "unknown"))].append(row)
        inner_train, validation = [], []
        for events in by_participant.values():
            events.sort(key=lambda row: (int(row.get("timestamp", 0)), str(row.get("id", ""))))
            if len(events) < 3:
                inner_train.extend(events)
                continue
            cut = max(1, int(len(events) * .8))
            inner_train.extend(events[:cut])
            validation.extend(events[cut:])
        parent = (fit_em(rows_to_sequences(inner_train), base, seed=seed + len(subject))
                  ["parameters"] if len(inner_train) >= min_attempts else project(base))
        by_skill: dict[str, list[dict]] = defaultdict(list)
        for row in inner_train:
            for skill in sorted(set(map(str, row.get("skills") or row.get("skill_ids") or []))):
                by_skill[skill].append(row)
        for skill, skill_rows in sorted(by_skill.items()):
            if len(skill_rows) < min_attempts:
                continue
            child = fit_em(rows_to_sequences(skill_rows), parent, seed=seed + len(skill))["parameters"]
            skill_validation = [row for row in validation
                                if skill in set(map(str, row.get("skills") or row.get("skill_ids") or []))]
            sequences = rows_to_sequences(skill_validation)
            if not sequences:
                continue
            n_validation += sum(len(sequence) for sequence in sequences)
            for k in candidates:
                weight = len(skill_rows) / (len(skill_rows) + k)
                params = project({key: parent[key] + weight * (child[key] - parent[key]) for key in PARAMS})
                for sequence in sequences:
                    probabilities = predict_sequence(sequence, params)
                    totals[k] += -sum(y * math.log(_clip(p)) + (1-y) * math.log(_clip(1-p))
                                      for y, p in zip(map(int, sequence), probabilities))
    if not n_validation:
        return 50.0, {"method": "predeclared fallback; no inner validation skill sequences", "n": 0,
                      "candidates": list(candidates), "scores": {}}
    scores = {str(k): totals[k] / n_validation for k in candidates}
    selected = min(candidates, key=lambda k: (scores[str(k)], k))
    return selected, {"method": "chronological inner validation within outer train", "n": n_validation,
                      "candidates": list(candidates), "scores": scores}


def fit_hierarchy(rows: list[dict], base: dict[str, float], min_attempts: int = 20,
                  shrink_k: float | None = None, seed: int = 1) -> dict:
    """Fit global, subject, and skill models; shrink sparse skill fits to subject."""
    clean = [row for row in rows if row.get("mode") not in {"placement", "lesson"}]
    if shrink_k is None:
        shrink_k, shrink_validation = _select_shrink_k(
            clean, base, min_attempts, (10.0, 25.0, 50.0, 100.0), seed)
    else:
        shrink_validation = {"method": "predeclared caller value", "n": 0,
                             "candidates": [], "scores": {}}
    global_fit = fit_em(rows_to_sequences(clean), base, seed=seed) if clean else {"status": "insufficient_data"}
    by_subject: dict[str, list[dict]] = defaultdict(list)
    by_skill: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for row in clean:
        by_subject[str(row.get("subject", "unknown"))].append(row)
        skill_ids = row.get("skills") or row.get("skill_ids") or []
        for skill_id in sorted(set(map(str, skill_ids))):
            by_skill[(str(row.get("subject", "unknown")), skill_id)].append(row)
    subjects = {}
    skills = {}
    for subject, values in sorted(by_subject.items()):
        subjects[subject] = {"status": "fitted" if len(values) >= min_attempts else "insufficient_data", "n": len(values)}
        if len(values) >= min_attempts:
            subjects[subject]["fit"] = fit_em(rows_to_sequences(values), base, seed=seed + len(subject))
    for (subject, skill), values in sorted(by_skill.items()):
        parent = subjects.get(subject, {})
        parent_params = (parent.get("fit") or {}).get("parameters", base)
        if len(values) < min_attempts:
            skills[f"{subject}|{skill}"] = {"status": "shrunk_to_subject", "n": len(values), "parameters": parent_params}
            continue
        raw = fit_em(rows_to_sequences(values), parent_params, seed=seed + len(skill))
        weight = len(values) / (len(values) + shrink_k)
        fitted = {key: parent_params[key] + weight * (raw["parameters"][key] - parent_params[key]) for key in PARAMS}
        skills[f"{subject}|{skill}"] = {"status": "fitted_shrunk", "n": len(values), "weight": weight,
                                         "parameters": project(fitted), "raw_fit": raw}
    return {"global": global_fit, "subjects": subjects, "skills": skills,
            "min_attempts": min_attempts, "shrink_k": shrink_k,
            "shrink_k_validation": shrink_validation,
            "method": "hierarchical EM with empirical shrinkage"}


def predict_sequence(sequence: list[bool], params: dict[str, float]) -> list[float]:
    from backend.app.recommenders import bkt_update, predict_bkt
    state = params["p_init"]
    out = []
    for correct in sequence:
        out.append(predict_bkt(state, params))
        state = bkt_update(state, correct, params)
    return out


def _metric(labels: list[int], probs: list[float]) -> dict:
    if not labels:
        return {"n": 0, "log_loss": None, "brier": None, "rmse": None, "auc_roc": None}
    log_loss = -sum(y * math.log(_clip(p)) + (1-y) * math.log(_clip(1-p)) for y, p in zip(labels, probs)) / len(labels)
    brier = sum((p-y) ** 2 for y, p in zip(labels, probs)) / len(labels)
    pairs = sorted(zip(probs, labels)); positives = sum(labels); negatives = len(labels) - positives
    auc = None
    if positives and negatives:
        rank = 0.0; i = 0
        while i < len(pairs):
            j = i + 1
            while j < len(pairs) and pairs[j][0] == pairs[i][0]: j += 1
            rank += ((i + 1 + j) / 2) * sum(y for _, y in pairs[i:j]); i = j
        auc = (rank - positives * (positives + 1) / 2) / (positives * negatives)
    return {"n": len(labels), "log_loss": log_loss, "brier": brier, "rmse": math.sqrt(brier), "auc_roc": auc}


def compare_models(sequences: list[list[bool]], base: dict[str, float], seed: int = 1) -> dict:
    """Compare assumed, grid-compatible, and EM fits on held-out suffixes."""
    split = max(1, int(len(sequences[0]) * .7)) if sequences else 1
    train = [seq[:split] for seq in sequences if len(seq) > 1]
    test = [seq[split:] for seq in sequences if len(seq) > split]
    em = fit_em(train, base, seed=seed) if train else {"parameters": base}
    models = {"assumed": base, "em_global": em["parameters"]}
    result = {"train_fraction": .7, "models": {}, "fit": em}
    for name, params in models.items():
        labels, probs = [], []
        for seq in test:
            probs.extend(predict_sequence(seq, params)); labels.extend(map(int, seq))
        result["models"][name] = _metric(labels, probs)
    return result


def _synthetic_sequences(params: dict[str, float], learners: int, length: int, seed: int) -> list[list[bool]]:
    rng = random.Random(seed); out = []
    for _ in range(learners):
        state = rng.random() < params["p_init"]; seq = []
        for _ in range(length):
            correct = rng.random() < ((1-params["slip"]) if state else params["guess"]); seq.append(correct)
            if not state and rng.random() < params["learn"]: state = True
        out.append(seq)
    return out


def recovery_experiment(seed: int = 1) -> dict:
    truth = [dict(p_init=.2, learn=.1, slip=.05, guess=.15), dict(p_init=.5, learn=.25, slip=.1, guess=.2),
             dict(p_init=.8, learn=.4, slip=.2, guess=.05), dict(p_init=.35, learn=.55, slip=.08, guess=.12),
             dict(p_init=.65, learn=.15, slip=.18, guess=.22)]
    jobs = [(truth_index, params, learners, length, seed)
            for truth_index, params in enumerate(truth)
            for learners in (20, 100, 500) for length in (5, 10, 20)]
    rows = []
    workers = max(1, min(6, os.cpu_count() or 1))
    with concurrent.futures.ProcessPoolExecutor(max_workers=workers) as pool:
        rows = list(pool.map(_recovery_cell, jobs))
    rows.sort(key=lambda row: (row["truth_index"], row["learners"], row["length"]))
    return {"truth": truth, "rows": rows, "seed": seed, "method": "20 paired seeds per cell"}


def _recovery_cell(job: tuple) -> dict:
    truth_index, params, learners, length, seed = job
    from scripts.evaluate_recommenders import fit_bkt_parameters

    root = Path(__file__).resolve().parents[1]
    content = json.loads((root / "data/seed_content.json").read_text(encoding="utf-8"))
    assumed = content["models"]["bkt"]
    errors = {"em": [], "grid": []}
    for replicate in range(20):
        cell_seed = seed + truth_index * 10000 + learners * 10 + length + replicate
        sequences = _synthetic_sequences(params, learners, length, cell_seed)
        fit = fit_em(sequences, seed=seed + replicate, starts=5, max_iter=200)
        grid_rows = [{"participant_id": f"p{i}", "topic": "recovery",
                      "timestamp": t, "id": f"{i}-{t}", "correct": correct}
                     for i, sequence in enumerate(sequences)
                     for t, correct in enumerate(sequence)]
        grid_fit = fit_bkt_parameters(grid_rows, assumed, min_attempts=1)
        for model, fitted in (("em", fit["parameters"]), ("grid", grid_fit["parameters"])):
            errors[model].append({key: abs(fitted[key] - params[key]) for key in PARAMS})

    rng = random.Random(seed + truth_index * 100000 + learners * 100 + length)
    summary, ci = {}, {}
    for model, model_errors in errors.items():
        summary[model] = {key: statistics.mean(row[key] for row in model_errors) for key in PARAMS}
        ci[model] = {}
        for key in PARAMS:
            values = [row[key] for row in model_errors]
            means = sorted(statistics.mean(rng.choice(values) for _ in values) for _ in range(2000))
            ci[model][key] = {"low": means[49], "high": means[1949]}
    return {"truth_index": truth_index, "learners": learners, "length": length,
            "mean_abs_error": summary, "mean_abs_error_ci95": ci,
            "n_seed": len(errors["em"]), "ci_method": "paired-seed percentile bootstrap of mean absolute error"}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--recovery", action="store_true")
    parser.add_argument("--out-dir", type=Path, default=Path("docs/research/bkt-fit"))
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--reuse-recovery", action="store_true",
                        help="reuse existing recovery results and rebuild comparison/report")
    args = parser.parse_args()
    args.out_dir.mkdir(parents=True, exist_ok=True)
    existing = args.out_dir / "results.json"
    if args.reuse_recovery and existing.exists():
        recovery = json.loads(existing.read_text(encoding="utf-8"))["recovery"]
    else:
        recovery = recovery_experiment(args.seed)
    from scripts.bkt_research import write_results
    print(json.dumps(write_results(recovery, args.out_dir, args.seed), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
