#!/usr/bin/env python3
"""Merge Gemini reference parts into the offline, learner-facing reference bank.

The source is kept under incoming/ for auditability. This builder only performs
mechanical merges and the explicit corrections recorded in CLAUDE_REVIEW.md;
it never invents missing history after 1848.
"""
from __future__ import annotations
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'incoming' / 'gemini' / 'content' / 'reference'
OUT = ROOT / 'data' / 'reference'

def walk_replace(value):
    if isinstance(value, str):
        return value.replace('фо́льга', 'фольга́').replace('ви́дання (книжка)', 'вида́ння (книжка)')
    if isinstance(value, list): return [walk_replace(v) for v in value]
    if isinstance(value, dict): return {k: walk_replace(v) for k, v in value.items()}
    return value

def apply_review_corrections(item):
    """Apply only corrections explicitly listed in CLAUDE_REVIEW.md.

    These are mechanical, auditable edits; uncertain history after 1848 is
    deliberately not synthesized here.
    """
    sid = item.get('id', '')
    if sid == 'hist.mazepa.hetmanate_poltava_orlyk':
        table = item.get('table') or []
        if len(table) > 1 and len(table[1]) > 2:
            table[1][2] = table[1][2].replace('обрання Мазепи гетьманом у Батурині', 'обрання Мазепи гетьманом на раді на р. Коломак')
        if table and len(table[-1]) > 2:
            table[-1][2] = ('Росія зобов’язалася вивести війська з Правобережжя та не втручатися '
                            'в його справи; у 1714 р. Правобережжя повернуто Речі Посполитій.')
    if sid == 'ukr.orthography.apostrophe':
        item['table'] = [[cell.replace("жираф'ячий, ", '').replace("жираф'ячий", '').rstrip(', ') if isinstance(cell, str) else cell for cell in row] for row in item.get('table', [])]
        item['table'] = [[cell.replace("арф'яр", "верф'ю") if isinstance(cell, str) else cell for cell in row] for row in item.get('table', [])]
        item['table'] = [[cell.replace("зекономити, зобов'язати", "зекономити, знебарвити") if isinstance(cell, str) else cell for cell in row] for row in item.get('table', [])]
        item['uncertain_note'] = 'У джерелі було сумнівне слово «арф\'яр»; його замінено на загальновживане «верф\'ю».'
        item['examples'] = [str(x).replace('священник', 'священик') for x in item.get('examples', [])]
    if sid == 'ukr.morphology.numerals_declension':
        item['examples'] = [str(x).replace(" (Д. в.)", " (Р. в.)") if 'до чотирьохсот' in str(x) else x for x in item.get('examples', [])]
    if sid == 'ukr.orthography.orthography_2019_foreign':
        item['rule'] = ('За Правописом 2019 року слова проєкт, проєкція, траєкторія пишуться через є; у словах фоє, феєрверк, конвеєр, плеєр, флаєр, лояльний, рояль перед я, ю, є, ї не пишеться й. '
                        'Разом пишуться міні-, міді-, максі-, веб-, поп-, прес-, топ-, флеш-, арт-, бліц-, а через дефіс — віце-, екс-, лейб-, обер-, штабс-.')
        table = item.get('table', [])
        table = [row for row in table if not any('іншомовні префіксоїди' in str(cell) or 'Через дефіс для' in str(cell) for cell in row)]
        insert_at = next((i for i, row in enumerate(table) if any('Написання ПІВ' in str(cell) for cell in row)), len(table))
        table[insert_at:insert_at] = [
            ['Разом: міні-, міді-, максі-, веб-, поп-, прес-, топ-, флеш-, арт-, бліц-', 'мінімаркет, мідіспідниця, максіпальто, вебсайт, попмузика, пресреліз, топменеджер, флешпам’ять, артгалерея, бліцтурнір'],
            ['Через дефіс: віце-, екс-, лейб-, обер-, штабс-', 'віце-президент, екс-чемпіон, лейб-гвардія, обер-лейтенант, штабс-капітан'],
        ]
        item['table'] = table
    return item

def merge_sections(sections):
    result, by_base = [], {}
    for raw in sections:
        item = apply_review_corrections(walk_replace(raw))
        sid = item.get('id', '')
        base = sid[:-3] if sid.endswith(('.p1', '.p2')) else sid
        if base not in by_base:
            item['id'] = base
            item['title'] = item.get('title', '').replace(' (Частина 1)', '').replace(' (Частина 2)', '')
            item['_merged_parts'] = [sid] if sid != base else []
            by_base[base] = item
            result.append(item)
            continue
        target = by_base[base]
        target['_merged_parts'].append(sid)
        for key in ('table', 'examples', 'exceptions'):
            if isinstance(item.get(key), list):
                existing = target.setdefault(key, [])
                for row in item[key]:
                    if row not in existing: existing.append(row)
        for key in ('skill_tags',):
            target[key] = list(dict.fromkeys([*(target.get(key) or []), *(item.get(key) or [])]))
    for item in result:
        if not item.get('_merged_parts'): item.pop('_merged_parts', None)
    return result

def build(name):
    source = json.loads((SRC / f'{name}.json').read_text(encoding='utf-8'))
    sections = merge_sections(source.get('sections', []))
    output = {
        'format': 'vektor-gemini-reference',
        'version': 1,
        'subject': source.get('subject', name),
        'sections': sections,
        'uncertain': source.get('uncertain', []) + [s['uncertain_note'] for s in sections if s.get('uncertain_note')],
        'provenance': {
            'source': f'incoming/gemini/content/reference/{name}.json',
            'review': 'incoming/gemini/content/CLAUDE_REVIEW.md',
            'merged_parts': sum(1 for s in source.get('sections', []) if str(s.get('id','')).endswith(('.p1','.p2'))),
            'history_coverage_note': 'Джерело закінчується 1848 роком; період 1848–2022 потребує окремого підтвердженого файлу.' if name == 'history' else None,
        },
    }
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f'{name}.json').write_text(json.dumps(output, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    return len(source.get('sections', [])), len(sections)

if __name__ == '__main__':
    for subject in ('ukrainian', 'history', 'english'):
        before, after = build(subject)
        print(f'{subject}: {before} -> {after} sections')
