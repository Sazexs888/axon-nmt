#!/usr/bin/env python3
"""Validate and import the reviewed Gemini practice bank without reordering choices."""
import json,re
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
SRC=ROOT/'incoming/gemini/bank'; OUT=ROOT/'data/generated/gemini_bank.json'
source_id='gemini-bank-2026-11'
all_items=[]
for subject in ('math','ukrainian','history','english'):
 data=json.loads((SRC/f'{subject}.json').read_text())
 if len(data.get('items',[])) != {'math':40,'ukrainian':60,'history':60,'english':40}[subject]: raise SystemExit(f'{subject}: wrong count')
 for q in data['items']:
  q=json.loads(json.dumps(q,ensure_ascii=False)); q['subject']=subject; q['source']=source_id; q['status']='draft'; q['reviewed_at']=None; q['purposes']=['practice']; q['skills']=list(q.get('skill_tags',[]))
  if subject=='ukrainian' and q['id']=='gem.ukr.foreign_words.04':
   q['choices'][0]='меседж, блогер, ріелтор'
   q['explanation']['steps'][2]='Крок 3: У слові рієлтор нормативне сполучення передається літерою є, тому варіант із написанням ріелтор містить помилку.'
   q['explanation']['answer']='А — тому що нормативна форма «рієлтор», а в першому рядку подано ненормативне «ріелтор».'
   q['explanation']['typical_error']='Неправильне перенесення моделі написання з іншомовних слів на слово «рієлтор».'
  if q['id']=='gem.hist.rev.01':
   q['choices']=['Третім Універсалом','Другим Універсалом','Першим Універсалом','Четвертим Універсалом']
   q['hint']='Зіставте зміст проголошення з номером Універсалу та послідовністю подій революції.'
  if any(str(c).strip().lower() in str(q.get('hint','')).lower() for c in q.get('choices',[])):
   q['hint']='Зіставте умову із правилом теми, не підглядаючи у варіанти відповіді.'
  if any(str(c).strip().lower() in str(q.get('hint','')).lower() for c in q.get('choices',[])):
   raise SystemExit(f'hint leaks answer {q["id"]}')
  if len(q.get('choices',[]))<4 or not isinstance(q.get('answer'),int) or not 0<=q['answer']<len(q['choices']): raise SystemExit(f'bad question {q["id"]}')
  if any(re.search(r'жоден із|none of the listed|none of the above',str(c),re.I) for c in q['choices']): raise SystemExit(f'placeholder {q["id"]}')
  all_items.append(q)
OUT.write_text(json.dumps({'format':'vektor-gemini-bank','version':1,'source':{'id':source_id,'label':'Банк практичних завдань Gemini','org':'Gemini','status':'draft'},'questions':all_items},ensure_ascii=False,indent=2)+'\n')
print(f'imported {len(all_items)} questions to {OUT}')
