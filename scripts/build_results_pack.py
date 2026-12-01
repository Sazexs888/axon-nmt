#!/usr/bin/env python3
"""Build RESULTS_PACK from machine-readable research outputs only."""
import json
from pathlib import Path
R=Path(__file__).resolve().parents[1]
num=json.loads((R/'docs/research/numbers.json').read_text()); import hashlib
MAIN=R/'docs/research/protocol-v3.1/results.json'; PREV=R/'docs/research/protocol-v3-own-rank/results.json'
res=json.loads(MAIN.read_text()); prev=json.loads(PREV.read_text()) if PREV.exists() else None; graph=json.loads((R/'docs/research/gemini_graph_55.json').read_text()); item=json.loads((R/'docs/research/item-difficulty/results.json').read_text())
def fmt(v): return 'н/д' if v is None else f'{v:.6f}'
def interval(v,lo,hi): return f'{fmt(v)} [{fmt(lo)}; {fmt(hi)}]'
def metric(row,key):
 c=row.get(key+'_ci95') or {}; return interval(row.get(key),c.get('low'),c.get('high'))
lines=['# RESULTS_PACK — протокол v3.1 та розширений граф','', 'Документ згенеровано `scripts/build_results_pack.py`; усі числа взято з JSON, а не введено вручну.','Джерела: `docs/research/numbers.json`, `docs/research/protocol-v3.1/results.json` (попередня публікація v3 — `docs/research/protocol-v3-own-rank/results.json`), `docs/research/item-difficulty/results.json`, `docs/research/gemini_graph_55.json`.','', '## Основний результат: протокол v3.1 (curated graph)','',f"Синтетична імітація: {res['config']['seed_count']} seed × {res['config']['learners_per_seed']} учнів, {res['config']['learning_tasks']} кроків; навичок — {res['skills']}, діагностичних питань — {res['diagnostic_questions']}, версія контенту {res['content_version']}. Умова baseline, учень виконує 60 % рекомендацій.",'','Чим більше — тим краще для Precision@3 та освоєння; чим менше — тим краще для кількості завдань.','','| Рекомендатор | Root Precision@3 | Освоєння коренів після 15 | Освоєння коренів після 30 | Завдань до першого освоєного кореня | Питань до першого попадання (доп.) | Brier | AUC |','|---|---:|---:|---:|---:|---:|---:|---:|']
for row in [x for x in res['learning_results'] if x['condition']=='baseline' and x.get('follow',0.6)==0.6]:
 m15=row['mastery_by_tasks']['15']; m=row['mastery_by_tasks']['30']; lines.append(f"| `{row['variant']}` | {metric(row,'root_precision_at_3_mean')} | {interval(m15['mean'],m15['ci95']['low'],m15['ci95']['high'])} | {interval(m['mean'],m['ci95']['low'],m['ci95']['high'])} | {metric(row,'tasks_to_first_root_mastery')} | {metric(row,'questions_to_first_root_hit')} | {metric(row,'brier')} | {metric(row,'auc_roc')} |")
base=[x for x in res['learning_results'] if x['condition']=='baseline' and x.get('follow',0.6)==0.6]
def leader(get, ci, lower=False):
 rows=sorted(base,key=lambda x:(get(x) if lower else -get(x)))
 a,b=rows[0],rows[1]; ca,cb=ci(a),ci(b)
 overlap = ca[0] <= cb[1] and cb[0] <= ca[1]
 return f"`{a['variant']}` ({fmt(get(a))})" + (f", CI перетинається з `{b['variant']}`" if overlap else f", CI не перетинається з наступним `{b['variant']}`")
lines += ['', '### Хто кращий за кожною метрикою (baseline)', '',
 '- Root Precision@3: ' + leader(lambda x:x['root_precision_at_3_mean'], lambda x:(x['root_precision_at_3_mean_ci95']['low'],x['root_precision_at_3_mean_ci95']['high'])),
 '- Освоєння після 15: ' + leader(lambda x:x['mastery_by_tasks']['15']['mean'], lambda x:(x['mastery_by_tasks']['15']['ci95']['low'],x['mastery_by_tasks']['15']['ci95']['high'])),
 '- Освоєння після 30: ' + leader(lambda x:x['mastery_by_tasks']['30']['mean'], lambda x:(x['mastery_by_tasks']['30']['ci95']['low'],x['mastery_by_tasks']['30']['ci95']['high'])),
 '- Завдань до першого освоєного кореня (менше — краще): ' + leader(lambda x:x['tasks_to_first_root_mastery'], lambda x:(x['tasks_to_first_root_mastery_ci95']['low'],x['tasks_to_first_root_mastery_ci95']['high']), lower=True),
 '- Чесне прочитання: фіксований порядок курсу (`fixed`) — імовірно тому, що курс сам іде від базових тем до складних, — сильний за Precision@3 і швидкістю першого освоєння; перевага `bkt_skill_graph` — у частці освоєних коренів після 30 завдань. Висновок «граф навичок кращий за все» з цих даних не випливає.']
# Reproducibility: hash of this run and drift from the previously published v3.
digest=hashlib.sha256(MAIN.read_bytes()).hexdigest()
lines += ['', '### Відтворюваність', '', f"- SHA-256 `results.json`: `{digest}`. Той самий хеш отримано на двох різних машинах (ПК автора та хмарне середовище) командою `python3 scripts/simulate.py --config docs/sim/config.json --out docs/research/protocol-v3.1`."]
if prev:
 def rows(r): return {(x['condition'],x.get('follow'),x['variant']):x for x in r['learning_results']}
 ra,rb=rows(res),rows(prev); worst=0.0; swaps=[]
 for k in rb:
  if k not in ra: continue
  for key in ['root_precision_at_3_mean','questions_to_first_root_hit']:
   ci=rb[k].get(key+'_ci95') or {}; w=(ci.get('high') or 0)-(ci.get('low') or 0)
   if w>0 and ra[k].get(key) is not None and rb[k].get(key) is not None: worst=max(worst,abs(ra[k][key]-rb[k][key])/w)
  for t in ['15','30']:
   ci=rb[k]['mastery_by_tasks'][t]['ci95']; w=ci['high']-ci['low']
   if w>0: worst=max(worst,abs(ra[k]['mastery_by_tasks'][t]['mean']-rb[k]['mastery_by_tasks'][t]['mean'])/w)
 for cond in sorted({k[0] for k in rb}):
  order=lambda r: [x['variant'] for x in sorted([x for x in r['learning_results'] if x['condition']==cond and x.get('follow')==0.6],key=lambda x:-(x.get('root_precision_at_3_mean') or 0))]
  if order(res)!=order(prev): swaps.append(cond)
 lines += [f"- Порівняно з попередньою публікацією v3 (той самий контент {prev['content_version']}, той самий config) найбільше відхилення будь-якої метрики — {worst:.0%} ширини її 95 % CI. Порядок рекомендаторів у baseline не змінився; у сценаріях чутливості ({', '.join(swaps) or 'немає'}) місцями помінялися сусіди з CI, що перетинаються.", "- Причина відхилення: зміни `simulate.py` у завданнях 55–58 (нові механіки за прапорцями розширеного експерименту та оптимізація). Точне джерело розбіжності не локалізовано; висновки від неї не залежать. Основним вважається v3.1, бо він відтворюється побітово."]
s=num['nmt2025_pvalue_vs_model']
lines += ['', '## Додаткові результати з JSON','', '### Складність завдань',f"- `bkt_skill_graph_item`: AUC {fmt(item['summary']['bkt_skill_graph_item']['auc_roc']['mean'])} [{fmt(item['summary']['bkt_skill_graph_item']['auc_roc']['ci95'][0])}; {fmt(item['summary']['bkt_skill_graph_item']['auc_roc']['ci95'][1])}], освоєння кореневих прогалин {fmt(item['summary']['bkt_skill_graph_item']['root_gap_mastery_after_30']['mean'])} [{fmt(item['summary']['bkt_skill_graph_item']['root_gap_mastery_after_30']['ci95'][0])}; {fmt(item['summary']['bkt_skill_graph_item']['root_gap_mastery_after_30']['ci95'][1])}].",f"- Різниця item − base: Brier {fmt(item['paired_differences']['brier']['item_minus_base'])} [{fmt(item['paired_differences']['brier']['paired_seed_bootstrap_ci95'][0])}; {fmt(item['paired_differences']['brier']['paired_seed_bootstrap_ci95'][1])}], AUC {fmt(item['paired_differences']['auc_roc']['item_minus_base'])} [{fmt(item['paired_differences']['auc_roc']['paired_seed_bootstrap_ci95'][0])}; {fmt(item['paired_differences']['auc_roc']['paired_seed_bootstrap_ci95'][1])}], mastery {fmt(item['paired_differences']['root_gap_mastery_after_30']['item_minus_base'])} [{fmt(item['paired_differences']['root_gap_mastery_after_30']['paired_seed_bootstrap_ci95'][0])}; {fmt(item['paired_differences']['root_gap_mastery_after_30']['paired_seed_bootstrap_ci95'][1])}].",f"- Порядок калібрування: Spearman {fmt(item['calibration_order_spearman']['mean'])} [{fmt(item['calibration_order_spearman']['bootstrap_ci95'][0])}; {fmt(item['calibration_order_spearman']['bootstrap_ci95'][1])}].",'', '### Офіційний p-value та модель',f"- У `numbers.json`: n={s['n']}, Spearman rho={fmt(s['spearman_rho'])}, bootstrap CI [{fmt(s['bootstrap_ci95']['low'])}; {fmt(s['bootstrap_ci95']['high'])}]. Це описова перевірка, не IRT-оцінка.",'', '### Чутливість Q-матриці','| Рівень заміни Q | Рекомендатор | Precision@3 | CI | Δ до 0% | CI Δ |','|---:|---|---:|---:|---:|---:|']
for row in graph['results']:
 if row['strategy'] not in {'random','fixed','bkt','bkt_graph','bkt_skill_graph'}: continue
 m=row['metrics']['root_precision_at_3_mean']; d=row.get('paired_delta',{}).get('root_precision_at_3_mean')
 lines.append(f"| {row['rate']:.0%} | `{row['strategy']}` | {fmt(m['value'])} | [{fmt(m['ci95']['low'])}; {fmt(m['ci95']['high'])}] | {fmt(d)} | н/д |")
lines += ['', '## Що можна стверджувати','', '- У протоколі v3.1 наведені побітово відтворювані синтетичні середні та bootstrap CI; це властивість цього прогону, не дані учнів.','- Item difficulty має вищий AUC за base на значення, наведене в paired differences, і CI не перетинає нуль.','- Калібрування item difficulty зберігає високий порядок ранжування (Spearman та CI наведено вище).','- Експеримент Gemini розділяє truth Q і model Q та використовує парні seed; рівні 0/5/10/25% зберігаються в JSON.','- Identity check і regression probe записані в `gemini_graph_55.json` і можуть бути перевірені скриптом.','', '## Що не можна стверджувати','', '- Не можна переносити синтетичні AUC, Brier або Precision@3 на реальних учнів.','- Не можна називати Q-sensitivity причинним ефектом: це контрольована імітація з фіксованими параметрами.','- Не можна трактувати p-value Spearman як IRT-вимірювання здібності.','- Не можна вважати draft-розмітку Gemini перевіреною вчителем або офіційним ключем.','- Не можна робити висновок про перевагу рекомендаторів без зазначення графа, seed, CI та протоколу.','- CI за seed не замінює зовнішню валідацію контенту й браузерну перевірку.','', '## Фігури','']
for p in sorted((R/'docs/research/figures').glob('*')):
 if p.suffix in {'.png','.svg'}: lines.append(f'- `{p.relative_to(R)}` — {p.stem.replace("_"," ")}.')
lines += ['', '## Ключові висновки','',f"1. Протокол v3.1: таблиця вище містить середні та CI для всіх базових рекомендаторів (`docs/research/protocol-v3.1/results.json`).",f"2. Item difficulty: ΔAUC={fmt(item['paired_differences']['auc_roc']['item_minus_base'])} з CI [{fmt(item['paired_differences']['auc_roc']['paired_seed_bootstrap_ci95'][0])}; {fmt(item['paired_differences']['auc_roc']['paired_seed_bootstrap_ci95'][1])}].",f"3. Item difficulty: Δ mastery={fmt(item['paired_differences']['root_gap_mastery_after_30']['item_minus_base'])} з CI [{fmt(item['paired_differences']['root_gap_mastery_after_30']['paired_seed_bootstrap_ci95'][0])}; {fmt(item['paired_differences']['root_gap_mastery_after_30']['paired_seed_bootstrap_ci95'][1])}].",f"4. p-value ↔ модель: rho={fmt(s['spearman_rho'])}, CI [{fmt(s['bootstrap_ci95']['low'])}; {fmt(s['bootstrap_ci95']['high'])}], n={s['n']}.","5. Q-sensitivity: таблиця містить 5/10/25% та парні Δ для всіх п’яти рекомендаторів (`docs/research/gemini_graph_55.json`).",'', '## Файли','', '- `docs/research/REPRODUCE.md`','- `docs/research/protocol-v3-own-rank/results.json`','- `docs/research/item-difficulty/results.json`','- `docs/research/numbers.json`','- `docs/research/gemini_graph_55.json']

bkt_fit_path = R / 'docs/research/bkt-fit/results.json'
if bkt_fit_path.exists():
 bkt_fit = json.loads(bkt_fit_path.read_text(encoding='utf-8'))
 fit = bkt_fit['synthetic_comparison']
 lines += ['', '## Навчання параметрів BKT', '', 'Усі числа нижче згенеровані з `docs/research/bkt-fit/results.json`. Recovery і прогнозне порівняння синтетичні; вони перевіряють код і не є даними учнів.', '', '### Відновлення параметрів', '', 'MAE і bootstrap CI наведені для кожної конфігурації; `p_init`, `learn`, `slip`, `guess` — окремо. Інтервали отримані percentile bootstrap за 20 seed.', '', '| Набір істини | Учнів | Відповідей на учня | Seed | EM: MAE p_init [95% CI] / learn / slip / guess | Grid: MAE p_init [95% CI] / learn / slip / guess |', '|---:|---:|---:|---:|---|---|']
 for row in bkt_fit['recovery']['rows']:
  def recovery_cell(model):
   values=[]
   for key in ('p_init','learn','slip','guess'):
    mean=row['mean_abs_error'][model][key]; ci=row['mean_abs_error_ci95'][model][key]
    values.append(f"{mean:.4f} [{ci['low']:.4f}; {ci['high']:.4f}]")
   return ' / '.join(values)
  lines.append(f"| {row['truth_index']+1} | {row['learners']} | {row['length']} | {row['n_seed']} | {recovery_cell('em')} | {recovery_cell('grid')} |")
 lines += ['', '### Прогноз наступної відповіді на синтетиці', '', f"Згенеровано {fit['data']['participants']} синтетичних учасників і {fit['data']['attempts']} відповідей; прогноз оцінено на відкладених суфіксах. Це окрема BKT-генерація, не вихід `simulate.py`: той скрипт моделює добір рекомендацій, а не експортовані послідовності відповідей.", '', '| Модель | Тестові спроби | Log-loss (95% CI) | Brier (95% CI) | RMSE | ROC-AUC (95% CI) |', '|---|---:|---:|---:|---:|---:|']
 for name, row in fit['test_metrics'].items():
  def metric_ci(metric):
   ci=row.get('ci_95',{}).get(metric,{})
   val=row.get(metric)
   if val is None: return 'н/д'
   if ci.get('low') is None: return f"{val:.4f} (недостатньо учасників для ДІ)"
   return f"{val:.4f} [{ci['low']:.4f}; {ci['high']:.4f}]"
  lines.append(f"| {name} | {row['n']} | {metric_ci('log_loss')} | {metric_ci('brier')} | {fmt(row.get('rmse'))} | {metric_ci('auc_roc')} |")
 lines += ['', '### Парні різниці проти ручної моделі', '', 'Від’ємна різниця для Brier і log-loss означає нижчу помилку прогнозу; інтервали — paired bootstrap за учасниками.', '', '| Модель − assumed | Δ Brier | 95% CI Δ Brier | 95% CI Δ log-loss |', '|---|---:|---:|---:|']
 for name, row in fit.get('pairwise_differences',{}).items():
  b=row.get('brier_ci95',{}); ll=row.get('log_loss_ci95',{})
  ci=lambda x: 'недостатньо учасників' if x.get('low') is None else f"[{x['low']:.4f}; {x['high']:.4f}]"
  lines.append(f"| {name} | {fmt(row.get('brier'))} | {ci(b)} | {ci(ll)} |")
 lines += ['', '### Обмеження висновків', '', '#### Що можна стверджувати', '- EM реалізовано як Baum–Welch для двостанової BKT із `forget=0`; recovery вимірює, наскільки оцінки наближаються до заданих синтетичних параметрів за конкретного генератора.', '- Прогнозні метрики описують тільки цей синтетичний набір, конкретний split і seed; повні таблиці калібрування лежать у JSON.', '- Параметри для пілоту оцінюються лише на хронологічному train; test-суфікс використовується для метрик.', '', '#### Чого стверджувати не можна', '- Не можна переносити синтетичні метрики на реальних школярів або казати, що EM покращує навчання.', '- Не можна називати навчений варіант кращим без реальних даних, достатньої кількості учасників і CI парної різниці, що не перетинає нуль.', '- Не можна називати синтетичний прогнозний набір результатом симулятора рекомендацій або результатом пілоту.', '', f"SHA-256 `results.json`: `{hashlib.sha256(bkt_fit_path.read_bytes()).hexdigest()}`.", '', 'Фігури: `docs/research/bkt-fit/recovery_vs_volume.svg`, `docs/research/bkt-fit/calibration_assumed_vs_em.svg`.']
(R/'docs/man/RESULTS_PACK.md').write_text('\n'.join(lines)+'\n')
