#!/usr/bin/env python3
"""Wrap clearly mathematical fragments in delimited LaTeX, preserving answer keys."""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FILES = [ROOT / "data/templates/math_templates.json", ROOT / "data/seed_content.json", ROOT / "data/generated/math_items.json", ROOT / "data/official/math/nmt-2026-demo.json", ROOT / "data/official/math/nmt-2025-lrc-math-2.json"]

_PLACEHOLDER = r"\{[A-Za-z][A-Za-z0-9_]*\}"
_ATOM = rf"(?:{_PLACEHOLDER}|\([^()$]+\)|\d+\{{,\}}\d+|[0-9]*[A-Za-zπ][A-Za-z0-9π{{}}^_().]*|\d+(?:[.,]\d+)?|∞)"
FORMULA = re.compile(
    rf"(?<![\w$]){_ATOM}(?:\s*(?:[+−-]|=|≤|≥|<|>|×|·|/|\\cdot|\\times)\s*{_ATOM})+"
    r"(?![\w$])"
)
FRACTION = re.compile(rf"({_ATOM})\s*/\s*({_ATOM})")


def convert(text: str) -> str:
    # Existing display fractions are already valid LaTeX.  Protect them from
    # the generic slash heuristic, which otherwise sees the braces as atoms
    # and turns ``\dfrac{a}{b}`` into the invalid ``\dfraca{b}``.
    protected: list[str] = []
    def protect(match: re.Match[str]) -> str:
        protected.append(match.group(0))
        return f"__VEKTOR_FRACTION_{len(protected) - 1}__"
    text = re.sub(r"\\dfrac\{[^{}$]+\}\{[^{}$]+\}", protect, text)
    # Existing delimiters are opaque: never wrap math inside math again.
    text = re.sub(r"\${3,}", "$$", text)
    parts = re.split(r"(\$\$[\s\S]*?\$\$|\$[^$\n]*\$)", text)
    for index in range(len(parts)):
        if index % 2:
            # Fractions in already delimited formulas also need proper layout.
            parts[index] = FRACTION.sub(lambda m: rf"\dfrac{{{m.group(1)}}}{{{m.group(2)}}}", parts[index])
            continue
        plain = parts[index]
        plain = re.sub(r"(?<!\$)(\{[A-Za-z][A-Za-z0-9_]*\}%)(?!\$)", r"$\1$", plain)
        plain = re.sub(r"([A-Za-zπ]|\d+)²", r"$\1^2$", plain)
        plain = re.sub(r"([A-Za-zπ]|\d+)³", r"$\1^3$", plain)
        plain = re.sub(r"√\s*([A-Za-z0-9]+)", r"$\\sqrt{\1}$", plain)
        plain = re.sub(r"([A-Za-z])\^([0-9]+)", r"$\1^\2$", plain)
        def wrap_formula(match: re.Match[str]) -> str:
            expression = match.group(0).replace("−", "-")
            expression = FRACTION.sub(lambda item: rf"\dfrac{{{item.group(1)}}}{{{item.group(2)}}}", expression)
            return f"${expression}$"
        parts[index] = FORMULA.sub(wrap_formula, plain)
    result = "".join(parts)
    for index, value in enumerate(protected):
        result = result.replace(f"__VEKTOR_FRACTION_{index}__", value)
    return result


TEXT_FIELDS = {"prompt", "choices", "hint", "explanation", "error", "steps", "answer", "front", "back",
               "title", "description_uk", "remediation_uk", "example_uk", "mistake", "why", "summary",
               "common_errors", "explain_from_zero", "full_explanation", "stem_uk", "explanation_uk",
               "hint_uk", "note_uk", "time_tip"}


def visit(value, parent_key: str = ""):
    changed = []
    if isinstance(value, dict):
        for key, item in value.items():
            if key in TEXT_FIELDS and isinstance(item, str):
                new = convert(item)
                if new != item:
                    changed.append((item, new)); value[key] = new
            elif key in TEXT_FIELDS and isinstance(item, list):
                for index, text in enumerate(item):
                    if isinstance(text, str):
                        new = convert(text)
                        if new != text:
                            changed.append((text, new)); item[index] = new
                    else:
                        changed.extend(visit(text, key))
            else:
                changed.extend(visit(item, key))
    elif isinstance(value, list):
        for item in value:
            if not isinstance(item, str):
                changed.extend(visit(item, parent_key))
    return changed


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true", help="show proposed edits without writing")
    args = parser.parse_args()
    total = 0
    for path in FILES:
        original = json.loads(path.read_text(encoding="utf-8"))
        data = json.loads(json.dumps(original, ensure_ascii=False))
        if path.name == "seed_content.json":
            for subject in data["subjects"]:
                if subject["id"] == "math":
                    changes = []
                    frozen_demo = {"m1", "m2"}
                    for question in subject["questions"]:
                        if question["id"] not in frozen_demo:
                            changes.extend(visit(question))
                    for topic in subject["topics"]:
                        changes.extend(visit(topic))
                    break
        elif path.name == "math_templates.json":
            changes = visit(data)
        elif path.name == "math_items.json":
            changes = visit(data["questions"])
            changes.extend(visit(data.get("misconceptions", [])))
        else:
            changes = visit(data["questions"])
        total += len(changes)
        print(f"{path.relative_to(ROOT)}: {len(changes)} рядків")
        for old, new in changes[:12]:
            print(f"  було: {old}\n  стане: {new}")
        if not args.dry_run and changes:
            path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Усього змінених рядків: {total}" + (" (dry-run)" if args.dry_run else ""))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
