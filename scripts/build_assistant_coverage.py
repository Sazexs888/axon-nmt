#!/usr/bin/env python3
"""Report how many official questions have a genuinely stepwise explanation."""
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
rows=[]
for subject in ('math','ukrainian','history','english'):
    total=covered=0
    files=sorted((ROOT/'data'/'official'/subject).glob('*.json'))
    for path in files:
        try: data=json.loads(path.read_text(encoding='utf-8'))
        except Exception: continue
        for q in data.get('questions',[]):
            total += 1
            e=q.get('detailed_explanation') or q.get('explanation')
            steps=e.get('steps',[]) if isinstance(e,dict) else []
            if isinstance(steps,list) and len([x for x in steps if str(x).strip()]) >= 3: covered += 1
    rows.append((subject,total,covered))
out=['# Покриття покрокового розбору улюбленця','',
     'Вважається покритим лише завдання з полем `detailed_explanation.steps`, де є щонайменше три непорожні кроки. Це технічна метрика, не схвалення вчителя.','',
     '| Предмет | Офіційних завдань | ≥3 кроки | Частка |','|---|---:|---:|---:|']
for subject,total,covered in rows:
    out.append(f'| {subject} | {total} | {covered} | {(covered/total*100 if total else 0):.1f}% |')
(ROOT/'docs'/'ASSISTANT_COVERAGE.md').write_text('\n'.join(out)+'\n',encoding='utf-8')
print('assistant coverage: '+', '.join(f'{s} {c}/{t}' for s,t,c in rows))
