#!/usr/bin/env python3
"""Control for the «корінь-фронтир» study (MAN paper §3.3), added after the round-3 jury review — NOT part of
the preregistration in docs/research/root-frontier/PREREGISTRATION.md, and reported as such.

    py scripts/research_root_control.py --out docs/research/root-frontier/control.json

Question: is the gain of root_frontier (formula 3.1, w = 0, e = 2) just the knowledge that the synthetic
generator puts gaps only at root skills? Control `bkt_roots_only` ranks the graph's root skills (no prerequisites)
by 1 − p first and every other skill after them — it uses exactly that knowledge and nothing else.
Same simulator, config, frozen parameters and test seeds 201–220 (200 learners each); paired differences by seed.
Conditions: baseline and 30 % changed graph edges (roots are then taken from the changed graph, as the strategy
would see it). Synthetic data only.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import simulate as sim  # noqa: E402
import research_root_frontier as rf  # noqa: E402

VARIANTS = ["bkt_skill_graph", "bkt_roots_only", "root_frontier"]


def install(weight: float, exponent: float) -> None:
    frontier_rank = rf.make_rank(weight, exponent)

    def rank_skills(variant, skills, states, history, errors, graph, topo_order, rng, recent_order, fixed_order=None):
        if variant == "bkt_roots_only":
            roots = {row["id"] for row in graph if not row.get("requires")}
            return sorted((row["id"] for row in skills),
                          key=lambda sid: (sid not in roots, -(1 - states[sid]), sid))
        return frontier_rank(variant, skills, states, history, errors, graph, topo_order, rng, recent_order, fixed_order)

    sim.rank_skills = rank_skills


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out", type=Path, default=ROOT / "docs/research/root-frontier/control.json")
    args = parser.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    frozen = json.loads((ROOT / "docs/research/root-frontier/frozen.json").read_text(encoding="utf-8"))
    weight, exponent = frozen["weight"], frozen["exponent"]
    install(weight, exponent)
    config, skills, questions, params = rf.setup()
    out = {"banner": "СИНТЕТИЧНА ІМІТАЦІЯ — НЕ ДАНІ УЧНІВ", "not_preregistered": True,
           "added": "2026-11-29 after jury review round 3", "frozen": {"weight": weight, "exponent": exponent},
           "test_seeds": [rf.TEST_SEEDS.start, rf.TEST_SEEDS.stop - 1], "learners_per_seed": rf.LEARNERS,
           "conditions": {}}
    for name, kwargs in (("baseline", {}), ("graph_errors_30%", {"edge_error": 0.3})):
        per_seed = rf.run_condition(rf.TEST_SEEDS, VARIANTS, skills, questions, params, config, **kwargs)
        summary, diffs = rf.summarise(per_seed, ["bkt_skill_graph", "bkt_roots_only"])
        out["conditions"][name] = {"summary": summary, "paired_differences_root_frontier_minus": diffs}
        print(name, {v: round(summary[v]["mastery_30"]["mean"], 4) for v in VARIANTS},
              "rf−roots_only:", {m: [round(diffs["bkt_roots_only"][m]["mean"], 4), [round(x, 4) for x in diffs["bkt_roots_only"][m]["ci95"]]]
                                 for m in ("mastery_30", "root_precision_at_3_mean")}, flush=True)
    text = json.dumps(out, ensure_ascii=False, indent=2) + "\n"
    args.out.write_text(text, encoding="utf-8", newline="\n")
    print(f"wrote {args.out}; sha256 {hashlib.sha256(text.encode()).hexdigest()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
