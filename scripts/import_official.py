#!/usr/bin/env python3
"""Validate all locally stored, attributed UЦОЯО mathematics banks."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.app.content import OFFICIAL_MATH_DIR, load_content, validate_content  # noqa: E402

OFFICIAL_ORGS = {
    "Український центр оцінювання якості освіти",
    "Львівський регіональний центр оцінювання якості освіти (ЛРЦОЯО), УЦОЯО",
}
OFFICIAL_HOSTS = {"testportal.gov.ua", "lv.testportal.gov.ua"}

def is_official_source(source: dict) -> bool:
    host = urlparse(str(source.get("url", ""))).hostname
    return source.get("org") in OFFICIAL_ORGS and host in OFFICIAL_HOSTS


def bank_files() -> list[Path]:
    return sorted(path for path in OFFICIAL_MATH_DIR.glob("*.json") if path.name != "index.json")


def validate() -> list[str]:
    issues: list[str] = []
    seen_ids: set[str] = set()
    files = bank_files()
    if not files:
        return ["Не знайдено жодного офіційного банку"]
    for path in files:
        bank = json.loads(path.read_text(encoding="utf-8"))
        if bank.get("format") != "vektor-official-math" or bank.get("version") != 1:
            issues.append(f"{path.name}: невідомий формат/версія")
        source = bank.get("source", {})
        if not is_official_source(source):
            issues.append(f"{path.name}: потрібне пряме офіційне джерело УЦОЯО")
        numbers: set[int] = set()
        for q in bank.get("questions", []):
            number = q.get("original_number")
            if not isinstance(number, int) or number in numbers:
                issues.append(f"{path.name}: некоректний або повторний номер завдання {number}")
            numbers.add(number)
            if q.get("id") in seen_ids:
                issues.append(f"{path.name}: повторний глобальний ID {q.get('id')}")
            seen_ids.add(q.get("id"))
            if q.get("source") != source.get("id") or q.get("status") != "draft" or q.get("reviewed_at") is not None:
                issues.append(f"{q.get('id')}: некоректні provenance/status")
            if q.get("format_year") != source.get("year"):
                issues.append(f"{q.get('id')}: рік не збігається з джерелом")
            transcription = q.get("transcription", {})
            if (not isinstance(transcription, dict) or not isinstance(transcription.get("pdf_page"), int)
                    or transcription.get("pdf_page", 0) < 1 or transcription.get("checked_by") != "codex"
                    or transcription.get("method") not in {"page_image", "pdf_text"}):
                issues.append(f"{q.get('id')}: потрібні метадані перевірки транскрипції")
            if q.get("type") == "single_choice" and (len(q.get("choices", [])) not in {4, 5}
                                                        or q.get("answer") not in range(len(q.get("choices", [])))):
                issues.append(f"{q.get('id')}: потрібні 4–5 варіантів і чинний ключ")
            if q.get("type") == "matching":
                left, right, answer = q.get("left", []), q.get("right", []), q.get("answer", {})
                if len(left) not in {3, 4} or len(right) != 5 or len(answer) != len(left):
                    issues.append(f"{q.get('id')}: потрібен формат matching 3×5 або 4×5")
            if q.get("type") == "short_answer" and not isinstance(q.get("answer"), str):
                issues.append(f"{q.get('id')}: коротка відповідь має бути рядком")
            if q.get("type") not in {"single_choice", "matching", "short_answer"}:
                issues.append(f"{q.get('id')}: непідтримуваний формат")
            if q.get("verified") not in {"computed", "key_only"}:
                issues.append(f"{q.get('id')}: відсутня позначка незалежної перевірки ключа")
            if source.get("id") == "lrczno-nmt2025-math-1":
                psych = q.get("psychometrics", {})
                required_metrics = ("p_correct_percent", "discrimination_d_index_percent", "item_total_correlation_rit")
                if (not isinstance(psych, dict) or any(not isinstance(psych.get(key), (int, float)) for key in required_metrics)
                        or psych.get("source_pdf_page") != transcription.get("pdf_page")
                        or not isinstance(psych.get("response_distribution_percent"), dict)
                        or not isinstance(psych.get("as_published"), dict)):
                    issues.append(f"{q.get('id')}: потрібні опубліковані психометричні показники з номером сторінки")
            detail = q.get("detailed_explanation", {})
            for field in ("given", "idea", "steps", "answer"):
                if not detail.get(field):
                    issues.append(f"{q.get('id')}: пояснення не має поля {field}")
    index_path = OFFICIAL_MATH_DIR / "index.json"
    if index_path.is_file():
        index = json.loads(index_path.read_text(encoding="utf-8"))
        indexed = sorted(row.get("file", "") for row in index.get("banks", []))
        actual = sorted(path.name for path in files)
        if index.get("format") != "vektor-official-math-index" or indexed != actual:
            issues.append("index.json не збігається з файлами офіційного банку")
    content = load_content()
    issues.extend(validate_content(content))
    return issues


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true", help="validate without writing")
    parser.parse_args()
    issues = validate()
    if issues:
        print("\n".join(f"ERROR: {issue}" for issue in issues))
        return 1
    total = 0
    print("Офіційні банки:")
    for path in bank_files():
        bank = json.loads(path.read_text(encoding="utf-8"))
        total += len(bank["questions"])
        counts = {kind: sum(row.get("type") == kind for row in bank["questions"])
                  for kind in ("single_choice", "matching", "short_answer")}
        print(f"- {path.name}: {len(bank['questions'])}; типи {counts}; лише draft")
    print(f"OK: разом {total} офіційних завдань; усі проходять загальну валідацію й лишаються draft")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
