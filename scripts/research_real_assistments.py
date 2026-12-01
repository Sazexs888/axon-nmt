#!/usr/bin/env python3
"""Real-data checks on ASSISTments 2009–2010 (MAN paper, section 3.4). Protocol fixed beforehand:
docs/research/real-assistments/PROTOCOL.md.

    py scripts/research_real_assistments.py --data tmp/external/assistments2009/skill_builder_corrected.csv \
        --out docs/research/real-assistments

R1: BKT prediction on held-out answers — hand-set vs fitted parameters (reuses compare_fitted_bkt from §3.4).
R2: do AXON graph edges reflect real dependencies better than arbitrary skill pairs (placebo control)?
The raw data stays local (ASSISTments terms: do not pass the data on); only aggregates are written.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import random
import statistics
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

EDGES = [  # (AXON edge, prerequisite in ASSISTments, dependent in ASSISTments) — fixed in PROTOCOL.md
    ("Перехід між числом, дробом і часткою → Обчислення відсотка", "Conversion of Fraction Decimals Percents", "Finding Percents"),
    ("Перехід між числом, дробом і часткою → Обчислення відсотка", "Conversion of Fraction Decimals Percents", "Percent Of"),
    ("Перехід між числом, дробом і часткою → Дії зі звичайними дробами", "Conversion of Fraction Decimals Percents", "Addition and Subtraction Fractions"),
    ("Перехід між числом, дробом і часткою → Дії зі звичайними дробами", "Conversion of Fraction Decimals Percents", "Multiplication Fractions"),
    ("Елементарна ймовірність → Імовірність незалежних подій", "Probability of a Single Event", "Probability of Two Distinct Events"),
    ("Дії зі звичайними дробами → Імовірність незалежних подій", "Multiplication Fractions", "Probability of Two Distinct Events"),
    ("Застосування правил степенів → Головний квадратний корінь", "Exponents", "Square Root"),
]
MIN_PRIOR, MIN_DEP, STRONG, MIN_GROUP = 3, 3, 0.6, 30


def load(path: Path) -> dict[str, list[tuple[int, str, int]]]:
    by_user: dict[str, list[tuple[int, str, int]]] = defaultdict(list)
    with path.open(encoding="latin-1", newline="") as handle:
        for row in csv.DictReader(handle):
            skill = (row["skill_name"] or "").strip()
            if not skill or row["correct"] not in ("0", "1"):
                continue
            by_user[row["user_id"]].append((int(row["order_id"]), skill, int(row["correct"])))
    for events in by_user.values():
        events.sort()
    return by_user


def r1(by_user: dict, seed: int, sample: int) -> dict:
    from scripts.evaluate_recommenders import compare_fitted_bkt

    content = json.loads((ROOT / "data/seed_content.json").read_text(encoding="utf-8"))
    eligible = sorted(user for user, events in by_user.items() if len(events) >= 20)
    chosen = sorted(random.Random(seed).sample(eligible, min(sample, len(eligible))))
    rows = [{"id": f"{user}-{i:05d}", "participant_id": user, "subject": "math", "topic": skill, "skills": [skill],
             "correct": bool(correct), "mode": "learn", "timestamp": order}
            for user in chosen for i, (order, skill, correct) in enumerate(by_user[user])]
    one_subject = {"models": content["models"], "subjects": [{"id": "math", "topics": []}]}
    result = compare_fitted_bkt(rows, one_subject, seed=seed, min_attempts=300)
    result["data"] = {"students_eligible": len(eligible), "students_used": len(chosen), "answers_used": len(rows),
                      "skills_used": len({row["topic"] for row in rows})}
    return result


def pair_delta(by_user: dict, prereq: str, dependent: str) -> dict | None:
    strong, weak = [], []
    for events in by_user.values():
        first_dep = next((i for i, (_, skill, _) in enumerate(events) if skill == dependent), None)
        if first_dep is None:
            continue
        before = [c for _, skill, c in events[:first_dep] if skill == prereq]
        dep = [c for _, skill, c in events[first_dep:] if skill == dependent][:MIN_DEP]
        if len(before) < MIN_PRIOR or len(dep) < MIN_DEP:
            continue
        (strong if sum(before) / len(before) >= STRONG else weak).append(sum(dep) / len(dep))
    if len(strong) < MIN_GROUP or len(weak) < MIN_GROUP:
        return None
    return {"delta": statistics.mean(strong) - statistics.mean(weak), "n_strong": len(strong), "n_weak": len(weak),
            "acc_strong": statistics.mean(strong), "acc_weak": statistics.mean(weak)}


def r2(by_user: dict) -> dict:
    skills = sorted({skill for events in by_user.values() for _, skill, _ in events})
    edge_pairs = {(a, b) for _, a, b in EDGES}
    controls = []
    for a in skills:
        for b in skills:
            if a != b and (a, b) not in edge_pairs:
                result = pair_delta(by_user, a, b)
                if result:
                    controls.append(result["delta"])
    controls.sort()
    median = statistics.median(controls)
    edges = []
    for label, a, b in EDGES:
        result = pair_delta(by_user, a, b)
        row = {"axon_edge": label, "prerequisite": a, "dependent": b}
        if result:
            percentile = sum(d < result["delta"] for d in controls) / len(controls)
            row.update(result, percentile=percentile, above_median=result["delta"] > median)
        else:
            row["note"] = "недостатньо учнів у групах"
        edges.append(row)
    tested = [row for row in edges if "delta" in row]
    return {"controls": {"pairs": len(controls), "median_delta": median,
                         "q25": controls[len(controls) // 4], "q75": controls[3 * len(controls) // 4]},
            "edges": edges, "edges_tested": len(tested),
            "edges_above_median": sum(row["above_median"] for row in tested),
            "mean_percentile": statistics.mean(row["percentile"] for row in tested) if tested else None}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--out", type=Path, default=ROOT / "docs/research/real-assistments")
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--sample", type=int, default=1000)
    parser.add_argument("--only", choices=("r1", "r2"), default=None)
    args = parser.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    sha = hashlib.sha256(args.data.read_bytes()).hexdigest()
    by_user = load(args.data)
    out = {"dataset": "ASSISTments 2009-2010 skill builder (corrected)", "data_sha256": sha,
           "students": len(by_user), "answers": sum(len(v) for v in by_user.values()),
           "protocol": "docs/research/real-assistments/PROTOCOL.md v1.0", "seed": args.seed}
    args.out.mkdir(parents=True, exist_ok=True)
    if args.only in (None, "r2"):
        out["r2"] = r2(by_user)
        print(json.dumps(out["r2"], ensure_ascii=False, indent=1)[:3000], flush=True)
    if args.only in (None, "r1"):
        out["r1"] = r1(by_user, args.seed, args.sample)
    name = f"results{'_' + args.only if args.only else ''}.json"
    text = json.dumps(out, ensure_ascii=False, indent=2, default=str) + "\n"
    (args.out / name).write_text(text, encoding="utf-8", newline="\n")
    print(f"wrote {args.out / name}; sha256 {hashlib.sha256(text.encode()).hexdigest()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
