#!/usr/bin/env python3
"""Expanded prerequisite graph check (R2-ext) on REAL ASSISTments 2009–2010 data.

Protocol pre-registered BEFORE running: docs/research/real-assistments/PROTOCOL_R2_EXT.md.
Computes strictly chronological prerequisite transfer deltas across 20 pre-registered
school math prerequisite edges, compares them against the empirical placebo distribution
of all other eligible ordered skill pairs in the same dataset, and applies Holm-Bonferroni
multiple-testing correction + Mann-Whitney U test against the placebo distribution.

Usage:
    py scripts/research_real_assistments_r2_ext.py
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
DEFAULT_CSV = ROOT / "tmp/external/assistments2009/skill_builder_corrected.csv"
DEFAULT_OUT = ROOT / "docs/research/real-assistments/results_r2_extended.json"

MIN_ATTEMPTS = 3
MIN_GROUP = 30
MASTERED_THRESHOLD = 0.80
UNMASTERED_THRESHOLD = 0.50
BOOTSTRAP_ITERS = 2000
PERM_ITERS = 2000
SEED = 42

# Exact 20 pre-registered prerequisite pairs from PROTOCOL_R2_EXT.md (prereq -> dependent)
PREREG_EDGES: list[tuple[str, str]] = [
    ("Addition and Subtraction Integers", "Equation Solving Two or Fewer Steps"),
    ("Multiplication and Division Integers", "Equation Solving Two or Fewer Steps"),
    ("Equation Solving Two or Fewer Steps", "Equation Solving More Than Two Steps"),
    ("Equation Solving Two or Fewer Steps", "Solving for a variable"),
    ("Addition and Subtraction Integers", "Order of Operations All"),
    ("Multiplication and Division Integers", "Order of Operations All"),
    ("Exponents", "Order of Operations All"),
    ("Ordering Fractions", "Addition and Subtraction Fractions"),
    ("Equivalent Fractions", "Addition and Subtraction Fractions"),
    ("Addition and Subtraction Fractions", "Multiplication Fractions"),
    ("Multiplication Fractions", "Division Fractions"),
    ("Conversion of Fraction Decimals Percents", "Finding Percents"),
    ("Conversion of Fraction Decimals Percents", "Percent Of"),
    ("Percent Of", "Percent Discount"),
    ("Unit Rate", "Proportion"),
    ("Proportion", "Calculations with Similar Figures"),
    ("Exponents", "Scientific Notation"),
    ("Exponents", "Square Root"),
    ("Square Root", "Pythagorean Theorem"),
    ("Probability of a Single Event", "Probability of Two Distinct Events"),
]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_user_skill_sequences(csv_path: Path) -> tuple[dict[str, dict[str, list[tuple[int, int]]]], dict]:
    """Load strictly original binary attempts grouped by user_id -> skill_name -> [(order_id, correct)]."""
    by_user: dict[str, dict[str, list[tuple[int, int]]]] = defaultdict(lambda: defaultdict(list))
    n_rows = 0
    with csv_path.open(encoding="latin-1", newline="") as f:
        for row in csv.DictReader(f):
            if (row.get("original") or "").strip() != "1":
                continue
            skill = (row.get("skill_name") or "").strip()
            if not skill:
                continue
            c_raw = (row.get("correct") or "").strip()
            if c_raw not in ("0", "1"):
                continue
            uid = (row.get("user_id") or "").strip()
            try:
                oid = int(row.get("order_id") or "0")
            except ValueError:
                continue
            by_user[uid][skill].append((oid, int(c_raw)))
            n_rows += 1
    for uid, smap in by_user.items():
        for skill in smap:
            smap[skill].sort(key=lambda x: x[0])
    meta = {"filtered_rows": n_rows, "filtered_users": len(by_user)}
    return by_user, meta


def eval_ordered_pair(
    skill_a: str,
    skill_b: str,
    users_with_skill: dict[str, set[str]],
    by_user: dict[str, dict[str, list[tuple[int, int]]]],
) -> tuple[list[float], list[float]] | None:
    """Strictly chronological evaluation: A attempts BEFORE first B attempt (>=3) -> B accuracy (>=3)."""
    common = users_with_skill.get(skill_a, set()) & users_with_skill.get(skill_b, set())
    if len(common) < 2 * MIN_GROUP:
        return None
    mastered_b: list[float] = []
    unmastered_b: list[float] = []
    for uid in common:
        seq_a = by_user[uid][skill_a]
        seq_b = by_user[uid][skill_b]
        if len(seq_b) < MIN_ATTEMPTS:
            continue
        first_b = seq_b[0][0]
        if seq_a[0][0] >= first_b:
            continue
        prior_a = [c for oid, c in seq_a if oid < first_b]
        if len(prior_a) < MIN_ATTEMPTS:
            continue
        acc_a = sum(prior_a) / len(prior_a)
        acc_b = sum(c for _, c in seq_b) / len(seq_b)
        if acc_a >= MASTERED_THRESHOLD:
            mastered_b.append(acc_b)
        elif acc_a <= UNMASTERED_THRESHOLD:
            unmastered_b.append(acc_b)
    if len(mastered_b) < MIN_GROUP or len(unmastered_b) < MIN_GROUP:
        return None
    return mastered_b, unmastered_b


def bootstrap_diff_ci(a: list[float], b: list[float], rng: random.Random, iters: int = BOOTSTRAP_ITERS) -> tuple[float, float]:
    na, nb = len(a), len(b)
    diffs = []
    for _ in range(iters):
        ma = sum(a[rng.randrange(na)] for _ in range(na)) / na
        mb = sum(b[rng.randrange(nb)] for _ in range(nb)) / nb
        diffs.append(ma - mb)
    diffs.sort()
    return diffs[int(0.025 * iters)], diffs[int(0.975 * iters)]


def perm_pvalue_one_sided(a: list[float], b: list[float], rng: random.Random, iters: int = PERM_ITERS) -> float:
    obs = (sum(a) / len(a)) - (sum(b) / len(b))
    combined = a + b
    na = len(a)
    nb = len(b)
    ge = 0
    for _ in range(iters):
        rng.shuffle(combined)
        d = (sum(combined[:na]) / na) - (sum(combined[na:]) / nb)
        if d >= obs - 1e-12:
            ge += 1
    return (ge + 1) / (iters + 1)


def mann_whitney_one_sided_greater(x: list[float], y: list[float]) -> dict:
    """Normal-approximation Mann-Whitney U test (H1: x tends to be larger than y) with tie correction."""
    nx, ny = len(x), len(y)
    if nx == 0 or ny == 0:
        return {"u": None, "z": None, "p_one_sided": None}
    tagged = [(v, 0) for v in x] + [(v, 1) for v in y]
    tagged.sort(key=lambda t: t[0])
    n = nx + ny
    ranks_x = 0.0
    tie_sum = 0.0
    i = 0
    while i < n:
        j = i + 1
        while j < n and tagged[j][0] == tagged[i][0]:
            j += 1
        t = j - i
        if t > 1:
            tie_sum += t ** 3 - t
        avg_rank = (i + 1 + j) / 2.0
        for k in range(i, j):
            if tagged[k][1] == 0:
                ranks_x += avg_rank
        i = j
    u_x = ranks_x - nx * (nx + 1) / 2.0
    mean_u = nx * ny / 2.0
    var_u = (nx * ny / 12.0) * ((n + 1) - tie_sum / (n * (n - 1))) if n > 1 else 0.0
    if var_u <= 0:
        return {"u": u_x, "z": 0.0, "p_one_sided": 0.5}
    z = (u_x - mean_u) / math.sqrt(var_u)
    p = 0.5 * math.erfc(z / math.sqrt(2.0))
    return {"u": u_x, "z": z, "p_one_sided": p, "cliffs_delta": (2.0 * u_x / (nx * ny)) - 1.0}


def holm_bonferroni(pvals: list[float]) -> list[float]:
    m = len(pvals)
    order = sorted(range(m), key=lambda idx: pvals[idx])
    adj = [0.0] * m
    running_max = 0.0
    for rank, idx in enumerate(order):
        val = min(1.0, pvals[idx] * (m - rank))
        running_max = max(running_max, val)
        adj[idx] = running_max
    return adj


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", type=Path, default=DEFAULT_CSV)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    csv_hash = sha256_file(args.csv)
    by_user, meta = load_user_skill_sequences(args.csv)

    users_with_skill: dict[str, set[str]] = defaultdict(set)
    for uid, smap in by_user.items():
        for skill, seq in smap.items():
            if len(seq) >= MIN_ATTEMPTS:
                users_with_skill[skill].add(uid)

    # 1. Evaluate all 20 pre-registered edges (and their reverse direction for asymmetry test)
    rng = random.Random(SEED)
    edge_rows = []
    excluded_pairs = set()
    for a, b in PREREG_EDGES:
        excluded_pairs.add((a, b))
        excluded_pairs.add((b, a))
        res = eval_ordered_pair(a, b, users_with_skill, by_user)
        rev = eval_ordered_pair(b, a, users_with_skill, by_user)
        row = {"prereq": a, "dependent": b, "eligible": res is not None}
        if res is not None:
            m_b, u_b = res
            delta = (sum(m_b) / len(m_b)) - (sum(u_b) / len(u_b))
            ci_lo, ci_hi = bootstrap_diff_ci(m_b, u_b, rng)
            pval = perm_pvalue_one_sided(m_b, u_b, rng)
            row.update({
                "n_mastered": len(m_b),
                "n_unmastered": len(u_b),
                "mean_acc_mastered": sum(m_b) / len(m_b),
                "mean_acc_unmastered": sum(u_b) / len(u_b),
                "delta": delta,
                "ci95": [ci_lo, ci_hi],
                "p_one_sided": pval,
            })
        if rev is not None:
            rm, ru = rev
            row["reverse_eligible"] = True
            row["reverse_n_mastered"] = len(rm)
            row["reverse_n_unmastered"] = len(ru)
            row["reverse_delta"] = (sum(rm) / len(rm)) - (sum(ru) / len(ru))
            if res is not None:
                row["asymmetry_forward_minus_reverse"] = row["delta"] - row["reverse_delta"]
        else:
            row["reverse_eligible"] = False
        edge_rows.append(row)

    # 2. Build empirical placebo distribution over ALL other ordered skill pairs meeting MIN_GROUP
    active_skills = sorted(s for s, uset in users_with_skill.items() if len(uset) >= 2 * MIN_GROUP)
    placebo_deltas: list[float] = []
    for i, sa in enumerate(active_skills):
        for sb in active_skills:
            if sa == sb or (sa, sb) in excluded_pairs:
                continue
            res = eval_ordered_pair(sa, sb, users_with_skill, by_user)
            if res is not None:
                m_b, u_b = res
                placebo_deltas.append((sum(m_b) / len(m_b)) - (sum(u_b) / len(u_b)))
    placebo_deltas.sort()

    # 3. Holm-Bonferroni & placebo percentiles for eligible pre-registered edges
    eligible_edges = [r for r in edge_rows if r["eligible"]]
    adj_p = holm_bonferroni([r["p_one_sided"] for r in eligible_edges])
    for r, ph in zip(eligible_edges, adj_p):
        r["p_holm"] = ph
        if placebo_deltas:
            below = sum(1 for v in placebo_deltas if v < r["delta"])
            equal = sum(1 for v in placebo_deltas if v == r["delta"])
            r["placebo_percentile"] = 100.0 * (below + 0.5 * equal) / len(placebo_deltas)
        else:
            r["placebo_percentile"] = None

    edge_deltas = [r["delta"] for r in eligible_edges]
    mw = mann_whitney_one_sided_greater(edge_deltas, placebo_deltas)
    sig_holm = sum(1 for r in eligible_edges if r["delta"] > 0 and r["p_holm"] < 0.05)
    above_placebo_med = sum(
        1 for r in eligible_edges if placebo_deltas and r["delta"] > statistics.median(placebo_deltas)
    )
    asym_pairs = [r["asymmetry_forward_minus_reverse"] for r in eligible_edges if r.get("reverse_eligible")]

    def q(vals: list[float], p: float) -> float | None:
        if not vals:
            return None
        s = sorted(vals)
        idx = (len(s) - 1) * p
        lo, hi = math.floor(idx), math.ceil(idx)
        return s[lo] + (s[hi] - s[lo]) * (idx - lo)

    summary = {
        "n_prereg_edges_total": len(PREREG_EDGES),
        "n_prereg_edges_eligible": len(eligible_edges),
        "n_significant_holm_005": sig_holm,
        "n_above_placebo_median": above_placebo_med,
        "prereq_delta_mean": statistics.mean(edge_deltas) if edge_deltas else None,
        "prereq_delta_median": statistics.median(edge_deltas) if edge_deltas else None,
        "prereq_delta_iqr": [q(edge_deltas, 0.25), q(edge_deltas, 0.75)],
        "prereq_mean_placebo_percentile": (
            statistics.mean(r["placebo_percentile"] for r in eligible_edges) if eligible_edges else None
        ),
        "prereq_median_placebo_percentile": (
            statistics.median(r["placebo_percentile"] for r in eligible_edges) if eligible_edges else None
        ),
        "placebo_n_pairs": len(placebo_deltas),
        "placebo_delta_mean": statistics.mean(placebo_deltas) if placebo_deltas else None,
        "placebo_delta_median": statistics.median(placebo_deltas) if placebo_deltas else None,
        "placebo_delta_iqr": [q(placebo_deltas, 0.25), q(placebo_deltas, 0.75)],
        "placebo_delta_p10_p90": [q(placebo_deltas, 0.10), q(placebo_deltas, 0.90)],
        "mann_whitney_prereq_gt_placebo": mw,
        "bidirectional_n": len(asym_pairs),
        "bidirectional_asymmetry_mean": statistics.mean(asym_pairs) if asym_pairs else None,
        "bidirectional_asymmetry_median": statistics.median(asym_pairs) if asym_pairs else None,
        "hypotheses": {
            "H2_ext_1_half_significant_holm": bool(eligible_edges and sig_holm >= math.ceil(len(eligible_edges) / 2)),
            "H2_ext_2_prereq_gt_placebo_mw_005": bool(mw["p_one_sided"] is not None and mw["p_one_sided"] < 0.05),
        },
    }

    out = {
        "banner": "РЕАЛЬНІ ВІДКРИТІ ДАНІ УЧНІВ — ASSISTments 2009–2010 (АГРЕГАТИ, БЕЗ СИРИХ ЗАПИСІВ)",
        "protocol": "docs/research/real-assistments/PROTOCOL_R2_EXT.md",
        "input_csv_sha256": csv_hash,
        "dataset_meta": meta,
        "config": {
            "min_attempts": MIN_ATTEMPTS,
            "min_group": MIN_GROUP,
            "mastered_threshold": MASTERED_THRESHOLD,
            "unmastered_threshold": UNMASTERED_THRESHOLD,
            "bootstrap_iters": BOOTSTRAP_ITERS,
            "perm_iters": PERM_ITERS,
            "seed": SEED,
        },
        "summary": summary,
        "edges": edge_rows,
        "placebo_histogram_deciles": [round(q(placebo_deltas, i / 10), 4) for i in range(11)] if placebo_deltas else [],
    }

    args.out.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(out, ensure_ascii=False, indent=2) + "\n"
    args.out.write_text(text, encoding="utf-8", newline="\n")

    print(f"Eligible prereg edges: {len(eligible_edges)} / {len(PREREG_EDGES)}")
    print(f"Significant (Holm p < 0.05): {sig_holm} / {len(eligible_edges)}")
    print(f"Prereq median delta: {summary['prereq_delta_median']:.4f} vs Placebo median ({len(placebo_deltas)} pairs): {summary['placebo_delta_median']:.4f}")
    print(f"Prereq median placebo percentile: {summary['prereq_median_placebo_percentile']:.1f}%, mean: {summary['prereq_mean_placebo_percentile']:.1f}%")
    print(f"Mann-Whitney U (prereq > placebo): z={mw['z']:.3f}, p={mw['p_one_sided']:.4f}, Cliff's delta={mw['cliffs_delta']:.3f}")
    print(f"Bidirectional pairs: {len(asym_pairs)}, mean asymmetry (fwd-rev): {summary['bidirectional_asymmetry_mean']}")
    for r in eligible_edges:
        print(f"  {r['prereq']} -> {r['dependent']}: delta={r['delta']:+.3f} [{r['ci95'][0]:+.3f}; {r['ci95'][1]:+.3f}] "
              f"n=({r['n_mastered']},{r['n_unmastered']}) pct={r['placebo_percentile']:.1f}% p_holm={r['p_holm']:.4f}")
    print(f"wrote {args.out}; sha256={hashlib.sha256(text.encode()).hexdigest()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
