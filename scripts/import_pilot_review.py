#!/usr/bin/env python3
"""Import explicit teacher decisions for the math pilot lessons and skill graph."""
import argparse
import csv
import json
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONTENT = ROOT / 'data/seed_content.json'
GRAPH = ROOT / 'data/pilot/math_skill_graph_review.json'
EXPECTED_HEADER = ['item_type', 'item_id', 'verdict', 'comment']


def apply_review(path: Path, reviewer: str, reviewed_on: str):
    if not reviewer.strip(): raise ValueError('Вкажіть рецензента.')
    parsed = date.fromisoformat(reviewed_on)
    if parsed.isoformat() != reviewed_on or parsed > date.today(): raise ValueError('Некоректна або майбутня дата.')
    with path.open(encoding='utf-8-sig', newline='') as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames != EXPECTED_HEADER: raise ValueError('CSV має колонки item_type,item_id,verdict,comment.')
        rows = list(reader)
    content = json.loads(CONTENT.read_text(encoding='utf-8'))
    math = next(subject for subject in content['subjects'] if subject['id'] == 'math')
    expected = {('lesson', topic['id']) for topic in math['topics'] if topic.get('lesson') and topic.get('pilot_scope') is not False}
    expected.add(('skill_graph', 'math-skill-graph-v1'))
    ids = [(row['item_type'].strip(), row['item_id'].strip()) for row in rows]
    if len(ids) != len(set(ids)) or set(ids) != expected: raise ValueError('CSV має містити рівно всі математичні уроки та один граф навичок; дублікати/пропуски заборонені.')
    if any(row['verdict'].strip().lower() not in {'ok', 'fix'} for row in rows): raise ValueError('Для кожного рядка потрібне verdict=ok або fix.')
    topics = {topic['id']: topic for topic in math['topics']}
    math_questions = {question['id']: question for question in math.get('questions', [])}
    graph_state = {'format': 'vektor-math-skill-graph-review-v1', 'status': 'draft', 'reviewed_at': None, 'reviewed_by': None}
    for row in rows:
        kind, item_id = row['item_type'].strip(), row['item_id'].strip()
        ok = row['verdict'].strip().lower() == 'ok'
        target = graph_state if kind == 'skill_graph' else topics[item_id]['lesson']
        target.update(status='reviewed' if ok else 'draft', reviewed_at=reviewed_on if ok else None,
                      reviewed_by=reviewer.strip() if ok else None)
        if not ok and row.get('comment', '').strip(): target['review_note'] = row['comment'].strip()
        else: target.pop('review_note', None)
        if kind == 'lesson':
            check = math_questions.get(target.get('check_question'))
            if check:
                check.update(status='reviewed' if ok else 'draft', reviewed_at=reviewed_on if ok else None,
                             reviewed_by=reviewer.strip() if ok else None)
                if not ok and row.get('comment', '').strip(): check['review_note'] = row['comment'].strip()
                else: check.pop('review_note', None)
    CONTENT.write_text(json.dumps(content, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    GRAPH.parent.mkdir(parents=True, exist_ok=True)
    GRAPH.write_text(json.dumps(graph_state, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    return sum(r['verdict'].strip().lower() == 'ok' for r in rows), len(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--file', type=Path, required=True)
    parser.add_argument('--reviewer', required=True)
    parser.add_argument('--date', required=True)
    args = parser.parse_args()
    try: approved, total = apply_review(args.file, args.reviewer, args.date)
    except (OSError, ValueError, KeyError, json.JSONDecodeError) as exc:
        print(f'Рецензію не імпортовано: {exc}', file=sys.stderr); return 1
    print(f'Імпортовано рецензію уроків/графа: reviewed {approved}/{total}; решта лишена draft.')
    return 0

if __name__ == '__main__': raise SystemExit(main())
