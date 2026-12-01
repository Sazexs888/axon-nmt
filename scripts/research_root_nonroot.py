#!/usr/bin/env python3
"""Scenario «gaps not only at roots» for the «корінь-фронтир» study (MAN paper §3.3).
Protocol fixed before the run: docs/research/root-frontier/NONROOT_PREREG.md.

    py scripts/research_root_nonroot.py --out docs/research/root-frontier/nonroot.json

Same simulator/config/frozen w and e; gaps are drawn from ALL skills (gap_candidates = every skill);
new seeds 301–320 × 200 learners; strategies fixed, bkt, bkt_skill_graph, bkt_roots_only, root_frontier.
Synthetic data only.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import simulate as sim  # noqa: E402
import research_root_frontier as rf  # noqa: E402
import research_root_control as control  # noqa: E402

SEEDS = range(301, 321)
VARIANTS = ["fixed", "bkt", "bkt_skill_graph", "bkt_roots_only", "root_frontier"]


def run(skills, questions, params, config):
    candidates = [row["id"] for row in skills]
    misconception = config["misconception_match_probability"]
    per_seed = {v: [] for v in VARIANTS}
    for seed in SEEDS:
        for variant in VARIANTS:
            rows = [sim.learning_run(variant, seed * 1000003 + learner * 97, skills, questions, params, config,
                                     0.6, 0.0, 0.0, misconception, 0.0, gap_candidates=candidates)
                    for learner in range(rf.LEARNERS)]
            per_seed[variant].append({
                "root_precision_at_3_mean": sum(r["root_precision_at_3_mean"] for r in rows) / len(rows),
                "mastery_15": sum(r["mastery_by_tasks"][15] for r in rows) / len(rows),
                "mastery_30": sum(r["mastery_by_tasks"][30] for r in rows) / len(rows),
                "tasks_to_first_root_mastery": sum(r["tasks_to_first_root_mastery"] for r in rows) / len(rows),
            })
    return per_seed


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out", type=Path, default=ROOT / "docs/research/root-frontier/nonroot.json")
    args = parser.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    frozen = json.loads((ROOT / "docs/research/root-frontier/frozen.json").read_text(encoding="utf-8"))
    control.install(frozen["weight"], frozen["exponent"])
    config, skills, questions, params = rf.setup()
    per_seed = run(skills, questions, params, config)
    summary, diffs = rf.summarise(per_seed, ["bkt_roots_only", "bkt_skill_graph", "fixed", "bkt"])
    # Added after jury round 5 (not in NONROOT_PREREG.md): does the graph help BKT when gaps can be anywhere?
    _, graph_vs_bkt = rf.summarise(per_seed, ["bkt"], candidate="bkt_skill_graph")
    out = {"banner": "СИНТЕТИЧНА ІМІТАЦІЯ — НЕ ДАНІ УЧНІВ", "protocol": "docs/research/root-frontier/NONROOT_PREREG.md",
           "scenario": "gaps drawn from all skills", "seeds": [SEEDS.start, SEEDS.stop - 1], "learners_per_seed": rf.LEARNERS,
           "frozen": frozen, "input_sha256": rf.input_hashes(), "summary": summary,
           "paired_differences_root_frontier_minus": diffs,
           "post_hoc_not_preregistered": {"bkt_skill_graph_minus_bkt": graph_vs_bkt["bkt"]},
           "per_seed": per_seed}
    text = json.dumps(out, ensure_ascii=False, indent=2) + "\n"
    args.out.write_text(text, encoding="utf-8", newline="\n")
    print({v: round(summary[v]["mastery_30"]["mean"], 4) for v in VARIANTS})
    print({ref: {m: (round(x["mean"], 4), [round(y, 4) for y in x["ci95"]]) for m, x in d.items()} for ref, d in diffs.items()})
    print("graph-bkt", {m: (round(x["mean"], 4), [round(y, 4) for y in x["ci95"]]) for m, x in graph_vs_bkt["bkt"].items()})
    print(f"wrote {args.out}; sha256 {hashlib.sha256(text.encode()).hexdigest()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
