#!/usr/bin/env python3
"""Paired synthetic experiment: truth Q is fixed, model Q is corrupted."""
from __future__ import annotations
import copy, json, random, statistics, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]; sys.path.insert(0,str(ROOT))
from scripts.simulate import learning_run, rank_skills

GRAPH=json.loads((ROOT/'data/generated/gemini_skill_graph.json').read_text())
MATH_NODES=[n for n in GRAPH['nodes'] if n['subject']=='math']
SKILLS=[{'id':n['id'],'requires':n.get('prerequisites',[]),'topic':n['id']} for n in MATH_NODES]
# Graph-aware BKT needs meaningful topic groups.  Assign each node to its
# nearest foundation instead of the previous constant ``math`` topic.
_parents={s['id']:set(s['requires']) for s in SKILLS}
def _foundation(sid):
 seen=set(); frontier=[sid]
 while frontier:
  x=frontier.pop()
  if x in seen: continue
  seen.add(x)
  if not _parents.get(x): return x
  frontier.extend(_parents[x])
 return sid
for _s in SKILLS: _s['topic']=_foundation(_s['id'])
BANK=json.loads((ROOT/'data/generated/gemini/math.json').read_text())['questions']
TRUTH=[{'id':q['id'],'skills':list(q['skills'])} for q in BANK if q.get('skills')]
IDS=[s['id'] for s in SKILLS]
ROOTS={s['id'] for s in SKILLS if not s.get('requires')}
PARENTS={s['id']:set(s.get('requires',[])) for s in SKILLS}
CHILDREN={sid:set() for sid in IDS}
for sid, parents in PARENTS.items():
 for parent in parents: CHILDREN.setdefault(parent,set()).add(sid)
DEPTH={sid:(0 if not PARENTS[sid] else 1 if all(not PARENTS[p] for p in PARENTS[sid]) else 2) for sid in IDS}
GAP_CANDIDATES=sorted(sid for sid in IDS if DEPTH[sid] <= 1 and len(CHILDREN.get(sid,set())) >= 2)
if len(GAP_CANDIDATES) < 8: GAP_CANDIDATES=sorted(ROOTS)
# The syllabus order is the control condition: numbers/expressions, equations,
# functions, probability/statistics, planimetry, stereometry.  Within a module
# use stable lexical order so the control remains reproducible.
_MODULE_WORDS=[('numbers',('number','fraction','percent','proportion','exponent','root','absolute','factor')),
 ('equations',('equation','inequality','linear_','quadratic_','rational_','irrational_','parameter','systems','interval')),
 ('functions',('function','logarithm','derivative','antiderivative','integral','progression')),
 ('probability',('combinatorics','probability','statistics','median','mode','range')),
 ('planimetry',('geometry','triangle','quadrilateral','circle','coordinate')),
 ('stereometry',('spatial','solid','surface','volume','cone','vector')),
 ('trigonometry',('trig',))]
def _module_rank(sid):
 name=sid.rsplit('.',1)[-1]
 for rank,(_,words) in enumerate(_MODULE_WORDS):
  if any(word in name for word in words): return rank
 return len(_MODULE_WORDS)
FIXED_ORDER=sorted(IDS, key=lambda sid:(_module_rank(sid), sid))
PARAMS={'slip':0.1,'guess':0.2,'learn':0.16,'p_init':0.55}
CONFIG={'q_leak':0.1,'root_gaps_min':1,'root_gaps_max':3,'prior_mastery':0.7,'prior_mastery_child':0.85,'learning_tasks':30,'learning_checkpoints':[0,5,10,15,20,25,30],'misconceptions':[]}
STRATEGIES=['random','fixed','bkt','bkt_graph','bkt_skill_graph']
# The old simulator calls this six-way set; `recent` is included separately
# because task 55 asks for the five named baselines plus the skill graph.
STRATEGIES=['random','fixed','frequency','bkt','bkt_graph','bkt_skill_graph']
SEEDS=list(range(1,21)); LEARNERS=100

def corrupt_truth(rate:float, seed:int):
 rng=random.Random(seed); out=copy.deepcopy(TRUTH); n=round(len(out)*rate)
 for i in rng.sample(range(len(out)),n):
  old=out[i]['skills'][0]; choices=[x for x in IDS if x!=old]; out[i]['skills'][0]=rng.choice(choices)
 return out

def ci(values, seed=5514, iterations=4000):
 if not values:return {'low':None,'high':None}
 rng=random.Random(seed); n=len(values); means=[]
 for _ in range(iterations): means.append(sum(values[rng.randrange(n)] for _ in range(n))/n)
 means.sort(); return {'low':means[int(.025*iterations)],'high':means[int(.975*iterations)-1]}

def mean_ci(seed_rows, key):
 vals=[statistics.mean(row[key] for row in rows) for rows in seed_rows]
 return statistics.mean(vals), ci(vals)

def run_rate(rate, model_q, label_seed):
 by={s:[] for s in STRATEGIES}
 # Same participant seeds and learner IDs are intentionally reused at every rate.
 for seed in SEEDS:
  for strategy in STRATEGIES:
   rows=[]
   for learner in range(LEARNERS):
    rows.append(learning_run(strategy, seed*1000003+learner*97, SKILLS, model_q, PARAMS, CONFIG, follow=.6, truth_questions=TRUTH, gap_candidates=GAP_CANDIDATES, fixed_order=FIXED_ORDER))
   by[strategy].append(rows)
 return by

all_results=[]
for rate in (0.0,0.05,0.10,0.25):
 model=TRUTH if rate==0 else corrupt_truth(rate,55100+round(rate*1000))
 by=run_rate(rate,model,55100+round(rate*1000))
 for strategy, seed_rows in by.items():
  metrics={}
  for key in ('root_precision_at_3_mean','mastery_by_tasks','questions_to_first_root_hit','brier','auc_roc'):
   if key=='mastery_by_tasks':
    val,interval=mean_ci(seed_rows,lambda r:r[key][30]) if False else (None,None)
    vals=[statistics.mean(row[key][30] for row in rows) for rows in seed_rows]; val=statistics.mean(vals); interval=ci(vals)
   else:
    vals=[statistics.mean([row[key] for row in rows if row[key] is not None]) for rows in seed_rows if any(row[key] is not None for row in rows)]
    val=statistics.mean(vals) if vals else None; interval=ci(vals) if vals else {'low':None,'high':None}
   metrics[key]={'value':val,'ci95':interval}
  seed_values={}
  for key in ('root_precision_at_3_mean','mastery_by_tasks','questions_to_first_root_hit','brier','auc_roc'):
   values=[]
   for rows in seed_rows:
    raw=([row[key][30] for row in rows] if key=='mastery_by_tasks' else [row[key] for row in rows if row[key] is not None])
    values.append(statistics.mean(raw) if raw else None)
   seed_values[key]=values
  all_results.append({'rate':rate,'strategy':strategy,'metrics':metrics,'seed_values':seed_values})
# 0% identity check is exact for the same seeds and copied Q.
identity=True
base_by=run_rate(0.0,TRUTH,55100)
# Re-run comparison deterministically through a digest of key metrics.
base_by2=run_rate(0.0,corrupt_truth(0.0,55100),55100)
for st in STRATEGIES:
 for a,b in zip(base_by[st],base_by2[st]):
  for x,y in zip(a,b):
   if (x['root_precision_at_3_mean'],x['mastery_by_tasks'][30],x['questions_to_first_root_hit']) != (y['root_precision_at_3_mean'],y['mastery_by_tasks'][30],y['questions_to_first_root_hit']): identity=False
# Paired deltas versus 0% for every strategy, bootstrap over seed-level differences.
for item in all_results:
 if item['rate']==0: continue
 base=next(x for x in all_results if x['rate']==0 and x['strategy']==item['strategy'])
 item['paired_delta']={}; item['paired_delta_ci95']={}
 for k in item['metrics']:
  a,b=item['seed_values'][k],base['seed_values'][k]
  if all(x is not None and y is not None for x,y in zip(a,b)):
   diffs=[x-y for x,y in zip(a,b)]; item['paired_delta'][k]=statistics.mean(diffs); item['paired_delta_ci95'][k]=ci(diffs,seed=5514+round(item['rate']*1000))
  else: item['paired_delta'][k]=None; item['paired_delta_ci95'][k]={'low':None,'high':None}
# Regression probe: graph activation must alter a rank on a tiny chain.
probe=[{'id':'a','requires':[],'topic':'t1'},{'id':'b','requires':['a'],'topic':'t2'},{'id':'c','requires':['b'],'topic':'t2'}]
probe_states={'a':0.1,'b':0.1,'c':0.1}; probe_history={x:[] for x in 'abc'}
probe_bkt=rank_skills('bkt',probe,probe_states,probe_history,{'c':2},probe,['a','b','c'],random.Random(1),[])
probe_graph=rank_skills('bkt_graph',probe,probe_states,probe_history,{'c':2},probe,['a','b','c'],random.Random(1),[])
if probe_bkt == probe_graph: raise RuntimeError('bkt_graph regression probe did not change rank')
# figures: compact SVGs with actual values and CIs
out_dir=ROOT/'docs/research/figures/gemini_graph_55'; out_dir.mkdir(parents=True,exist_ok=True)
def esc(x): return str(x).replace('&','&amp;').replace('<','&lt;').replace('>','&gt;')
def write_svg(path,title, rows, value_key, y_label):
 W,H=1200,700; left,top=230,70; plotw,ploth=900,520
 vals=[r['metrics'][value_key]['value'] for r in rows]; highs=[r['metrics'][value_key]['ci95']['high'] for r in rows if r['metrics'][value_key]['ci95']['high'] is not None]; ymax=max(highs+[.01])*1.18
 parts=[f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}"><rect width="100%" height="100%" fill="#fff"/><text x="30" y="34" font-family="sans-serif" font-size="22" font-weight="700">{esc(title)}</text><text x="30" y="58" font-family="sans-serif" font-size="13" fill="#5b6678">Синтетичні дані; 95% CI bootstrap за 20 парами seed</text>']
 for i,r in enumerate(rows):
  y=top+i*34; v=r['metrics'][value_key]['value']; lo=r['metrics'][value_key]['ci95']['low']; hi=r['metrics'][value_key]['ci95']['high']; w=plotw*v/ymax
  parts.append(f'<text x="{left-12}" y="{y+19}" text-anchor="end" font-family="sans-serif" font-size="13">{esc(r["strategy"])} / {r["rate"]:.0%}</text><rect x="{left}" y="{y}" width="{w:.1f}" height="22" fill="#5168b5"/><text x="{left+w+8:.1f}" y="{y+16}" font-family="sans-serif" font-size="12">{v:.4f} [{lo:.4f}; {hi:.4f}]</text>')
 parts.append('</svg>'); path.write_text(''.join(parts))
write_svg(out_dir/'recommenders.svg','Рекомендатор × root Precision@3', [r for r in all_results if r['rate']==0], 'root_precision_at_3_mean','Precision@3')
write_svg(out_dir/'q_sensitivity.svg','Метрика × рівень помилки Q (skill graph)', [r for r in all_results if r['strategy']=='bkt_skill_graph'], 'root_precision_at_3_mean','Precision@3')
# serialize without bulky per-learner rows
for _item in all_results: _item.pop('seed_values',None)
out={'format':'vektor-gemini-graph-research-v3','synthetic_only':True,'status':'draft','method':{'truth_q':'manual reviewed Q after B','model_q':'copy with primary skill replaced randomly at fixed corruption seed','paired_seeds':SEEDS,'learners_per_seed':LEARNERS,'bootstrap_iterations':4000,'follow':.6,'parameters':PARAMS,'gap_candidates':GAP_CANDIDATES,'fixed_order':FIXED_ORDER,'identity_check_at_0_percent':identity,'bkt_graph_probe':{'bkt':probe_bkt,'bkt_graph':probe_graph}},'graph':{'nodes':len(SKILLS),'edges':sum(len(s['requires']) for s in SKILLS),'roots':sorted(ROOTS),'gap_candidates':GAP_CANDIDATES,'questions':len(TRUTH),'random_precision_observed':next(x['metrics']['root_precision_at_3_mean']['value'] for x in all_results if x['rate']==0 and x['strategy']=='random')},'results':all_results}
(ROOT/'docs/research/gemini_graph_55.json').write_text(json.dumps(out,ensure_ascii=False,indent=2)+'\n')
# report tables
lines=['# Дослідження розширеного графа Gemini — протокол v3','', 'Це синтетична імітація. Для кожного рівня помилки використані ті самі 20 seed × 100 учнів; відповіді генеруються істинною Q, а BKT/рекомендатор бачить лише модельну Q. 95% CI — bootstrap за 20 seed.', '', '## Відтворюваність', '', f'- 0% identity check: `{identity}` (однакові seed і Q дають однакові метрики).', f'- Математичний граф: {len(SKILLS)} вузлів, {sum(len(s["requires"]) for s in SKILLS)} ребер, коренів {len(ROOTS)}; кандидатів пробілів {len(GAP_CANDIDATES)}: `{", ".join(sorted(ROOTS))}`.', f"- Випадковий рівень root Precision@3: емпіричне середнє `{next(x['metrics']['root_precision_at_3_mean']['value'] for x in all_results if x['rate']==0 and x['strategy']=='random'):.12f}` з CI; його не підмінено формулою `|gap candidates| / |skills|`, бо метрика рахує top-3 та парні learner-прогони.", '', '## Базова Q (0% порчі): всі рекомендателі', '', '| Рекомендатор | Root Precision@3 | Освоєння кореневих прогалин після 30 | Перше попадання | Brier | AUC |', '|---|---:|---:|---:|---:|---:|']
def fmt(m): return f"{m['value']:.12f} [{m['ci95']['low']:.12f}; {m['ci95']['high']:.12f}]"
for st in STRATEGIES:
 r=next(x for x in all_results if x['rate']==0 and x['strategy']==st); m=r['metrics']; lines.append(f"| `{st}` | {fmt(m['root_precision_at_3_mean'])} | {fmt(m['mastery_by_tasks'])} | {fmt(m['questions_to_first_root_hit'])} | {fmt(m['brier']) if m['brier']['value'] is not None else 'n/a'} | {fmt(m['auc_roc']) if m['auc_roc']['value'] is not None else 'n/a'} |")
lines += ['', f'Що це показує: при {len(GAP_CANDIDATES)} кандидатах пробілів у графі з {len(SKILLS)} вузлів root Precision@3 має низьку абсолютну шкалу; її не можна читати як відсоток усіх умінь. Порівняння з випадковим рівнем і CI є обов’язковим.', '', '## Чутливість Q-матриці (парні різниці до 0%)', '', '| Порча Q | Рекомендатор | Δ Precision@3 [95% CI] | Δ освоєння після 30 [95% CI] | Δ перше попадання [95% CI] |', '|---:|---|---:|---:|---:|']
for rate in (.05,.10,.25):
 for st in STRATEGIES:
  r=next(x for x in all_results if x['rate']==rate and x['strategy']==st); d=r['paired_delta']; dc=r['paired_delta_ci95']
  def delta(k):
   if d[k] is None:return 'n/a'
   return f"{d[k]:+.12f} [{dc[k]['low']:+.12f}; {dc[k]['high']:+.12f}]"
  lines.append(f"| {rate:.0%} | `{st}` | {delta('root_precision_at_3_mean')} | {delta('mastery_by_tasks')} | {delta('questions_to_first_root_hit')} |")
random_value=next(x['metrics']['root_precision_at_3_mean']['value'] for x in all_results if x['rate']==0 and x['strategy']=='random')
lines += ['', 'Що це показує: кожен рядок порівнює тих самих синтетичних учнів; знак і величина ефекту залежать від розмітки та CI, а не від зміни seed.', '', '## Перевірки методики', '', f'Кандидати пробілів: {len(GAP_CANDIDATES)}; емпіричний random baseline `{random_value:.12f}`. Окремий regression probe підтверджує, що bkt_graph змінює порядок на малому графі; якщо в основному прогоні метрики збігаються, це результат структури даних, а не прихована підміна.', '', '## Рисунки', '', '- [`recommenders.svg`](figures/gemini_graph_55/recommenders.svg) — базові рекомендатели з CI.', '- [`q_sensitivity.svg`](figures/gemini_graph_55/q_sensitivity.svg) — skill graph від рівня помилки Q.', '', 'Методичний результат може не показати перевагу `bkt_skill_graph`; це збережено без підгонки. Повні числа й seed — `gemini_graph_55.json`.']
(ROOT/'docs/research/gemini_graph_55.md').write_text('\n'.join(lines)+'\n')
print('done',identity,'rows',len(all_results))
