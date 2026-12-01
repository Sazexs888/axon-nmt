#!/usr/bin/env python3
"""Rebuild the reviewable near-copy inventory from current seed content."""
from __future__ import annotations
import difflib, json, re, unicodedata
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def norm(value):
    text=unicodedata.normalize('NFKC',str(value)).casefold()
    text=re.sub(r'\d+(?:[.,]\d+)?','0',text)
    return re.sub(r'\s+',' ',text).strip()
def main():
    content=json.loads((ROOT/'data/seed_content.json').read_text(encoding='utf-8'))
    rows=[]
    for subject in content.get('subjects',[]):
      by={}
      for q in subject.get('questions',[]):
        if q.get('template_id'): continue
        by.setdefault(q.get('topic',''),[]).append(q)
      for topic, qs in by.items():
       for i,a in enumerate(qs):
        for b in qs[i+1:]:
          sim=difflib.SequenceMatcher(None,norm(a.get('prompt','')),norm(b.get('prompt',''))).ratio()
          common=len(set(norm(x) for x in a.get('choices',[])) & set(norm(x) for x in b.get('choices',[])))
          same_key=False
          if isinstance(a.get('answer'),int) and isinstance(b.get('answer'),int):
            ac=a.get('choices',[]); bc=b.get('choices',[])
            same_key=a['answer']<len(ac) and b['answer']<len(bc) and norm(ac[a['answer']])==norm(bc[b['answer']])
          if sim>=.85 and ((common>=3 or same_key) and (sim>=.85 or common>=3)):
            rows.append({'subject':subject.get('id'),'topic':topic,'first':a.get('id'),'second':b.get('id'),'similarity':round(sim,3),'shared_choices':common,'classification':'needs_review'})
    rows.sort(key=lambda x:(-x['similarity'],x['first'],x['second']))
    out=ROOT/'docs/QUALITY_AUDIT_40.md'
    lines=['# Аудит схожості контенту — етап 40','',f'Дата: 2026-11-09','',f'- Поточний seed-контент: **{sum(len(s.get("questions",[])) for s in content.get("subjects",[]))} завдань**.','- Старий звіт етапу 38 (186 завдань, 384 пари) був знятий з іншої версії контенту й не є поточним інвентарем.','- Поточний алгоритм повторює блокувальне правило `audit_content.py`: шаблонні екземпляри виключені, спільні 3+ варіанти або однаковий нормалізований ключ підсилюють сигнал.','',f'## Результат: {len(rows)} пар із порогом ≥ 0,85','']
    if rows:
      lines += ['| Предмет | Тема | Перше | Друге | Схожість | Спільні варіанти | Рішення |','|---|---|---|---|---:|---:|---|']
      lines += [f"| {r['subject']} | {r['topic']} | `{r['first']}` | `{r['second']}` | {r['similarity']:.3f} | {r['shared_choices']} | залишити для предметної перевірки |" for r in rows]
    else: lines += ['Поточний seed-аудит не містить таких пар; переписувати или додавати allowlist не потрібно.']
    lines += ['', '## Обмеження', '', 'Це евристична перевірка, а не доказ плагіату. Офіційні банки й шаблонні екземпляри перевіряються окремими аудитами; статус `reviewed` не встановлюється автоматично.']
    out.write_text('\n'.join(lines)+'\n',encoding='utf-8')
    print(f'Wrote {out}: {len(rows)} pairs')
if __name__=='__main__': main()
