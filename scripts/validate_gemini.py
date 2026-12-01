#!/usr/bin/env python3
"""Strict offline validator for Gemini 2 package files. It only validates; it never rewrites content."""
import argparse,json,re,sys
from pathlib import Path
CYR=re.compile(r'[А-Яа-яІіЇїЄєҐґ]'); LAT=re.compile(r'[A-Za-z]')
TYPES={'single','single_choice','matching','sequence','ordering','short','short_answer','multi3','multiple_choice','mock','lesson','misconception','card','explain','DM'}
def words(s): return re.findall(r"[A-Za-zА-Яа-яІіЇїЄєҐґ’']+",str(s))
def mixed(s):
 return any(CYR.search(w) and LAT.search(w) for w in words(s))
def walk(x):
 if isinstance(x,str): yield x
 elif isinstance(x,dict):
  for v in x.values(): yield from walk(v)
 elif isinstance(x,list):
  for v in x: yield from walk(v)
def check(path):
 d=json.loads(Path(path).read_text(encoding='utf-8')); errs=[]; items=d.get('items',d.get('questions',[]))
 if not isinstance(items,list): return [f'{path}: items/questions must be array']
 seen=set()
 for n,q in enumerate(items,1):
  where=f'{path}:{q.get("id",n)}'
  if not q.get('id') or q['id'] in seen: errs.append(f'{where}: duplicate/empty id')
  seen.add(q.get('id'))
  typ=q.get('type','single')
  if typ not in TYPES: errs.append(f'{where}: unknown type {typ}')
  if q.get('status') not in (None,'draft'): errs.append(f'{where}: new content must be draft')
  if q.get('reviewed_at') not in (None,''): errs.append(f'{where}: reviewed_at must be null')
  if any(mixed(s) for s in walk(q)): errs.append(f'{where}: mixed Latin/Cyrillic token')
  if typ in ('single','single_choice','multi3'):
   choices=q.get('choices',[]); ans=q.get('answer')
   if not isinstance(choices,list) or len(choices)<4: errs.append(f'{where}: choices missing')
   if typ=='multi3' and (len(choices)!=7 or not isinstance(ans,list) or len(ans)!=3 or len(set(ans))!=3 or any(not isinstance(i,int) or i<0 or i>=7 for i in ans)): errs.append(f'{where}: multi3 requires three of seven')
   elif typ!='multi3' and (not isinstance(ans,int) or ans<0 or ans>=len(choices)): errs.append(f'{where}: answer outside choices')
   wrong=q.get('explanation',{}).get('wrong_options',[])
   if typ=='single' and len(wrong)!=len(choices)-1: errs.append(f'{where}: wrong_options count')
   if typ=='single' and isinstance(ans,int):
    for note,idx in zip(wrong,[i for i in range(len(choices)) if i!=ans]):
     if not str(note).lstrip().startswith(('«'+str(choices[idx])+'»','"'+str(choices[idx])+'"')): errs.append(f'{where}: wrong_options order/prefix')
  elif typ=='matching':
   if not isinstance(q.get('left'),list) or not isinstance(q.get('right'),list) or not isinstance(q.get('answer'),dict): errs.append(f'{where}: matching fields')
  elif typ in ('sequence','ordering'):
   if not isinstance(q.get('items'),list) or not isinstance(q.get('answer'),list): errs.append(f'{where}: sequence fields')
  elif typ=='short':
   if 'answer' not in q and 'answer_value' not in q: errs.append(f'{where}: short answer missing')
  hint=str(q.get('hint','')).casefold()
  if any(str(c).casefold() in hint for c in q.get('choices',[]) if str(c).strip()): errs.append(f'{where}: hint leaks choice')
  for s in walk(q):
   if s.count('$')%2: errs.append(f'{where}: unbalanced KaTeX delimiters')
 return errs
if __name__=='__main__':
 ap=argparse.ArgumentParser();ap.add_argument('paths',nargs='+');args=ap.parse_args(); errors=[]
 for p in args.paths: errors.extend(check(p))
 if errors: print('\n'.join(errors));sys.exit(1)
 print(f'Gemini validation OK ({len(args.paths)} files)')
