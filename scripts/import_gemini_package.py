#!/usr/bin/env python3
"""Import validated Gemini 2 files without reordering or inventing content."""
import argparse,json
from pathlib import Path
from validate_gemini import check

def convert(q):
 q=json.loads(json.dumps(q,ensure_ascii=False)); typ=q.get('type','single')
 if typ=='single': q['type']='single_choice'
 if typ=='short': q['type']='short_answer'; q['accepted_answers']=q.get('accepted_answers',q.get('accepted',[]))
 if typ=='sequence': q['type']='ordering'; q['items']=q.pop('events',q.get('items',[]))
 if typ=='multi3': q['type']='multiple_choice'; q['select']=3
 q['status']='draft';q['reviewed_at']=None;q.setdefault('purposes',['practice']);q.setdefault('source','gemini-2')
 return q
if __name__=='__main__':
 ap=argparse.ArgumentParser();ap.add_argument('input');ap.add_argument('output');args=ap.parse_args(); p=Path(args.input); errors=check(p)
 if errors: raise SystemExit('\n'.join(errors))
 d=json.loads(p.read_text(encoding='utf8')); items=d.get('items',d.get('questions',[])); out={'format':'vektor-gemini-package','version':1,'source':{'id':'gemini-2','label':'Gemini 2','org':'Gemini','status':'draft'},'questions':[convert(q) for q in items]}; Path(args.output).parent.mkdir(parents=True,exist_ok=True);Path(args.output).write_text(json.dumps(out,ensure_ascii=False,indent=2)+'\n');print(f'imported {len(items)}')
