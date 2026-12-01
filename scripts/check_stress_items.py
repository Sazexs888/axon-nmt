#!/usr/bin/env python3
"""Check every stress task against the official NMT stress list.

A task is checked only when every marked word in it is on the list, so the verdict is certain.
"Правильно ..." tasks: the key has no wrong word, every other option has one.
"Помилку ..." tasks: the key has a wrong word, every other option is fully correct.
"""
import json, re, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1] / 'data'
V = 'АЕЄИІЇОУЮЯ'
official = {x['stressed'].lower(): x['stressed'] for x in json.loads((ROOT / 'generated/gemini/reference/ukr_stress_dict.json').read_text(encoding='utf-8'))['data']['items']}
def verdict(option):
    """True = all correct, False = has a wrong word, None = cannot judge."""
    words = [w for w in re.split(r'[\s,;]+', option) if sum(c in V for c in w) == 1]
    if not words: return None
    result = True
    for w in words:
        clean = w.strip('.«»"')
        norm = official.get(clean.lower())
        if norm is None: return None
        if clean != norm: result = False
    return result
problems, checked = [], 0
files = list((ROOT / 'generated').rglob('*.json')) + list((ROOT / 'official/ukrainian').glob('*.json'))
for path in files:
    try: data = json.loads(path.read_text(encoding='utf-8'))
    except Exception: continue
    stack = [data]
    while stack:
        node = stack.pop()
        if isinstance(node, list): stack.extend(node); continue
        if not isinstance(node, dict): continue
        stack.extend(v for v in node.values() if isinstance(v, (list, dict)))
        prompt = str(node.get('prompt', '')).lower()
        if node.get('hidden') or 'наголош' not in prompt or not isinstance(node.get('choices'), list) or not isinstance(node.get('answer'), int): continue
        verdicts = [verdict(str(c)) for c in node['choices']]
        if None in verdicts: continue
        checked += 1
        key = node['answer']
        if prompt.startswith('правильно') or 'правильно наголош' in prompt:
            ok = verdicts[key] is True and all(v is False for i, v in enumerate(verdicts) if i != key)
        elif 'помилк' in prompt or 'неправильно' in prompt:
            ok = verdicts[key] is False and all(v is True for i, v in enumerate(verdicts) if i != key)
        else: continue
        if not ok: problems.append(f"{path.relative_to(ROOT)} {node.get('id')}: {node['choices']} key={key}")
print(f'stress tasks checked against the official list: {checked}')
for row in problems: print('ERROR', row)
sys.exit(1 if problems else 0)
