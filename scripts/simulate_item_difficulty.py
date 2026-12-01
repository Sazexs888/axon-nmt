#!/usr/bin/env python3
"""Synthetic held-out comparison for item-specific BKT guess/slip parameters.

All generated observations are synthetic. Official NMT P-values are not used as
both calibration inputs and evaluation labels.
"""
from __future__ import annotations

import argparse
import json
import math
import random
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.item_difficulty import item_params_from_pvalue
from scripts import simulate as sim


def _auc(labels: list[int], scores: list[float]) -> float | None:
    return sim.auc(labels, scores)


def _bootstrap_mean_ci(values: list[float], seed: int, iterations: int) -> tuple[float, float]:
    rng = random.Random(seed)
    means = sorted(sum(rng.choices(values, k=len(values))) / len(values) for _ in range(iterations))
    return means[math.floor(.025 * (iterations - 1))], means[math.ceil(.975 * (iterations - 1))]


def _item_bank(skills: list[dict], rng: random.Random, items_per_skill: int) -> tuple[list[dict], dict[str, dict]]:
    bank = []
    truth_params = {}
    for skill in skills:
        for item_no in range(items_per_skill):
            difficulty = rng.uniform(-0.9, 0.9)
            # Known synthetic data-generating mechanism, fixed before comparing models.
            params = {
                "guess": min(.45, max(.02, .20 * math.exp(-.5 * difficulty))),
                "slip": min(.45, max(.02, .10 * math.exp(.5 * difficulty))),
            }
            item_id = f"{skill['id']}::item{item_no + 1}"
            bank.append({"id": item_id, "skill_id": skill["id"], "difficulty": difficulty})
            truth_params[item_id] = params
    return bank, truth_params


def _calibrate(bank: list[dict], true_params: dict, p_init: float, n_calibration: int,
               seed: int, guess: float, slip: float) -> tuple[dict, dict]:
    """Estimate per-item p-values from a separate synthetic calibration cohort."""
    rng = random.Random(seed)
    observed = {}
    for item in bank:
        params = true_params[item["id"]]
        correct = 0
        for _ in range(n_calibration):
            mastered = rng.random() < p_init
            p_correct = 1 - params["slip"] if mastered else params["guess"]
            correct += rng.random() < p_correct
        observed[item["id"]] = correct / n_calibration
    center = sorted(observed.values())[len(observed) // 2]
    estimated = {item_id: item_params_from_pvalue(p, center, guess, slip)
                 for item_id, p in observed.items()}
    return observed, estimated


def _run_arm(variant: str, skills: list[dict], bank: list[dict], true_params: dict,
             estimated: dict, params: dict, config: dict, seed: int,
             learners: int) -> dict:
    rng = random.Random(seed)
    items_by_skill: dict[str, list[dict]] = defaultdict(list)
    for item in bank:
        items_by_skill[item["skill_id"]].append(item)
    order = sim.topo(skills)
    labels: list[int] = []
    scores: list[float] = []
    mastered_roots = total_initial_root_gaps = 0
    root_rates = []
    for learner_index in range(learners):
        truth, root_gaps = sim.true_states(
            skills, rng, config["q_leak"],
            rng.randint(config["root_gaps_min"], config["root_gaps_max"]),
            config["prior_mastery"], config["prior_mastery_child"])
        states = {row["id"]: params["p_init"] for row in skills}
        history: dict[str, list[bool]] = defaultdict(list)
        errors: dict[str, int] = defaultdict(int)
        recent: list[str] = []
        for _ in range(config["learning_tasks"]):
            recommended = sim.rank_skills(variant, skills, states, history, errors,
                                          skills, order, rng, recent)[:3]
            chosen = recommended[0] if rng.random() < config["follow_rates"][1] else rng.choice(order)
            item = rng.choice(items_by_skill[chosen])
            item_id = item["id"]
            model_item_params = estimated[item_id] if variant == "bkt_skill_graph_item" else params
            model_prob = states[chosen] * (1 - model_item_params["slip"]) + (1 - states[chosen]) * model_item_params["guess"]
            true_item_params = true_params[item_id]
            actual_prob = (1 - true_item_params["slip"]) if truth[chosen] else true_item_params["guess"]
            correct = rng.random() < actual_prob
            labels.append(int(correct)); scores.append(model_prob)
            posterior = sim.posterior(states[chosen], correct, model_item_params)
            states[chosen] = min(1.0, posterior + (1 - posterior) * params["learn"])
            history[chosen].append(correct); recent.append(chosen)
            if not correct:
                errors[chosen] += 1
            if not truth[chosen] and rng.random() < params["learn"]:
                truth[chosen] = True
        total_initial_root_gaps += len(root_gaps)
        mastered = sum(1 for sid in root_gaps if truth[sid])
        mastered_roots += mastered
        root_rates.append(mastered / len(root_gaps) if root_gaps else 0.0)
    brier = sum((p-y)**2 for p, y in zip(scores, labels)) / len(labels)
    return {"brier": brier, "auc_roc": _auc(labels, scores),
            "root_gap_mastery_after_30": mastered_roots / total_initial_root_gaps if total_initial_root_gaps else 0.0,
            "per_learner_root_gap_mastery": root_rates, "n_responses": len(labels)}


def _official_parameter_proposals() -> list[dict]:
    """Export the registered heuristic for the 22 official P-values; never evaluate on them."""
    banks = [ROOT / "data/official/math/nmt-2025-lrc-math-1.json",
             ROOT / "data/official/math/nmt-2025-lrc-math-2.json"]
    questions = []
    for path in banks:
        if not path.exists():
            continue
        data = json.loads(path.read_text(encoding="utf-8"))
        questions.extend(q for q in data.get("questions", []) if q.get("psychometrics", {}).get("p_correct_percent") is not None)
    pvalues = [q["psychometrics"]["p_correct_percent"] / 100 for q in questions]
    if not pvalues:
        return []
    center = sorted(pvalues)[len(pvalues)//2]
    proposals=[]
    for q, p in zip(questions, pvalues):
        parameters=item_params_from_pvalue(p, center)
        proposals.append({"id":q["id"],"original_number":q.get("original_number"),
                          "pdf_page":q.get("transcription",{}).get("pdf_page"),
                          "p_correct_percent":q["psychometrics"]["p_correct_percent"],
                          "relative_difficulty":parameters["relative_difficulty"],
                          "guess_i":parameters["guess"],"slip_i":parameters["slip"],
                          "used_in_synthetic_evaluation":False})
    return proposals


def run(config: dict, output: Path) -> dict:
    content, skills, _ = sim.prepare_content()
    params = dict(content["models"]["bkt"])
    params["p_init"] = config["baseline_p_init"]
    rows = []
    per_seed = {"bkt_skill_graph": [], "bkt_skill_graph_item": []}
    pvalue_orders = []
    for seed in range(config["seed_start"], config["seed_start"] + config["seed_count"]):
        bank, true_params = _item_bank(skills, random.Random(seed + 61), config["items_per_skill"])
        p_values, estimated = _calibrate(bank, true_params, params["p_init"],
                                         config["calibration_learners"], seed + 103,
                                         params["guess"], params["slip"])
        item_by_id = {item["id"]: item for item in bank}
        truth_difficulty = [item_by_id[item_id]["difficulty"] for item_id in p_values]
        observed_difficulty = [math.log((1-p)/(p)) for p in p_values.values()]
        rho = __import__("scripts.research_stats", fromlist=["spearman"]).spearman(truth_difficulty, observed_difficulty)
        pvalue_orders.append(rho)
        for variant in per_seed:
            result = _run_arm(variant, skills, bank, true_params, estimated, params,
                              config, seed * 1000 + 10000,
                              config["learners_per_seed"])
            per_seed[variant].append(result)
            rows.append({"seed": seed, "variant": variant, **{k:v for k,v in result.items() if k != "per_learner_root_gap_mastery"}})
    rng_seed = config["bootstrap_seed"]
    summary = {}
    metric_names = ("brier", "auc_roc", "root_gap_mastery_after_30")
    for variant, cluster_rows in per_seed.items():
        summary[variant] = {}
        for metric_i, metric in enumerate(metric_names):
            values = [row[metric] for row in cluster_rows if row[metric] is not None]
            ci = _bootstrap_mean_ci(values, rng_seed + metric_i, config["bootstrap_iterations"])
            summary[variant][metric] = {"mean": sum(values)/len(values), "ci95": list(ci)}
    differences = {}
    for metric_i, metric in enumerate(metric_names):
        diffs = [a[metric] - b[metric] for a,b in zip(per_seed["bkt_skill_graph_item"], per_seed["bkt_skill_graph"]) if a[metric] is not None and b[metric] is not None]
        ci = _bootstrap_mean_ci(diffs, rng_seed + 20 + metric_i, config["bootstrap_iterations"])
        differences[metric] = {"item_minus_base": sum(diffs)/len(diffs), "paired_seed_bootstrap_ci95": list(ci)}
    rho_ci = _bootstrap_mean_ci(pvalue_orders, rng_seed + 50, config["bootstrap_iterations"])
    result = {"synthetic_only": True, "method": "empirical calibration P(correct) -> monotone relative guess_i/slip_i heuristic",
              "config": config, "skills": len(skills), "items": len(skills)*config["items_per_skill"],
              "per_seed": rows, "summary": summary, "paired_differences": differences,
              "calibration_order_spearman": {"mean": sum(pvalue_orders)/len(pvalue_orders), "bootstrap_ci95": list(rho_ci)},
              "limitations": ["Згенеровані item-параметри відомі за конструкцією; це не реальні відповіді НМТ чи пілоту.",
                              "Для оцінки параметрів використано окрему синтетичну когорту; відповіді тестових учнів незалежні.",
                              "Однонавичкові синтетичні завдання спрощують реальні питання з кількома навичками.",
                              "22 офіційні P-value НМТ-2025 не використовуються одночасно як джерело параметрів і ціль оцінювання.",
                              "Експеримент запозичує ідею item-conditioned guess/slip із KT-IDEM, але не є реалізацією чи реплікацією KT-IDEM."],
              "official_pvalue_parameter_proposals_not_evaluated": _official_parameter_proposals(),
              "source": "Pardos & Heffernan (2011), https://people.csail.mit.edu/zp/papers/UMAP2011_IDEM.pdf"}
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    base=result["summary"]["bkt_skill_graph"]; item=result["summary"]["bkt_skill_graph_item"]
    delta=result["paired_differences"]
    report=["# Синтетичний експеримент: item-specific BKT", "", "**Лише синтетичні дані. Не є результатом пілоту або перевіркою на реальних учнях.**", "",
            f"Повторення: `python3 scripts/simulate_item_difficulty.py --config docs/sim/item_difficulty_config.json --out docs/research/item-difficulty/results.json`; {config['seed_count']} незалежних seed, {config['learners_per_seed']} тестових учнів на seed, окрема калібрувальна когорта {config['calibration_learners']} на item, {len(skills)} навичок, {len(bank)} штучних item.", "",
            "## Метрики test-only; 95% CI bootstrap за seed-кластерами", "", "| Варіант | Brier ↓ | ROC-AUC ↑ | Початкові root-прогалини, освоєні після 30 ↑ |", "|---|---:|---:|---:|"]
    for variant, label in (("bkt_skill_graph","BKT + граф навичок"),("bkt_skill_graph_item","BKT + граф + оцінка параметрів item")):
        m=result["summary"][variant]
        report.append(f"| {label} | {m['brier']['mean']:.3f} [{m['brier']['ci95'][0]:.3f}; {m['brier']['ci95'][1]:.3f}] | {m['auc_roc']['mean']:.3f} [{m['auc_roc']['ci95'][0]:.3f}; {m['auc_roc']['ci95'][1]:.3f}] | {m['root_gap_mastery_after_30']['mean']:.3f} [{m['root_gap_mastery_after_30']['ci95'][0]:.3f}; {m['root_gap_mastery_after_30']['ci95'][1]:.3f}] |")
    report += ["", "## Парні різниці: item-варіант мінус базовий", "", "| Метрика | Різниця (95% CI) | Інтерпретація знака |", "|---|---:|---|",
               f"| Brier | {delta['brier']['item_minus_base']:.3f} [{delta['brier']['paired_seed_bootstrap_ci95'][0]:.3f}; {delta['brier']['paired_seed_bootstrap_ci95'][1]:.3f}] | нижче краще |",
               f"| ROC-AUC | {delta['auc_roc']['item_minus_base']:.3f} [{delta['auc_roc']['paired_seed_bootstrap_ci95'][0]:.3f}; {delta['auc_roc']['paired_seed_bootstrap_ci95'][1]:.3f}] | вище краще |",
               f"| Освоєння root-прогалин після 30 | {delta['root_gap_mastery_after_30']['item_minus_base']:.3f} [{delta['root_gap_mastery_after_30']['paired_seed_bootstrap_ci95'][0]:.3f}; {delta['root_gap_mastery_after_30']['paired_seed_bootstrap_ci95'][1]:.3f}] | вище краще |", "",
               f"Калібрувальна оцінка відновила порядок заданої синтетичної трудності: середній Spearman ρ={result['calibration_order_spearman']['mean']:.3f} [bootstrap 95% CI {result['calibration_order_spearman']['bootstrap_ci95'][0]:.3f}; {result['calibration_order_spearman']['bootstrap_ci95'][1]:.3f}]. Це демонструє поведінку в контрольованій симуляції з навмисно узгодженим механізмом генерації; не гарантує такої ж поведінки на реальних завданнях.", "",
               "## Обмеження", "", *[f"- {x}" for x in result["limitations"]], "",
               f"Для {len(result['official_pvalue_parameter_proposals_not_evaluated'])} офіційних P-value з добірки 1 створені лише пропозиції `guess_i`/`slip_i` за попередньо записаною формулою (див. JSON); ці самі значення не входять до оцінювання. P-value тут лишається емпіричною часткою правильних відповідей, а не параметром IRT. Методологічний контекст: Pardos & Heffernan (2011), [KT-IDEM](https://people.csail.mit.edu/zp/papers/UMAP2011_IDEM.pdf); цей експеримент не є реплікацією статті.", ""]
    output.with_name("report.md").write_text("\n".join(report), encoding="utf-8")
    return result


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--out", type=Path, default=ROOT / "docs/research/item-difficulty/results.json")
    args = parser.parse_args()
    config = json.loads(args.config.read_text(encoding="utf-8"))
    result = run(config, args.out)
    print(f"SYNTHETIC ONLY: {len(result['per_seed'])} seed-arms; skills={result['skills']}; items={result['items']}")
    for variant, metrics in result["summary"].items():
        print(variant, json.dumps(metrics, ensure_ascii=False))
    print("paired differences", json.dumps(result["paired_differences"], ensure_ascii=False))
    print("calibration rank", json.dumps(result["calibration_order_spearman"], ensure_ascii=False))
    print(f"saved {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
