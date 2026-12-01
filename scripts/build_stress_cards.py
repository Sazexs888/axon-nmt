#!/usr/bin/env python3
"""Build the «Наголоси · перелік НМТ» flash-card deck strictly from the official NMT-2026 stress list.

The Gemini «Наголоси» deck stays hidden: 30 of its 120 cards contradicted the list. These cards are generated
from data/sources/nmt_stress_list_2026.txt only (capital letter = stressed vowel); homographs listed twice are
skipped because a single card cannot show both meanings. Idempotent: replaces previously generated cards.
Run: py scripts/build_stress_cards.py   (add --check to verify without writing).
"""
import json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
LIST = ROOT / 'data/sources/nmt_stress_list_2026.txt'
CARDS = ROOT / 'data/generated/vektor1/cards_ukrainian.json'
DECK = 'Наголоси · перелік НМТ'
VOWELS = 'аеєиіїоуюя'
ORD = {1: '1-й', 2: '2-й', 3: '3-й', 4: '4-й', 5: '5-й', 6: '6-й', 7: '7-й'}

def words():
    rows = [l.strip().replace("'", '’') for l in LIST.read_text(encoding='utf-8').splitlines() if l.strip() and not l.startswith('#')]
    count = {}
    for w in rows: count[w.lower()] = count.get(w.lower(), 0) + 1
    return [w for w in rows if count[w.lower()] == 1]

def card(i, w):
    syll = 0; stressed = None; out = ''
    for ch in w:
        if ch.lower() in VOWELS:
            syll += 1
            if ch.isupper() and stressed is None: stressed = syll; out += ch.lower() + '́'; continue
        out += ch.lower() if ch.isupper() else ch
    if stressed is None: raise SystemExit(f'Немає позначеного наголосу: {w}')
    plain = w.lower()
    return {'id': f'XU.stress.{i:03d}', 'deck': DECK, 'front': f'Де наголос у слові «{plain}»?', 'back': out,
            'note': f'Наголос на {ORD.get(stressed, f"{stressed}-й")} склад · перелік НМТ-2026.', 'skill_tags': ['ukr.stress'],
            'status': 'source-verified', 'reviewed_at': None, 'source': 'nmt_stress_list_2026', 'hidden': False}

def build():
    data = json.loads(CARDS.read_text(encoding='utf-8'))
    kept = [c for c in data['cards'] if not str(c.get('id', '')).startswith('XU.stress.')]
    data['cards'] = kept + [card(i + 1, w) for i, w in enumerate(words())]
    return data

if __name__ == '__main__':
    raw = CARDS.read_text(encoding='utf-8')
    compact = not raw.startswith('{\n')
    out = json.dumps(build(), ensure_ascii=False, separators=(',', ':')) if compact else json.dumps(build(), ensure_ascii=False, indent=2) + '\n'
    if '--check' in sys.argv:
        sys.exit(0 if out.strip() == raw.strip() else f'{CARDS}: застарілий, запусти scripts/build_stress_cards.py')
    CARDS.write_text(out, encoding='utf-8'); print(f'{DECK}: {len(words())} карток')
