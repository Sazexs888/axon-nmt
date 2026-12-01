#!/usr/bin/env python3
"""Offline evaluation of AXON recommendation strategies on REAL ASSISTments 2009–2010 logs (R3).

Protocol pre-registered BEFORE running: docs/research/real-offline/PROTOCOL.md.
No synthetic learners and no fabricated counterfactuals: evaluates strategies purely on
chronological real-student logs via (A) prospective future-weakness ranking on a 50/50 split
and (B) descriptive off-policy behavioral transition replay.

Usage:
    py scripts/research_real_offline_recs.py
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import random
import statistics
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from research_real_assistments_r2_ext import PREREG_EDGES, sha256_file  # noqa: E402

DEFAULT_CSV = ROOT / "tmp/external/assistments2009/skill_builder_corrected.csv"
DEFAULT_R1 = ROOT / "docs/research/real-assistments/results_r1.json"
DEFAULT_OUT = ROOT / "docs/research/real-offline/results.json"

AXON_MATH_PARAMS = {"p_init": 0.50, "learn": 0.15, "slip": 0.10, "guess": 0.25}
GRAPH_DECAY = 0.68
GRAPH_WEIGHT = 0.25
MAX_DEPTH = 8
WEAK_THRESHOLD = 0.70
MIN_STUDENT_ATTEMPTS = 20
MIN_FUTURE_SKILLS = 3
MIN_FUTURE_SKILL_ATTEMPTS = 2
BOOTSTRAP_ITERS = 2000
SEED = 42

STRATEGIES = ["random", "frequency", "bkt", "bkt_skill_graph", "root_frontier", "bkt_roots_only"]


def build_dag(edges: list[tuple[str, str]]) -> tuple[list[str], dict[str, list[str]], set[str]]:
    nodes_set = set()
    parents: dict[str, list[str]] = defaultdict(list)
    for prereq, dep in edges:
        nodes_set.add(prereq)
        nodes_set.add(dep)
        parents[dep].append(prereq)
    nodes = sorted(nodes_set)
    for n in nodes:
        parents.setdefault(n, [])
    roots = {n for n in nodes if not parents[n]}
    return nodes, dict(parents), roots


def bkt_update(p: float, correct: bool, params: dict) -> float:
    slip, guess, learn = params["slip"], params["guess"], params["learn"]
    if correct:
        denom = p * (1.0 - slip) + (1.0 - p) * guess
        post = (p * (1.0 - slip) / denom) if denom else p
    else:
        denom = p * slip + (1.0 - p) * (1.0 - guess)
        post = (p * slip / denom) if denom else p
    return min(1.0, max(0.0, post + (1.0 - post) * learn))


def propagate_activation(errors: dict[str, int], parents: dict[str, list[str]]) -> dict[str, float]:
    act: dict[str, float] = defaultdict(float)
    for source, count in errors.items():
        if count <= 0:
            continue
        queue = [(source, min(1.0, count / 2.0), 0, frozenset({source}))]
        while queue:
            node, signal, depth, path = queue.pop(0)
            if depth >= MAX_DEPTH:
                continue
            for par in parents.get(node, []):
                if par in path:
                    continue
                val = signal * GRAPH_DECAY
                if val > act[par]:
                    act[par] = val
                queue.append((par, val, depth + 1, path | {par}))
    return act


def score_strategies(
    nodes: list[str],
    parents: dict[str, list[str]],
    roots: set[str],
    prefix: list[tuple[str, int]],
    params: dict,
    rng: random.Random,
) -> dict[str, dict[str, float]]:
    states = {n: params["p_init"] for n in nodes}
    errors: dict[str, int] = defaultdict(int)
    totals: dict[str, int] = defaultdict(int)
    for skill, correct in prefix:
        states[skill] = bkt_update(states[skill], bool(correct), params)
        totals[skill] += 1
        if not correct:
            errors[skill] += 1

    act = propagate_activation(errors, parents)
    scores: dict[str, dict[str, float]] = {}

    # 1. random (fixed deterministic score per student/step)
    scores["random"] = {n: rng.random() for n in nodes}

    # 2. frequency: Laplace error rate
    scores["frequency"] = {n: (errors[n] + 1.0) / (totals[n] + 2.0) for n in nodes}

    # 3. bkt: 1 - p(s)
    scores["bkt"] = {n: 1.0 - states[n] for n in nodes}

    # 4. bkt_skill_graph: (1 - p(s)) + 0.25 * A(s)
    scores["bkt_skill_graph"] = {n: (1.0 - states[n]) + GRAPH_WEIGHT * act.get(n, 0.0) for n in nodes}

    # 5. root_frontier (frozen w=0, e=2): (1 - p(s)) * (prod p(parent))^2
    rf_scores = {}
    for n in nodes:
        ready = 1.0
        for par in parents[n]:
            ready *= states[par]
        rf_scores[n] = (1.0 - states[n]) * (ready ** 2)
    scores["root_frontier"] = rf_scores

    # 6. bkt_roots_only: roots always ranked above non-roots, ordered by 1 - p(s)
    scores["bkt_roots_only"] = {n: (2.0 if n in roots else 0.0) + (1.0 - states[n]) for n in nodes}
    return scores


def rank_from_scores(score_map: dict[str, float], pool: list[str], tie_breaker: dict[str, float]) -> list[str]:
    return sorted(pool, key=lambda s: (-score_map[s], tie_breaker[s], s))


def roc_auc(labels: list[int], scores: list[float]) -> float | None:
    pos = sum(labels)
    neg = len(labels) - pos
    if pos == 0 or neg == 0:
        return None
    ranked = sorted(zip(scores, labels))
    rank_sum = 0.0
    i = 0
    while i < len(ranked):
        j = i + 1
        while j < len(ranked) and ranked[j][0] == ranked[i][0]:
            j += 1
        avg_r = (i + 1 + j) / 2.0
        rank_sum += avg_r * sum(lbl for _, lbl in ranked[i:j])
        i = j
    return (rank_sum - pos * (pos + 1) / 2.0) / (pos * neg)


def bootstrap_mean_ci(vals: list[float], rng: random.Random, iters: int = BOOTSTRAP_ITERS) -> dict:
    n = len(vals)
    if n == 0:
        return {"mean": None, "ci95": [None, None], "n": 0}
    mean_v = sum(vals) / n
    if n == 1:
        return {"mean": mean_v, "ci95": [mean_v, mean_v], "n": 1}
    samples = [sum(vals[rng.randrange(n)] for _ in range(n)) / n for _ in range(iters)]
    samples.sort()
    return {"mean": mean_v, "ci95": [samples[int(0.025 * iters)], samples[int(0.975 * iters)]], "n": n}


def paired_diff_ci(a: list[float], b: list[float], rng: random.Random) -> dict:
    diffs = [x - y for x, y in zip(a, b)]
    return bootstrap_mean_ci(diffs, rng)


def load_dag_logs(csv_path: Path, dag_nodes: set[str]) -> tuple[dict[str, list[tuple[int, str, int]]], dict]:
    by_user: dict[str, list[tuple[int, str, int]]] = defaultdict(list)
    total_rows = 0
    dag_rows = 0
    with csv_path.open(encoding="latin-1", newline="") as f:
        for row in csv.DictReader(f):
            if (row.get("original") or "").strip() != "1":
                continue
            skill = (row.get("skill_name") or "").strip()
            c_raw = (row.get("correct") or "").strip()
            if not skill or c_raw not in ("0", "1"):
                continue
            total_rows += 1
            if skill not in dag_nodes:
                continue
            uid = (row.get("user_id") or "").strip()
            try:
                oid = int(row.get("order_id") or "0")
            except ValueError:
                continue
            by_user[uid].append((oid, skill, int(c_raw)))
            dag_rows += 1
    for uid in by_user:
        by_user[uid].sort(key=lambda t: t[0])
    return by_user, {"total_filtered_rows": total_rows, "dag_rows": dag_rows, "dag_users": len(by_user)}


def evaluate_prospective(
    by_user: dict[str, list[tuple[int, str, int]]],
    nodes: list[str],
    parents: dict[str, list[str]],
    roots: set[str],
    params: dict,
) -> dict:
    rng = random.Random(SEED)
    metrics_per_student: dict[str, dict[str, list[float]]] = {
        s: defaultdict(list) for s in STRATEGIES
    }
    unseen_metrics: dict[str, dict[str, list[float]]] = {
        s: defaultdict(list) for s in STRATEGIES
    }
    eligible_users = 0
    unseen_users = 0
    total_future_skills = 0
    total_future_weak = 0

    for uid in sorted(by_user):
        seq = by_user[uid]
        if len(seq) < MIN_STUDENT_ATTEMPTS:
            continue
        mid = len(seq) // 2
        prefix = [(sk, c) for _, sk, c in seq[:mid]]
        suffix = [(sk, c) for _, sk, c in seq[mid:]]

        future_by_skill: dict[str, list[int]] = defaultdict(list)
        for sk, c in suffix:
            future_by_skill[sk].append(c)
        eval_pool = sorted(sk for sk, cs in future_by_skill.items() if len(cs) >= MIN_FUTURE_SKILL_ATTEMPTS)
        if len(eval_pool) < MIN_FUTURE_SKILLS:
            continue
        future_acc = {sk: sum(future_by_skill[sk]) / len(future_by_skill[sk]) for sk in eval_pool}
        weak_set = {sk for sk in eval_pool if future_acc[sk] < WEAK_THRESHOLD}
        strong_set = {sk for sk in eval_pool if future_acc[sk] >= WEAK_THRESHOLD}
        if not weak_set or not strong_set:
            continue

        eligible_users += 1
        total_future_skills += len(eval_pool)
        total_future_weak += len(weak_set)

        seen_prefix = {sk for sk, _ in prefix}
        unseen_weak = weak_set - seen_prefix
        has_unseen = bool(unseen_weak)
        if has_unseen:
            unseen_users += 1

        tie = {n: rng.random() for n in nodes}
        strat_scores = score_strategies(nodes, parents, roots, prefix, params, rng)

        for strat in STRATEGIES:
            smap = strat_scores[strat]
            ranked_pool = rank_from_scores(smap, eval_pool, tie)
            ranked_full = rank_from_scores(smap, nodes, tie)

            top1 = ranked_pool[0]
            hit1 = 1.0 if top1 in weak_set else 0.0
            top1_err = 1.0 - future_acc[top1]
            labels = [1 if sk in weak_set else 0 for sk in eval_pool]
            auc_val = roc_auc(labels, [smap[sk] for sk in eval_pool])
            full_hit3 = 1.0 if (set(ranked_full[:3]) & weak_set) else 0.0

            metrics_per_student[strat]["auc"].append(auc_val)
            metrics_per_student[strat]["hit_at_1"].append(hit1)
            metrics_per_student[strat]["top1_future_error"].append(top1_err)
            metrics_per_student[strat]["full_dag_hit_at_3"].append(full_hit3)

            if has_unseen:
                unseen_hit3 = 1.0 if (set(ranked_full[:3]) & unseen_weak) else 0.0
                # Also rank strictly among unseen DAG skills
                unseen_pool = [n for n in nodes if n not in seen_prefix]
                ranked_unseen = rank_from_scores(smap, unseen_pool, tie)
                unseen_only_hit3 = 1.0 if (set(ranked_unseen[:3]) & unseen_weak) else 0.0
                unseen_metrics[strat]["unseen_gap_hit_at_3"].append(unseen_hit3)
                unseen_metrics[strat]["unseen_pool_hit_at_3"].append(unseen_only_hit3)

    summary = {}
    for strat in STRATEGIES:
        summary[strat] = {
            m: bootstrap_mean_ci(metrics_per_student[strat][m], rng)
            for m in ("auc", "hit_at_1", "top1_future_error", "full_dag_hit_at_3")
        }
        summary[strat]["unseen_gap_hit_at_3"] = bootstrap_mean_ci(unseen_metrics[strat]["unseen_gap_hit_at_3"], rng)
        summary[strat]["unseen_pool_hit_at_3"] = bootstrap_mean_ci(unseen_metrics[strat]["unseen_pool_hit_at_3"], rng)

    paired = {}
    comparisons = [
        ("bkt", "random"),
        ("bkt_skill_graph", "random"),
        ("bkt_skill_graph", "bkt"),
        ("bkt_skill_graph", "frequency"),
        ("root_frontier", "random"),
        ("root_frontier", "bkt"),
        ("root_frontier", "bkt_skill_graph"),
        ("root_frontier", "bkt_roots_only"),
    ]
    for a, b in comparisons:
        key = f"{a}_minus_{b}"
        paired[key] = {
            m: paired_diff_ci(metrics_per_student[a][m], metrics_per_student[b][m], rng)
            for m in ("auc", "hit_at_1", "top1_future_error", "full_dag_hit_at_3")
        }
        paired[key]["unseen_gap_hit_at_3"] = paired_diff_ci(
            unseen_metrics[a]["unseen_gap_hit_at_3"], unseen_metrics[b]["unseen_gap_hit_at_3"], rng
        )
        paired[key]["unseen_pool_hit_at_3"] = paired_diff_ci(
            unseen_metrics[a]["unseen_pool_hit_at_3"], unseen_metrics[b]["unseen_pool_hit_at_3"], rng
        )

    hypotheses = {
        "O1_bkt_gt_random_auc": bool(paired["bkt_minus_random"]["auc"]["ci95"][0] > 0),
        "O1_bkt_gt_random_hit1": bool(paired["bkt_minus_random"]["hit_at_1"]["ci95"][0] > 0),
        "O1_bkt_skill_graph_gt_random_auc": bool(paired["bkt_skill_graph_minus_random"]["auc"]["ci95"][0] > 0),
        "O1_bkt_skill_graph_gt_random_hit1": bool(paired["bkt_skill_graph_minus_random"]["hit_at_1"]["ci95"][0] > 0),
        "O2_bkt_skill_graph_gt_bkt_unseen_hit3": bool(paired["bkt_skill_graph_minus_bkt"]["unseen_gap_hit_at_3"]["ci95"][0] > 0),
        "O2_root_frontier_gt_bkt_unseen_hit3": bool(paired["root_frontier_minus_bkt"]["unseen_gap_hit_at_3"]["ci95"][0] > 0),
    }

    return {
        "n_eligible_students": eligible_users,
        "n_students_with_unseen_weak_gap": unseen_users,
        "mean_future_skills_per_student": total_future_skills / eligible_users if eligible_users else 0.0,
        "mean_future_weak_rate": total_future_weak / total_future_skills if total_future_skills else 0.0,
        "summary": summary,
        "paired_differences": paired,
        "hypotheses": hypotheses,
    }


def evaluate_behavioral_replay(
    by_user: dict[str, list[tuple[int, str, int]]],
    nodes: list[str],
    parents: dict[str, list[str]],
    roots: set[str],
    params: dict,
) -> dict:
    """Task B: Descriptive off-policy transition replay (no causal claims)."""
    rng = random.Random(SEED + 1)
    # 1. Skill transition alignment: when student switches to a new DAG skill block after >=5 prior attempts
    in_top3_acc: dict[str, list[float]] = {s: [] for s in STRATEGIES}
    out_top3_acc: dict[str, list[float]] = {s: [] for s in STRATEGIES}
    total_transitions = 0

    # 2. Prerequisite-remediation episodes: mistake on dep D -> practice prereq P -> return to D
    # vs mistake on dep D -> next attempt on D without practicing P
    remediated_next_acc: list[float] = []
    direct_retry_next_acc: list[float] = []

    for uid in sorted(by_user):
        seq = by_user[uid]
        if len(seq) < 10:
            continue
        # Segment into contiguous skill blocks
        blocks: list[tuple[str, list[int]]] = []
        for _, sk, c in seq:
            if blocks and blocks[-1][0] == sk:
                blocks[-1][1].append(c)
            else:
                blocks.append((sk, [c]))

        # Transition alignment (incrementally maintain BKT states for speed)
        states = {n: params["p_init"] for n in nodes}
        errors: dict[str, int] = defaultdict(int)
        totals: dict[str, int] = defaultdict(int)
        prior_count = 0

        for b_idx, (sk, cs) in enumerate(blocks):
            if prior_count >= 5 and len(cs) >= 2:
                total_transitions += 1
                block_acc = sum(cs[:3]) / len(cs[:3])
                act = propagate_activation(errors, parents)
                tie = {n: rng.random() for n in nodes}
                smaps = {
                    "random": {n: rng.random() for n in nodes},
                    "frequency": {n: (errors[n] + 1.0) / (totals[n] + 2.0) for n in nodes},
                    "bkt": {n: 1.0 - states[n] for n in nodes},
                    "bkt_skill_graph": {n: (1.0 - states[n]) + GRAPH_WEIGHT * act.get(n, 0.0) for n in nodes},
                    "root_frontier": {n: (1.0 - states[n]) * (math.prod(states[p] for p in parents[n]) ** 2) for n in nodes},
                    "bkt_roots_only": {n: (2.0 if n in roots else 0.0) + (1.0 - states[n]) for n in nodes},
                }
                for strat in STRATEGIES:
                    top3 = set(rank_from_scores(smaps[strat], nodes, tie)[:3])
                    if sk in top3:
                        in_top3_acc[strat].append(block_acc)
                    else:
                        out_top3_acc[strat].append(block_acc)
            for c in cs:
                states[sk] = bkt_update(states[sk], bool(c), params)
                totals[sk] += 1
                if not c:
                    errors[sk] += 1
                prior_count += 1

        # Prerequisite remediation episodes across blocks
        for i in range(len(blocks) - 1):
            sk_d, cs_d = blocks[i]
            if not parents.get(sk_d):
                continue
            acc_d = sum(cs_d) / len(cs_d)
            if acc_d > 0.50:  # not struggling
                continue
            # Look ahead for next return to sk_d
            seen_prereq = False
            for j in range(i + 1, len(blocks)):
                sk_j, cs_j = blocks[j]
                if sk_j in parents[sk_d]:
                    seen_prereq = True
                elif sk_j == sk_d:
                    next_acc = sum(cs_j) / len(cs_j)
                    if seen_prereq:
                        remediated_next_acc.append(next_acc)
                    else:
                        direct_retry_next_acc.append(next_acc)
                    break

    trans_summary = {}
    for strat in STRATEGIES:
        in_v = in_top3_acc[strat]
        out_v = out_top3_acc[strat]
        trans_summary[strat] = {
            "n_in_top3": len(in_v),
            "alignment_rate": len(in_v) / total_transitions if total_transitions else 0.0,
            "mean_initial_acc_in_top3": sum(in_v) / len(in_v) if in_v else None,
            "mean_initial_acc_outside_top3": sum(out_v) / len(out_v) if out_v else None,
            "diff_in_minus_out": ((sum(in_v) / len(in_v)) - (sum(out_v) / len(out_v))) if (in_v and out_v) else None,
        }

    remediation = {
        "n_with_prereq_between": len(remediated_next_acc),
        "n_without_prereq_between": len(direct_retry_next_acc),
        "mean_return_acc_with_prereq": bootstrap_mean_ci(remediated_next_acc, rng) if remediated_next_acc else None,
        "mean_return_acc_without_prereq": bootstrap_mean_ci(direct_retry_next_acc, rng) if direct_retry_next_acc else None,
    }
    return {
        "note": "Описовий спостережний аналіз (без причинних висновків: переходи залежать від платформи та вчителя).",
        "total_skill_transitions": total_transitions,
        "transition_alignment": trans_summary,
        "prerequisite_remediation_episodes": remediation,
    }


def load_r1_global_em(path: Path) -> dict | None:
    if not path.is_file():
        return None
    d = json.loads(path.read_text(encoding="utf-8"))
    try:
        params = d["r1"]["fitted_parameters_by_subject"]["math"]["parameters"]
        if isinstance(params, dict) and all(k in params for k in ("p_init", "slip", "guess", "learn")):
            return params
    except (KeyError, TypeError):
        pass
    return None


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", type=Path, default=DEFAULT_CSV)
    parser.add_argument("--r1", type=Path, default=DEFAULT_R1)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    csv_hash = sha256_file(args.csv)
    nodes, parents, roots = build_dag(PREREG_EDGES)
    by_user, meta = load_dag_logs(args.csv, set(nodes))

    primary = evaluate_prospective(by_user, nodes, parents, roots, AXON_MATH_PARAMS)
    replay = evaluate_behavioral_replay(by_user, nodes, parents, roots, AXON_MATH_PARAMS)

    em_params = load_r1_global_em(args.r1)
    secondary = evaluate_prospective(by_user, nodes, parents, roots, em_params) if em_params else None

    out = {
        "banner": "РЕАЛЬНІ ВІДКРИТІ ДАНІ УЧНІВ — ОФЛАЙН-ПЕРЕВІРКА РЕКОМЕНДАЦІЙ НА ASSISTments 2009–2010",
        "protocol": "docs/research/real-offline/PROTOCOL.md",
        "input_csv_sha256": csv_hash,
        "dag": {"n_nodes": len(nodes), "n_edges": len(PREREG_EDGES), "n_roots": len(roots), "roots": sorted(roots)},
        "dataset_meta": meta,
        "axon_math_params": AXON_MATH_PARAMS,
        "task_a_prospective_axon_params": primary,
        "task_a_prospective_em_global_params": {"params": em_params, "results": secondary} if em_params else None,
        "task_b_behavioral_replay": replay,
    }

    args.out.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(out, ensure_ascii=False, indent=2) + "\n"
    args.out.write_text(text, encoding="utf-8", newline="\n")

    print(f"Eligible students (Task A): {primary['n_eligible_students']} (with unseen weak gap: {primary['n_students_with_unseen_weak_gap']})")
    for strat in STRATEGIES:
        s = primary["summary"][strat]
        print(
            f"  {strat:16s} | AUC={s['auc']['mean']:.3f} | Hit@1={s['hit_at_1']['mean']:.3f} "
            f"| Top1Err={s['top1_future_error']['mean']:.3f} | FullHit@3={s['full_dag_hit_at_3']['mean']:.3f} "
            f"| UnseenHit@3={s['unseen_gap_hit_at_3']['mean']:.3f} | UnseenPool@3={s['unseen_pool_hit_at_3']['mean']:.3f}"
        )
    print("Paired key diffs:")
    for k in ("bkt_minus_random", "bkt_skill_graph_minus_random", "bkt_skill_graph_minus_bkt", "root_frontier_minus_bkt", "root_frontier_minus_bkt_roots_only"):
        d = primary["paired_differences"][k]
        print(
            f"  {k:34s}: AUC={d['auc']['mean']:+.3f} [{d['auc']['ci95'][0]:+.3f};{d['auc']['ci95'][1]:+.3f}] | "
            f"Hit@1={d['hit_at_1']['mean']:+.3f} [{d['hit_at_1']['ci95'][0]:+.3f};{d['hit_at_1']['ci95'][1]:+.3f}] | "
            f"Unseen@3={d['unseen_gap_hit_at_3']['mean']:+.3f} [{d['unseen_gap_hit_at_3']['ci95'][0]:+.3f};{d['unseen_gap_hit_at_3']['ci95'][1]:+.3f}]"
        )
    print("Hypotheses:", primary["hypotheses"])
    print("Task B replay:", replay["prerequisite_remediation_episodes"])
    print(f"wrote {args.out}; sha256={hashlib.sha256(text.encode()).hexdigest()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
