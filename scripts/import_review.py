#!/usr/bin/env python3
"""Apply a human-filled review CSV.

Default mode: math generator templates (template_id, verdict, comment).
`--lessons`: course lessons from the teacher packet (docs/review/TEACHER_PACKET_15_answers.csv):
columns lesson_id, item_id, verdict, comment; item_id is "lesson" for the lesson text or a
mini-test question id. A lesson becomes `reviewed` (with reviewed_at and reviewed_by) only when
the teacher marked the lesson and every one of its mini-test questions `ok`. Any `fix` keeps the
lesson `draft` and writes the comments to docs/REVIEW_FIXES.md. The reviewer's name and the date
are the signature; this script is the only way a course lesson gets `reviewed`.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE_PATH = ROOT / "data" / "templates" / "math_templates.json"
BANK_PATH = ROOT / "data" / "generated" / "math_items.json"
FIXES_PATH = ROOT / "docs" / "REVIEW_FIXES.md"
COURSE_DIR = ROOT / "data" / "course"
LESSON_HEADER = ["lesson_id", "item_id", "verdict", "comment"]
SUBJECT_DIR = {"math": "math", "ukrainian": "ukrainian", "history": "history", "eng": "english"}
sys.path.insert(0, str(ROOT))
from scripts.generate_items import generate  # noqa: E402


def _signature(reviewer: str, reviewed_on: str) -> date:
    """The reviewer's name and a real, non-future date: the signature behind `reviewed`."""
    if not reviewer.strip():
        raise ValueError("Вкажіть ініціали або ім’я рецензента.")
    try:
        review_date = date.fromisoformat(reviewed_on)
    except ValueError as exc:
        raise ValueError("Дата має бути у форматі YYYY-MM-DD.") from exc
    if review_date.isoformat() != reviewed_on or review_date > date.today():
        raise ValueError("Дата перевірки має бути коректною й не може бути в майбутньому.")
    return review_date


def apply_lesson_review(file: Path, reviewer: str, reviewed_on: str, *, course_dir: Path = COURSE_DIR,
                        fixes_path: Path = FIXES_PATH) -> tuple[int, int]:
    """Apply teacher decisions for course lessons. Returns (lessons reviewed, lessons left draft).

    Validates everything before writing anything: one bad row leaves every lesson file untouched.
    """
    review_date = _signature(reviewer, reviewed_on)
    with file.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames != LESSON_HEADER:
            raise ValueError("CSV має колонки: lesson_id, item_id, verdict, comment (у цьому порядку).")
        rows = [{key: (value or "").strip() for key, value in row.items()} for row in reader]
    if not rows:
        raise ValueError("CSV не містить рішень рецензента.")
    if any(row["verdict"].lower() not in {"ok", "fix"} for row in rows):
        raise ValueError("Для кожного рядка вкажіть verdict=ok або verdict=fix (порожніх рішень бути не може).")
    if any(row["verdict"].lower() == "fix" and not row["comment"] for row in rows):
        raise ValueError("Для verdict=fix потрібен коментар: що саме виправити.")
    keys = [(row["lesson_id"], row["item_id"]) for row in rows]
    if len(keys) != len(set(keys)):
        raise ValueError("Рядки lesson_id + item_id повторюються.")
    by_lesson: dict[str, list[dict]] = {}
    for row in rows:
        by_lesson.setdefault(row["lesson_id"], []).append(row)
    lessons, paths = {}, {}
    for lesson_id, lesson_rows in by_lesson.items():
        subject = SUBJECT_DIR.get(lesson_id.split(".")[0])
        path = course_dir / (subject or "unknown") / f"{lesson_id}.json"
        if not subject or not path.is_file():
            raise ValueError(f"Невідомий урок: {lesson_id}")
        lesson = json.loads(path.read_text(encoding="utf-8"))
        expected = {"lesson", *(q["id"] for q in lesson.get("mini_test", []))}
        got = {row["item_id"] for row in lesson_rows}
        if got != expected:
            missing, extra = sorted(expected - got), sorted(got - expected)
            raise ValueError(f"{lesson_id}: потрібні рішення для уроку й кожного питання мінітесту"
                             + (f"; немає: {', '.join(missing)}" if missing else "")
                             + (f"; зайві: {', '.join(extra)}" if extra else ""))
        lessons[lesson_id], paths[lesson_id] = lesson, path
    approved, fix_rows = 0, []
    for lesson_id, lesson in lessons.items():
        fixes = [row for row in by_lesson[lesson_id] if row["verdict"].lower() == "fix"]
        if fixes:
            lesson.update(status="draft", reviewed_at=None)
            lesson.pop("reviewed_by", None)
            lesson["teacher_review_note"] = "; ".join(f"{row['item_id']}: {row['comment']}" for row in fixes)
            fix_rows += [(lesson_id, row["item_id"], row["comment"]) for row in fixes]
        else:
            lesson.update(status="reviewed", reviewed_at=review_date.isoformat(), reviewed_by=reviewer.strip())
            lesson.pop("teacher_review_note", None)
            approved += 1
    for lesson_id, lesson in lessons.items():
        paths[lesson_id].write_text(json.dumps(lesson, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if fix_rows:
        fixes_path.parent.mkdir(parents=True, exist_ok=True)
        old = fixes_path.read_text(encoding="utf-8") if fixes_path.exists() else "# Зауваження рецензентів\n"
        section = ["", f"## Уроки курсу: перевірка {review_date.isoformat()} — {reviewer.strip()}", ""]
        section += [f"- `{lesson_id}` / `{item}`: {comment}" for lesson_id, item, comment in fix_rows]
        fixes_path.write_text(old.rstrip() + "\n" + "\n".join(section) + "\n", encoding="utf-8")
    return approved, len(lessons) - approved


def apply_review(file: Path, reviewer: str, reviewed_on: str, *, template_path: Path = TEMPLATE_PATH,
                 bank_path: Path = BANK_PATH, fixes_path: Path = FIXES_PATH) -> tuple[int, int]:
    review_date = _signature(reviewer, reviewed_on)
    with file.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames != ["template_id", "verdict", "comment"]:
            raise ValueError("CSV має колонки: template_id, verdict, comment (у цьому порядку).")
        rows = list(reader)
    if not rows:
        raise ValueError("CSV не містить рішень рецензента.")
    if any(row.get("verdict", "").strip().lower() not in {"ok", "fix"} for row in rows):
        raise ValueError("Для кожного шаблону вкажіть verdict=ok або verdict=fix.")
    ids = [row.get("template_id", "").strip() for row in rows]
    if not all(ids) or len(ids) != len(set(ids)):
        raise ValueError("template_id мають бути заповнені й не повторюватися.")
    doc = json.loads(template_path.read_text(encoding="utf-8"))
    by_id = {template["id"]: template for template in doc["templates"]}
    unknown = set(ids) - set(by_id)
    if unknown:
        raise ValueError(f"Невідомі шаблони: {', '.join(sorted(unknown))}")
    if set(ids) != set(by_id):
        missing = sorted(set(by_id) - set(ids))
        raise ValueError(f"У файлі мають бути рішення для всіх шаблонів; немає: {', '.join(missing)}")

    fix_rows = []
    for row in rows:
        template = by_id[row["template_id"].strip()]
        if row["verdict"].strip().lower() == "ok":
            template.update(status="reviewed", reviewed_at=review_date.isoformat(), reviewed_by=reviewer.strip())
            template.pop("review_note", None)
        else:
            comment = row.get("comment", "").strip()
            template.update(status="draft", reviewed_at=None, review_note=comment)
            template.pop("reviewed_by", None)
            fix_rows.append((template["id"], comment or "Рецензент позначив шаблон для виправлення."))

    bank = generate(2026, 8, doc)
    template_path.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    bank_path.parent.mkdir(parents=True, exist_ok=True)
    bank_path.write_text(json.dumps(bank, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if fix_rows:
        fixes_path.parent.mkdir(parents=True, exist_ok=True)
        old = fixes_path.read_text(encoding="utf-8") if fixes_path.exists() else "# Зауваження до математичних шаблонів\n"
        section = ["", f"## Перевірка {review_date.isoformat()} — {reviewer.strip()}", ""]
        section += [f"- `{template_id}`: {comment}" for template_id, comment in fix_rows]
        fixes_path.write_text(old.rstrip() + "\n" + "\n".join(section) + "\n", encoding="utf-8")
    return sum(row["verdict"].strip().lower() == "ok" for row in rows), len(fix_rows)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--file", type=Path, required=True)
    parser.add_argument("--reviewer", required=True)
    parser.add_argument("--date", required=True, dest="reviewed_on")
    parser.add_argument("--lessons", action="store_true", help="CSV із пакета вчителя для уроків курсу")
    args = parser.parse_args()
    if args.lessons:
        try:
            approved, drafts = apply_lesson_review(args.file, args.reviewer, args.reviewed_on)
        except (OSError, ValueError, json.JSONDecodeError) as exc:
            print(f"Рецензію не імпортовано: {exc}", file=sys.stderr)
            return 1
        print(f"Уроки: reviewed {approved}; лишено draft для виправлень {drafts}. Зауваження — у docs/REVIEW_FIXES.md.")
        print("Далі: py scripts/build_teacher_packet.py, py scripts/build_sw_manifest.py, py scripts/check_all.py --skip-simulation")
        return 0
    try:
        approved, fixes = apply_review(args.file, args.reviewer, args.reviewed_on)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"Рецензію не імпортовано: {exc}", file=sys.stderr)
        return 1
    print(f"Імпортовано людську рецензію: reviewed {approved}; лишено draft для виправлень {fixes}.")
    print("Якщо є виправлення, дивіться docs/REVIEW_FIXES.md. Перед повторною генерацією їх має внести власник.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
