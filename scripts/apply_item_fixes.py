#!/usr/bin/env python3
"""Apply hand-reviewed item fixes (task 67) to the learner-visible banks without reformatting them.

Fixes live in ``data/qa/item_fixes_67*.json`` as a list of
``{"id": <question id>, "set": {<dotted path>: <new value>, …}, "why": <reason>}``.
A dotted path addresses nested keys and list indexes, e.g. ``explanation.wrong_options`` or ``choices.2``.

Each bank file is rewritten with the exact serialisation it already had (indent / separators / trailing newline);
the script refuses a file whose original bytes it cannot reproduce. Running it twice changes nothing.

    py scripts/apply_item_fixes.py           # apply
    py scripts/apply_item_fixes.py --check   # exit 1 if some fix is not applied yet
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIXES = sorted((ROOT / "data" / "qa").glob("item_fixes_67*.json"))
BANKS = sorted(
    list((ROOT / "data" / "generated" / "gemini").rglob("*.json"))
    + list((ROOT / "data" / "generated" / "vektor1").glob("*.json"))
    + list((ROOT / "data" / "generated").glob("gemini_bank*.json"))
)
PROTECTED = {"m1", "m2", "e1", "e2", "u1", "u2", "h1", "h2"}  # demo baseline (AGENTS.md §5)
FORBIDDEN_KEYS = {"reviewed_at"}
STYLES = [
    {"indent": 2},
    {"separators": (",", ":")},
    {"indent": 1},
]


def detect_style(raw: str, data) -> tuple[dict, bool, str] | None:
    for style in STYLES:
        for ascii_ in (False, True):
            text = json.dumps(data, ensure_ascii=ascii_, **style)
            for tail in ("\n", ""):
                if text + tail == raw:
                    return style, ascii_, tail
    return None


def dump(data, style: tuple[dict, bool, str]) -> str:
    kwargs, ascii_, tail = style
    return json.dumps(data, ensure_ascii=ascii_, **kwargs) + tail


def find_questions(node, qid: str):
    if isinstance(node, dict):
        if node.get("id") == qid and ("prompt" in node or "type" in node):
            yield node
        for value in node.values():
            yield from find_questions(value, qid)
    elif isinstance(node, list):
        for value in node:
            yield from find_questions(value, qid)


def get_parent(node, path: str):
    parts = path.split(".")
    for part in parts[:-1]:
        node = node[int(part)] if isinstance(node, list) else node[part]
    last = parts[-1]
    return node, (int(last) if isinstance(node, list) else last)


def load_fixes() -> list[dict]:
    fixes = []
    for path in FIXES:
        for fix in json.loads(path.read_text(encoding="utf-8")):
            fix["_file"] = path.name
            fixes.append(fix)
    return fixes


def validate(fix: dict) -> list[str]:
    errors = []
    if fix["id"] in PROTECTED:
        errors.append(f"{fix['id']}: демоваріант не змінюємо")
    if not str(fix.get("why", "")).strip():
        errors.append(f"{fix['id']}: немає поля why")
    for path, value in fix.get("set", {}).items():
        if path.split(".")[-1] in FORBIDDEN_KEYS or (path == "status" and value != "draft"):
            errors.append(f"{fix['id']}: {path} змінює лише вчитель")
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    fixes = load_fixes()
    errors = [e for fix in fixes for e in validate(fix)]
    if errors:
        print("\n".join(errors))
        return 2
    pending, found = 0, {fix["id"]: 0 for fix in fixes}
    for bank in BANKS:
        raw = bank.read_text(encoding="utf-8")
        data = json.loads(raw)
        changed = False
        for fix in fixes:
            if fix["id"] not in raw:
                continue
            for question in find_questions(data, fix["id"]):
                found[fix["id"]] += 1
                for path, value in fix["set"].items():
                    parent, key = get_parent(question, path)
                    current = parent[key] if (isinstance(parent, list) and key < len(parent)) or (isinstance(parent, dict) and key in parent) else None
                    if current != value:
                        pending += 1
                        parent[key] = value
                        changed = True
        if changed and not args.check:
            style = detect_style(raw, json.loads(raw))
            if style is None:
                print(f"{bank.relative_to(ROOT)}: не вдалося відтворити форматування, файл не змінено")
                return 2
            bank.write_text(dump(data, style), encoding="utf-8", newline="\n")
            print(f"оновлено {bank.relative_to(ROOT)}")
    missing = [qid for qid, n in found.items() if not n]
    if missing:
        print("не знайдено завдань:", ", ".join(missing))
        return 2
    print(f"{len(fixes)} виправлень; {'не застосовано' if args.check else 'змінено'} полів: {pending}")
    return 1 if args.check and pending else 0


if __name__ == "__main__":
    raise SystemExit(main())
