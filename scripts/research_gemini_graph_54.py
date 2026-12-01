#!/usr/bin/env python3
"""Synthetic-only expanded-Gemini graph simulation and Q-matrix sensitivity."""
import json, random, statistics, copy, sys
from pathlib import Path
R=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(R))
from scripts.simulate import learning_run, true_states
G=json.loads((R/'data/generated/gemini_skill_graph.json').read_text())
all_nodes=G['nodes']; math_nodes=[n for n in all_nodes if n['subject']=='math']
skills=[{'id':n['id'],'requires':n.get('prerequisites',[]),'topic':'math'} for n in math_nodes]
rows=json.loads((R/'data/generated/gemini/math.json').read_text())['questions']
questions=[{'id':q['id'],'skills':q['skills']} for q in rows if q.get('skills')]
params={'slip':0.1,'guess':0.2,'learn':0.16,'p_init':0.55}
config={'q_leak':0.1,'root_gaps_min':1,'root_gaps_max':3,'prior_mastery':0.7,'prior_mastery_child':0.85,'learning_tasks':30,'learning_checkpoints':[0,5,10,15,20,25,30],'misconceptions':[]}
ids=[s['id'] for s in skills]
def run(qs, seed_offset=0, nseed=10, nlearn=100):
 vals=[]
 for seed in range(1,nseed+1):
  chunk=[]
  for learner in range(nlearn):
   r=learning_run('bkt_skill_graph',seed*100003+learner*97+seed_offset,skills,qs,params,config,follow=0.6)
   chunk.append(r)
  vals.append({'precision':statistics.mean(x['root_precision_at_3_mean'] for x in chunk),'mastery30':statistics.mean(x['mastery_by_tasks'][30] for x in chunk),'first_hit':statistics.mean(x['questions_to_first_root_hit'] for x in chunk)})
 return {k:statistics.mean(v[k] for v in vals) for k in vals[0]}, vals
base, per=run(questions, nseed=10,nlearn=100)
# Corrupt Q rows (assignment error) by replacing one required skill with a random extant skill.
def corrupt(rate,seed):
 rng=random.Random(seed); qs=copy.deepcopy(questions); count=round(len(qs)*rate); chosen=rng.sample(range(len(qs)),count)
 for i in chosen:
  q=qs[i]; old=q['skills'][0]; candidates=[x for x in ids if x!=old]; q['skills'][0]=rng.choice(candidates)
 return qs
sens=[]
for rate in (0.05,0.10,0.25):
 m,_=run(corrupt(rate,5400+round(rate*100)),seed_offset=round(rate*1000),nseed=10,nlearn=100)
 sens.append({'rate':rate,'metrics':m,'delta':{k:m[k]-base[k] for k in base}})
out={'format':'vektor-gemini-graph-research-v1','synthetic_only':True,'status':'draft','graph_format':G['format'],'nodes':len(skills),'questions':len(questions),'config':{'seeds':10,'learners_per_seed':100,'follow':0.6,'params':params},'baseline':base,'sensitivity_q_matrix':sens,'method':'Each corrupted row has its primary skill replaced by a random existing skill with fixed seeds; no tuning.'}
(R/'docs/research/gemini_graph_54.json').write_text(json.dumps(out,ensure_ascii=False,indent=2)+'\n')
lines=['# Дослідження розширеного графа Gemini (пункт 45 C)','', 'Це синтетична імітація, не дані учнів. Використано новий математичний граф і 1440 Gemini-завдань; 10 seed × 100 учнів, 30 навчальних кроків, `bkt_skill_graph`, follow=0.6.', '', '## Базовий прогін','',f"- вузлів: {len(skills)}; Q-рядків: {len(questions)}; root Precision@3 (середнє): **{base['precision']:.4f}**",f"- частка освоєних кореневих прогалин після 30 кроків: **{base['mastery30']:.4f}**",f"- середня кількість питань до першого попадання в кореневу прогалину: **{base['first_hit']:.2f}**",'', '## Чутливість до помилок Q-матриці','', '| Помилково розмічені Q-рядки | Precision@3 | Зміна | Освоєння коренів після 30 | Зміна |', '|---:|---:|---:|---:|---:|']
for x in sens:
 m=x['metrics']; d=x['delta']; lines.append(f"| {x['rate']:.0%} | {m['precision']:.4f} | {d['precision']:+.4f} | {m['mastery30']:.4f} | {d['mastery30']:+.4f} |")
lines += ['', 'Помилки внесені механічно заміною primary навички на випадкову іншу навичку; параметри, seed і розмір вибірки не підганялися під результат. Повний JSON: `gemini_graph_54.json`.']
(R/'docs/research/gemini_graph_54.md').write_text('\n'.join(lines)+'\n')
print(json.dumps(out,ensure_ascii=False,indent=2))
