#!/usr/bin/env python3
"""Reproducible, stdlib-only prequential evaluation for browser-exported attempts CSV."""
from __future__ import annotations

import argparse
import csv
import json
import math
import random
import re
import sys
from collections import defaultdict, deque
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.app.recommenders import (ALLOWED_MODES, WINDOW_MS, bkt_update, graph_activation_counts,
                                     predict_bkt, rank_from_state)  # noqa: E402
from scripts.fit_bkt import fit_hierarchy, fit_em, rows_to_sequences  # noqa: E402


def read_csv(path: Path) -> list[dict]:
    out = []
    with path.open(encoding="utf-8-sig", newline="") as f:
        for i, row in enumerate(csv.DictReader(f), 2):
            try:
                stamp = datetime.fromisoformat(row["timestamp_utc"].replace("Z", "+00:00")).timestamp() * 1000
                if row.get("correct", "") not in {"0", "1"}:
                    continue
                participant = row["participant_id"].strip()
                out.append({"id": f"csv-line-{i}", "participant_id": participant,
                            "subject": row["subject_id"].strip(), "topic": row["topic_id"].strip(),
                            "question": row.get("question_id", ""), "response": row.get("response", ""), "correct": row["correct"] == "1",
                            "mode": row.get("mode", ""), "timestamp": int(stamp),
                            "seconds": float(row["seconds"]) if row.get("seconds", "").strip() else None,
                            "error_type_id": row.get("error_type_id", ""),
                            "misconception_id": row.get("misconception_id", ""),
                            "content_version": row.get("content_version", ""),
                            "assigned_variant": pilot_variant_for_code(participant)})
            except (KeyError, ValueError, AttributeError) as e:
                raise ValueError(f"Некоректний рядок CSV {i}: {e}") from e
    return sorted(out, key=lambda a: (a["participant_id"], a["timestamp"], a["id"]))


def pilot_variant_for_code(code: str) -> str | None:
    if not re.fullmatch(r"P(?:0[1-9]|[1-9][0-9])", str(code).upper()):
        return None
    value = 0x811C9DC5
    for char in str(code).upper():
        value = ((value ^ ord(char)) * 0x01000193) & 0xFFFFFFFF
    return "frequency" if value % 2 == 0 else "bkt_graph"


def read_pilot_json(path: Path) -> tuple[list[dict], list[dict]]:
    bundle = json.loads(path.read_text(encoding="utf-8"))
    if bundle.get("format") != "vektor-pilot" or bundle.get("version") != 1:
        raise ValueError(f"Непідтримуваний файл пілоту: {path.name}")
    rows = []
    for i, row in enumerate(bundle.get("attempts", []), 1):
        stamp = datetime.fromisoformat(str(row["timestamp_utc"]).replace("Z", "+00:00")).timestamp() * 1000
        correct = row.get("correct")
        if type(correct) not in (bool, int) or correct not in (0, 1):
            raise ValueError(f"Некоректна правильність відповіді у {path.name}, спроба {i}: очікується true/false.")
        participant = str(row.get("participant_id") or bundle["participantId"])
        rows.append({"id": str(row.get("id") or f"{path.name}:{i}"), "participant_id": participant,
                     "subject": row["subject_id"], "topic": row["topic_id"], "question": row.get("question_id", ""),
                     "skills": row.get("skill_ids", row.get("skills", [])),
                     "response": row.get("response", ""),
                     "correct": bool(correct), "mode": row.get("mode", ""),
                     "timestamp": int(stamp), "seconds": row.get("seconds"), "error_type_id": row.get("error_type_id", ""),
                     "misconception_id": row.get("misconception_id", ""),
                     "content_version": row.get("content_version", bundle.get("contentVersion", "")),
                     "assigned_variant": bundle.get("variant") or pilot_variant_for_code(participant)})
    return rows, bundle.get("recommendationEvents", [])


def read_input_dir(folder: Path) -> tuple[list[dict], list[dict]]:
    rows: list[dict] = []
    events: list[dict] = []
    for path in sorted(folder.iterdir(), key=lambda item: (item.suffix.lower() == ".csv", item.name)):
        if path.name.startswith("vektor-pilot-") and path.suffix.lower() == ".json":
            pilot_rows, pilot_events = read_pilot_json(path)
            rows.extend(pilot_rows)
            events.extend(pilot_events)
        elif path.suffix.lower() == ".csv":
            rows.extend(read_csv(path))
    # CSV does not have stable event IDs. This key also removes repeated exports
    # of the same local attempt without conflating two different responses.
    unique: dict[tuple, dict] = {}
    seen_keys: set[tuple] = set()
    for row in rows:
        participant = row["participant_id"]
        fallback = ("observation", participant, row["timestamp"], row["question"], json.dumps(row.get("correct")), json.dumps(row.get("response", "")))
        stable = ("id", participant, row["id"]) if not str(row["id"]).startswith("csv-line-") else fallback
        if stable in seen_keys or fallback in seen_keys:
            continue
        seen_keys.update((stable, fallback))
        unique[stable] = row
    event_unique = {str(event.get("id") or json.dumps(event, sort_keys=True)): event for event in events}
    return sorted(unique.values(), key=lambda a: (a["participant_id"], a["timestamp"], a["id"])), list(event_unique.values())


def prospective_recommendation_metrics(rows: list[dict], events: list[dict]) -> dict:
    eligible = [row for row in rows if row["mode"] in ALLOWED_MODES]
    by_participant = defaultdict(list)
    for row in eligible:
        by_participant[row["participant_id"]].append(row)
    summary = defaultdict(lambda: {"shown_topics": 0, "practiced_24h": 0, "correct_7d": 0})
    for event in events:
        if event.get("action") != "shown":
            continue
        variant = event.get("variant", "unknown")
        participant = event.get("participantId") or event.get("participant_id", "")
        timestamp = int(event.get("timestamp", 0))
        for topic_id in event.get("shownTopicIds", []):
            summary[variant]["shown_topics"] += 1
            future = [a for a in by_participant.get(participant, []) if a["topic"] == topic_id and timestamp < a["timestamp"] <= timestamp + 7 * 86400000]
            if any(a["timestamp"] <= timestamp + 86400000 for a in future):
                summary[variant]["practiced_24h"] += 1
            if any(a["correct"] for a in future):
                summary[variant]["correct_7d"] += 1
    result = {}
    for variant, counts in summary.items():
        n = counts["shown_topics"]
        result[variant] = {**counts,
                           "practice_rate_24h": counts["practiced_24h"] / n if n else None,
                           "correct_rate_7d": counts["correct_7d"] / n if n else None,
                           "note": "недостатньо даних (n < 5)" if n < 5 else ""}
    return result


def auc(labels: list[int], probs: list[float]) -> float | None:
    positive_count = sum(y == 1 for y in labels)
    negative_count = sum(y == 0 for y in labels)
    if not positive_count or not negative_count:
        return None
    ranked = sorted(zip(probs, labels), key=lambda row: row[0])
    positive_rank_sum = 0.0
    start = 0
    while start < len(ranked):
        end = start + 1
        while end < len(ranked) and ranked[end][0] == ranked[start][0]:
            end += 1
        average_rank = ((start + 1) + end) / 2
        positive_rank_sum += average_rank * sum(label == 1 for _, label in ranked[start:end])
        start = end
    return (positive_rank_sum - positive_count * (positive_count + 1) / 2) / (positive_count * negative_count)


def metrics(labels: list[int], probs: list[float]) -> dict:
    if not labels:
        return {"n": 0, "auc_roc": None, "rmse": None, "brier": None, "log_loss": None, "note": "недостатньо даних"}
    brier = sum((p - y) ** 2 for y, p in zip(labels, probs)) / len(labels)
    log_loss = -sum(y * math.log(max(1e-12, p)) + (1-y) * math.log(max(1e-12, 1-p)) for y, p in zip(labels, probs)) / len(labels)
    return {"n": len(labels), "auc_roc": auc(labels, probs),
            "rmse": math.sqrt(brier), "brier": brier, "log_loss": log_loss,
            "note": "" if auc(labels, probs) is not None else "недостатньо даних для ROC-AUC: у вибірці лише один клас"}


def metric_value(labels: list[int], probs: list[float], name: str) -> float | None:
    if not labels:
        return None
    if name == "auc_roc":
        return auc(labels, probs)
    brier = sum((p - y) ** 2 for y, p in zip(labels, probs)) / len(labels)
    if name in {"brier", "rmse"}:
        return math.sqrt(brier) if name == "rmse" else brier
    if name == "log_loss":
        return -sum(y * math.log(max(1e-12, p)) + (1-y) * math.log(max(1e-12, 1-p))
                    for y, p in zip(labels, probs)) / len(labels)
    raise ValueError(f"Невідома метрика: {name}")


def calibration_table(labels: list[int], probs: list[float], bins: int = 10) -> list[dict]:
    rows = []
    for index in range(bins):
        low, high = index / bins, (index + 1) / bins
        # Half-open bins [low, high); only the last bin also takes p == 1.0. (An earlier version put
        # every prediction into the last bin because `or` bound looser than the range test.)
        selected = [(y, p) for y, p in zip(labels, probs) if low <= p < high or (index == bins - 1 and p == high)]
        rows.append({"bin": index, "low": low, "high": high, "n": len(selected),
                     "mean_predicted": sum(p for _, p in selected) / len(selected) if selected else None,
                     "observed_accuracy": sum(y for y, _ in selected) / len(selected) if selected else None})
    return rows


def bootstrap_ci(per_participant: dict[str, dict], metric: str, seed: int, iterations: int = 1000) -> dict:
    participants = sorted(per_participant)
    if len(participants) < 5:
        return {"low": None, "high": None, "note": "CI: недостатньо учасників"}
    rng = random.Random(seed)
    estimates = []
    for _ in range(iterations):
        sample = [rng.choice(participants) for _ in participants]
        if metric == "hit_at_3":
            hit = sum(per_participant[p]["hit"][0] for p in sample)
            n = sum(per_participant[p]["hit"][1] for p in sample)
            estimate = hit / n if n else None
        else:
            labels = [y for p in sample for y in per_participant[p]["pred"]["labels"]]
            probs = [x for p in sample for x in per_participant[p]["pred"]["probs"]]
            estimate = metric_value(labels, probs, metric)
        if estimate is not None:
            estimates.append(estimate)
    if not estimates:
        return {"low": None, "high": None, "note": "CI: недостатньо даних у bootstrap-вибірках"}
    estimates.sort()
    return {"low": estimates[int(0.025 * (len(estimates) - 1))],
            "high": estimates[int(0.975 * (len(estimates) - 1))], "note": "", "iterations": iterations}


def random_topic_sample(topic_ids: list[str], rng: random.Random, count: int = 3) -> list[str]:
    return rng.sample(topic_ids, min(count, len(topic_ids)))


def temporal_test_target_ids(events: list[dict], train_fraction: float) -> set[str]:
    """Chronological targets excluding adaptive placement responses."""
    targets = [event for event in events if event["mode"] != "placement"]
    cutoff = max(1, math.floor(len(targets) * train_fraction))
    return {event["id"] for event in targets[cutoff:]}


def fit_bkt_parameters(rows: list[dict], base_params: dict, min_attempts: int = 300) -> dict:
    """Fit shared parameters by a deterministic coordinate grid with step 0.05."""
    if len(rows) < min_attempts:
        return {"status": "insufficient_data", "n_train": len(rows), "minimum": min_attempts,
                "parameters": None, "log_likelihood": None}
    grouped: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for row in rows:
        grouped[(row["participant_id"], row["topic"])].append(row)
    sequences = []
    for sequence in grouped.values():
        sequence.sort(key=lambda row: (row["timestamp"], row["id"]))
        sequences.append([bool(row["correct"]) for row in sequence])

    def likelihood(params: dict) -> float:
        total = 0.0
        for sequence in sequences:
            state = params["p_init"]
            for correct in sequence:
                probability = predict_bkt(state, params)
                total += math.log(max(1e-12, probability if correct else 1 - probability))
                state = bkt_update(state, correct, params)
        return total

    grids = {"p_init": [i / 20 for i in range(1, 20)],
             "slip": [i / 20 for i in range(0, 7)],
             "guess": [i / 20 for i in range(0, 7)],
             "learn": [i / 20 for i in range(0, 11)]}
    fitted = {key: float(base_params[key]) for key in grids}
    for _ in range(4):
        for key, values in grids.items():
            candidates = []
            for value in values:
                candidate = {**fitted, key: value}
                if candidate["slip"] + candidate["guess"] >= 0.95:
                    continue
                candidates.append((likelihood(candidate), -abs(value - float(base_params[key])), -value, value))
            if candidates:
                fitted[key] = max(candidates)[-1]
    return {"status": "fitted", "n_train": len(rows), "minimum": min_attempts,
            "parameters": fitted, "log_likelihood": likelihood(fitted), "method": "coordinate grid, step=0.05"}


def compare_fitted_bkt(rows: list[dict], content: dict, seed: int = 1,
                       train_fraction: float = 0.7, min_attempts: int = 300) -> dict:
    """Fit only on each participant's chronological training prefix; compare on suffix."""
    by_participant: dict[str, list[dict]] = defaultdict(list)
    for row in rows:
        if row.get("mode") in ALLOWED_MODES:
            by_participant[row["participant_id"]].append(row)
    train, test_ids = split_bkt_rows(rows, train_fraction)
    train = [row for row in train if row.get("mode") != "placement"]
    base = content["models"]["bkt"]
    fitted_by_subject = {}
    for subject in content["subjects"]:
        selected = [row for row in train if row.get("subject") == subject["id"]]
        fitted_by_subject[subject["id"]] = fit_bkt_parameters(selected, base, min_attempts)

    hierarchy = fit_hierarchy(train, base, min_attempts=max(20, min_attempts // 10), seed=seed)
    em_global = (hierarchy.get("global") or {}).get("parameters", base)
    em_subject = {sid: ((row.get("fit") or {}).get("parameters", em_global) if row.get("status") == "fitted" else em_global)
                  for sid, row in hierarchy.get("subjects", {}).items()}
    em_skill = {key: row.get("parameters", em_subject.get(key.split("|", 1)[0], em_global))
                for key, row in hierarchy.get("skills", {}).items()}
    model_names = ("assumed", "grid", "em_global", "em_subject", "em_skill_shrunk")
    per_model: dict[str, dict[str, dict]] = {name: defaultdict(lambda: {"pred": {"labels": [], "probs": []}})
                                              for name in model_names}
    for participant, events in by_participant.items():
        states: dict[str, dict[str, float]] = {name: {} for name in per_model}
        for event in events:
            subject_fit = fitted_by_subject.get(event.get("subject"), {})
            grid_params = subject_fit.get("parameters") if subject_fit.get("status") == "fitted" else base
            sid = str(event.get("subject"))
            event_skills = event.get("skills") or event.get("skill_ids") or []
            available_skill_params = [em_skill[f"{sid}|{skill}"] for skill in event_skills if f"{sid}|{skill}" in em_skill]
            if available_skill_params:
                skill_params = {key: sum(params[key] for params in available_skill_params) / len(available_skill_params)
                                for key in ("p_init", "learn", "slip", "guess")}
            else:
                skill_params = em_subject.get(sid, em_global)
            params_for_model = {"assumed": base, "grid": grid_params, "em_global": em_global,
                                "em_subject": em_subject.get(sid, em_global),
                                "em_skill_shrunk": skill_params}
            for name, params in params_for_model.items():
                prior = states[name].get(event["topic"], params["p_init"])
                if (participant, event["id"]) in test_ids:
                    record = per_model[name][participant]["pred"]
                    record["labels"].append(int(event["correct"]))
                    record["probs"].append(predict_bkt(prior, params))
                states[name][event["topic"]] = bkt_update(prior, bool(event["correct"]), params)
    comparisons = {}
    for name, by_user in per_model.items():
        labels = [y for user in by_user.values() for y in user["pred"]["labels"]]
        probs = [p for user in by_user.values() for p in user["pred"]["probs"]]
        metrics_row = metrics(labels, probs)
        metrics_row["ci_95"] = {key: bootstrap_ci(by_user, key, seed) for key in ("auc_roc", "rmse", "brier", "log_loss")}
        metrics_row["calibration_10_bins"] = calibration_table(labels, probs, 10)
        comparisons[name] = metrics_row
    assumed = per_model["assumed"]
    pairwise = {}
    def paired_difference_ci(model_name: str, metric_name: str) -> dict:
        shared = sorted(set(per_model[model_name]) & set(assumed))
        if len(shared) < 5:
            return {"low": None, "high": None, "note": "CI: недостатньо учасників"}
        rng = random.Random(seed)
        estimates = []
        for _ in range(1000):
            sample = [rng.choice(shared) for _ in shared]
            labels_a, probs_a, labels_b, probs_b = [], [], [], []
            for participant in sample:
                a = assumed[participant]["pred"]
                b = per_model[model_name][participant]["pred"]
                labels_a.extend(a["labels"]); probs_a.extend(a["probs"])
                labels_b.extend(b["labels"]); probs_b.extend(b["probs"])
            ma = metric_value(labels_a, probs_a, metric_name)
            mb = metric_value(labels_b, probs_b, metric_name)
            if ma is not None and mb is not None:
                estimates.append(mb - ma)
        estimates.sort()
        if not estimates:
            return {"low": None, "high": None, "note": "CI: немає парних оцінок"}
        return {"low": estimates[int(.025 * (len(estimates) - 1))],
                "high": estimates[int(.975 * (len(estimates) - 1))], "iterations": len(estimates),
                "unit": "participant paired bootstrap"}
    for name in model_names:
        if name == "assumed":
            continue
        fitted_metric = metrics([y for u in per_model[name].values() for y in u["pred"]["labels"]], [p for u in per_model[name].values() for p in u["pred"]["probs"]]).get("brier")
        assumed_metric = metrics([y for u in assumed.values() for y in u["pred"]["labels"]], [p for u in assumed.values() for p in u["pred"]["probs"]]).get("brier")
        paired_count = len(set(per_model[name]) & set(assumed))
        pairwise[name + "_minus_assumed"] = {
            "brier": fitted_metric - assumed_metric if paired_count >= 5 and fitted_metric is not None and assumed_metric is not None else None,
            "brier_ci95": paired_difference_ci(name, "brier"),
            "log_loss_ci95": paired_difference_ci(name, "log_loss"),
            "note": "" if paired_count >= 5 else "недостатньо даних: менше п’яти учасників із тестовими відповідями",
        }
    return {"training_fraction": train_fraction, "minimum_training_attempts_per_subject": min_attempts,
            "training_attempts": len(train),
            "data_sufficiency": {"participants_with_test_attempts": len(per_model["assumed"]),
                                 "status": "adequate_for_descriptive_bootstrap" if len(per_model["assumed"]) >= 5 else "insufficient_data",
                                 "note": "" if len(per_model["assumed"]) >= 5 else "менше п’яти учасників із тестовими відповідями; парні оцінки переваги не наводяться"},
            "fitted_parameters_by_subject": fitted_by_subject, "hierarchical_fit": hierarchy,
            "test_metrics": comparisons, "pairwise_differences": pairwise, "test_attempts": len(test_ids),
            "models": list(model_names), "split": "chronological per participant; fit uses train only"}


def split_bkt_rows(rows: list[dict], train_fraction: float = .7) -> tuple[list[dict], set[tuple[str, str]]]:
    """Return chronological train rows and held-out target IDs, by participant."""
    by_participant: dict[str, list[dict]] = defaultdict(list)
    for row in rows:
        if row.get("mode") in ALLOWED_MODES:
            by_participant[row["participant_id"]].append(row)
    test_ids: set[tuple[str, str]] = set()
    for participant, events in by_participant.items():
        events.sort(key=lambda row: (row["timestamp"], row["id"]))
        test_ids.update((participant, event_id) for event_id in temporal_test_target_ids(events, train_fraction))
    train = [row for participant, events in by_participant.items() for row in events
             if (participant, row["id"]) not in test_ids]
    return train, test_ids


def evaluate(rows: list[dict], content: dict, seed: int = 1, train_fraction: float = 0.7, synthetic: bool = False, pilot_events: list[dict] | None = None) -> dict:
    topics = [{**t, "subject_id": s["id"]} for s in content["subjects"] for t in s["topics"]]
    by_subject = defaultdict(list)
    for t in topics:
        by_subject[t["subject_id"]].append(t)
    params = content["models"]["bkt"]
    per_user = defaultdict(list)
    for a in rows:
        if a["mode"] in ALLOWED_MODES and a["topic"] in {t["id"] for t in topics}:
            per_user[a["participant_id"]].append(a)
    predicted = {name: {"labels": [], "probs": []} for name in ("frequency", "bkt", "bkt_graph")}
    variant_names = ("fixed", "frequency", "bkt", "bkt_graph")
    hits = {name: [0, 0] for name in variant_names}
    informative_hits = {name: [0, 0] for name in variant_names}
    baselines = {name: [0, 0] for name in ("recent", "random")}
    per_participant = defaultdict(lambda: {name: {"pred": {"labels": [], "probs": []}, "hit": [0, 0]} for name in ("frequency", "bkt", "bkt_graph")})
    participant_hits = defaultdict(lambda: {name: [0, 0] for name in variant_names})
    rng = random.Random(seed)
    tested = 0
    for participant, events in sorted(per_user.items()):
        events.sort(key=lambda a: (a["timestamp"], a["id"]))
        # Placement answers update the chronological learner state but are never
        # evaluation targets: the adaptive selector chose those questions.
        test_target_ids = temporal_test_target_ids(events, train_fraction)
        state: dict[str, float] = {}
        seen_by_subject: dict[str, set[str]] = defaultdict(set)
        last_topic_time: dict[str, int] = {}
        last_two: dict[str, list[bool]] = defaultdict(list)
        recommendation_history: dict[str, list[dict]] = defaultdict(list)
        windows: dict[str, deque] = defaultdict(deque)
        correct_counts: dict[str, int] = defaultdict(int)
        error_counts: dict[str, int] = defaultdict(int)
        for event in events:
            subject_topics = by_subject[event["subject"]]
            topic_id = event["topic"]
            timestamp = event["timestamp"]
            for tid, window in windows.items():
                while window and timestamp - window[0][0] > WINDOW_MS:
                    _, was_correct = window.popleft()
                    correct_counts[tid] -= int(was_correct)
                    error_counts[tid] -= int(not was_correct)
            if event["id"] in test_target_ids:
                tested += 1
                n_recent = len(windows[topic_id])
                fprob = (correct_counts[topic_id] + 1) / (n_recent + 2)
                prior = state.get(topic_id, params["p_init"])
                bprob = predict_bkt(prior, params)
                for name, probability in (("frequency", fprob), ("bkt", bprob), ("bkt_graph", bprob)):
                    predicted[name]["labels"].append(int(event["correct"]))
                    predicted[name]["probs"].append(probability)
                    per_participant[participant][name]["pred"]["labels"].append(int(event["correct"]))
                    per_participant[participant][name]["pred"]["probs"].append(probability)
                activation = graph_activation_counts(subject_topics, error_counts)
                subject_seen = seen_by_subject[event["subject"]]
                frequency = {tid: (correct_counts[tid], len(windows[tid])) for tid in subject_seen}
                for name in variant_names:
                    recs = rank_from_state(name, subject_topics, subject_seen, last_two, frequency, state, activation, 3,
                                           recommendation_history[event["subject"]], timestamp)
                    if not event["correct"]:
                        hits[name][1] += 1
                        hits[name][0] += int(topic_id in recs)
                        participant_hits[participant][name][1] += 1
                        participant_hits[participant][name][0] += int(topic_id in recs)
                        if name in per_participant[participant]:
                            per_participant[participant][name]["hit"][1] += 1
                            per_participant[participant][name]["hit"][0] += int(topic_id in recs)
                        if len(seen_by_subject[event["subject"]]) >= 4:
                            informative_hits[name][1] += 1
                            informative_hits[name][0] += int(topic_id in recs)
                if not event["correct"]:
                    practiced = sorted(seen_by_subject[event["subject"]], key=lambda tid: (-last_topic_time.get(tid, -1), next(i for i,t in enumerate(subject_topics) if t["id"] == tid)))
                    recent_ids = practiced[:3]
                    baselines["recent"][1] += 1
                    baselines["recent"][0] += int(topic_id in recent_ids)
                    participant_hits[participant].setdefault("recent", [0, 0])
                    participant_hits[participant]["recent"][1] += 1
                    participant_hits[participant]["recent"][0] += int(topic_id in recent_ids)
                    random_ids = random_topic_sample([t["id"] for t in subject_topics], rng)
                    baselines["random"][1] += 1
                    baselines["random"][0] += int(topic_id in random_ids)
                    participant_hits[participant].setdefault("random", [0, 0])
                    participant_hits[participant]["random"][1] += 1
                    participant_hits[participant]["random"][0] += int(topic_id in random_ids)
            state[topic_id] = bkt_update(state.get(topic_id, params["p_init"]), event["correct"], params)
            seen_by_subject[event["subject"]].add(topic_id)
            last_topic_time[topic_id] = timestamp
            recent = last_two[topic_id]
            recent.append(bool(event["correct"]))
            del recent[:-2]
            windows[topic_id].append((timestamp, bool(event["correct"])))
            correct_counts[topic_id] += int(bool(event["correct"]))
            error_counts[topic_id] += int(not bool(event["correct"]))
            recommendation_history[event["subject"]].append({"topic": topic_id, "correct": bool(event["correct"]),
                                                               "mode": event.get("mode", "learn"), "timestamp": timestamp})
    result = {name: metrics(value["labels"], value["probs"]) for name, value in predicted.items()}
    result["fixed"] = {"n_errors": hits["fixed"][1], "hit_at_3": hits["fixed"][0] / hits["fixed"][1] if hits["fixed"][1] else None}
    for name in ("frequency", "bkt", "bkt_graph"):
        result[name]["n_errors"] = hits[name][1]
        result[name]["hit_at_3"] = hits[name][0] / hits[name][1] if hits[name][1] else None
    for name in variant_names:
        if name not in result:
            result[name] = {"n_errors": hits[name][1], "hit_at_3": hits[name][0] / hits[name][1] if hits[name][1] else None}
    for name in variant_names:
        result[name]["ci_95"] = {"hit_at_3": bootstrap_ci({p: {"hit": participant_hits[p][name]} for p in participant_hits}, "hit_at_3", seed)}
        result[name]["hit_at_3_informative"] = {"value": informative_hits[name][0] / informative_hits[name][1] if informative_hits[name][1] else None, "n": informative_hits[name][1]}
        if name in ("frequency", "bkt", "bkt_graph"):
            result[name]["ci_95"].update({metric: bootstrap_ci({p: per_participant[p][name] for p in per_participant}, metric, seed)
                                           for metric in ("auc_roc", "brier")})
    for name, (hit, n) in baselines.items():
        result.setdefault("baselines", {})[name] = {"n_errors": n, "hit_at_3": hit / n if n else None}
    for name in ("recent", "random"):
        result["baselines"][name]["ci_95"] = bootstrap_ci({p: {"hit": participant_hits[p].get(name, [0, 0])} for p in participant_hits}, "hit_at_3", seed)
    auto_synthetic = synthetic or any(str(a.get("content_version", "")).lower() == "synthetic" or str(a.get("participant_id", "")).startswith("synthetic-") for a in rows)
    return {"metadata": {"synthetic": auto_synthetic, "content_version": content.get("content_version", "unknown"),
                          "bkt_version": params["version"], "seed": seed, "split": "chronological per participant",
                          "train_fraction": train_fraction, "participants": len(per_user), "eligible_attempts": sum(map(len, per_user.values())),
                          "test_attempts": tested, "topics": len(topics), "allowed_modes": sorted(ALLOWED_MODES),
                          "limitation": "Офлайн hit@3 приблизний: історичні учні бачили рекомендації попередньої версії; причинний ефект не оцінюється."},
            "prospective": prospective_recommendation_metrics(rows, pilot_events or []),
            "variants": result}


def write_report(result: dict, json_path: Path, md_path: Path) -> None:
    json_path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    lines = (["СИНТЕТИЧНІ ДАНІ — НЕ РЕЗУЛЬТАТ ПІЛОТУ", ""] if result["metadata"].get("synthetic") else [])
    lines += ["# Порівняння рекомендателів", "", "## Основні варіанти", "", "| Варіант | ROC-AUC (95% CI) | RMSE | Brier (95% CI) | hit@3 (95% CI) | hit@3, інформативні теми (n) |", "|---|---:|---:|---:|---:|---:|"]
    fmt = lambda x: "н/д" if x is None else f"{x:.4f}"
    ci_fmt = lambda ci: "недостатньо учасників" if ci.get("low") is None else f"[{ci['low']:.4f}, {ci['high']:.4f}]"
    for name, row in result["variants"].items():
        ci = row.get("ci_95", {})
        info = row.get("hit_at_3_informative", {})
        lines.append(f"| {name} | {fmt(row.get('auc_roc'))} {ci_fmt(ci.get('auc_roc', {'low': None}))} | {fmt(row.get('rmse'))} | {fmt(row.get('brier'))} {ci_fmt(ci.get('brier', {'low': None}))} | {fmt(row.get('hit_at_3'))} {ci_fmt(ci.get('hit_at_3', {'low': None}))} | {fmt(info.get('value'))} (n={info.get('n', 0)}) |")
    lines += ["", "## Нижні орієнтири (не кандидати)", "", "| Орієнтир | hit@3 (95% CI) | n помилок |", "|---|---:|---:|"]
    for name, row in result.get("baselines", {}).items():
        lines.append(f"| {name} | {fmt(row.get('hit_at_3'))} {ci_fmt(row.get('ci_95', {'low': None}))} | {row.get('n_errors', 0)} |")
    if result.get("prospective"):
        lines += ["", "## Проспективні події показу рекомендацій", "", "| Варіант | Показано тем | Практика за 24 год | Правильна відповідь за 7 днів | Примітка |", "|---|---:|---:|---:|---|"]
        for name, row in result["prospective"].items():
            lines.append(f"| {name} | {row['shown_topics']} | {fmt(row['practice_rate_24h'])} | {fmt(row['correct_rate_7d'])} | {row['note']} |")
    lines += ["", f"Учасників: {result['metadata']['participants']}; тестових спроб: {result['metadata']['test_attempts']}; seed: {result['metadata']['seed']}.", "", result["metadata"]["limitation"]]
    md_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--input", type=Path, help="CSV з локального експорту застосунку")
    source.add_argument("--input-dir", type=Path, help="папка з CSV та/або JSON-файлами vektor-pilot")
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--train-fraction", type=float, default=0.7)
    parser.add_argument("--synthetic", action="store_true", help="позначити вхід як синтетичний, а не як пілот")
    parser.add_argument("--json", type=Path)
    parser.add_argument("--markdown", type=Path)
    args = parser.parse_args()
    content = json.loads((ROOT / "data/seed_content.json").read_text(encoding="utf-8"))
    pilot_events: list[dict] = []
    if args.input_dir:
        rows, pilot_events = read_input_dir(args.input_dir)
        default_out = args.input_dir / "evaluation"
    else:
        rows = read_csv(args.input)
        default_out = args.input
    output = evaluate(rows, content, args.seed, args.train_fraction, args.synthetic, pilot_events)
    json_path = args.json or default_out.with_suffix(".evaluation.json")
    md_path = args.markdown or default_out.with_suffix(".evaluation.md")
    write_report(output, json_path, md_path)
    if output["metadata"].get("synthetic"):
        print("СИНТЕТИЧНІ ДАНІ — НЕ РЕЗУЛЬТАТ ПІЛОТУ")
    print(f"Seed: {args.seed}; учасників: {output['metadata']['participants']}; тестових спроб: {output['metadata']['test_attempts']}")
    print(f"JSON: {json_path}\nMarkdown: {md_path}")
    print(output["metadata"]["limitation"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
