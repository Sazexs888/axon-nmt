#!/usr/bin/env python3
"""Rebuild the stress block U1.single.151–210 from verified words of the stress dictionary.

The original Gemini items had wrong keys in about a third of the cases (15.11 audit).
Here every option is derived from one verified norm: the correct form keeps the
dictionary stress, a wrong form moves the stress to another vowel of the same word.
Words with two accepted stresses are excluded.
"""
import argparse, json, random
from pathlib import Path
argparse.ArgumentParser(description='Rebuild stress items U1.single.151–210 from the stress dictionary (no options).').parse_args()
ROOT = Path(__file__).resolve().parents[1] / 'data/generated/gemini'
EXCL = set()  # the dictionary items are the official NMT list; double-stress words are excluded there
V = 'аеєиіїоуюя'
items = json.loads((ROOT / 'reference/ukr_stress_dict.json').read_text(encoding='utf-8'))['data']['items']
vowels = lambda w: [i for i, c in enumerate(w) if c.lower() in V]
words = [x['stressed'] for x in items if x['stressed'] not in EXCL and len(vowels(x['stressed'])) >= 2]
def wrong(w, rnd):
    vs = vowels(w); cur = next(i for i in vs if w[i].isupper())
    j = rnd.choice([i for i in vs if i != cur]); s = w.lower()
    return s[:j] + s[j].upper() + s[j + 1:]
def acute(w):
    i = next(k for k, c in enumerate(w) if c.isupper()); s = w.lower()
    return s[:i + 1] + '́' + s[i + 1:]
path = ROOT / 'ukrainian/ukr_phonetics.json'
data = json.loads(path.read_text(encoding='utf-8'))
byid = {q['id']: q for q in data['questions']}
rnd = random.Random('vektor-stress-2026')
pool = words[:]; rnd.shuffle(pool); k = 0
def take(n):
    global k
    out = []
    while len(out) < n:
        if k >= len(pool): rnd.shuffle(pool); k = 0
        w = pool[k]; k += 1
        if w not in out: out.append(w)
    return out
for n in range(151, 211):
    q = byid[f'U1.single.{n}']; ws = take(4); ans = rnd.randrange(4)
    if n % 2:
        choices = [wrong(w, rnd) if i == ans else w for i, w in enumerate(ws)]
        prompt = 'Помилку в наголошуванні слова допущено в рядку (наголошений голосний позначено великою літерою)'
        idea = f'Нормативний наголос: {acute(ws[ans])}; у варіанті «{choices[ans]}» наголос поставлено неправильно.'
        notes = [f'«{choices[i]}» — правильно: {acute(ws[i])}.' for i in range(4) if i != ans]
    else:
        choices = [w if i == ans else wrong(w, rnd) for i, w in enumerate(ws)]
        prompt = 'Правильно наголошено слово в рядку (наголошений голосний позначено великою літерою)'
        idea = f'Нормативний наголос: {acute(ws[ans])}.'
        notes = [f'«{choices[i]}» — неправильно; норма: {acute(ws[i])}.' for i in range(4) if i != ans]
    q.update(prompt=prompt, choices=choices, answer=ans, difficulty=1 if n < 181 else 2,
             hint='Пригадайте наголос за переліком слів НМТ; вимовте слово повільно, виділяючи кожен склад.',
             explanation={'idea': idea, 'steps': ['Перевіряємо кожне слово за орфоепічним словником (перелік слів НМТ).'] + notes,
                          'answer': f'Правильна відповідь: {choices[ans]}.', 'typical_error': 'Наголос «як у російській» або як чуємо в розмовній мові.'},
             review_note='15.11: блок побудовано з офіційного переліку слів із наголосами для НМТ (osvita.ua / УЦОЯО).')
    for key in ('hidden', 'hidden_reason', 'detailed_explanation'): q.pop(key, None)
path.write_text(json.dumps(data, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
print('stress items rebuilt: 60 from', len(words), 'words')
