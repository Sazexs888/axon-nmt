#!/usr/bin/env python3
"""Import Gemini package 2 as a draft, preserving IDs and hiding reviewed defects."""
from __future__ import annotations
import argparse,json,tempfile,zipfile,re
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
PACK=ROOT/'incoming/gemini/pack2'; PACK1=ROOT/'incoming/gemini/pack1'; OUT=ROOT/'data/generated/gemini_pack2.json'
HIDE={
 'U8.single.048','U8.single.053','U8.single.100','U8.single.103','U8.single.127','U8.match.002','U8.match.028',
 'H1.single.001','H1.single.008','H1.single.025','H2.single.069','H2.single.111','H2.single.116','H2.single.196',
 'H3.single.031','H3.single.111','H3.single.100','H3.single.121','H3.single.116','H4.single.033','H3.match.028',
 'H4.single.017','H4.single.098','H5.single.114','H5.single.026','H5.single.040','H6.single.129',
 'H7.single.015','H7.single.044','H7.single.079','H7.single.111','H7.single.189','H8.single.065','H8.match.012',
 'H8.single.069','H8.single.131','H8.single.191','PM.v5.16','LE.2.q2','LE.3.q2','LE.4.q1','M1.single.045','M1.single.050','M1.single.051','M1.single.052','M1.single.060','M1.single.097','M1.single.120','M1.single.121','M1.single.122','M1.single.137','M2.single.048','M2.single.074','M3.single.074','M3.single.083','M3.single.132','M4.single.069','M4.short.025','M4.match.003','M5.match.012','M6.single.098','M6.single.102','M6.single.111','M6.single.006','M6.single.012','U1.match.021','U1.match.022','U1.match.028','U2.single.081','U2.single.092','U2.single.167','U2.single.207','U3.single.019','U3.single.038','U3.single.048','U3.single.075','U3.single.116','U3.single.141','U3.single.205','U3.single.208','U4.single.039','U4.single.153','U4.single.042','U4.single.067','U5.single.153','U5.single.031','U5.single.081','U6.single.031','U6.single.183','U6.single.032'
}
def norm(q, source):
 q=json.loads(json.dumps(q,ensure_ascii=False)); q.setdefault('status','draft'); q['status']='draft'; q['reviewed_at']=None; q.setdefault('source','gemini-1' if 'pack1' in source else 'gemini-2'); q.setdefault('purposes',['practice'])
 typ=q.get('type','single')
 if typ=='single': q['type']='single_choice'
 if typ=='short': q['type']='short_answer'; q['accepted_answers']=q.get('accepted_answers',q.get('accepted',[q.get('answer')]))
 if typ=='sequence': q['type']='ordering'; q['items']=q.pop('events',q.get('items',[])); q['hint']=''
 if typ=='multi3': q['type']='multiple_choice'; q['select']=3
 if q.get('type')=='ordering': q['hint']=''
 q['source_package']=source
 if any(f'/{x}/' in f'/{source}' for x in ('U1','U2','U3','U4','U5','U6')): q['subject']='ukrainian'
 elif any(f'/{x}/' in f'/{source}' for x in ('R1','R2')): q['subject']='history' if '/R2/' in f'/{source}' else 'ukrainian'
 elif any(f'/{x}/' in f'/{source}' for x in ('M1','M2','M3','M4','M5','M6')): q['subject']='math'
 elif any(f'/{x}/' in f'/{source}' for x in ('U7','U8')): q['subject']='ukrainian'
 elif any(f'/{x}/' in f'/{source}' for x in ('H1','H2','H3','H4','H5','H6','H7','H8')): q['subject']='history'
 elif '/PM/' in f'/{source}': q['subject']='math'
 elif '/PE/' in f'/{source}' or '/LE/' in f'/{source}': q['subject']='english'
 if q.get('topic')=='наголос' or str(q.get('id','')).startswith('U1.') and 'stress' in str(q.get('topic','')).lower(): q['hidden']=True
 if str(q.get('id','')).startswith('M4.') and any(w in str(q).lower() for w in ('інтеграл','первісн')):
  q['scope']='extended'; q['purposes']=['practice']
 # Review-approved technical normalizations only.
 def clean(v):
  if isinstance(v,str):
   if '$' in v: v=re.sub(r'(?<=\d),(?=\d)', '{,}', v); v=v.replace('\\\\','\\')
   return v.replace("'",'’') if q.get('subject') in ('ukrainian','history') else v
  if isinstance(v,list): return [clean(x) for x in v]
  if isinstance(v,dict): return {k:clean(x) for k,x in v.items()}
  return v
 q=clean(q)
 if q.get('id')=='M4.short.031': q['answer']='4'; q['accepted_answers']=['4']
 if q.get('id') in HIDE: q['hidden']=True
 return q
def collect(roots):
 qs=[]; exams=[]; lessons=[]; references=[]
 if not isinstance(roots,(list,tuple)): roots=[roots]
 for root in roots:
  for p in sorted(root.rglob('*.json')):
   try:d=json.loads(p.read_text(encoding='utf8'))
   except Exception: continue
   rel=str(p.relative_to(root)); source=f"{root.name}/{rel}"
   if '/reference/' in f'/{rel}' or rel.startswith('reference/'):
    references.append({'id':source,'source_package':source,'status':'draft','data':d}); continue
   if 'mock/' in rel:
    exams.append({'id':f"{d.get('subject','')}.mock.v{d.get('variant')}",'subject':d.get('subject'),'variant':d.get('variant'),'title':d.get('title'),'time_minutes':d.get('time_minutes'),'structure_note':d.get('structure_note'),'uncertain':d.get('uncertain',False),'status':'draft','items':[norm(x,source) for x in d.get('items',[])]}); continue
   if 'lessons/' in rel:
    for lesson in d.get('lessons',[]):
     lessons.append({**lesson,'type':'lesson','status':'draft','reviewed_at':None,'source':'gemini-2','source_package':source})
     qs.extend(norm(x,source) for x in lesson.get('check',[]))
    continue
   qs.extend(norm(x,source) for x in d.get('items',[]))
 by={}
 for q in qs: by[q['id']]=q
 return list(by.values()), exams, lessons, references
def main():
 ap=argparse.ArgumentParser(); ap.add_argument('--accept',action='store_true'); ap.add_argument('--vektor',type=Path); ap.add_argument('--output',type=Path,default=OUT); args=ap.parse_args()
 if not args.accept: raise SystemExit('Refusing to write without --accept')
 if args.vektor:
  with tempfile.TemporaryDirectory() as td:
   with zipfile.ZipFile(args.vektor) as z: z.extractall(td)
   questions,exams,lessons,references=collect([Path(td)])
 else: questions,exams,lessons,references=collect([PACK1,PACK])
 out={'format':'vektor-gemini-pack2','version':1,'source':{'id':'gemini-2-pack2','label':'Gemini 2 package 2','org':'Gemini','status':'draft'},'questions':questions,'mock_exams':exams,'lessons':lessons,'references':references,'hidden_ids':sorted(q['id'] for q in questions if q.get('hidden')),'sequence_hints_hidden':True}
 base=ROOT/'data/generated/gemini'; (base/'mock').mkdir(parents=True,exist_ok=True); (base/'reference').mkdir(parents=True,exist_ok=True)
 for subject in ('math','ukrainian','history','english'):
  rows=[q for q in questions if q.get('subject')==subject]
  (base/f'{subject}.json').write_text(json.dumps({'format':'vektor-gemini-subject','version':1,'source':out['source'],'subject':subject,'questions':rows},ensure_ascii=False,indent=2)+'\n')
 for subject in ('math','english'):
  (base/'mock'/f'{subject}.json').write_text(json.dumps({'format':'vektor-gemini-mocks','version':1,'source':out['source'],'subject':subject,'variants':[x for x in exams if x['subject']==subject]},ensure_ascii=False,indent=2)+'\n')
 (base/'lessons_english.json').write_text(json.dumps({'format':'vektor-gemini-lessons','version':1,'source':out['source'],'lessons':lessons},ensure_ascii=False,indent=2)+'\n')
 for ref in references:
  name=Path(ref['id']).stem; (base/'reference'/f'{name}.json').write_text(json.dumps(ref,ensure_ascii=False,indent=2)+'\n')
 manifest={'format':'vektor-gemini-pack2-manifest','version':1,'source':out['source'],'subjects':{s:f'{s}.json' for s in ('math','ukrainian','history','english')},'mocks':{s:f'mock/{s}.json' for s in ('math','english')},'lessons':'lessons_english.json','references':[f'reference/{Path(r["id"]).stem}.json' for r in references],'hidden_ids':out['hidden_ids'],'counts':{'questions':len(questions),'visible':sum(not q.get('hidden') for q in questions),'mocks':len(exams),'lessons':len(lessons)}}
 (base/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n')
 if args.output != OUT:
  args.output.parent.mkdir(parents=True,exist_ok=True); args.output.write_text(json.dumps(out,ensure_ascii=False,indent=2)+'\n')
 print(f'imported {len(questions)} questions, {len(exams)} mock exams, {len(lessons)} lessons; hidden {len(out["hidden_ids"])}; split into {base}')
if __name__=='__main__': main()
