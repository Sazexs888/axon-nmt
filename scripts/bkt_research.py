#!/usr/bin/env python3
"""Synthetic prediction comparison and generated artifacts for BKT fitting."""
from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path

from scripts.fit_bkt import PARAMS, _synthetic_sequences


def synthetic_model_comparison(seed: int) -> dict:
    """Compare five fitted/assumed models on held-out synthetic BKT responses."""
    from scripts.evaluate_recommenders import compare_fitted_bkt

    root = Path(__file__).resolve().parents[1]
    content = json.loads((root / "data/seed_content.json").read_text(encoding="utf-8"))
    # Protocol v1.2: subjects differ in their true parameters (none equal to the hand-set ones) and
    # sequences are short enough that the held-out suffix is not saturated by learning. With one truth
    # and 20 steps (v1.1) every model predicted ≈0.9 on the suffix and AUC was at chance level.
    truth_by_subject = {
        "math": {"p_init": .30, "learn": .12, "slip": .08, "guess": .25},
        "english": {"p_init": .55, "learn": .20, "slip": .15, "guess": .15},
        "ukrainian": {"p_init": .40, "learn": .08, "slip": .12, "guess": .28},
        "history": {"p_init": .20, "learn": .18, "slip": .05, "guess": .10},
    }
    learners, length = 400, 12
    truth = truth_by_subject
    rows = []
    start = 1_800_000_000_000
    for learner in range(learners):
        subject = content["subjects"][learner % len(content["subjects"])]
        topic = subject["topics"][0]["id"]
        skill = f"synthetic.skill.{subject['id']}"
        sequence = _synthetic_sequences(truth_by_subject[subject["id"]], 1, length, seed + learner)[0]
        for index, correct in enumerate(sequence):
            rows.append({"id": f"synthetic-{learner:03d}-{index:02d}",
                         "participant_id": f"synthetic-{learner:03d}",
                         "subject": subject["id"], "topic": topic, "skills": [skill],
                         "correct": correct, "mode": "learn", "timestamp": start + index * 60_000})
    result = compare_fitted_bkt(rows, content, seed=seed, min_attempts=300)
    sim_config = root / "docs/sim/config.json"
    sim_results = root / "docs/research/protocol-v3.1/results.json"
    result["data"] = {"synthetic": True, "participants": learners, "attempts": len(rows), "protocol": "v1.2",
                      "truth": truth, "generator": "two-state BKT sequence simulator",
                      "content_version": content.get("content_version", "unknown"),
                      "simulate_config_sha256": hashlib.sha256(sim_config.read_bytes()).hexdigest(),
                      "simulate_content_version": json.loads(sim_results.read_text(encoding="utf-8")).get("content_version")}
    return result


PARAM_LABELS = {"p_init": "p_init — початкове знання", "learn": "learn — засвоєння за крок",
                "slip": "slip — помилка, знаючи", "guess": "guess — вгадування"}
PARAM_STYLE = {"p_init": ("#111", "", "circle"), "learn": ("#111", "8 5", "square"),
               "slip": ("#666", "", "triangle"), "guess": ("#666", "2 4", "diamond")}


def _marker(shape: str, x: float, y: float, color: str) -> str:
    if shape == "circle":
        return f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4.5" fill="white" stroke="{color}" stroke-width="2"/>'
    if shape == "square":
        return f'<rect x="{x-4:.1f}" y="{y-4:.1f}" width="8" height="8" fill="white" stroke="{color}" stroke-width="2"/>'
    if shape == "triangle":
        return f'<path d="M{x:.1f} {y-5:.1f} L{x+5:.1f} {y+4:.1f} L{x-5:.1f} {y+4:.1f} Z" fill="white" stroke="{color}" stroke-width="2"/>'
    return f'<path d="M{x:.1f} {y-5.5:.1f} L{x+5.5:.1f} {y:.1f} L{x:.1f} {y+5.5:.1f} L{x-5.5:.1f} {y:.1f} Z" fill="white" stroke="{color}" stroke-width="2"/>'


def _recovery_cells(data: dict, model: str) -> list[tuple[int, dict]]:
    """Mean error per learner count, averaged over sequence lengths and true-parameter sets."""
    cells = []
    for learners in (20, 100, 500):
        grouped = [row for row in data["rows"] if row["learners"] == learners]
        cells.append((learners, {key: sum(row["mean_abs_error"][model][key] for row in grouped) / len(grouped)
                                 for key in PARAMS}))
    return cells


def _svg_recovery(data: dict, path: Path) -> None:
    """Print-friendly (black & white) line chart: EM error per parameter vs data volume, grid as reference."""
    width, height = 900, 560
    left, right, top, bottom = 90, 610, 80, 470
    ymax = 0.12
    xmin, xmax = 15, 700
    sx = lambda v: left + (right - left) * math.log10(v / xmin) / math.log10(xmax / xmin)
    sy = lambda v: bottom - (bottom - top) * min(v, ymax) / ymax
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" font-family="Times New Roman, serif">',
             '<rect width="100%" height="100%" fill="white"/>',
             '<text x="30" y="34" font-size="22" font-weight="bold">Відновлення параметрів BKT алгоритмом EM</text>',
             '<text x="30" y="58" font-size="15">Середня абсолютна помилка оцінки; синтетичні дані з відомими параметрами</text>']
    for tick in (0, 0.02, 0.04, 0.06, 0.08, 0.10, 0.12):
        y = sy(tick)
        parts.append(f'<line x1="{left}" y1="{y:.1f}" x2="{right}" y2="{y:.1f}" stroke="#e3e3e3"/>')
        parts.append(f'<text x="{left-10}" y="{y+5:.1f}" font-size="14" text-anchor="end">{tick:.2f}</text>')
    for tick in (20, 50, 100, 200, 500):
        x = sx(tick)
        parts.append(f'<line x1="{x:.1f}" y1="{bottom}" x2="{x:.1f}" y2="{bottom+6}" stroke="#111"/>')
        parts.append(f'<text x="{x:.1f}" y="{bottom+24}" font-size="14" text-anchor="middle">{tick:,}</text>'.replace(",", " "))
    parts += [f'<line x1="{left}" y1="{bottom}" x2="{right}" y2="{bottom}" stroke="#111"/>',
              f'<line x1="{left}" y1="{top}" x2="{left}" y2="{bottom}" stroke="#111"/>',
              f'<text x="{(left+right)/2:.0f}" y="{bottom+50}" font-size="15" text-anchor="middle">Кількість учнів у вибірці (лог. шкала); середнє за довжинами 5, 10, 20</text>',
              f'<text transform="translate(30 {(top+bottom)/2:.0f}) rotate(-90)" font-size="15" text-anchor="middle">Середня абсолютна помилка</text>']
    em = _recovery_cells(data, "em")
    grid = _recovery_cells(data, "grid")
    grid_mean = [(x, sum(row.values()) / len(row)) for x, row in grid]
    parts.append('<polyline fill="none" stroke="#999" stroke-width="2" stroke-dasharray="3 3" points="'
                 + " ".join(f"{sx(x):.1f},{sy(v):.1f}" for x, v in grid_mean) + '"/>')
    for key in PARAMS:
        color, dash, shape = PARAM_STYLE[key]
        points = [(sx(x), sy(row[key])) for x, row in em]
        dash_attr = f' stroke-dasharray="{dash}"' if dash else ""
        parts.append(f'<polyline fill="none" stroke="{color}" stroke-width="2.2"{dash_attr} points="'
                     + " ".join(f"{x:.1f},{y:.1f}" for x, y in points) + '"/>')
        parts += [_marker(shape, x, y, color) for x, y in points]
    legend_y = top + 10
    for key in PARAMS:
        color, dash, shape = PARAM_STYLE[key]
        dash_attr = f' stroke-dasharray="{dash}"' if dash else ""
        parts.append(f'<line x1="640" y1="{legend_y}" x2="684" y2="{legend_y}" stroke="{color}" stroke-width="2.2"{dash_attr}/>')
        parts.append(_marker(shape, 662, legend_y, color))
        parts.append(f'<text x="694" y="{legend_y+5}" font-size="14">EM: {PARAM_LABELS[key]}</text>')
        legend_y += 30
    parts += [f'<line x1="640" y1="{legend_y}" x2="684" y2="{legend_y}" stroke="#999" stroke-width="2" stroke-dasharray="3 3"/>',
              f'<text x="694" y="{legend_y+5}" font-size="14">сітка (крок 0,05), середнє 4 парам.</text>',
              f'<text x="640" y="{legend_y+40}" font-size="13">5 наборів істинних параметрів,</text>',
              f'<text x="640" y="{legend_y+58}" font-size="13">20 seed у кожній клітинці</text>',
              '</svg>']
    path.write_text("\n".join(parts) + "\n", encoding="utf-8", newline="\n")


def _svg_calibration(comparison: dict, path: Path) -> None:
    """Reliability diagram for the hand-set parameters and the per-subject EM fit."""
    names = ("assumed", "em_subject")
    style = {"assumed": ("#111", "circle", "Ручні параметри (bkt-v0-assumed)"),
             "em_subject": ("#666", "square", "EM по предметах")}
    width, height = 900, 600
    left, top, size = 110, 90, 420
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" font-family="Times New Roman, serif">',
             '<rect width="100%" height="100%" fill="white"/>',
             '<text x="30" y="34" font-size="22" font-weight="bold">Калібрування прогнозу відповіді</text>',
             '<text x="30" y="58" font-size="15">Синтетичні дані (протокол v1.2) — не результат пілоту</text>']
    for tick in (0, 0.2, 0.4, 0.6, 0.8, 1.0):
        x, y = left + size * tick, top + size * (1 - tick)
        parts += [f'<line x1="{x:.1f}" y1="{top}" x2="{x:.1f}" y2="{top+size}" stroke="#ececec"/>',
                  f'<line x1="{left}" y1="{y:.1f}" x2="{left+size}" y2="{y:.1f}" stroke="#ececec"/>',
                  f'<text x="{x:.1f}" y="{top+size+22}" font-size="14" text-anchor="middle">{tick:.1f}</text>',
                  f'<text x="{left-10}" y="{y+5:.1f}" font-size="14" text-anchor="end">{tick:.1f}</text>']
    parts += [f'<line x1="{left}" y1="{top+size}" x2="{left+size}" y2="{top}" stroke="#888" stroke-dasharray="6 5"/>',
              f'<line x1="{left}" y1="{top}" x2="{left}" y2="{top+size}" stroke="#111"/>',
              f'<line x1="{left}" y1="{top+size}" x2="{left+size}" y2="{top+size}" stroke="#111"/>',
              f'<text x="{left+size/2:.0f}" y="{top+size+48}" font-size="15" text-anchor="middle">Прогнозована ймовірність правильної відповіді</text>',
              f'<text transform="translate(40 {top+size/2:.0f}) rotate(-90)" font-size="15" text-anchor="middle">Фактична частка правильних</text>']
    for name in names:
        color, shape, _label = style[name]
        bins = [row for row in comparison.get("test_metrics", {}).get(name, {}).get("calibration_10_bins", []) if row.get("n")]
        points = [(left + size * row["mean_predicted"], top + size * (1 - row["observed_accuracy"]), row["n"]) for row in bins]
        parts.append(f'<polyline fill="none" stroke="{color}" stroke-width="1.6" points="' + " ".join(f"{x:.1f},{y:.1f}" for x, y, _ in points) + '"/>')
        for x, y, n in points:
            parts.append(_marker(shape, x, y, color).replace("/>", f"><title>{name}; n={n}</title></" + ("circle>" if shape == "circle" else "rect>" if shape == "square" else "path>"), 1))
    ly = top + 20
    for name in names:
        color, shape, label = style[name]
        parts += [f'<line x1="580" y1="{ly}" x2="620" y2="{ly}" stroke="{color}" stroke-width="1.6"/>', _marker(shape, 600, ly, color),
                  f'<text x="632" y="{ly+5}" font-size="14">{label}</text>']
        ly += 30
    parts += [f'<line x1="580" y1="{ly}" x2="620" y2="{ly}" stroke="#888" stroke-dasharray="6 5"/>',
              f'<text x="632" y="{ly+5}" font-size="14">ідеальне калібрування</text>',
              f'<text x="580" y="{ly+40}" font-size="13">Точка — бін прогнозів шириною 0,1;</text>',
              f'<text x="580" y="{ly+58}" font-size="13">ближче до діагоналі — краще.</text>',
              '</svg>']
    path.write_text("\n".join(parts) + "\n", encoding="utf-8", newline="\n")


def write_results(recovery: dict, out_dir: Path, seed: int) -> dict:
    comparison = synthetic_model_comparison(seed)
    payload = {"recovery": recovery, "synthetic_comparison": comparison,
               "sha256_input": "generated_by_fit_bkt", "seed": seed}
    out = out_dir / "results.json"
    # newline="\n": on Windows the default would write CRLF and change the SHA-256 of the same results (task 65).
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    digest = hashlib.sha256(out.read_bytes()).hexdigest()
    _svg_recovery(recovery, out_dir / "recovery_vs_volume.svg")
    _svg_calibration(comparison, out_dir / "calibration_assumed_vs_em.svg")
    metric_lines = ["| Модель | n | Log-loss | Brier | RMSE | ROC-AUC |", "|---|---:|---:|---:|---:|---:|"]
    metrics = comparison["test_metrics"]
    for name in ("assumed", "grid", "em_global", "em_subject", "em_skill_shrunk"):
        row = metrics[name]
        metric_lines.append("| " + name + " | " + str(row["n"]) + " | " +
                            " | ".join("н/д" if row[key] is None else f"{row[key]:.6f}"
                                      for key in ("log_loss", "brier", "rmse", "auc_roc")) + " |")
    difference_lines = ["| Модель − assumed | Δ Brier | 95% CI Δ Brier | 95% CI Δ log-loss |", "|---|---:|---:|---:|"]
    for name, row in comparison.get("pairwise_differences", {}).items():
        brier_ci, loss_ci = row.get("brier_ci95", {}), row.get("log_loss_ci95", {})
        interval = lambda ci: "недостатньо учасників" if ci.get("low") is None else f"[{ci['low']:.6f}; {ci['high']:.6f}]"
        delta = row.get("brier")
        difference_lines.append(f"| {name} | {'н/д' if delta is None else f'{delta:.6f}'} | {interval(brier_ci)} | {interval(loss_ci)} |")
    calibration_lines = ["| Модель | Бін | Межі | n | Середній прогноз | Фактична частка |", "|---|---:|---|---:|---:|---:|"]
    for name in ("assumed", "em_subject"):
        for row in metrics[name]["calibration_10_bins"]:
            high_bracket = "]" if row["bin"] == 9 else ")"
            predicted = "н/д" if row["mean_predicted"] is None else f"{row['mean_predicted']:.6f}"
            observed = "н/д" if row["observed_accuracy"] is None else f"{row['observed_accuracy']:.6f}"
            calibration_lines.append(f"| {name} | {row['bin'] + 1} | [{row['low']:.1f}; {row['high']:.1f}{high_bracket} | {row['n']} | {predicted} | {observed} |")
    shrinkage = comparison["hierarchical_fit"].get("shrink_k_validation", {})
    report = ["# Навчання параметрів BKT", "", "Звіт згенеровано `scripts/fit_bkt.py`; синтетична перевірка не є даними учнів.",
              "", f"SHA-256 `results.json`: `{digest}`.", "",
              "Прогноз на відкладених синтетичних відповідях. Це окрема BKT-генерація, не вихід `simulate.py`, який моделює добір рекомендацій.",
              "", *metric_lines, "", "Парні різниці проти ручної моделі; від’ємне значення означає меншу помилку.",
              "", *difference_lines, "", f"Внутрішня validation для shrinkage: k={comparison['hierarchical_fit'].get('shrink_k')}; {shrinkage.get('method')}; n={shrinkage.get('n', 0)}.",
              "", "Калібрування десяти бінів для assumed та em_subject:", "", *calibration_lines, "",
              "Recovery містить MAE і bootstrap CI окремо для кожного параметра, клітинки, EM та grid baseline; усі seed та інтервали — у `results.json`.",
              "", "Фігури: `recovery_vs_volume.svg`, `calibration_assumed_vs_em.svg`. "]
    (out_dir / "REPORT.md").write_text("\n".join(report) + "\n", encoding="utf-8", newline="\n")
    return {"path": str(out), "sha256": digest, "cells": len(recovery["rows"])}
