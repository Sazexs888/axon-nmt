#!/usr/bin/env python3
"""Import the reviewed VEKTOR-2026-11-14 drop as draft, with reviewed exclusions."""
from __future__ import annotations
import json, re, tempfile, zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]; ZIP=ROOT/'incoming/gemini/vektor1/VEKTOR_2026-11-14.zip'; OUT=ROOT/'data/generated/vektor1'
HIDE={
'PU.v2.1','PU.v3.7','PU.v3.14','PU.v2.5','PU.v1.11','PU.v3.17',
'PH.v2.18','PH.v5.24','PH.v5.14','PH.v5.15','PH.v5.5','PH.v1.9','PH.v4.29','PH.v2.24','PH.v3.7',
'H9.single.125','H9.match.023','H9.single.088','H9.seq.027','H9.seq.038','H9.single.004','H9.single.085','H9.single.032',
'XH.010','XH.048','XH.128','XH.200','XH.477','XH.338','XH.051','XH.183','XH.124','XH.197','XH.133','XH.199',
'XU.005','XU.006','XU.014','XU.054',
'E3.053','E3.088','E3.098','E3.008','E4.081','E4.155','E4.177','E4.094','E4.064',
}
HIDE_LESSONS={'LU.ukr.stress','LU.ukr.soft_sign','LU.ukr.compound_nouns_adj','LU.ukr.numerals','LU.ukr.subject_predicate_agreement','LU.ukr.ne_spelling',
'LH.hist.central_rada','LH.hist.1990s','LH.hist.khmelnytskyi','LH.hist.?'}
HIDE_DECKS={'Наголоси'}  # verified replacement: scripts/build_stress_cards.py (rerun it after a re-import)
def dump(path,data): path.parent.mkdir(parents=True,exist_ok=True); path.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n')
def typ(q,source,subject):
 q=json.loads(json.dumps(q,ensure_ascii=False)); q['status']='draft'; q['reviewed_at']=None; q['source']='gemini-vektor1'; q['source_package']=source; q['subject']=subject; q.setdefault('purposes',['practice'])
 t=q.get('type','single'); q['type']={'single':'single_choice','short':'short_answer','sequence':'ordering','match':'matching','multi3':'multiple_choice'}.get(t,t)
 if q['type']=='ordering': q['items']=q.pop('events',q.get('items',[])); q['hint']=''
 if q['type']=='multiple_choice': q['select']=q.get('select',3)
 if q.get('type')=='short_answer': q['accepted_answers']=q.get('accepted_answers',q.get('accepted',[q.get('answer')]))
 q['topic']=q.get('topic') or 'imported'; q['skills']=q.get('skill_tags') or q.get('skills') or []
 # Reviewed technical cleanup only.
 def clean(v):
  if isinstance(v,str): return v.replace('Крок 1 (тема): ','')
  if isinstance(v,list): return [clean(x) for x in v]
  if isinstance(v,dict): return {k:clean(x) for k,x in v.items()}
  return v
 return clean(q)
def norm_id(q,block):
 if q.get('id'): return q['id']
 return f"{block}.{q.get('number',len(str(q)))}"
def main():
 with tempfile.TemporaryDirectory() as td:
  with zipfile.ZipFile(ZIP) as z: z.extractall(td)
  root=Path(td); qs={'ukrainian':[],'history':[],'english':[]}; mocks=[]; lessons={'ukrainian':[],'history':[]}; cards={'ukrainian':[],'history':[]}; vocab=[]; hidden=[]
  for p in sorted(root.rglob('*.json')):
   rel=str(p.relative_to(root)); d=json.loads(p.read_text())
   block=rel.split('/')[0]
   if '/mock/' in rel:
    if block=='PU' and int(d.get('variant',0)) in (4,5): continue
    subject='ukrainian' if block=='PU' else 'history'; items=[]
    for item in d.get('items',[]):
     q=typ(item,rel,subject); q['id']=norm_id(q,block); q['hidden']=q['id'] in HIDE; items.append(q)
     if q['hidden']: hidden.append(q['id'])
    mocks.append({'id':f'vektor1.{subject}.mock.{d.get("variant")}', 'subject':subject,'variant':d.get('variant'),'title':d.get('title'),'time_minutes':d.get('time_minutes'),'status':'draft','items':items})
   elif '/bank/' in rel:
    if block in ('E1','E2'): continue
    subject='history' if block=='H9' else 'english';
    for item in d.get('items',[]):
     if block=='E5' and int(str(item.get('id','0')).rsplit('.',1)[-1] or 0) >= 331: continue
     q=typ(item,rel,subject); q['id']=norm_id(q,block); q['hidden']=q['id'] in HIDE
     if q['hidden']: hidden.append(q['id'])
     qs[subject].append(q)
   elif '/lessons/' in rel:
    subject='ukrainian' if block=='LU' else 'history'
    for l in d.get('lessons',[]):
     l=json.loads(json.dumps(l,ensure_ascii=False)); lid=l.get('id',''); l.update(status='draft',reviewed_at=None,source='gemini-vektor1',source_package=rel,hidden=lid in HIDE_LESSONS)
     if l['hidden']: hidden.append(lid)
     lessons[subject].append(l)
     for item in l.get('check',[]):
      q=typ(item,rel,subject); q['id']=f"{lid}.{len([x for x in qs[subject] if x['id'].startswith(lid+'.')])+1}"; q['hidden']=l['hidden']; qs[subject].append(q)
   elif '/cards/' in rel:
    subject='ukrainian' if block=='XU' else 'history'
    for c in d.get('cards',[]):
     c=json.loads(json.dumps(c,ensure_ascii=False)); cid=c.get('id',''); c.update(status='draft',reviewed_at=None,source='gemini-vektor1',source_package=rel,hidden=(c.get('deck') in HIDE_DECKS or cid in HIDE))
     if c['hidden']: hidden.append(cid)
     cards[subject].append(c)
   elif '/vocab/' in rel:
    for w in d.get('words',[]):
     if '_' in str(w.get('word','')) or any(x in str(w.get('word','')).lower() for x in ('desert','downtown','dish','miss','continent')): continue
     vocab.append({**w,'status':'draft','reviewed_at':None,'source':'gemini-vektor1','source_package':rel})
   else:
    continue
  OUT.mkdir(parents=True,exist_ok=True)
  source={'id':'gemini-vektor1','label':'Gemini VEKTOR 2026-11-14','org':'Gemini','status':'draft'}
  for s in qs: dump(OUT/f'{s}.json',{'format':'vektor-gemini-vektor1-subject','version':1,'source':source,'subject':s,'questions':qs[s]})
  for s in mocks: dump(OUT/f'mock_{s["subject"]}.json',{'format':'vektor-gemini-vektor1-mocks','version':1,'source':source,'subject':s['subject'],'variants':[x for x in mocks if x['subject']==s['subject']]})
  for subject in lessons: dump(OUT/f'lessons_{subject}.json',{'format':'vektor-gemini-vektor1-lessons','version':1,'source':source,'lessons':lessons[subject]})
  for subject in cards: dump(OUT/f'cards_{subject}.json',{'format':'vektor-gemini-vektor1-cards','version':1,'source':source,'cards':cards[subject]})
  dump(OUT/'english_vocab.json',{'format':'vektor-gemini-vektor1-vocab','version':1,'source':source,'words':vocab})
  dump(OUT/'manifest.json',{'format':'vektor-gemini-vektor1-manifest','version':1,'source':source,'subjects':{s:f'{s}.json' for s in qs},'mocks':{'ukrainian':'mock_ukrainian.json','history':'mock_history.json'},'lessons':{s:f'lessons_{s}.json' for s in lessons},'cards':{s:f'cards_{s}.json' for s in cards},'vocab':'english_vocab.json','hidden_ids':sorted(set(hidden)),'counts':{'questions':sum(map(len,qs.values())),'mocks':len(mocks),'lessons':sum(map(len,lessons.values())),'cards':sum(map(len,cards.values())),'vocab':len(vocab)}})
  print('imported',sum(map(len,qs.values())),'questions',len(mocks),'mocks',sum(map(len,lessons.values())),'lessons',sum(map(len,cards.values())),'cards',len(vocab),'vocab; hidden',len(set(hidden)))
if __name__=='__main__': main()
