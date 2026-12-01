#!/usr/bin/env python3
"""Create descriptive, reproducible pilot tables and print-friendly SVG plots (stdlib only)."""
from __future__ import annotations
import argparse
import html
import json
import math
import random
import statistics
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.app.content import load_content
from backend.app.recommenders import ALLOWED_MODES, bkt_update
from scripts.evaluate_recommenders import compare_fitted_bkt, evaluate, read_csv, read_input_dir, read_pilot_json

SYNTHETIC_BANNER = "СИНТЕТИЧНІ ДАНІ — НЕ РЕЗУЛЬТАТ ПІЛОТУ"


def esc(text: object) -> str:
    return html.escape(str(text), quote=True)


def percentile_ci(row: dict, metric: str) -> tuple[float | None, float | None]:
    ci = row.get("ci_95", {}).get(metric, {})
    return ci.get("low"), ci.get("high")


def svg_start(title: str, synthetic: bool, width: int = 900, height: int = 500) -> list[str]:
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
             '<rect width="100%" height="100%" fill="white"/>',
             '<style>text{font-family:Arial,sans-serif;fill:#111}.axis{stroke:#555;stroke-width:1}.grid{stroke:#bbb;stroke-width:1;stroke-dasharray:3 4}</style>',
             f'<text x="32" y="34" font-size="21" font-weight="bold">{esc(title)}</text>']
    if synthetic:
        parts.append(f'<text x="32" y="60" font-size="15" font-weight="bold">{esc(SYNTHETIC_BANNER)}</text>')
    return parts


def svg_end(parts: list[str], path: Path) -> None:
    path.write_text("\n".join([*parts, "</svg>", ""]), encoding="utf-8")


def line_chart(rows: list[dict], variant_by_participant: dict[str, str | None], path: Path, synthetic: bool) -> None:
    daily = defaultdict(lambda: [0, 0])
    for row in rows:
        variant = variant_by_participant.get(row["participant_id"])
        if variant not in ("frequency", "bkt_graph"):
            continue
        date = datetime.fromtimestamp(row["timestamp"] / 1000, timezone.utc).date().isoformat()
        cell = daily[(variant, date)]
        cell[0] += int(row["correct"])
        cell[1] += 1
    dates = sorted({date for _, date in daily})
    parts = svg_start("Частка правильних відповідей за днями", synthetic)
    x0, y0, chart_w, chart_h = 80, 110, 760, 300
    if not dates:
        parts.append('<text x="80" y="150" font-size="16">Немає допустимих спроб для графіка.</text>')
    else:
        for tick in range(6):
            y = y0 + chart_h * tick / 5
            parts += [f'<line class="grid" x1="{x0}" x2="{x0+chart_w}" y1="{y:.1f}" y2="{y:.1f}"/>',
                      f'<text x="42" y="{y+5:.1f}" font-size="12">{100-tick*20}%</text>']
        parts.append(f'<line class="axis" x1="{x0}" x2="{x0+chart_w}" y1="{y0+chart_h}" y2="{y0+chart_h}"/>')
        colors = {"frequency": "#111", "bkt_graph": "#555"}
        dashes = {"frequency": "", "bkt_graph": 'stroke-dasharray="8 5"'}
        for variant in colors:
            points = []
            for i, date in enumerate(dates):
                correct, n = daily[(variant, date)]
                if not n:
                    continue
                x = x0 + (chart_w * i / max(1, len(dates) - 1))
                y = y0 + chart_h * (1 - correct / n)
                points.append((x, y, n, date))
            if points:
                parts.append(f'<polyline fill="none" stroke="{colors[variant]}" stroke-width="3" {dashes[variant]} points="{" ".join(f"{x:.1f},{y:.1f}" for x,y,_,_ in points)}"/>')
                for x, y, n, _ in points:
                    parts.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4" fill="white" stroke="{colors[variant]}" stroke-width="2"><title>n={n}</title></circle>')
        step = max(1, len(dates) // 8)
        for i in range(0, len(dates), step):
            x = x0 + (chart_w * i / max(1, len(dates) - 1))
            parts.append(f'<text transform="translate({x:.1f},{y0+chart_h+25}) rotate(-35)" font-size="11">{esc(dates[i])}</text>')
        parts += ['<line x1="620" y1="95" x2="660" y2="95" stroke="#111" stroke-width="3"/>', '<text x="668" y="100" font-size="13">Частотний</text>', '<line x1="760" y1="95" x2="800" y2="95" stroke="#555" stroke-width="3" stroke-dasharray="8 5"/>', '<text x="808" y="100" font-size="13">BKT + граф</text>']
    svg_end(parts, path)


def bar_chart(errors: dict[str, int], labels: dict[str, str], path: Path, synthetic: bool) -> None:
    selected = sorted(errors.items(), key=lambda item: (-item[1], item[0]))[:10]
    parts = svg_start("Десятка тем із найбільшою кількістю помилок", synthetic, height=520)
    max_value = max((count for _, count in selected), default=1)
    for i, (topic, count) in enumerate(selected):
        y = 105 + i * 36
        width = int(520 * count / max_value)
        label = labels.get(topic, topic)
        parts += [f'<text x="28" y="{y+17}" font-size="13">{esc(label[:44])}</text>',
                  f'<rect x="380" y="{y}" width="{width}" height="22" fill="{("#222" if i % 2 == 0 else "#777")}" stroke="#111"/>',
                  f'<text x="{390+width}" y="{y+17}" font-size="13">{count}</text>']
    if not selected:
        parts.append('<text x="30" y="110" font-size="14">У допустимих спроб немає помилок.</text>')
    svg_end(parts, path)


def edge_chart(edges: list[dict], path: Path, synthetic: bool) -> None:
    rows = [row for row in edges if row.get("difference_high_minus_low") is not None]
    height = max(300, 100 + len(rows) * 34)
    parts = svg_start("Зв’язки-передумови: різниця точності", synthetic, height=height)
    left, center, scale, top = 260, 600, 280, 105
    parts.append(f'<line x1="{center}" x2="{center}" y1="75" y2="{height-55}" stroke="#555"/>')
    parts.append(f'<text x="{center-5}" y="65" text-anchor="middle" font-size="12">0</text>')
    if not rows:
        parts.append('<text x="80" y="135" font-size="16">Недостатньо даних для оцінювання зв’язків.</text>')
    for index, row in enumerate(rows):
        y = top + index * 34
        diff = row["difference_high_minus_low"]
        endpoint = center + scale * diff
        color = "#158f82" if diff >= 0 else "#c04a45"
        parts.append(f'<text x="{left-8}" y="{y+5}" text-anchor="end" font-size="12">{esc(row["prerequisite"])} → {esc(row["dependent"])}</text>')
        parts.append(f'<rect x="{min(center,endpoint):.1f}" y="{y-8}" width="{abs(endpoint-center):.1f}" height="16" fill="{color}"/>')
        ci = row.get("ci_95", {})
        if ci.get("low") is not None:
            x1, x2 = center + scale * ci["low"], center + scale * ci["high"]
            parts.append(f'<line x1="{x1:.1f}" x2="{x2:.1f}" y1="{y}" y2="{y}" stroke="#222" stroke-width="2"/>')
        parts.append(f'<text x="{center+scale+18}" y="{y+5}" font-size="11">{diff:.2f} [{row["status"]}]</text>')
    svg_end(parts, path)


def model_chart(model_eval: dict, path: Path, synthetic: bool) -> None:
    names = ["frequency", "bkt", "bkt_graph"]
    parts = svg_start("Імовірнісні метрики моделей із 95% ДІ", synthetic, height=450)
    left, width = 190, 640
    for tick in range(6):
        x = left + width * tick / 5
        parts += [f'<line class="grid" x1="{x:.1f}" x2="{x:.1f}" y1="100" y2="390"/>',
                  f'<text x="{x-9:.1f}" y="415" font-size="12">{tick/5:.1f}</text>']
    for i, name in enumerate(names):
        row = model_eval["variants"].get(name, {})
        for metric, shift, stroke in (("auc_roc", -5, "#111"), ("brier", 7, "#666")):
            value = row.get(metric)
            if value is None:
                continue
            lo, hi = percentile_ci(row, metric)
            y = 135 + i * 82 + shift
            x = left + width * value
            if lo is not None and hi is not None:
                x1, x2 = left + width * lo, left + width * hi
                parts.append(f'<line x1="{x1:.1f}" x2="{x2:.1f}" y1="{y}" y2="{y}" stroke="{stroke}" stroke-width="3"/>')
                parts += [f'<line x1="{x1:.1f}" x2="{x1:.1f}" y1="{y-5}" y2="{y+5}" stroke="{stroke}"/>', f'<line x1="{x2:.1f}" x2="{x2:.1f}" y1="{y-5}" y2="{y+5}" stroke="{stroke}"/>']
            parts.append(f'<circle cx="{x:.1f}" cy="{y}" r="5" fill="white" stroke="{stroke}" stroke-width="3"><title>{name} {metric}={value:.3f}</title></circle>')
        parts.append(f'<text x="28" y="{141+i*82}" font-size="14">{esc(name)}</text>')
    parts += ['<circle cx="640" cy="70" r="5" fill="white" stroke="#111" stroke-width="3"/>', '<text x="652" y="75" font-size="12">ROC-AUC</text>', '<circle cx="750" cy="70" r="5" fill="white" stroke="#666" stroke-width="3"/>', '<text x="762" y="75" font-size="12">Brier</text>', '<text x="190" y="438" font-size="12">Значення (шкала 0–1); інтервали bootstrap за учасниками</text>']
    svg_end(parts, path)


def trajectory_chart(rows: list[dict], content: dict, path: Path, synthetic: bool) -> dict:
    groups = defaultdict(list)
    for row in rows:
        groups[(row["participant_id"], row["topic"])].append(row)
    candidates = [(key, values) for key, values in groups.items() if len(values) >= 2]
    params = content["models"]["bkt"]
    if not candidates:
        svg_end(svg_start("Приклад траєкторії BKT", synthetic) + ['<text x="80" y="130">Недостатньо повторних спроб в одній темі.</text>'], path)
        return {"participant_id": None, "topic_id": None, "p": []}
    (participant, topic), values = sorted(candidates, key=lambda pair: (-len(pair[1]), pair[0]))[0]
    values.sort(key=lambda row: (row["timestamp"], row["id"]))
    p = params["p_init"]
    points = [p]
    for row in values:
        p = bkt_update(p, row["correct"], params)
        points.append(p)
    parts = svg_start("Приклад послідовного оновлення BKT", synthetic)
    x0, y0, chart_w, chart_h = 80, 105, 760, 300
    for tick in range(6):
        value = tick / 5
        y = y0 + chart_h * (1 - value)
        parts += [f'<line class="grid" x1="{x0}" x2="{x0+chart_w}" y1="{y:.1f}" y2="{y:.1f}"/>', f'<text x="38" y="{y+5:.1f}" font-size="12">{value:.1f}</text>']
    coords = [(x0 + chart_w * i / max(1, len(points)-1), y0 + chart_h * (1-value)) for i, value in enumerate(points)]
    parts.append(f'<polyline fill="none" stroke="#222" stroke-width="3" points="{" ".join(f"{x:.1f},{y:.1f}" for x,y in coords)}"/>')
    for i, (x, y) in enumerate(coords):
        parts.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4" fill="{"#222" if i == 0 else ("#111" if values[i-1]["correct"] else "white")}" stroke="#111" stroke-width="2"><title>{"Початкове p" if i == 0 else ("Правильно" if values[i-1]["correct"] else "Помилка")}: {points[i]:.3f}</title></circle>')
    parts += [f'<text x="80" y="460" font-size="13">Учасник {esc(participant)}, тема {esc(topic)}; коло заповнене — правильна відповідь, порожнє — помилка.</text>']
    svg_end(parts, path)
    return {"participant_id": participant, "topic_id": topic, "p": [round(value, 6) for value in points]}


def analyze_misconceptions(rows: list[dict], content: dict, seed: int = 1, repeats: int = 500) -> dict:
    """Summarize tagged wrong answers and compare repetition with random distractor choice."""
    questions = {q["id"]: q for subject in content["subjects"] for q in subject.get("questions", [])}
    catalog = {row["id"] for row in content.get("math_misconceptions", [])}
    wrong = [row for row in rows if not row.get("correct")]
    tagged = [row for row in wrong if row.get("misconception_id") in catalog]
    counts = Counter(row["misconception_id"] for row in tagged)
    by_skill = Counter()
    for row in tagged:
        question = questions.get(row.get("question"), {})
        skills = question.get("skills") or content.get("math_question_skills", {}).get(row.get("question"), [])
        for skill_id in skills:
            by_skill[(row["misconception_id"], skill_id)] += 1
    user_tag_counts = Counter((row["participant_id"], row["misconception_id"]) for row in tagged)
    observed_repeats = sum(count for count in user_tag_counts.values() if count >= 2)
    candidate_rows = []
    for row in tagged:
        question = questions.get(row.get("question"), {})
        tags = [tag for tag in question.get("choice_misconceptions", []) if tag in catalog]
        if tags:
            candidate_rows.append((row["participant_id"], tags))
    rng = random.Random(seed)
    randomized_repeats = []
    for _ in range(repeats):
        random_counts = Counter((participant, rng.choice(tags)) for participant, tags in candidate_rows)
        randomized_repeats.append(sum(count for count in random_counts.values() if count >= 2))
    return {"wrong_attempts": len(wrong), "tagged_wrong_attempts": len(tagged),
            "tagged_fraction": len(tagged) / len(wrong) if wrong else None,
            "counts_by_misconception": dict(counts),
            "counts_by_misconception_and_skill": {f"{mid}|{skill}": count for (mid, skill), count in by_skill.items()},
            "repeat_attempts_same_participant_misconception": observed_repeats,
            "random_distractor_repeat_attempts_mean": sum(randomized_repeats) / len(randomized_repeats) if randomized_repeats else None,
            "randomization_replicates": repeats if candidate_rows else 0}


def analyze_prerequisite_edges(rows: list[dict], content: dict, seed: int = 1,
                               bootstrap_iterations: int = 1000, min_per_level: int = 20) -> list[dict]:
    """Describe topic-edge associations using parent BKT state before child answers."""
    topics = {topic["id"]: topic for subject in content["subjects"] for topic in subject.get("topics", [])}
    edges = [(parent, child) for child, topic in topics.items() for parent in topic.get("requires", []) if parent in topics]
    states: dict[str, dict[str, float]] = defaultdict(dict)
    observations: dict[tuple[str, str], dict[str, dict[str, list[int]]]] = defaultdict(
        lambda: defaultdict(lambda: {"low": [], "high": []}))
    grouped: dict[str, list[dict]] = defaultdict(list)
    for row in rows:
        if row.get("topic") in topics:
            grouped[row["participant_id"]].append(row)
    params = content["models"]["bkt"]
    for participant, events in grouped.items():
        events.sort(key=lambda row: (row["timestamp"], row["id"]))
        state = states[participant]
        for event in events:
            child = event["topic"]
            for parent, edge_child in edges:
                if edge_child != child:
                    continue
                prior = state.get(parent, params["p_init"])
                level = "low" if prior <= 0.25 else "high" if prior >= 0.75 else None
                if level:
                    observations[(parent, child)][participant][level].append(int(bool(event["correct"])))
            prior = state.get(child, params["p_init"])
            state[child] = bkt_update(prior, bool(event["correct"]), params)

    rng = random.Random(seed)
    results = []
    for parent, child in edges:
        per_user = observations[(parent, child)]
        low_users = {p: data["low"] for p, data in per_user.items() if data["low"]}
        high_users = {p: data["high"] for p, data in per_user.items() if data["high"]}
        low_values = [y for values in low_users.values() for y in values]
        high_values = [y for values in high_users.values() for y in values]
        enough = (len(low_values) >= min_per_level and len(high_values) >= min_per_level
                  and len(low_users) >= 5 and len(high_users) >= 5)
        low_rate = sum(low_values) / len(low_values) if low_values else None
        high_rate = sum(high_values) / len(high_values) if high_values else None
        diff = high_rate - low_rate if enough else None
        samples = []
        if enough:
            low_ids, high_ids = sorted(low_users), sorted(high_users)
            for _ in range(bootstrap_iterations):
                low_sample = [rng.choice(low_ids) for _ in low_ids]
                high_sample = [rng.choice(high_ids) for _ in high_ids]
                low_y = [y for pid in low_sample for y in low_users[pid]]
                high_y = [y for pid in high_sample for y in high_users[pid]]
                samples.append(sum(high_y) / len(high_y) - sum(low_y) / len(low_y))
        ci = {"low": None, "high": None}
        status = "недостатньо даних"
        if samples:
            samples.sort()
            ci = {"low": samples[int(0.025 * (len(samples)-1))], "high": samples[int(0.975 * (len(samples)-1))]}
            status = "підтверджується даними" if ci["low"] > 0 else "не підтверджується"
        results.append({"prerequisite": parent, "dependent": child, "low_n": len(low_values),
                        "high_n": len(high_values), "low_participants": len(low_users),
                        "high_participants": len(high_users), "accuracy_low": low_rate,
                        "accuracy_high": high_rate, "difference_high_minus_low": diff,
                        "ci_95": ci, "status": status,
                        "interpretation": "асоціація, не доказ причинності"})
    return results


def analyze(input_dir: Path, out_dir: Path, seed: int = 1, min_attempts: int = 20) -> dict:
    if min_attempts < 1:
        raise ValueError("--min-attempts має бути не меншим за 1")
    input_dir = input_dir.expanduser().resolve()
    if not input_dir.is_dir():
        raise ValueError(f"Каталог з файлами не знайдено: {input_dir}")
    raw_count = 0
    integrity_errors: list[str] = []
    export_codes: dict[str, Path] = {}
    for path in input_dir.iterdir():
        if path.suffix.lower() == ".csv":
            try:
                parsed = read_csv(path)
                raw_count += len(parsed)
                if not parsed:
                    integrity_errors.append(f"Порожній CSV: {path.name}")
            except (ValueError, KeyError) as exc:
                integrity_errors.append(f"Некоректний CSV {path.name}: {exc}")
        elif path.name.startswith("vektor-pilot-") and path.suffix.lower() == ".json":
            try:
                payload = json.loads(path.read_text(encoding="utf-8"))
                code = str(payload.get("participantId", ""))
                if payload.get("format") != "vektor-pilot" or payload.get("version") != 1:
                    integrity_errors.append(f"Непідтримуваний формат або версія: {path.name}")
                export_key = code.upper()
                if not code or export_key in export_codes:
                    integrity_errors.append(f"Дубльований або порожній код учасника: {path.name}")
                else:
                    export_codes[export_key] = path
                attempts = payload.get("attempts")
                if not isinstance(attempts, list) or not attempts:
                    integrity_errors.append(f"Порожній експорт: {path.name}")
                elif any(row.get("participantId", code) != code for row in attempts if isinstance(row, dict)):
                    integrity_errors.append(f"Код у спробі не збігається з export: {path.name}")
                raw_count += len(read_pilot_json(path)[0])
            except (ValueError, KeyError, TypeError, json.JSONDecodeError) as exc:
                integrity_errors.append(f"Некоректний JSON {path.name}: {exc}")
    if integrity_errors:
        raise ValueError("Перевірка цілісності пілоту не пройдена:\n- " + "\n- ".join(integrity_errors))
    rows, events = read_input_dir(input_dir)
    synthetic_flags = [str(row.get("content_version", "")).lower() == "synthetic" or row["participant_id"].startswith("synthetic-") for row in rows]
    if any(synthetic_flags) and not all(synthetic_flags):
        raise ValueError("У вхідній папці змішані синтетичні та реальні спроби. Розділи їх перед аналізом.")
    synthetic = bool(synthetic_flags) and all(synthetic_flags)
    ids_seen: dict[str, set[str]] = defaultdict(set)
    for row in rows:
        ids_seen[row["participant_id"]].add(row.get("assigned_variant") or "unknown")
    conflicts = [participant for participant, variants in ids_seen.items() if len(variants) > 1 and "unknown" not in variants]
    if conflicts:
        raise ValueError(f"Для одного коду знайдено кілька призначених варіантів: {', '.join(sorted(conflicts))}")
    after_dedup = len(rows)
    allowed = [row for row in rows if row.get("mode") in ALLOWED_MODES]
    counts = Counter(row["participant_id"] for row in allowed)
    excluded = {participant for participant, count in counts.items() if count < min_attempts}
    retained = [row for row in allowed if row["participant_id"] not in excluded]
    retained_ids = {row["participant_id"] for row in retained}
    retained_events = [event for event in events if (event.get("participantId") or event.get("participant_id")) in retained_ids]
    content = load_content()
    variant_by_participant = {}
    for row in retained:
        variant = row.get("assigned_variant")
        if variant is None and synthetic and row["participant_id"].startswith("synthetic-"):
            suffix = row["participant_id"].rsplit("-", 1)[-1]
            if suffix.isdigit():
                variant = "frequency" if int(suffix) % 2 else "bkt_graph"
        variant_by_participant.setdefault(row["participant_id"], variant)
    participant_counts = Counter(row["participant_id"] for row in retained)
    participants_by_variant = Counter(variant_by_participant.get(p) or "не визначено" for p in participant_counts)
    subject_names = {subject["id"]: subject["title"] for subject in content["subjects"]}
    topic_names = {topic["id"]: topic["title"] for subject in content["subjects"] for topic in subject["topics"]}
    error_names = {error["id"]: error["title"] for error in content.get("error_types", [])}
    subjects = {}
    for subject_id in subject_names:
        subset = [row for row in retained if row["subject"] == subject_id]
        subjects[subject_id] = {"title": subject_names[subject_id], "attempts": len(subset), "correct": sum(row["correct"] for row in subset), "accuracy": sum(row["correct"] for row in subset) / len(subset) if subset else None}
    topics = {}
    for topic_id, name in topic_names.items():
        subset = [row for row in retained if row["topic"] == topic_id]
        if subset:
            topics[topic_id] = {"title": name, "attempts": len(subset), "errors": sum(not row["correct"] for row in subset), "accuracy": sum(row["correct"] for row in subset) / len(subset)}
    errors = Counter(row.get("error_type_id") for row in retained if not row["correct"] and row.get("error_type_id"))
    counts_by_participant = list(participant_counts.values())
    seconds = [float(row["seconds"]) for row in retained if row.get("seconds") is not None and math.isfinite(float(row["seconds"])) and float(row["seconds"]) >= 0]
    active_days = {}
    for participant in participant_counts:
        active_days[participant] = len({datetime.fromtimestamp(row["timestamp"] / 1000, timezone.utc).date().isoformat() for row in retained if row["participant_id"] == participant})
    model_eval = evaluate(retained, content, seed=seed, pilot_events=retained_events)
    parameter_fit = compare_fitted_bkt(retained, content, seed=seed)
    misconception_analysis = analyze_misconceptions(retained, content, seed=seed)
    edge_analysis = analyze_prerequisite_edges(retained, content, seed=seed)
    errors_by_topic = {topic: value["errors"] for topic, value in topics.items()}
    output = out_dir.expanduser().resolve()
    output.mkdir(parents=True, exist_ok=True)
    line_chart(retained, variant_by_participant, output / "accuracy_by_day.svg", synthetic)
    bar_chart(errors_by_topic, topic_names, output / "top_errors.svg", synthetic)
    model_chart(model_eval, output / "model_metrics.svg", synthetic)
    trajectory = trajectory_chart(retained, content, output / "bkt_trajectory.svg", synthetic)
    edge_chart(edge_analysis, output / "prerequisite_edges.svg", synthetic)
    stages = [
        {"stage": "Усі рядки у файлах", "n": raw_count},
        {"stage": "Після дедуплікації", "n": after_dedup},
        {"stage": "Допустимі режими практики", "n": len(allowed)},
        {"stage": f"Спроби після виключення учасників із < {min_attempts} спробами", "n": len(retained)},
    ]
    warnings = []
    if len(participant_counts) < 5:
        warnings.append("Недостатньо даних: для порівняння учасників потрібно щонайменше 5 кодів.")
    if synthetic:
        warnings.append("Це синтетичні дані для перевірки аналітичного стенда; не включати їх у результати дослідження.")
    if len(participant_counts) < 10:
        warnings.append(f"Мала кількість учасників (n={len(participant_counts)}); висновки мають бути лише описовими.")
    for variant, n in participants_by_variant.items():
        if variant != "не визначено" and n < 5:
            warnings.append(f"У варіанті {variant} лише {n} учасників; статистичної потужності недостатньо.")
    if not retained_events:
        warnings.append("Немає подій показу рекомендацій; проспективні показники не обчислюються.")
    if not any(variant in {"frequency", "bkt_graph"} for variant in variant_by_participant.values()):
        warnings.append("Не знайдено призначених кодів/варіантів; денний графік порівняння груп не має даних.")
    summary = {
        "synthetic": synthetic, "banner": SYNTHETIC_BANNER if synthetic else None,
        "seed": seed, "minimum_attempts_per_participant": min_attempts,
        "cleaning": {"stages": stages, "excluded_low_attempt_participants": sorted(excluded), "excluded_modes": len(rows) - len(allowed)},
        "participants": {"total": len(participant_counts), "by_assigned_variant": dict(participants_by_variant),
                         "attempts_per_participant": {"median": statistics.median(counts_by_participant) if counts_by_participant else None,
                                                      "min": min(counts_by_participant) if counts_by_participant else None,
                                                      "max": max(counts_by_participant) if counts_by_participant else None},
                         "active_days": active_days},
        "attempts": {"total": len(retained), "by_subject": subjects, "by_topic": topics,
                     "error_types": {key: {"title": error_names.get(key, key), "count": value} for key, value in errors.items()},
                     "median_seconds": statistics.median(seconds) if seconds else None},
        "offline_model_evaluation": model_eval, "bkt_parameter_fit": parameter_fit,
        "misconception_analysis": misconception_analysis,
        "prerequisite_edge_analysis": edge_analysis,
        "bkt_trajectory": trajectory, "warnings": warnings,
        "plots": ["accuracy_by_day.svg", "top_errors.svg", "model_metrics.svg", "bkt_trajectory.svg", "prerequisite_edges.svg"],
    }
    (output / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    write_report(summary, output / "report.md")
    return summary


def fmt(value: object) -> str:
    return "н/д" if value is None else f"{float(value):.4f}" if isinstance(value, (float, int)) else str(value)


def write_report(summary: dict, path: Path) -> None:
    lines = []
    if summary["synthetic"]:
        lines += [f"> **{SYNTHETIC_BANNER}**", "> Цей звіт створений лише для перевірки скриптів; не використовувати як емпіричний результат.", ""]
    lines += ["# Описова аналітика пілотного дослідження", "", "## Очищення даних", "", "Поріг включення: щонайменше **{} допустимих спроб на учасника**.".format(summary["minimum_attempts_per_participant"]), "", "| Крок | Кількість рядків/спроб |", "|---|---:|"]
    lines.extend(f"| {stage['stage']} | {stage['n']} |" for stage in summary["cleaning"]["stages"])
    counts = summary["participants"]["attempts_per_participant"]
    lines += ["", f"Вилучені через малу кількість спроб: {len(summary['cleaning']['excluded_low_attempt_participants'])} учасників; вилучені режими: {summary['cleaning']['excluded_modes']} спроб.", "", "## Учасники та активність", "", f"Учасників після очищення: **{summary['participants']['total']}**. За варіантами: {summary['participants']['by_assigned_variant']}.", "", f"Спроб на учасника: медіана {fmt(counts['median'])}, межі {fmt(counts['min'])}–{fmt(counts['max'])}. Медіанний час відповіді: {fmt(summary['attempts']['median_seconds'])} с.", "", "| Код | Активних днів |", "|---|---:|"]
    lines.extend(f"| {participant} | {days} |" for participant, days in sorted(summary["participants"]["active_days"].items()))
    lines += ["", "## Результати за предметами", "", "| Предмет | Спроб | Правильно | Частка правильних |", "|---|---:|---:|---:|"]
    for row in summary["attempts"]["by_subject"].values():
        lines.append(f"| {row['title']} | {row['attempts']} | {row['correct']} | {fmt(row['accuracy'])} |")
    lines += ["", "## Результати за темами", "", "| Тема | Спроб | Помилок | Частка правильних |", "|---|---:|---:|---:|"]
    for row in summary["attempts"]["by_topic"].values():
        lines.append(f"| {row['title']} | {row['attempts']} | {row['errors']} | {fmt(row['accuracy'])} |")
    lines += ["", "## Типи помилок", "", "| Тип | Кількість |", "|---|---:|"]
    lines.extend(f"| {row['title']} (`{key}`) | {row['count']} |" for key, row in summary["attempts"]["error_types"].items())
    lines += ["", "## Офлайн-порівняння моделей", "", "| Варіант | AUC-ROC (95% ДІ) | RMSE | Brier (95% ДІ) | hit@3 (95% ДІ) |", "|---|---:|---:|---:|---:|"]
    for name, row in summary["offline_model_evaluation"]["variants"].items():
        ci_hit = row.get("ci_95", {}).get("hit_at_3", {})
        ci_auc = row.get("ci_95", {}).get("auc_roc", {})
        ci_brier = row.get("ci_95", {}).get("brier", {})
        ci_text = lambda ci, value: "н/д" if value is None else "мало учасників" if ci.get("low") is None else f"[{ci['low']:.3f}; {ci['high']:.3f}]"
        lines.append(f"| {name} | {fmt(row.get('auc_roc'))} {ci_text(ci_auc, row.get('auc_roc'))} | {fmt(row.get('rmse'))} | {fmt(row.get('brier'))} {ci_text(ci_brier, row.get('brier'))} | {fmt(row.get('hit_at_3'))} {ci_text(ci_hit, row.get('hit_at_3'))} |")
    lines += ["", "### Нижні орієнтири (не кандидати)", "", "| Орієнтир | hit@3 (95% ДІ) | n помилок |", "|---|---:|---:|"]
    for name, row in summary["offline_model_evaluation"].get("baselines", {}).items():
        lines.append(f"| {name} | {fmt(row.get('hit_at_3'))} {ci_text(row.get('ci_95', {}), row.get('hit_at_3'))} | {row.get('n_errors', 0)} |")
    if summary["offline_model_evaluation"].get("prospective"):
        lines += ["", "### Події після показу рекомендацій", "", "| Варіант | Показані теми | Практика за 24 год | Правильна відповідь за 7 днів |", "|---|---:|---:|---:|"]
        for variant, row in summary["offline_model_evaluation"]["prospective"].items():
            lines.append(f"| {variant} | {row['shown_topics']} | {fmt(row['practice_rate_24h'])} | {fmt(row['correct_rate_7d'])} |")
    fit = summary.get("bkt_parameter_fit", {})
    if fit:
        lines += ["", "## Підгонка параметрів BKT", "", f"Параметри спільні в межах предмета; сітковий coordinate search із кроком 0.05 навчається лише на хронологічному префіксі ({fit.get('training_fraction', 0.7):.0%}). За менш ніж {fit.get('minimum_training_attempts_per_subject', 300)} спроб предмет позначається як «недостатньо даних». Оцінювання — на пізнішому суфіксі.", "", "| Предмет | Статус | Навчальні спроби | p_init | slip | guess | learn |", "|---|---|---:|---:|---:|---:|---:|---:|"]
        for subject, row in fit.get("fitted_parameters_by_subject", {}).items():
            values = row.get("parameters") or {}
            lines.append(f"| {subject} | {row['status']} | {row['n_train']} | {fmt(values.get('p_init'))} | {fmt(values.get('slip'))} | {fmt(values.get('guess'))} | {fmt(values.get('learn'))} |")
        lines += ["", "| Параметри прогнозу | Тестові спроби | ROC-AUC (95% ДІ) | RMSE | Brier (95% ДІ) |", "|---|---:|---:|---:|---:|"]
        for name, row in fit.get("test_metrics", {}).items():
            auc_ci = row.get("ci_95", {}).get("auc_roc", {})
            brier_ci = row.get("ci_95", {}).get("brier", {})
            lines.append(f"| {name} | {row.get('n', 0)} | {fmt(row.get('auc_roc'))} {ci_text(auc_ci, row.get('auc_roc'))} | {fmt(row.get('rmse'))} | {fmt(row.get('brier'))} {ci_text(brier_ci, row.get('brier'))} |")
        lines += ["", "### Порівняння п’яти моделей прогнозу", "", "| Модель | n | Log-loss | Brier | RMSE | ROC-AUC |", "|---|---:|---:|---:|---:|---:|"]
        for name, row in fit.get("test_metrics", {}).items():
            lines.append(f"| {name} | {row.get('n', 0)} | {fmt(row.get('log_loss'))} | {fmt(row.get('brier'))} | {fmt(row.get('rmse'))} | {fmt(row.get('auc_roc'))} |")
        lines += ["", "### Парні різниці проти ручних параметрів (модель − assumed)", "", "Від’ємне значення означає меншу прогнозну помилку; для менш ніж п’яти учасників оцінку переваги не наводимо.", "", "| Модель | Δ Brier | 95% ДІ Δ Brier | 95% ДІ Δ log-loss | Примітка |", "|---|---:|---:|---:|---|"]
        for name, row in fit.get("pairwise_differences", {}).items():
            brier_ci, loss_ci = row.get("brier_ci95", {}), row.get("log_loss_ci95", {})
            ci = lambda value: "недостатньо учасників" if value.get("low") is None else f"[{value['low']:.4f}; {value['high']:.4f}]"
            lines.append(f"| {name} | {fmt(row.get('brier'))} | {ci(brier_ci)} | {ci(loss_ci)} | {row.get('note', '')} |")
        lines += ["", "### Калібрування за десятьма біноми", "", "| Модель | Бін | Діапазон прогнозу | n | Середній прогноз | Фактична точність |", "|---|---:|---|---:|---:|---:|"]
        for name, row in fit.get("test_metrics", {}).items():
            for bin_row in row.get("calibration_10_bins", []):
                closing = "]" if bin_row["bin"] == 9 else ")"
                lines.append(f"| {name} | {bin_row['bin'] + 1} | [{bin_row['low']:.1f}; {bin_row['high']:.1f}{closing} | {bin_row['n']} | {fmt(bin_row.get('mean_predicted'))} | {fmt(bin_row.get('observed_accuracy'))} |")
    micro = summary.get("misconception_analysis", {})
    if micro:
        lines += ["", "## Аналіз типових хибних уявлень", "",
                  f"Відомі мітки є у {micro.get('tagged_wrong_attempts', 0)} з {micro.get('wrong_attempts', 0)} помилкових спроб ({fmt(micro.get('tagged_fraction'))}). Повторні спроби з тією самою міткою в того самого псевдоніма учасника: {micro.get('repeat_attempts_same_participant_misconception', 0)}; випадкове призначення одного з дистракторних тегів дає в середньому {fmt(micro.get('random_distractor_repeat_attempts_mean'))} повторних спроб ({micro.get('randomization_replicates', 0)} симуляцій). Це описовий контроль частот, не діагноз учня.",
                  "", "| Типове хибне уявлення | Кількість позначених помилок |", "|---|---:|"]
        for misconception_id, count in sorted(micro.get("counts_by_misconception", {}).items(), key=lambda row: (-row[1], row[0]))[:20]:
            lines.append(f"| {misconception_id} | {count} |")
    edge_rows = summary.get("prerequisite_edge_analysis", [])
    if edge_rows:
        lines += ["", "## Перевірка зв’язків між темами", "",
                  "Порівнюється точність на завданнях теми-нащадка, коли попередня BKT-оцінка теми-передумови була ≤0.25 або ≥0.75. Bootstrap виконується за учасниками окремо в кожній групі; асоціація не доводить причинності.",
                  "", "| Передумова → тема | n низького / високого p | Точність низько / високо | Різниця (95% ДІ) | Статус |", "|---|---:|---:|---:|---|"]
        for row in edge_rows:
            ci = row["ci_95"]
            diff = "н/д" if row["difference_high_minus_low"] is None else f"{row['difference_high_minus_low']:.3f} [{ci['low']:.3f}; {ci['high']:.3f}]"
            lines.append(f"| {row['prerequisite']} → {row['dependent']} | {row['low_n']} / {row['high_n']} | {fmt(row['accuracy_low'])} / {fmt(row['accuracy_high'])} | {diff} | {row['status']} |")
    lines += ["", "## Графіки", "", "- [Частка правильних відповідей за днями](accuracy_by_day.svg)", "- [Десятка тем за кількістю помилок](top_errors.svg)", "- [ROC-AUC і Brier з інтервалами](model_metrics.svg)", "- [Приклад траєкторії BKT](bkt_trajectory.svg)", "- [Різниця точності на ребрах графа](prerequisite_edges.svg)", "", "## Обмеження", ""]
    lines.extend(f"- {warning}" for warning in summary["warnings"])
    lines += ["- Історичні офлайн-порівняння не доводять причинного ефекту алгоритму; учасники раніше бачили рекомендації іншої версії.", "- Параметри, оцінені на тренувальних даних, є описовими й не перезаписують припущення вмісту; за малого n лишається статус «недостатньо даних».", "- Контент і типи помилок залишаються чернетками до перевірки предметними вчителями.", "- Фіксований план не видає ймовірності відповіді, тому для нього ROC-AUC, RMSE і Brier не визначаються."]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input-dir', required=True, type=Path)
    parser.add_argument('--out-dir', required=True, type=Path)
    parser.add_argument('--seed', type=int, default=1)
    parser.add_argument('--min-attempts', type=int, default=20)
    args = parser.parse_args()
    summary = analyze(args.input_dir, args.out_dir, args.seed, args.min_attempts)
    print(f"Звіт створено: {args.out_dir.resolve()} · учасників {summary['participants']['total']} · спроб {summary['attempts']['total']}")
    if summary['synthetic']:
        print(SYNTHETIC_BANNER)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
