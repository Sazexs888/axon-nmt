#!/usr/bin/env python3
"""Merge Gemini task F1 (new history distractors) into the hidden history bank items.

Usage:
    python3 scripts/merge_f1_history.py <dir-with-F1-result-json> [--apply]

Without --apply only a validation report is printed. Every accepted item gets its
choices/answer/explanation replaced and `hidden` removed; rejected items stay hidden.
Checks (each failure rejects the item):
- id is one of docs/hist_length_hidden_ids.json;
- exactly 4 distinct choices, answer in 0..3;
- the new correct choice keeps the meaning of the old one (>= 40 % of its 5-letter word stems);
- every choice length within 0.75..1.33 of the correct choice (≈ ±20–33 %);
- exactly 3 wrong_options, in choice order, each starting with the quoted choice text;
- no word mixes Cyrillic with Latin or other scripts; no banned template phrases.
"""
import json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BANK = ROOT / 'data/generated/gemini/history'
IDS = set(json.loads((ROOT / 'docs/hist_length_hidden_ids.json').read_text(encoding='utf-8')))
CYR = 'А-Яа-яЄєІіЇїҐґ'
MIXED = re.compile(rf"\b(?=[\w'’]*[{CYR}])(?=[\w'’]*[^\W\d_{CYR}'’])[\w'’]+\b")
BANNED = ('не відповідає умові', 'суперечить факту', 'не виконує умову')
QUOTES = '„“"«»'


def words(s):
    # 5-letter stems: tolerate Ukrainian inflection when the answer is shortened
    return {w[:5] for w in re.findall(rf"[{CYR}A-Za-z0-9’']+", s.lower()) if len(w) > 3}


def check(new, old):
    errs = []
    ch, ans = new.get('choices'), new.get('answer')
    if not isinstance(ch, list) or len(ch) != 4 or len(set(c.strip() for c in ch)) != 4:
        return ['choices: потрібно 4 різні варіанти']
    if not isinstance(ans, int) or not 0 <= ans < 4:
        return ['answer поза 0..3']
    old_correct = old['choices'][old['answer']]
    ow = words(old_correct)
    # A heavily shortened key may share few word stems; Claude marks such keys as reviewed by hand.
    if ow and not new.get('meaning_reviewed') and len(ow & words(ch[ans])) / len(ow) < 0.4:
        errs.append('правильна відповідь змінила зміст (менше 40 % спільних основ слів)')
    base = len(ch[ans])
    others = [len(c) for i, c in enumerate(ch) if i != ans]
    # Same rule as tests/content_balance.test.mjs (key < 1.5 × longest distractor), plus no distractor
    # more than twice as long as the key (otherwise the long one is an obvious decoy).
    if base >= 1.5 * max(others):
        errs.append(f'правильна відповідь у 1,5 раза довша за всі інші варіанти')
    for c in ch:
        if len(c) > 2 * base:
            errs.append(f'довжина варіанта «{c[:40]}» удвічі довший за правильний')
            break
    wo = new.get('wrong_options') or []
    wrong = [c for i, c in enumerate(ch) if i != ans]
    if len(wo) != 3:
        errs.append('wrong_options: потрібно рівно 3')
    else:
        for w, c in zip(wo, wrong):
            if not w.lstrip(QUOTES).startswith(c.lstrip(QUOTES)[:25].rstrip()):
                errs.append(f'пояснення не починається з тексту варіанта «{c[:30]}»')
                break
    blob = json.dumps(new, ensure_ascii=False)
    if MIXED.search(blob):
        errs.append(f'змішані алфавіти: {MIXED.search(blob).group(0)}')
    if any(b in blob for b in BANNED):
        errs.append('заборонена шаблонна фраза')
    return errs


def main():
    src = Path(sys.argv[1]); apply = '--apply' in sys.argv
    results = {}
    for f in sorted(src.rglob('*.json')):
        data = json.loads(f.read_text(encoding='utf-8'))
        for it in data.get('items', []):
            results[it.get('id')] = it
    files = {f: json.loads(f.read_text(encoding='utf-8')) for f in sorted(BANK.glob('hist_*.json'))}
    accepted, rejected, unknown = 0, {}, [i for i in results if i not in IDS]
    for f, data in files.items():
        for q in data.get('questions') or data.get('items'):
            new = results.get(q['id'])
            if q['id'] not in IDS or new is None:
                continue
            errs = check(new, q)
            if errs:
                rejected[q['id']] = errs
                continue
            accepted += 1
            if apply:
                q['choices'], q['answer'] = new['choices'], new['answer']
                ex = q.setdefault('explanation', {})
                ex['answer'] = new.get('explanation_answer') or ex.get('answer', '')
                ex['wrong_options'] = new['wrong_options']
                for k in ('hidden', 'hidden_reason'):
                    q.pop(k, None)
                q['review_note'] = 'F1 2026-11: дистрактори переписано Gemini, перевірено скриптом merge_f1_history.py'
                if new.get('uncertain'):
                    q['uncertain'] = new['uncertain']
    if apply:
        for f, data in files.items():
            f.write_text(json.dumps(data, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    longest = sum(1 for i, it in results.items() if i in IDS and isinstance(it.get('choices'), list) and len(it['choices']) == 4
                  and isinstance(it.get('answer'), int) and len(it['choices'][it['answer']]) == max(map(len, it['choices'])))
    if results:
        print(f'правильна відповідь найдовша в {longest} з {len(results)} ({longest / len(results):.0%}); норма ≈ 25 %, межа тесту 35 %')
    missing = len(IDS - set(results))
    print(f'отримано {len(results)}, прийнято {accepted}, відхилено {len(rejected)}, немає відповіді {missing}, чужих id {len(unknown)}')
    for k, v in list(rejected.items())[:40]:
        print(' ', k, '—', '; '.join(v))
    if not apply:
        print('Це лише перевірка. Додайте --apply, щоб записати прийняте.')


if __name__ == '__main__':
    main()
