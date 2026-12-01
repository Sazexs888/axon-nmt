#!/usr/bin/env python3
"""Build interactive review packets of the official (UCOYAO) tasks for a subject teacher.

One self-contained HTML file per subject in docs/pilot/official_review_<subject>.html.
The teacher opens it straight from disk, marks every task «ок» or «виправити» with a comment,
and downloads a CSV (item_id, verdict, comment). The CSV is applied by
scripts/import_official_review.py — only that step, run with the teacher's name and date,
may change a task status to «reviewed». This script never changes any content.
"""
from __future__ import annotations

import html
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / 'docs' / 'pilot'
SUBJECTS = {'math': 'Математика', 'ukrainian': 'Українська мова', 'history': 'Історія України', 'english': 'Англійська мова'}
LETTERS = 'АБВГДЕЖЗ'
EN_LETTERS = 'ABCDEFGH'


def load_items(subject: str) -> list[dict]:
    items = []
    folder = ROOT / 'data' / 'official' / subject
    stimuli = {}
    seed = json.loads((ROOT / 'data' / 'seed_content.json').read_text(encoding='utf-8'))
    for row in seed.get('stimuli', []):
        stimuli[row['id']] = row
    for path in sorted(folder.glob('*.json')):
        if path.name == 'index.json':
            continue
        bank = json.loads(path.read_text(encoding='utf-8'))
        title = bank.get('source', {}).get('title', path.stem)
        for question in bank.get('questions', []):
            items.append({'bank': title, 'file': path.name, 'question': question,
                          'stimulus': stimuli.get(question.get('stimulus_id', ''), {}).get('body') or question.get('stimulus') or ''})
    return items


def key_text(question: dict, subject: str) -> str:
    letters = EN_LETTERS if subject == 'english' else LETTERS
    answer = question.get('answer')
    kind = question.get('type')
    if kind in ('single_choice', 'cloze_choice') and isinstance(answer, int):
        return f"{letters[answer]}. {question['choices'][answer]}"
    if kind == 'multiple_choice' and isinstance(answer, list):
        return ', '.join(f"{i + 1}. {question['choices'][i]}" for i in answer)
    if kind == 'matching' and isinstance(answer, dict):
        left, right = question.get('left', []), question.get('right', [])
        return ' · '.join(f"{int(k) + 1} → {letters[v]} ({right[v]})" for k, v in sorted(answer.items(), key=lambda kv: int(kv[0])) if int(k) < len(left) and v < len(right))
    return str(answer)


def item_record(entry: dict, subject: str) -> dict:
    q = entry['question']
    detail = q.get('detailed_explanation') or {}
    letters = EN_LETTERS if subject == 'english' else LETTERS
    options = []
    if q.get('choices'):
        options = [f"{(str(i + 1) if q.get('type') == 'multiple_choice' else letters[i])}. {c}" for i, c in enumerate(q['choices'])]
    elif q.get('left'):
        options = [f"{i + 1}. {c}" for i, c in enumerate(q['left'])] + [f"{letters[i]}. {c}" for i, c in enumerate(q.get('right', []))]
    return {
        'id': q['id'], 'bank': entry['bank'], 'number': q.get('original_number') or ', '.join(map(str, q.get('original_numbers', []))),
        'status': q.get('status', 'draft'), 'prompt': q.get('prompt', ''), 'stimulus': entry['stimulus'], 'options': options,
        'key': key_text(q, subject), 'hint': q.get('hint', ''), 'explanation': q.get('explanation', '') if isinstance(q.get('explanation'), str) else '',
        'steps': [str(s) for s in detail.get('steps', [])],
        'wrong': [f"{k}: {v}" for k, v in (detail.get('wrong_options') or detail.get('distractor_notes') or {}).items()],
        'check': detail.get('check', ''), 'uncertain': q.get('uncertain', ''), 'key_fix': bool(q.get('key_fix')),
        'pdf_page': (q.get('transcription') or {}).get('pdf_page'),
        'figure': q.get('illustration_svg') or '', 'choice_figures': [x or '' for x in q.get('choice_svg') or []],
    }


PAGE = """<!doctype html>
<html lang="uk"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Рецензія офіційних завдань · __TITLE__</title>
<link rel="stylesheet" href="../../app/vendor/katex/katex.min.css">
<style>
:root{color-scheme:light}body{font:16px/1.55 system-ui,sans-serif;max-width:960px;margin:0 auto;padding:16px;color:#172033;background:#f7f8fb}
h1{font-size:26px;margin:8px 0}header{position:sticky;top:0;background:#f7f8fb;padding:10px 0;border-bottom:1px solid #cbd5e1;z-index:2}
.bar{display:flex;flex-wrap:wrap;gap:8px;align-items:center}.bar button,.bar select{min-height:44px;padding:8px 14px;border-radius:10px;border:1px solid #94a3b8;background:#fff;font:inherit;cursor:pointer}
.bar .primary{background:#3b2f8f;color:#fff;border-color:#3b2f8f}.progress{font-weight:600}
article{background:#fff;border:1px solid #cbd5e1;border-radius:14px;padding:16px;margin:14px 0}article.ok{border-left:6px solid #1f7a55}article.fix{border-left:6px solid #b42318}
.meta{color:#475467;font-size:14px}.stim{white-space:pre-line;background:#f1f5f9;border-radius:10px;padding:10px;margin:8px 0;font-size:15px}
.key{background:#ecfdf3;border-radius:8px;padding:6px 10px;display:inline-block}.warn{background:#fff7e6;border-radius:8px;padding:6px 10px;margin-top:6px}
.verdict{display:flex;flex-wrap:wrap;gap:12px;align-items:center;margin-top:10px}.verdict label{display:flex;gap:6px;align-items:center;min-height:44px}
textarea{width:100%;min-height:60px;font:inherit;border-radius:8px;border:1px solid #94a3b8;padding:8px;box-sizing:border-box}
details{margin-top:6px}.fig{max-width:100%;height:auto;max-height:320px;display:block;margin:8px 0;background:#fff}.figs{display:flex;flex-wrap:wrap;gap:10px}.figs figure{margin:0;width:200px}.figs .fig{max-height:180px}summary{cursor:pointer;min-height:36px}
@media print{header{position:static}.verdict,textarea{display:none}}
</style></head><body>
<header><h1>Рецензія офіційних завдань: __TITLE__</h1>
<p class="meta">Перевірте умову, ключ і пояснення кожного завдання (оригінал — PDF УЦОЯО, сторінка вказана). Познач «ок» або «виправити» з коментарем. Рішення зберігаються в цьому браузері. Наприкінці натисни «Завантажити CSV» і передай файл власникові.</p>
<div class="bar"><span class="progress" id="progress"></span><select id="filter" aria-label="Показати"><option value="all">Усі</option><option value="todo">Неперевірені</option><option value="fix">Позначені «виправити»</option></select><button type="button" class="primary" id="export">Завантажити CSV</button><button type="button" id="reset">Очистити мої позначки</button></div></header>
<main id="list"></main>
<script id="data" type="application/json">__DATA__</script>
<script src="../../app/vendor/katex/katex.min.js"></script>
<script>
(function(){
const DATA = JSON.parse(document.getElementById('data').textContent);
const KEY = 'vektor-official-review-__SUBJECT__';
let state = {}; try { state = JSON.parse(localStorage.getItem(KEY) || '{}'); } catch (e) { state = {}; }
const save = () => { try { localStorage.setItem(KEY, JSON.stringify(state)); } catch (e) {} };
function mathText(parent, text) {
  const parts = String(text).split(/(\\$[^$]+\\$)/g);
  for (const part of parts) {
    if (/^\\$[^$]+\\$$/.test(part) && window.katex) { const span = document.createElement('span'); try { katex.render(part.slice(1, -1), span, {throwOnError: false}); } catch (e) { span.textContent = part; } parent.append(span); }
    else parent.append(document.createTextNode(part));
  }
  return parent;
}
// Figures are our own generated SVG from data/official; parsed as XML and imported as nodes (no innerHTML).
function svgNode(markup, label) { const doc = new DOMParser().parseFromString(markup, 'image/svg+xml'); const svg = doc.documentElement; if (svg.nodeName !== 'svg') return el('p', 'warn', 'Рисунок не вдалося показати'); svg.querySelectorAll('script,foreignObject').forEach(n => n.remove()); svg.setAttribute('role', 'img'); svg.setAttribute('aria-label', label); svg.classList.add('fig'); return document.importNode(svg, true); }
function el(tag, cls, text) { const n = document.createElement(tag); if (cls) n.className = cls; if (text !== undefined) mathText(n, text); return n; }
function render() {
  const list = document.getElementById('list'); const filter = document.getElementById('filter').value; list.replaceChildren();
  for (const item of DATA) {
    const s = state[item.id] || {};
    if (filter === 'todo' && s.verdict) continue;
    if (filter === 'fix' && s.verdict !== 'fix') continue;
    const card = el('article', s.verdict || '');
    card.append(el('div', 'meta', `${item.bank} · завдання ${item.number} · сторінка PDF ${item.pdf_page || '—'} · ${item.id}${item.key_fix ? ' · ключ виправлено за таблицею УЦОЯО' : ''}`));
    if (item.stimulus) card.append(el('div', 'stim', item.stimulus));
    if (item.figure) card.append(svgNode(item.figure, 'Рисунок до завдання'));
    if (item.choice_figures.length) { const row = el('div', 'figs'); item.choice_figures.forEach((fig, i) => { if (!fig) return; const box = el('figure'); box.append(svgNode(fig, 'Варіант ' + (i + 1))); box.append(el('figcaption', '', item.options[i] ? item.options[i].split('.')[0] : String(i + 1))); row.append(box); }); card.append(row); }
    card.append(el('p', '', item.prompt));
    if (item.options.length) { const ul = el('ul'); for (const o of item.options) ul.append(el('li', '', o)); card.append(ul); }
    const key = el('p'); key.append(document.createTextNode('Ключ: ')); key.append(el('span', 'key', item.key)); card.append(key);
    if (item.uncertain) card.append(el('div', 'warn', 'Сумнів автора: ' + item.uncertain));
    const det = el('details'); det.append(el('summary', '', 'Підказка, розбір і пояснення до неправильних варіантів'));
    if (item.hint) det.append(el('p', '', 'Підказка: ' + item.hint));
    if (item.explanation) det.append(el('p', '', 'Пояснення: ' + item.explanation));
    if (item.steps.length) { const ol = el('ol'); for (const step of item.steps) ol.append(el('li', '', step)); det.append(ol); }
    if (item.wrong.length) { const ul = el('ul'); for (const w of item.wrong) ul.append(el('li', '', w)); det.append(ul); }
    if (item.check) det.append(el('p', 'meta', item.check));
    card.append(det);
    const v = el('div', 'verdict');
    for (const [value, label] of [['ok', 'ок — можна давати учням'], ['fix', 'виправити']]) {
      const lab = el('label'); const input = document.createElement('input'); input.type = 'radio'; input.name = 'v-' + item.id; input.value = value; input.checked = s.verdict === value;
      input.addEventListener('change', () => { state[item.id] = {...(state[item.id] || {}), verdict: value}; save(); card.className = value; progress(); });
      lab.append(input, document.createTextNode(label)); v.append(lab);
    }
    const comment = document.createElement('textarea'); comment.placeholder = 'Коментар (обов’язково для «виправити»): що не так і як має бути'; comment.value = s.comment || ''; comment.setAttribute('aria-label', 'Коментар до ' + item.id);
    comment.addEventListener('input', () => { state[item.id] = {...(state[item.id] || {}), comment: comment.value}; save(); });
    card.append(v, comment); list.append(card);
  }
  progress();
}
function progress() {
  const done = DATA.filter(item => state[item.id] && state[item.id].verdict).length;
  const fixes = DATA.filter(item => state[item.id] && state[item.id].verdict === 'fix').length;
  document.getElementById('progress').textContent = `Перевірено ${done} з ${DATA.length}; «виправити»: ${fixes}`;
}
function csvCell(value) { let t = String(value == null ? '' : value); if (/^[=+\\-@\\t\\r]/.test(t)) t = "'" + t; return '"' + t.replace(/"/g, '""') + '"'; }
document.getElementById('export').addEventListener('click', () => {
  const rows = [['item_id', 'verdict', 'comment']];
  for (const item of DATA) { const s = state[item.id]; if (s && s.verdict) rows.push([item.id, s.verdict, s.comment || '']); }
  const missing = DATA.filter(item => state[item.id] && state[item.id].verdict === 'fix' && !(state[item.id].comment || '').trim()).length;
  if (missing && !confirm(`У ${missing} завданнях «виправити» без коментаря. Усе одно завантажити?`)) return;
  const blob = new Blob(['\\ufeff' + rows.map(r => r.map(csvCell).join(',')).join('\\r\\n') + '\\r\\n'], {type: 'text/csv;charset=utf-8'});
  const a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = 'official_review___SUBJECT__.csv'; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 1000);
});
document.getElementById('reset').addEventListener('click', () => { if (confirm('Видалити всі позначки на цій сторінці?')) { state = {}; save(); render(); } });
document.getElementById('filter').addEventListener('change', render);
render();
})();
</script></body></html>
"""


def build(subject: str, out_dir: Path = OUT_DIR) -> Path:
    records = [item_record(entry, subject) for entry in load_items(subject)]
    data = json.dumps(records, ensure_ascii=False).replace('</', '<\\/')
    page = PAGE.replace('__TITLE__', html.escape(SUBJECTS[subject])).replace('__SUBJECT__', subject).replace('__DATA__', data)
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f'official_review_{subject}.html'
    path.write_text(page, encoding='utf-8')
    return path


def main() -> int:
    for subject in SUBJECTS:
        path = build(subject)
        print(f'{path.relative_to(ROOT)}: {len(load_items(subject))} завдань')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
