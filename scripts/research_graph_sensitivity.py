#!/usr/bin/env python3
"""Sensitivity of the bkt_skill_graph strategy to its hand-picked constants (MAN paper, section 3.3).

    py scripts/research_graph_sensitivity.py --out docs/research/graph-sensitivity

Uses the protocol v3.1 simulator and config (docs/sim/config.json) unchanged, baseline condition, follow 0.6,
20 seeds × 200 synthetic learners, and varies one thing at a time:
- λ (GRAPH_DECAY) with the graph weight fixed at 0.25;
- the graph weight (GRAPH_WEIGHT) with λ fixed at 0.68; weight 0 is exactly the `bkt` strategy;
- misconception tags: random eligible tag (v3.1), tag naming a skill the learner really lacks, no tags.
Every setting sees the same learners (same seeds), so differences to the v3.1 default (λ 0.68, weight 0.25,
random tags) are paired: the 95 % CI of a difference is a bootstrap over the 20 seed means.
Synthetic data only — not learners, not a pilot.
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

DECAYS = [0.3, 0.5, 0.68, 0.8, 0.9, 1.0]
WEIGHTS = [0.0, 0.1, 0.25, 0.5, 1.0, 2.0]
METRICS = ("mastery_30", "root_precision_at_3_mean", "tasks_to_first_root_mastery")
DEFAULT = {"decay": 0.68, "weight": 0.25, "misconceptions": "random"}


def settings() -> list[dict]:
    rows = [dict(DEFAULT, decay=d, family="decay") for d in DECAYS]
    rows += [dict(DEFAULT, weight=w, family="weight") for w in WEIGHTS if w != DEFAULT["weight"]]
    rows += [dict(DEFAULT, misconceptions=m, family="misconceptions") for m in ("truthful", "none")]
    return rows


def run_setting(setting: dict, skills, questions, params, config) -> list[dict[str, float]]:
    sim.GRAPH_DECAY, sim.GRAPH_WEIGHT = setting["decay"], setting["weight"]
    sim.MISCONCEPTION_TRUTHFUL = setting["misconceptions"] == "truthful"
    match = 0.0 if setting["misconceptions"] == "none" else config["misconception_match_probability"]
    seed_means = []
    for seed in range(config["seed_start"], config["seed_start"] + config["seed_count"]):
        runs = [sim.learning_run("bkt_skill_graph", seed * 1000003 + learner * 97, skills, questions, params, config,
                                 0.6, 0.0, 0.0, match, 0.0)
                for learner in range(config["learners_per_seed"])]
        seed_means.append({
            "mastery_30": sum(r["mastery_by_tasks"][30] for r in runs) / len(runs),
            "root_precision_at_3_mean": sum(r["root_precision_at_3_mean"] for r in runs) / len(runs),
            "tasks_to_first_root_mastery": sum(r["tasks_to_first_root_mastery"] for r in runs) / len(runs),
        })
    sim.GRAPH_DECAY, sim.GRAPH_WEIGHT, sim.MISCONCEPTION_TRUTHFUL = 0.68, 0.25, False
    return seed_means


def summary(values: list[float], rng: random.Random, iterations: int) -> dict:
    low, high = sim.bootstrap_seed_ci(values, rng, iterations)
    return {"mean": sum(values) / len(values), "ci95": {"low": low, "high": high}}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out", type=Path, default=ROOT / "docs/research/graph-sensitivity")
    args = parser.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    config = json.loads((ROOT / "docs/sim/config.json").read_text(encoding="utf-8"))
    content, skills, questions = sim.prepare_content()
    params = dict(content["models"]["bkt"])
    params["p_init"] = config["baseline_p_init"]
    config["misconceptions"] = content.get("misconceptions", [])
    iterations = config["bootstrap_iterations"]

    default_key = json.dumps({k: DEFAULT[k] for k in ("decay", "weight", "misconceptions")}, sort_keys=True)
    cache: dict[str, list[dict]] = {}
    results = []
    for setting in settings():
        key = json.dumps({k: setting[k] for k in ("decay", "weight", "misconceptions")}, sort_keys=True)
        if key not in cache:
            cache[key] = run_setting(setting, skills, questions, params, config)
            print(f"done {setting['family']}: λ={setting['decay']} w={setting['weight']} tags={setting['misconceptions']}", flush=True)
        results.append((setting, key))
    base = cache[default_key]
    rows = []
    for setting, key in results:
        seeds = cache[key]
        rng = random.Random(20261127)
        row = {k: setting[k] for k in ("family", "decay", "weight", "misconceptions")}
        for metric in METRICS:
            values = [s[metric] for s in seeds]
            diffs = [s[metric] - b[metric] for s, b in zip(seeds, base)]
            row[metric] = summary(values, rng, iterations)
            row[f"{metric}_minus_default"] = summary(diffs, rng, iterations)
        rows.append(row)

    output = {"banner": "СИНТЕТИЧНА ІМІТАЦІЯ — НЕ ДАНІ УЧНІВ", "strategy": "bkt_skill_graph", "condition": "baseline",
              "follow": 0.6, "seeds": config["seed_count"], "learners_per_seed": config["learners_per_seed"],
              "bootstrap_iterations": iterations, "default": DEFAULT, "content_version": content["content_version"],
              "note": "weight 0 equals the bkt strategy; CI of differences are paired over seed means",
              "results": rows}
    args.out.mkdir(parents=True, exist_ok=True)
    text = json.dumps(output, ensure_ascii=False, indent=2) + "\n"
    (args.out / "results.json").write_text(text, encoding="utf-8", newline="\n")

    fmt = lambda s: f"{s['mean']:.3f} [{s['ci95']['low']:.3f}; {s['ci95']['high']:.3f}]".replace(".", ",")
    lines = ["# Чутливість стратегії bkt_skill_graph до λ, ваги графа й міток типових помилок", "",
             "> СИНТЕТИЧНА ІМІТАЦІЯ — НЕ ДАНІ УЧНІВ. Згенеровано `scripts/research_graph_sensitivity.py`; числа — з `results.json`.", "",
             f"Базовий сценарій протоколу v3.1, follow 0,6, {config['seed_count']} seed × {config['learners_per_seed']} учнів. "
             "Різниці до налаштування v3.1 (λ = 0,68, вага 0,25, випадкова мітка) — парні, 95 % CI бутстрепом за seed. Вага 0 = стратегія `bkt`.", "",
             "| Що змінено | Значення | Освоєння після 30 [95 % CI] | Δ до v3.1 [95 % CI] | Root Precision@3 | Δ Precision@3 |",
             "|---|---:|---:|---:|---:|---:|"]
    for row in rows:
        value = {"decay": f"λ = {row['decay']}", "weight": f"вага = {row['weight']}",
                 "misconceptions": {"random": "випадкова", "truthful": "вказує справжню прогалину", "none": "без міток"}[row["misconceptions"]]}[row["family"]]
        lines.append(f"| {row['family']} | {value.replace('.', ',')} | {fmt(row['mastery_30'])} | {fmt(row['mastery_30_minus_default'])} | "
                     f"{fmt(row['root_precision_at_3_mean'])} | {fmt(row['root_precision_at_3_mean_minus_default'])} |")
    lines += ["", f"SHA-256 `results.json`: `{hashlib.sha256(text.encode('utf-8')).hexdigest()}`", ""]
    (args.out / "report.md").write_text("\n".join(lines), encoding="utf-8", newline="\n")
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
