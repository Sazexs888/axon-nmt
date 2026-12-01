#!/usr/bin/env python3
"""Strict learner-course audit: repetition, answer leakage, language and topic fit."""
from __future__ import annotations
import argparse, json, re, difflib
from collections import Counter
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
COURSE=ROOT/'data/course'
BANNED_WRONG_PHRASES=('суперечить факту','відкидаємо на кроці перевірки','не виконує умову','не відповідає умові','не відповідає тексту')
STOP={'the','and','that','this','with','from','what','which','text','passage','варіант','текст','відповідь','правильний','правильна','правильне','для','в','і','та','що','це','як','на','до','у','не','є','про','з','а','або','після','має','дає'}

def norm(s): return re.sub(r'\s+',' ',str(s).lower()).strip()
def tokens(s): return set(re.findall(r"[a-zа-яіїєґ']{4,}",norm(s)))
def key_position_errors(lesson_id, keys):
 issues=[]
 if not keys: return issues
 counts=Counter(keys); top,n=counts.most_common(1)[0]
 if len(keys)>=5 and len(counts)<3: issues.append(f'{lesson_id}: mini-test keys use only {len(counts)} positions')
 if len(keys)>=5 and n/len(keys)>.6: issues.append(f'{lesson_id}: answer index {top} is {n}/{len(keys)} ({n/len(keys):.0%})')
 return issues
def has_numbered_template(prompt):
 return bool(re.search(r'\(\s*перевірка\s+\d+\s*\)', norm(prompt)))
PLACEHOLDER_RE = re.compile(r'(жоден із наведених|усі наведені|немає правильної|none of the above|none of the listed)', re.I)
MARKER_RE = re.compile(r'(?:маркер|marker)|(?=[A-Za-zА-Яа-яІіЇїЄєҐґ]{20,}\b)(?=[A-Za-zА-Яа-яІіЇїЄєҐґ]*[A-Za-z])(?=[A-Za-zА-Яа-яІіЇїЄєҐґ]*[А-Яа-яІіЇїЄєҐґ])[A-Za-zА-Яа-яІіЇїЄєҐґ]+', re.I)
POSITION_RE = re.compile(r'\b(?:перший|другий|третій|четвертий|останній)\s+варіант\b|\bваріант\s+[А-Е]\b', re.I)
DOUBLE_PUNCT_RE = re.compile(r'\.\.|\.\»|\.\"')
RUSSIAN_TRAP_RE = re.compile(r'\b(?:нос|ещё|его|что|это|как|или)\b', re.I)
FORMULA_RE = re.compile(r'\$(.*?)\$', re.S)
def is_sentence_heading(heading):
 words=re.findall(r"[a-zа-яіїєґ’']+", str(heading).lower())
 return len(words)>6 or bool(re.match(r'^\s*\d+\s*[.)]', str(heading)))
def main():
 ap=argparse.ArgumentParser(); ap.add_argument('--subject'); ap.add_argument('--json',action='store_true'); args=ap.parse_args()
 files=sorted(COURSE.glob(f'{args.subject}/*.json' if args.subject else '*/*.json'))
 errors=[]; warns=[]; stats={}
 for p in files:
  if p.name in {'syllabus.json','index.json'}: continue
  try:d=json.loads(p.read_text(encoding='utf-8'))
  except Exception as e: errors.append(f'{p}: invalid JSON {e}'); continue
  lid=d.get('id',p.stem); theory=d.get('theory',[]); tests=d.get('mini_test',[]); examples=d.get('worked_examples',[])
  texts=[norm(x.get('text','')) for x in theory]
  if len(theory)>10: errors.append(f'{lid}: theory has {len(theory)} sections (>10)')
  if len(theory)<6: errors.append(f'{lid}: theory has {len(theory)} sections (<6)')
  theory_words=sum(len(x.split()) for x in texts)
  # 15.11: the old 900-word floor pushed generators into filler (repeated sentences,
  # «Урок … розділ N …»). A focused lesson is judged by the anti-filler checks below.
  if theory_words<120: errors.append(f'{lid}: theory has only {theory_words} words (<120)')
  prefixes=[x[:80] for x in texts if x]
  if len(prefixes)!=len(set(prefixes)): errors.append(f'{lid}: duplicate theory paragraph prefix')
  for sec in theory:
   if is_sentence_heading(sec.get('heading','')): errors.append(f"{lid}: sentence-like theory heading {sec.get('heading','')!r}")
  dup=[t for t,c in Counter(texts).items() if t and c>1]
  if dup: errors.append(f'{lid}: duplicate theory sections ({len(dup)})')
  ex_prompts=[norm(x.get('prompt','')) for x in examples]
  test_prompts=[norm(x.get('prompt','')) for x in tests]
  if len(test_prompts)!=len(set(test_prompts)):
   errors.append(f'{lid}: duplicate mini-test prompts ({len(test_prompts)-len(set(test_prompts))})')
  overlaps=set(ex_prompts)&set(test_prompts)
  if overlaps: errors.append(f'{lid}: example/test prompt overlap ({len(overlaps)})')
  # Near-copies too: a mini-test must check the skill on new words/numbers (Claude 2026-11-16).
  from difflib import SequenceMatcher
  # Same question frame on a NEW quoted word or new numbers is the desired practice, not a repeat.
  def anchors(t): return set(re.findall(r'«[^»]+»|\d+',t))
  near=[t for t in test_prompts if t not in overlaps and any(e and SequenceMatcher(None,t,e).ratio()>=0.7 and not (anchors(t) and anchors(t)!=anchors(e)) for e in ex_prompts)]
  if near: errors.append(f'{lid}: mini-test repeats a worked example ({len(near)}): {near[0][:60]}')
  # Repeated seven-word runs are filler pasted across theory sections.
  repeated_run=False
  for sec_text in texts:
   theory_words_all=[w for w in re.findall(r"[a-zа-яіїєґ’']+", sec_text) if len(w)>1 and w not in {'frac','cdot','sqrt'}]
   runs=Counter(' '.join(theory_words_all[i:i+7]) for i in range(max(0,len(theory_words_all)-6)))
   repeated_run = repeated_run or any(n>1 for n in runs.values())
  if repeated_run: errors.append(f'{lid}: repeated seven-word theory run')
  step_texts=[]
  for q in tests:
   ch=[norm(x) for x in q.get('choices',[])]
   min_choices=4
   if len(ch)<min_choices: errors.append(f"{lid}/{q.get('id','?')}: fewer than 4 choices")
   if lid.startswith('math.') and len(ch) not in (4,5): errors.append(f"{lid}/{q.get('id','?')}: math question must have 4 or 5 choices")
   if len(ch)!=len(set(ch)): errors.append(f"{lid}/{q.get('id','?')}: duplicate choices")
   placeholders=[i for i,x in enumerate(ch) if PLACEHOLDER_RE.search(x)]
   if placeholders and not (len(placeholders)==1 and q.get('answer') in placeholders): errors.append(f"{lid}/{q.get('id','?')}: placeholder choice")
   if len(ch)>=2 and any(a.startswith(b) or b.startswith(a) for i,a in enumerate(ch) for b in ch[i+1:] if len(a)>8 and len(b)>8):
    warns.append(f"{lid}/{q.get('id','?')}: choice prefix similarity")
   exp=q.get('explanation',{}); wrong=exp.get('wrong_options',[])
   all_exp_text=' '.join([str(exp.get(k,'')) for k in ('idea','answer','typical_error')] + [str(x) for x in exp.get('steps',[])]+[str(x) for x in wrong])
   if MARKER_RE.search(all_exp_text): errors.append(f"{lid}/{q.get('id','?')}: marker or meaningless token in explanation")
   repeated_tokens=Counter(w for w in re.findall(r"[a-zа-яіїєґ’']{6,}", norm(all_exp_text)) if w not in STOP)
   if any(n>=3 and (('marker' in w) or ('маркер' in w) or len(w)>24) for w,n in repeated_tokens.items()):
    errors.append(f"{lid}/{q.get('id','?')}: repeated meaningless explanation token")
   if any(POSITION_RE.search(str(x)) for x in exp.get('steps',[])):
    errors.append(f"{lid}/{q.get('id','?')}: explanation step points to option position")
   if DOUBLE_PUNCT_RE.search(str(exp.get('answer',''))): errors.append(f"{lid}/{q.get('id','?')}: double punctuation in answer explanation")
   if RUSSIAN_TRAP_RE.search(all_exp_text): errors.append(f"{lid}/{q.get('id','?')}: Russian trap word in explanation")
   for formula in FORMULA_RE.findall(all_exp_text):
    if any(ord(ch) < 32 and ch not in '\t' for ch in formula):
     errors.append(f"{lid}/{q.get('id','?')}: control character inside KaTeX formula")
    if re.search(r'\\\\[A-Za-z]', formula) and 'aligned' not in formula:
     errors.append(f"{lid}/{q.get('id','?')}: doubled backslash inside KaTeX formula")
   step_texts.append(' '.join(norm(x) for x in exp.get('steps',[])))
   if len(wrong)!=max(0,len(ch)-1): errors.append(f"{lid}/{q.get('id','?')}: wrong_options count mismatch")
   if len(set(norm(x) for x in wrong))<len(wrong): errors.append(f"{lid}/{q.get('id','?')}: duplicate wrong-option notes")
   wrong_indices=[i for i in range(len(ch)) if i != q.get('answer')]
   if len(wrong)==len(wrong_indices):
    for wi,ci in enumerate(wrong_indices):
     w=norm(wrong[wi]); c=norm(ch[ci])
     if not (w.startswith('«'+c+'»') or w.startswith('\"'+c+'\"')):
      errors.append(f"{lid}/{q.get('id','?')}: wrong explanation not linked to choice {ci}")
     else:
      tail_choice=w.split('—',1)[-1].strip() if '—' in w else ''
      if tail_choice.startswith(c+' —') or tail_choice.startswith(c+' -'):
       errors.append(f"{lid}/{q.get('id','?')}: wrong explanation repeats choice text")
   if any(any(phrase in norm(x) for phrase in BANNED_WRONG_PHRASES) for x in wrong): errors.append(f"{lid}/{q.get('id','?')}: banned wrong-option template")
   if not isinstance(q.get('answer'),int) or not 0<=q['answer']<len(ch): errors.append(f"{lid}/{q.get('id','?')}: invalid answer index")
   if has_numbered_template(q.get('prompt','')):
    errors.append(f"{lid}/{q.get('id','?')}: numbered template marker in prompt")
   for wi, ci in zip(wrong, wrong_indices):
    wnorm=norm(wi)
    # The required prefix is the choice itself; inspect only the explanatory
    # tail for accidental references to another option.
    tail=wnorm.split('—',1)[-1]
    for oi, other in enumerate(ch):
     if oi != ci and len(other)>3 and re.search(r'(?<![a-zа-яіїєґ0-9])'+re.escape(norm(other))+r'(?![a-zа-яіїєґ0-9])', tail):
      errors.append(f"{lid}/{q.get('id','?')}: wrong explanation for choice {ci} mentions choice {oi}")
  for i,a in enumerate(step_texts):
   for j,b in enumerate(step_texts[:i]):
    if a and b and difflib.SequenceMatcher(None,a,b).ratio()>=0.7:
     errors.append(f'{lid}: repeated mini-test steps {i+1} and {j+1}')
  words=sum(len(x.split()) for x in texts)
  stats[lid]={'theory_words':words,'theory_sections':len(theory),'tests':len(tests),'examples':len(examples),'key_positions':[q.get('answer') for q in tests if isinstance(q.get('answer'),int)]}
 # Repeated distractor explanations across the whole course are a template smell.
 wrong_texts=[]
 for p in files:
  try: data=json.loads(p.read_text(encoding='utf-8'))
  except Exception: continue
  for q in data.get('mini_test',[]): wrong_texts.extend(norm(x) for x in q.get('explanation',{}).get('wrong_options',[]))
 hint_texts=[]
 for p in files:
  try: data=json.loads(p.read_text(encoding='utf-8'))
  except Exception: continue
  hint_texts.extend(norm(q.get('hint','')) for q in data.get('mini_test',[]) if q.get('hint'))
 for text,count in Counter(hint_texts).items():
  if count>=3: errors.append(f'course: same hint in {count} questions: {text[:70]}')
 for text,count in Counter(wrong_texts).items():
  if count>2: errors.append(f'course: repeated wrong-option explanation {count} times: {text[:70]}')
 # Any common phrase of six words plus a repeated next word signals a template.
 ngrams=Counter()
 for text in wrong_texts:
  words=re.findall(r"[a-zа-яіїєґ’'0-9]+", text)
  ngrams.update(' '.join(words[i:i+6]) for i in range(max(0,len(words)-5)))
 for phrase,count in ngrams.items():
  if count>=3 and len(phrase.split())>=6: errors.append(f'course: shared wrong-option phrase {count} times: {phrase[:70]}')
 # Check each mini-test independently. Aggregating by subject can hide a lesson
 # whose answer is always in the same position.
 for lid,s in stats.items():
  keys=s['key_positions']
  errors.extend(key_position_errors(lid,keys))
 # Identical key sequences across lessons make answer-position guessing possible.
 sequences={lid:tuple(s['key_positions']) for lid,s in stats.items() if len(s['key_positions'])>=5}
 rotations=[]
 for lid,seq in sequences.items():
  if len(seq)>=4 and all(seq[i]==(seq[0]+i)%4 for i in range(len(seq))): rotations.append(lid)
 if len(rotations)>=3: errors.append(f'course: mechanical cyclic key rotation in {len(rotations)} lessons')
 elif rotations: warns.extend(f'{lid}: cyclic answer-key rotation' for lid in rotations)
 for lid, seq in sequences.items():
  peers=[other for other,other_seq in sequences.items() if other<lid and other_seq==seq]
  if peers: warns.append(f'{lid}: identical answer-key order to {peers[0]}')
 out={'errors':errors,'warnings':warns,'lessons':stats}
 if args.json: print(json.dumps(out,ensure_ascii=False,indent=2))
 else:
  print(f'Course audit: {len(stats)} lessons, {len(errors)} errors, {len(warns)} warnings')
  for x in errors: print('ERROR',x)
  for x in warns: print('WARN',x)
 return 1 if errors else 0
if __name__=='__main__': raise SystemExit(main())
