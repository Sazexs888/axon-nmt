#!/usr/bin/env python3
"""Topic-level «корінь-фронтир» study (matching app/recommenders.js:261-275).

Protocol pre-registered BEFORE running: docs/research/root-frontier/TOPIC_PREREG.md.
Uses unmodified scripts/simulate.py and the frozen commit 625781c data snapshot
(data/seed_content.json sha256 88ab45dbaa10, data/generated/math_items.json sha256 c5dc6210dde3).

Phase 1 (dev seeds 101–110, 2000 learners): grid search over w in {0.0, 0.1, 0.25, 0.5} and
e in {0.5, 1.0, 2.0} optimizing balanced mean mastery_30 across BOTH scenarios (root-only and
gaps-anywhere) for both topic-level implementations:
  - root_frontier_topic_app: exact mirror of app/recommenders.js (topic-level BKT states)
  - root_frontier_topic_agg: aggregated skill-level BKT mean per topic (mirroring bkt_graph)

Phase 2 (frozen test seeds 401–420, 4000 learners, never used before): evaluates fixed, bkt,
bkt_graph, bkt_skill_graph, root_frontier_skill (w=0,e=2), root_frontier_topic_app (deployed
w=0,e=2 AND dev-optimal if different), and root_frontier_topic_agg (deployed w=0,e=2 AND
dev-optimal if different) across BOTH scenarios.

Usage:
    py scripts/research_root_frontier_topics.py
"""
from __future__ import annotations

import argparse
import concurrent.futures
import hashlib
import json
import os
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import simulate as sim  # noqa: E402
import research_root_frontier as rf  # noqa: E402

BASE_RANK = sim.rank_skills

DEV_SEEDS = range(101, 111)
TEST_SEEDS = range(401, 421)
LEARNERS = 200
FOLLOW = 0.6
WEIGHT_GRID = (0.0, 0.1, 0.25, 0.5)
EXP_GRID = (0.5, 1.0, 2.0)

DEFAULT_OUT = ROOT / "docs/research/root-frontier/results_topics.json"

_WORKER_STATE: dict = {}


def load_topic_graph() -> tuple[dict[str, list[str]], dict[str, list[str]], dict[str, str]]:
    """Return (topic_requires, topic_skills, skill_to_topic) from seed_content.json."""
    content = json.loads((ROOT / "data/seed_content.json").read_text(encoding="utf-8"))
    math_subj = next(s for s in content["subjects"] if s["id"] == "math")
    skill_to_topic = {sk["id"]: sk["topic"] for sk in content["math_skills"]}
    topic_skills: dict[str, list[str]] = defaultdict(list)
    for sk in content["math_skills"]:
        topic_skills[sk["topic"]].append(sk["id"])
    active_topics = set(topic_skills.keys())
    topic_requires: dict[str, list[str]] = {}
    for t in math_subj["topics"]:
        if t["id"] in active_topics:
            topic_requires[t["id"]] = [p for p in t.get("requires", []) if p in active_topics]
    return topic_requires, dict(topic_skills), skill_to_topic


def install_topic_rankers(
    topic_requires: dict[str, list[str]],
    topic_skills: dict[str, list[str]],
    skill_to_topic: dict[str, str],
    params: dict,
    topic_configs: dict[str, tuple[str, float, float]],
) -> None:
    """Install rank_skills supporting skill-level + topic-level root_frontier variants."""
    orig_rank = BASE_RANK
    skill_rf = rf.make_rank(0.0, 2.0)

    def rank_skills(variant, skills, states, history, errors, graph, topo_order, rng, recent_order, fixed_order=None):
        if variant == "root_frontier_skill":
            return skill_rf("root_frontier", skills, states, history, errors, graph, topo_order, rng, recent_order, fixed_order)
        if variant not in topic_configs:
            return orig_rank(variant, skills, states, history, errors, graph, topo_order, rng, recent_order, fixed_order)

        mode, w, e = topic_configs[variant]
        if mode == "app":
            # Exact mirror of app/recommenders.js:257-274: per-topic BKT state updated from attempts in that topic.
            topic_p = {tid: params["p_init"] for tid in topic_skills}
            cursors: dict[str, int] = defaultdict(int)
            for sid in recent_order:
                idx = cursors[sid]
                if idx < len(history[sid]):
                    correct = history[sid][idx]
                    cursors[sid] = idx + 1
                    tid = skill_to_topic[sid]
                    topic_p[tid] = sim.update(topic_p[tid], bool(correct), params)
        else:
            # Aggregated skill-level BKT mean per topic (matching simulate.py's bkt_graph).
            topic_p = {
                tid: sum(states[sid] for sid in members) / len(members)
                for tid, members in topic_skills.items()
            }

        topic_score = {}
        for tid in topic_skills:
            ready = 1.0
            for par in topic_requires.get(tid, []):
                ready *= topic_p[par]
            topic_score[tid] = (1.0 - topic_p[tid]) * ((w + (1.0 - w) * ready) ** e)

        ids = [row["id"] for row in skills]
        return sorted(ids, key=lambda sid: (-topic_score[skill_to_topic[sid]], states[sid], sid))

    sim.rank_skills = rank_skills


def _init_worker(topic_configs: dict[str, tuple[str, float, float]]) -> None:
    config, skills, questions, params = rf.setup()
    topic_requires, topic_skills, skill_to_topic = load_topic_graph()
    install_topic_rankers(topic_requires, topic_skills, skill_to_topic, params, topic_configs)
    _WORKER_STATE["config"] = config
    _WORKER_STATE["skills"] = skills
    _WORKER_STATE["questions"] = questions
    _WORKER_STATE["params"] = params
    _WORKER_STATE["all_skills"] = [row["id"] for row in skills]


def _run_seed_variant(task: tuple[int, str, bool]) -> tuple[int, str, dict]:
    seed, variant, use_all_gaps = task
    config = _WORKER_STATE["config"]
    skills = _WORKER_STATE["skills"]
    questions = _WORKER_STATE["questions"]
    params = _WORKER_STATE["params"]
    gcand = _WORKER_STATE["all_skills"] if use_all_gaps else None
    misconception = config["misconception_match_probability"]
    rows = [
        sim.learning_run(
            variant,
            seed * 1000003 + learner * 97,
            skills,
            questions,
            params,
            config,
            FOLLOW,
            0.0,
            0.0,
            misconception,
            0.0,
            gap_candidates=gcand,
        )
        for learner in range(LEARNERS)
    ]
    return seed, variant, {
        "root_precision_at_3_mean": sum(r["root_precision_at_3_mean"] for r in rows) / len(rows),
        "mastery_15": sum(r["mastery_by_tasks"][15] for r in rows) / len(rows),
        "mastery_30": sum(r["mastery_by_tasks"][30] for r in rows) / len(rows),
        "tasks_to_first_root_mastery": sum(r["tasks_to_first_root_mastery"] for r in rows) / len(rows),
    }


def run_batch_parallel(
    seeds,
    variants: list[str],
    topic_configs: dict[str, tuple[str, float, float]],
    use_all_gaps: bool,
    workers: int,
) -> dict[str, list[dict]]:
    seed_list = list(seeds)
    tasks = [(seed, v, use_all_gaps) for seed in seed_list for v in variants]
    results_map: dict[tuple[int, str], dict] = {}
    with concurrent.futures.ProcessPoolExecutor(
        max_workers=workers,
        initializer=_init_worker,
        initargs=(topic_configs,),
    ) as pool:
        for seed, variant, stats in pool.map(_run_seed_variant, tasks, chunksize=2):
            results_map[(seed, variant)] = stats
    return {v: [results_map[(seed, v)] for seed in seed_list] for v in variants}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--workers", type=int, default=min(12, os.cpu_count() or 4))
    args = parser.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    topic_requires, topic_skills, _ = load_topic_graph()
    print(f"Running topic-level root_frontier study with {args.workers} workers...", flush=True)

    # ---------- PHASE 1: DEV TUNING (seeds 101–110) ----------
    dev_configs: dict[str, tuple[str, float, float]] = {}
    for mode in ("app", "agg"):
        for w in WEIGHT_GRID:
            for e in EXP_GRID:
                dev_configs[f"{mode}_w{w}_e{e}"] = (mode, w, e)
    dev_variants = list(dev_configs.keys())

    dev_root = run_batch_parallel(DEV_SEEDS, dev_variants, dev_configs, use_all_gaps=False, workers=args.workers)
    dev_any = run_batch_parallel(DEV_SEEDS, dev_variants, dev_configs, use_all_gaps=True, workers=args.workers)

    dev_table = {}
    best_by_mode = {}
    for mode in ("app", "agg"):
        rows = []
        for w in WEIGHT_GRID:
            for e in EXP_GRID:
                v = f"{mode}_w{w}_e{e}"
                m_root = sum(r["mastery_30"] for r in dev_root[v]) / len(dev_root[v])
                m_any = sum(r["mastery_30"] for r in dev_any[v]) / len(dev_any[v])
                bal = 0.5 * (m_root + m_any)
                rows.append({"w": w, "e": e, "root_only_m30": m_root, "gaps_anywhere_m30": m_any, "balanced_m30": bal})
        rows.sort(key=lambda r: (-r["balanced_m30"], r["w"], r["e"]))
        dev_table[mode] = rows
        best_by_mode[mode] = {"w": rows[0]["w"], "e": rows[0]["e"], "balanced_m30": rows[0]["balanced_m30"]}
        print(
            f"DEV best [{mode}]: w={rows[0]['w']}, e={rows[0]['e']} "
            f"(root={rows[0]['root_only_m30']:.4f}, any={rows[0]['gaps_anywhere_m30']:.4f}, bal={rows[0]['balanced_m30']:.4f})",
            flush=True,
        )

    # ---------- PHASE 2: FROZEN TEST (fresh seeds 401–420) ----------
    test_topic_configs: dict[str, tuple[str, float, float]] = {
        "rf_topic_app_deployed": ("app", 0.0, 2.0),
        "rf_topic_agg_deployed": ("agg", 0.0, 2.0),
    }
    if (best_by_mode["app"]["w"], best_by_mode["app"]["e"]) != (0.0, 2.0):
        test_topic_configs["rf_topic_app_tuned"] = ("app", best_by_mode["app"]["w"], best_by_mode["app"]["e"])
    if (best_by_mode["agg"]["w"], best_by_mode["agg"]["e"]) != (0.0, 2.0):
        test_topic_configs["rf_topic_agg_tuned"] = ("agg", best_by_mode["agg"]["w"], best_by_mode["agg"]["e"])

    test_variants = ["fixed", "bkt", "bkt_graph", "bkt_skill_graph", "root_frontier_skill"] + list(test_topic_configs.keys())

    scenarios = {}
    for scen_name, use_all in (("root_only", False), ("gaps_anywhere", True)):
        per_seed = run_batch_parallel(TEST_SEEDS, test_variants, test_topic_configs, use_all_gaps=use_all, workers=args.workers)
        summary, _ = rf.summarise(per_seed, [], candidate="rf_topic_app_deployed")
        diffs_app_dep = rf.summarise(
            per_seed, ["fixed", "bkt", "bkt_graph", "bkt_skill_graph", "root_frontier_skill"], candidate="rf_topic_app_deployed"
        )[1]
        diffs_agg_dep = rf.summarise(
            per_seed, ["fixed", "bkt", "bkt_graph", "bkt_skill_graph", "root_frontier_skill"], candidate="rf_topic_agg_deployed"
        )[1]
        extra_diffs = {}
        for k in ("rf_topic_app_tuned", "rf_topic_agg_tuned"):
            if k in test_topic_configs:
                extra_diffs[f"{k}_minus"] = rf.summarise(
                    per_seed,
                    ["fixed", "bkt", "bkt_graph", "bkt_skill_graph", "root_frontier_skill", "rf_topic_app_deployed", "rf_topic_agg_deployed"],
                    candidate=k,
                )[1]
        scenarios[scen_name] = {
            "summary": summary,
            "paired_differences": {
                "rf_topic_app_deployed_minus": diffs_app_dep,
                "rf_topic_agg_deployed_minus": diffs_agg_dep,
                **extra_diffs,
            },
            "per_seed": per_seed,
        }
        print(f"TEST [{scen_name}] mastery_30:", {v: round(summary[v]["mastery_30"]["mean"], 4) for v in test_variants}, flush=True)

    d_root_app = scenarios["root_only"]["paired_differences"]["rf_topic_app_deployed_minus"]
    d_any_app = scenarios["gaps_anywhere"]["paired_differences"]["rf_topic_app_deployed_minus"]
    hypotheses = {
        "T1_app_deployed_gt_bkt_graph_root_only": bool(d_root_app["bkt_graph"]["mastery_30"]["ci95"][0] > 0),
        "T1_app_deployed_gt_bkt_root_only": bool(d_root_app["bkt"]["mastery_30"]["ci95"][0] > 0),
        "T2_app_deployed_gt_fixed_gaps_anywhere": bool(d_any_app["fixed"]["mastery_30"]["ci95"][0] > 0),
        "T2_app_deployed_gt_bkt_graph_gaps_anywhere": bool(d_any_app["bkt_graph"]["mastery_30"]["ci95"][0] > 0),
    }
    if "rf_topic_app_tuned_minus" in scenarios["gaps_anywhere"]["paired_differences"]:
        d_any_tuned = scenarios["gaps_anywhere"]["paired_differences"]["rf_topic_app_tuned_minus"]
        hypotheses["T2_app_tuned_gt_app_deployed_gaps_anywhere"] = bool(
            d_any_tuned["rf_topic_app_deployed"]["mastery_30"]["ci95"][0] > 0
        )

    out = {
        "banner": "СИНТЕТИЧНА ІМІТАЦІЯ — НЕ ДАНІ УЧНІВ",
        "protocol": "docs/research/root-frontier/TOPIC_PREREG.md",
        "input_sha256": rf.input_hashes(),
        "topic_graph": {
            "n_active_topics": len(topic_skills),
            "n_topic_edges": sum(len(v) for v in topic_requires.values()),
            "n_root_topics": sum(1 for v in topic_requires.values() if not v),
            "requires": topic_requires,
        },
        "dev_seeds": [DEV_SEEDS.start, DEV_SEEDS.stop - 1],
        "test_seeds": [TEST_SEEDS.start, TEST_SEEDS.stop - 1],
        "learners_per_seed": LEARNERS,
        "dev_tuning": dev_table,
        "dev_selected": best_by_mode,
        "test_topic_configs": {k: {"mode": m, "w": w, "e": e} for k, (m, w, e) in test_topic_configs.items()},
        "scenarios": scenarios,
        "hypotheses": hypotheses,
    }

    args.out.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(out, ensure_ascii=False, indent=2) + "\n"
    args.out.write_text(text, encoding="utf-8", newline="\n")
    print("Hypotheses:", hypotheses, flush=True)
    print(f"wrote {args.out}; sha256={hashlib.sha256(text.encode()).hexdigest()}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
