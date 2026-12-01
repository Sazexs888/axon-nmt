#!/usr/bin/env python3
"""Import Gemini №4 reviewed history reference and multi-format practice bank."""
import json,re
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]; SRC=ROOT/'incoming/gemini/bank2'; OUT=ROOT/'data/generated/gemini_bank2.json'; source_id='gemini-bank2-2026-11'
files=['math_matching.json','english_matching.json','ukrainian_matching.json','history_matching.json','history_sequence.json','math_short.json']
items=[]
for fn in files:
 data=json.loads((SRC/fn).read_text())
 for q in data['items']:
  q=json.loads(json.dumps(q,ensure_ascii=False)); q['subject']=data['subject']; q=json.loads(json.dumps(q,ensure_ascii=False).replace('duже','дуже').replace('ІV','IV').replace('uhа','uha')); q['source']=source_id; q['status']='draft'; q['reviewed_at']=None; q['purposes']=['practice']; q['skills']=list(q.get('skill_tags',[])); q['error']='Типова помилка: зіставлення ознаки, події або числової дії.'
  if q['id']=='gem2.ukr.match.10':
   q['left']=[x.replace('duже','дуже').replace('ІV','IV').replace('uhа','uha') for x in q['left']]
  if q['id']=='gem2.ukr.match.01':
   q['left'][0]=q['left'][0].replace('НАВвипередки','НАВИПЕРЕДКИ'); q['left'][3]=q['left'][3].replace('Маანდрівники','Мандрівники')
  if q['id']=='gem2.ukr.match.04':
   q['left']=[x.replace('Хлопець довго не міг наважитися ЗАЙТИ ДО КАБІНЕТУ','Хлопець рішуче ЗАЙШОВ ДО КАБІНЕТУ') for x in q['left']]
  if q['id']=='gem2.ukr.match.07': q['left']=[x.replace('Поверніться до табору, доти, доки не стемніло','Поверніться до табору, поки не стемніло') for x in q['left']]
  if q['id']=='gem2.hist.match.01': q['left']=[x.replace('המeретина','Меретина').replace('המеретина','Меретина') for x in q['left']]
  if q['type']=='matching': q['answer']={str(i):v for i,v in enumerate(q['answer'])}
  elif q['type']=='sequence': q['type']='ordering'; q['items']=q.pop('events'); q.pop('dates',None)
  elif q['type']=='short': q['type']='short_answer'; q['answer']=q.pop('answer_value'); q['accepted_answers']=q.pop('accepted')
  # reject mixed-script learner tokens
  text=' '.join(str(q.get(k,'')) for k in ('prompt','stimulus','hint','explanation','left','right','items'))
  for token in re.findall(r"[^\s,.;:!?()\[\]{}<>«»'\"/]+",text):
   parts=re.split(r'[-–—]',token)
   if any(re.search(r'[А-Яа-яІіЇїЄєҐґ]',part) and re.search(r'[A-Za-z]',part) for part in parts): raise SystemExit(f'mixed-script token {q["id"]}: {token}')
  items.append(q)
OUT.write_text(json.dumps({'format':'vektor-gemini-bank2','version':1,'source':{'id':source_id,'label':'Банк практичних завдань Gemini №4','org':'Gemini','status':'draft'},'questions':items},ensure_ascii=False,indent=2)+'\n')
print(f'imported {len(items)} questions')
