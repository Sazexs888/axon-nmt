#!/usr/bin/env python3
"""Build the math-only lesson and graph review packet for the classroom pilot."""
import csv
import html
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONTENT = ROOT / 'data/seed_content.json'
OUT = ROOT / 'docs/pilot/math_lessons_review.html'
CSV_OUT = ROOT / 'docs/pilot/math_lessons_graph_review.csv'
GRAPH_REVIEW = ROOT / 'data/pilot/math_skill_graph_review.json'


def build():
    content = json.loads(CONTENT.read_text(encoding='utf-8'))
    subject = next(s for s in content['subjects'] if s['id'] == 'math')
    sources = {row['id']: row for row in content.get('sources', [])}
    lessons = [topic for topic in subject['topics'] if topic.get('lesson') and topic.get('pilot_scope') is not False]
    questions = {q['id']: q for q in subject['questions']}
    skills = {s['id']: s for s in content['math_skills']}
    graph_state = json.loads(GRAPH_REVIEW.read_text(encoding='utf-8')) if GRAPH_REVIEW.exists() else {'status': 'draft', 'reviewed_at': None}
    sections = []
    rows = []
    for topic in lessons:
        lesson = topic['lesson']
        check = questions.get(lesson.get('check_question'))
        source = sources.get(lesson.get('source'), {})
        parts = [f'<section class="lesson"><h2>{html.escape(topic["title"])}</h2>',
                 f'<p><b>Тема:</b> {html.escape(topic["id"])} · <b>Статус:</b> {html.escape(lesson.get("status", "draft"))} · <b>Джерело:</b> {html.escape(source.get("title", lesson.get("source", "не вказано")))}</p>',
                 '<h3>Пояснення з нуля</h3>']
        parts.extend(f'<p>{html.escape(paragraph)}</p>' for paragraph in lesson.get('explain_from_zero', []))
        parts.append('<h3>Повне пояснення</h3>')
        parts.extend(f'<p>{html.escape(paragraph)}</p>' for paragraph in lesson.get('full_explanation', []))
        examples = [lesson.get('worked_example'), *(lesson.get('worked_examples') or [])]
        for example in examples:
            if not example: continue
            parts.append(f'<h3>Приклад: {html.escape(example.get("prompt", ""))}</h3><ol>')
            parts.extend(f'<li>{html.escape(step)}</li>' for step in example.get('steps', []))
            parts.append(f'</ol><p><b>Відповідь:</b> {html.escape(str(example.get("answer", "")))}</p>')
        parts.append('<h3>Типові помилки</h3><ul>')
        parts.extend(f'<li><b>{html.escape(error.get("mistake", ""))}</b> — {html.escape(error.get("why", ""))}</li>' for error in lesson.get('common_errors', []))
        parts.append('</ul>')
        if lesson.get('summary'):
            parts.append('<h3>Пам’ятка</h3><ul>')
            parts.extend(f'<li>{html.escape(point)}</li>' for point in lesson['summary'])
            parts.append('</ul>')
        if check:
            parts.append(f'<h3>Перевірка</h3><p>{html.escape(check.get("prompt", ""))}</p>')
            parts.extend(f'<p>{html.escape("АБВГҐД"[i])}) {html.escape(choice)}{" — ключ" if i == check.get("answer") else ""}</p>' for i, choice in enumerate(check.get('choices', [])))
            parts.append(f'<p><b>Пояснення:</b> {html.escape(check.get("explanation", ""))}</p>')
            parts.append(f'<p><b>Підказка:</b> {html.escape(check.get("hint", ""))} · <b>Тип помилки:</b> {html.escape(check.get("error", ""))}</p>')
        parts.append('<p class="review">Рішення: ☐ ОК　☐ Виправити　　Зауваження: __________________________________________</p></section>')
        sections.append(''.join(parts))
        rows.append(('lesson', topic['id']))

    graph_rows = []
    scope_topics = {topic['id'] for topic in subject['topics'] if topic.get('pilot_scope') is not False}
    for skill in (row for row in content['math_skills'] if row.get('topic') in scope_topics):
        parent_names = [skills[parent]['title_uk'] for parent in skill.get('requires', []) if parent in skills]
        rationale = skill.get('rationale_uk', {})
        why = '; '.join(rationale.get(parent, '') for parent in skill.get('requires', [])) or 'Базова навичка без передумов.'
        graph_rows.append('<tr><td>'+html.escape(skill['title_uk'])+'</td><td>'+html.escape('; '.join(parent_names) or '—')+'</td><td>'+html.escape(why)+'</td></tr>')
    # The one shared graph table is already printed in math_templates_review.html;
    # its single verdict is recorded as the final row in this combined CSV.
    rows.append(('skill_graph', 'math-skill-graph-v1'))
    html_doc = '<!doctype html><html lang="uk"><meta charset="utf-8"><title>Рецензія математичних уроків і графа</title><style>body{font:16px/1.5 system-ui,sans-serif;max-width:900px;margin:32px auto;padding:0 20px;color:#172033}h1{font-size:28px}.lesson{break-inside:avoid-page;border-top:2px solid #667085;padding:18px 0;margin:24px 0}table{border-collapse:collapse;width:100%;font-size:14px}td,th{border:1px solid #aab2c0;padding:6px;text-align:left}.review{margin-top:24px;border-top:1px solid #cbd5e1;padding-top:12px}@media print{body{max-width:none;margin:0} .lesson{break-inside:auto}}</style><h1>Математичний пілот: уроки й граф навичок</h1><p>Чернетка для предметної рецензії. Перевірка цього пакета не означає психометричної валідації. Заповніть рішення у CSV <code>docs/pilot/math_lessons_graph_review.csv</code>; шаблони та єдина таблиця графа — у <code>math_templates_review.html</code>. CSV містить окремий рядок рішення для графа.</p>'+''.join(sections)+'</html>'
    OUT.write_text(html_doc, encoding='utf-8')
    with CSV_OUT.open('w', encoding='utf-8', newline='') as stream:
        writer = csv.writer(stream)
        writer.writerow(['item_type', 'item_id', 'verdict', 'comment'])
        for kind, item_id in rows: writer.writerow([kind, item_id, '', ''])
    print(f'LESSONS={len(lessons)}; GRAPH=1; CSV={len(rows)}; HTML={OUT.relative_to(ROOT)}')


if __name__ == '__main__':
    build()
