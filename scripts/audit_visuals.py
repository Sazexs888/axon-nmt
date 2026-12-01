#!/usr/bin/env python3
"""Check learner-facing question figures for references, valid SVG and text alternatives."""
from __future__ import annotations

import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NEEDS_FIGURE = re.compile(
    r"(?:на|див\.?)\s*рисунк\w*|(?:на|за)\s+схем\w*|(?:на|за)\s+карт(?:і|ою|у)\b|"
    r"(?:на|за)\s+діаграм\w*|у таблиці|за таблицею|зображен\w* на рисунку", re.I
)
# Course figures use a local <style> element for theme variables; it has no
# external resource or script and is accepted by the passive SVG sanitizer.
ALLOWED_TAGS = {"svg", "g", "path", "rect", "line", "polyline", "circle", "ellipse", "text", "title", "desc", "polygon", "style"}


def question_rows(path: Path):
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    rows = []
    def visit(node):
        if isinstance(node, dict):
            if isinstance(node.get("id"), str) and isinstance(node.get("prompt"), str) and "answer" in node:
                rows.append(node)
            for value in node.values(): visit(value)
        elif isinstance(node, list):
            for value in node: visit(value)
    visit(data)
    return rows


def validate_svg(markup: str, label: str) -> list[str]:
    problems = []
    try:
        root = ET.fromstring(markup)
    except ET.ParseError as exc:
        return [f"{label}: SVG не розбирається ({exc})"]
    if root.tag.split("}")[-1] != "svg":
        return [f"{label}: кореневий елемент не svg"]
    if not root.get("viewBox"):
        problems.append(f"{label}: немає viewBox для адаптивного масштабу")
    name = root.get("aria-label", "").strip() or any(
        child.tag.split("}")[-1] == "title" and (child.text or "").strip() for child in root
    )
    if not name:
        problems.append(f"{label}: немає доступної назви (aria-label або title)")
    for element in root.iter():
        tag = element.tag.split("}")[-1]
        if tag not in ALLOWED_TAGS:
            problems.append(f"{label}: недозволений SVG-елемент {tag}")
            break
        for key, value in element.attrib.items():
            key = key.split("}")[-1]
            if key.lower().startswith("on") or re.search(r"url\s*\(|javascript:", value, re.I):
                problems.append(f"{label}: активний або зовнішній SVG-вміст у {key}")
                break
    return problems


def audit(root: Path = ROOT) -> tuple[list[str], int, int]:
    problems: list[str] = []
    seen: set[str] = set()
    question_count = figure_count = 0
    paths = [root / "data/seed_content.json", root / "data/generated/math_items.json"]
    paths += sorted((root / "data/official").rglob("*.json"))
    stimuli: dict[str, dict] = {}
    seed = json.loads((root / "data/seed_content.json").read_text(encoding="utf-8"))
    stimuli = {item.get("id"): item for item in seed.get("stimuli", [])}
    for path in paths:
        if not path.is_file() or path.name == "index.json":
            continue
        for q in question_rows(path):
            qid = q["id"]
            if qid in seen: continue
            seen.add(qid); question_count += 1
            stimulus = stimuli.get(q.get("stimulus_id"), {})
            svg = q.get("illustration_svg") or stimulus.get("illustration_svg")
            choices = q.get("choice_svg") or []
            prompt_needs_figure = bool(NEEDS_FIGURE.search(q["prompt"]))
            if prompt_needs_figure and not (svg or any(isinstance(item, str) and item for item in choices)):
                problems.append(f"{qid}: умова посилається на рисунок/схему/графік/таблицю, але зображення немає")
            if svg:
                figure_count += 1
                if not q.get("illustration_alt") and not stimulus.get("illustration_alt"):
                    problems.append(f"{qid}: для рисунка немає текстового опису illustration_alt")
                problems.extend(validate_svg(svg, qid))
            if choices:
                for index, markup in enumerate(choices):
                    if not markup: continue
                    figure_count += 1
                    problems.extend(validate_svg(markup, f"{qid}/choice-{index+1}"))
    # Course SVG files are also learner-facing visuals and need accessible names.
    for path in sorted((root / "data/course").rglob("*.svg")):
        figure_count += 1
        problems.extend(validate_svg(path.read_text(encoding="utf-8"), str(path.relative_to(root))))
    return problems, question_count, figure_count


def main() -> int:
    problems, questions, figures = audit()
    print(f"Visual audit: {questions} питань, {figures} SVG-зображень")
    if problems:
        print("VISUAL AUDIT FAIL:\n- " + "\n- ".join(problems[:80]))
        print(f"Проблем усього: {len(problems)}")
        return 1
    print("VISUAL AUDIT OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
