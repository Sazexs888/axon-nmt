#!/usr/bin/env python3
"""Apply a teacher's review CSV (from docs/pilot/official_review_<subject>.html) to official tasks.

Usage (run by the owner with the teacher's decisions):
    python3 scripts/import_official_review.py --subject history --file official_review_history.csv \
        --reviewer "Ініціали вчителя" --date 2026-11-20

* verdict=ok  → status «reviewed», reviewed_at = date, reviewed_by = reviewer.
* verdict=fix → task stays «draft», the comment is stored in review_comment and listed in
  docs/REVIEW_FIXES.md so that Codex/Claude can correct it; after the fix the teacher reviews it again.
Content (prompt, choices, keys, explanations) is never changed by this script.
"""
from __future__ import annotations

import argparse
import csv
import json
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SUBJECTS = ('math', 'ukrainian', 'history', 'english')
HEADER = ['item_id', 'verdict', 'comment']


def read_rows(file: Path) -> list[dict]:
    with file.open(encoding='utf-8-sig', newline='') as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames != HEADER:
            raise ValueError('CSV має колонки: item_id, verdict, comment (у цьому порядку).')
        rows = [{key: (value or '').strip() for key, value in row.items()} for row in reader]
    if not rows:
        raise ValueError('CSV не містить рішень рецензента.')
    for row in rows:
        row['comment'] = row['comment'][1:] if row['comment'].startswith("'") and row['comment'][1:2] in '=+-@' else row['comment']
    bad = [row['item_id'] for row in rows if row['verdict'] not in ('ok', 'fix')]
    if bad:
        raise ValueError(f'Невідоме рішення (потрібно ok або fix): {", ".join(bad[:5])}')
    empty = [row['item_id'] for row in rows if row['verdict'] == 'fix' and not row['comment']]
    if empty:
        raise ValueError(f'Для «fix» потрібен коментар: {", ".join(empty[:5])}')
    ids = [row['item_id'] for row in rows]
    if len(ids) != len(set(ids)):
        raise ValueError('У CSV є повторені item_id.')
    return rows


def apply_review(subject: str, file: Path, reviewer: str, reviewed_on: str, *, root: Path = ROOT) -> tuple[int, int]:
    if subject not in SUBJECTS:
        raise ValueError(f'Предмет має бути одним із: {", ".join(SUBJECTS)}')
    if not reviewer.strip():
        raise ValueError('Вкажіть ініціали або ім’я рецензента.')
    try:
        review_date = date.fromisoformat(reviewed_on)
    except ValueError as exc:
        raise ValueError('Дата має бути у форматі YYYY-MM-DD.') from exc
    if review_date > date.today():
        raise ValueError('Дата перевірки не може бути в майбутньому.')
    rows = read_rows(file)
    decisions = {row['item_id']: row for row in rows}
    folder = root / 'data' / 'official' / subject
    found: set[str] = set()
    ok = fixes = 0
    fix_lines = []
    for path in sorted(folder.glob('*.json')):
        if path.name == 'index.json':
            continue
        raw = path.read_text(encoding='utf-8')
        bank = json.loads(raw)
        changed = False
        for question in bank.get('questions', []):
            row = decisions.get(question.get('id'))
            if not row:
                continue
            found.add(question['id'])
            if row['verdict'] == 'ok':
                question.update(status='reviewed', reviewed_at=reviewed_on, reviewed_by=reviewer.strip())
                question.pop('review_comment', None)
                ok += 1
            else:
                question.update(status='draft', reviewed_at=None, review_comment={'by': reviewer.strip(), 'date': reviewed_on, 'text': row['comment']})
                question.pop('reviewed_by', None)
                fix_lines.append(f"- `{question['id']}` ({path.name}): {row['comment']}")
                fixes += 1
            changed = True
        if changed:
            indent = 2 if '\n  "' in raw[:300] else None
            path.write_text(json.dumps(bank, ensure_ascii=False, indent=indent) + ('\n' if raw.endswith('\n') else ''), encoding='utf-8')
    unknown = sorted(set(decisions) - found)
    if unknown:
        raise ValueError(f'У CSV є невідомі item_id (зміни частково застосовано, перевірте git diff): {", ".join(unknown[:5])}')
    if fix_lines:
        fixes_path = root / 'docs' / 'REVIEW_FIXES.md'
        fixes_path.parent.mkdir(parents=True, exist_ok=True)
        previous = fixes_path.read_text(encoding='utf-8') if fixes_path.exists() else '# Зауваження рецензентів\n'
        fixes_path.write_text(previous.rstrip('\n') + f'\n\n## Офіційні завдання · {subject} · {reviewer.strip()} · {reviewed_on}\n' + '\n'.join(fix_lines) + '\n', encoding='utf-8')
    return ok, fixes


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--subject', required=True, choices=SUBJECTS)
    parser.add_argument('--file', required=True, type=Path)
    parser.add_argument('--reviewer', required=True)
    parser.add_argument('--date', required=True)
    args = parser.parse_args()
    ok, fixes = apply_review(args.subject, args.file, args.reviewer, args.date)
    print(f'Позначено перевіреними: {ok}; на виправлення: {fixes}. Перегляньте git diff і запустіть check_all.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
