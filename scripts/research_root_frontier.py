#!/usr/bin/env python3
"""Root-frontier recommender: honest dev/test study for the MAN paper (task 69).

Idea. In the simulator (as in the learner model) a *root gap* is an unknown skill whose prerequisites are
known. bkt_skill_graph ranks skills by "weakness" 1 − p_s, so it often recommends descendants that look weak
only because a gap sits below them. `root_frontier` ranks by the posterior probability that the skill IS the
root gap, under independence of the BKT estimates:

    score(s) = (1 − p_s) · Π_{q ∈ requires(s)} p_q   +   w · a(s)

where a(s) is the same error-propagation activation as in bkt_skill_graph (formula 2.7). Early on, when all
p are equal, skills without prerequisites win (the course-order effect that made `fixed` strong); after
answers, the ranking follows the learner. Prerequisites are read from the (possibly corrupted) model graph.

Protocol (pre-registered in docs/research/root-frontier/PREREGISTRATION.md before the test run):
  • dev   — seeds 101–110: the only seeds used to choose w and the variant;
  • test  — seeds 201–220: run once with the frozen choice; v3.1 code and seeds 1–20 are not touched.
`simulate.py` is imported, not edited: its v3.1 output stays bit-for-bit reproducible.

    py scripts/research_root_frontier.py dev            # tuning table on dev seeds
    py scripts/research_root_frontier.py test           # frozen evaluation on test seeds → results.json
    py scripts/research_root_frontier.py curve          # baseline curve at every checkpoint → curve.json (figure)
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import simulate as sim  # noqa: E402

OUT = ROOT / "docs" / "research" / "root-frontier"
BASE_VARIANTS = ["fixed", "bkt", "bkt_skill_graph"]
DEV_SEEDS = range(101, 111)
TEST_SEEDS = range(201, 221)
LEARNERS = 200
METRICS = ["root_precision_at_3_mean", "mastery_15", "mastery_30", "tasks_to_first_root_mastery"]
_original_rank = sim.rank_skills


def frontier_scores(skills, states, graph, activation, weight, exponent=1.0):
    parents = {row["id"]: row.get("requires", []) for row in graph}
    scores = {}
    for row in skills:
        sid = row["id"]
        known_parents = math.prod(states[q] for q in parents.get(sid, []) if q in states)
        scores[sid] = (1 - states[sid]) * known_parents ** exponent + weight * activation.get(sid, 0.0)
    return scores


def make_rank(weight: float, exponent: float):
    def rank_skills(variant, skills, states, history, errors, graph, topo_order, rng, recent_order, fixed_order=None):
        if variant != "root_frontier":
            return _original_rank(variant, skills, states, history, errors, graph, topo_order, rng, recent_order, fixed_order)
        activation = sim.skill_activation(skills, errors, graph)
        scores = frontier_scores(skills, states, graph, activation, weight, exponent)
        return sorted(scores, key=lambda sid: (-scores[sid], sid))
    return rank_skills


def run_condition(seeds, variants, skills, questions, params, config, *, follow=0.6, edge_error=0.0,
                  offset=0.0, p_init_offset=0.0, misconception=None):
    misconception = config["misconception_match_probability"] if misconception is None else misconception
    per_seed = {v: [] for v in variants}
    for seed in seeds:
        for variant in variants:
            rows = [sim.learning_run(variant, seed * 1000003 + learner * 97, skills, questions, params, config,
                                     follow, edge_error, offset, misconception, p_init_offset)
                    for learner in range(LEARNERS)]
            per_seed[variant].append({
                "root_precision_at_3_mean": sum(r["root_precision_at_3_mean"] for r in rows) / len(rows),
                "mastery_15": sum(r["mastery_by_tasks"][15] for r in rows) / len(rows),
                "mastery_30": sum(r["mastery_by_tasks"][30] for r in rows) / len(rows),
                "tasks_to_first_root_mastery": sum(r["tasks_to_first_root_mastery"] for r in rows) / len(rows),
            })
    return per_seed


def ci(values, rng, iterations=2000):
    means = sorted(sum(rng.choices(values, k=len(values))) / len(values) for _ in range(iterations))
    return means[int(0.025 * iterations)], means[int(0.975 * iterations) - 1]


def summarise(per_seed, reference_variants, candidate="root_frontier"):
    rng = random.Random(20261128)
    out = {}
    for variant, rows in per_seed.items():
        out[variant] = {}
        for metric in METRICS:
            values = [row[metric] for row in rows]
            low, high = ci(values, rng)
            out[variant][metric] = {"mean": sum(values) / len(values), "ci95": [low, high]}
    diffs = {}
    for ref in reference_variants:
        diffs[ref] = {}
        for metric in METRICS:
            values = [c[metric] - r[metric] for c, r in zip(per_seed[candidate], per_seed[ref])]
            low, high = ci(values, rng)
            diffs[ref][metric] = {"mean": sum(values) / len(values), "ci95": [low, high]}
    return out, diffs


def input_hashes() -> dict:
    """SHA-256 of the two data files the simulator reads, so a result names its exact data version."""
    return {name: hashlib.sha256((sim.ROOT / name).read_bytes().replace(b"\r\n", b"\n")).hexdigest()
            for name in ("data/seed_content.json", "data/generated/math_items.json")}


def setup():
    config = json.loads((ROOT / "docs" / "sim" / "config.json").read_text(encoding="utf-8"))
    content, skills, questions = sim.prepare_content()
    params = dict(content["models"]["bkt"])
    params["p_init"] = config["baseline_p_init"]
    config["misconceptions"] = content.get("misconceptions", [])
    return config, skills, questions, params


def dev():
    config, skills, questions, params = setup()
    print("variant           | P@3    | m15    | m30    | first-root")
    base = run_condition(DEV_SEEDS, BASE_VARIANTS, skills, questions, params, config)
    for variant, rows in base.items():
        print(f"{variant:17} | " + " | ".join(f"{sum(r[m] for r in rows) / len(rows):.4f}" for m in METRICS))
    for weight in (0.0, 0.1, 0.25, 0.5):
        for exponent in (1.0, 2.0):
            sim.rank_skills = make_rank(weight, exponent)
            rows = run_condition(DEV_SEEDS, ["root_frontier"], skills, questions, params, config)["root_frontier"]
            print(f"rf w={weight:<4} e={exponent:<3}  | " + " | ".join(f"{sum(r[m] for r in rows) / len(rows):.4f}" for m in METRICS))
    sim.rank_skills = _original_rank


def test(weight: float, exponent: float):
    config, skills, questions, params = setup()
    sim.rank_skills = make_rank(weight, exponent)
    variants = BASE_VARIANTS + ["root_frontier"]
    conditions = {
        "baseline": {},
        "follow_0.3": {"follow": 0.3},
        "follow_0.9": {"follow": 0.9},
        "graph_errors_30%": {"edge_error": 0.3},
        "parameters_+0.10": {"offset": 0.1},
        "p_init_+0.20": {"p_init_offset": 0.2},
        "without_misconceptions": {"misconception": 0.0},
    }
    results = {"format": "axon-root-frontier-v1", "synthetic_only": True, "frozen": {"weight": weight, "exponent": exponent},
               "test_seeds": [TEST_SEEDS.start, TEST_SEEDS.stop - 1], "learners_per_seed": LEARNERS,
               "inputs_sha256": input_hashes(), "conditions": {}}
    for name, kwargs in conditions.items():
        per_seed = run_condition(TEST_SEEDS, variants, skills, questions, params, config, **kwargs)
        summary, diffs = summarise(per_seed, BASE_VARIANTS)
        results["conditions"][name] = {"summary": summary, "paired_differences_root_frontier_minus": diffs}
        print(name, {v: round(summary[v]["mastery_30"]["mean"], 4) for v in variants})
    sim.rank_skills = _original_rank
    OUT.mkdir(parents=True, exist_ok=True)
    text = json.dumps(results, ensure_ascii=False, indent=2) + "\n"
    (OUT / "results.json").write_text(text, encoding="utf-8", newline="\n")
    print("sha256", hashlib.sha256(text.encode()).hexdigest())


def curve():
    """Baseline mastery curve at every checkpoint, same frozen parameters and test seeds (for the paper figure)."""
    config, skills, questions, params = setup()
    frozen = json.loads((OUT / "frozen.json").read_text(encoding="utf-8"))
    sim.rank_skills = make_rank(frozen["weight"], frozen["exponent"])
    checkpoints = config["learning_checkpoints"]
    out = {"format": "axon-root-frontier-curve-v1", "synthetic_only": True, "condition": "baseline", "follow": 0.6,
           "test_seeds": [TEST_SEEDS.start, TEST_SEEDS.stop - 1], "learners_per_seed": LEARNERS, "checkpoints": checkpoints,
           "inputs_sha256": input_hashes(), "curves": {}}
    for variant in BASE_VARIANTS + ["root_frontier"]:
        seed_means = []
        for seed in TEST_SEEDS:
            rows = [sim.learning_run(variant, seed * 1000003 + learner * 97, skills, questions, params, config,
                                     0.6, 0.0, 0.0, config["misconception_match_probability"], 0.0)
                    for learner in range(LEARNERS)]
            seed_means.append([sum(r["mastery_by_tasks"][c] for r in rows) / len(rows) for c in checkpoints])
        out["curves"][variant] = [sum(s[i] for s in seed_means) / len(seed_means) for i in range(len(checkpoints))]
        print(variant, [round(v, 4) for v in out["curves"][variant]])
    sim.rank_skills = _original_rank
    (OUT / "curve.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("mode", choices=["dev", "test", "curve"])
    parser.add_argument("--weight", type=float, default=None)
    parser.add_argument("--exponent", type=float, default=None)
    parser.add_argument("--data-root", type=Path, default=None,
                        help="folder with data/seed_content.json and data/generated/math_items.json "
                             "(the paper uses the published commit 625781c, extracted with git show)")
    args = parser.parse_args()
    if args.data_root:
        # The simulator reads its two data files relative to its ROOT; the config stays the project's.
        sim.ROOT = args.data_root.resolve()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if args.mode == "dev":
        dev()
    elif args.mode == "curve":
        curve()
    else:
        prereg = json.loads((OUT / "frozen.json").read_text(encoding="utf-8"))
        weight = prereg["weight"] if args.weight is None else args.weight
        exponent = prereg["exponent"] if args.exponent is None else args.exponent
        if (weight, exponent) != (prereg["weight"], prereg["exponent"]):
            raise SystemExit("test must use the frozen parameters from frozen.json")
        test(weight, exponent)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
