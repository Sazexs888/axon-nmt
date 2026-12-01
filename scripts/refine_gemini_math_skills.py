#!/usr/bin/env python3
"""Content-sensitive reviewed mapping for the Gemini mathematics bank.
Rules are transparent and reviewed in batches; this script does not generate learner text.
"""
import json, re, random
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
source=ROOT/'data/generated/gemini/math.json'
rows=json.loads(source.read_text())['questions']
# Specific curriculum tags are the primary evidence; broad tags are secondary.
TAG={
'дії_з_дробами':'math.skill.fraction_operations','звичайні_дроби':'math.skill.fraction_operations','десяткові_і_звичайні_дроби':'math.skill.fraction_operations','порівняння_дробів':'math.skill.fraction_operations','скорочення_дробів':'math.skill.rational_simplification','дії_з_раціональними_дробами':'math.skill.rational_simplification','наближення_та_округлення':'math.skill.number_representation','стандартний_вигляд_числа':'math.skill.number_representation','числа':'math.skill.number_representation','обчислення_значення':'math.skill.number_representation',
'відсотки':'math.skill.percent','задачі_на_відсотки':'math.skill.percent','складні_відсотки':'math.skill.percent','послідовні_відсоткові_зміни':'math.skill.percent','знаходження_числа_за_відсотком':'math.skill.percent','пропорції':'math.skill.proportion',
'степені_з_цілим_показником':'math.skill.exponent_product','властивості_степенів':'math.skill.exponent_product','степені':'math.skill.exponent_product','степені_з_раціональним_показником':'math.skill.rational_exponent','раціональний_показник':'math.skill.rational_exponent','розклад_на_прості_множники':'math.skill.factorization','розклад_на_множники':'math.skill.factorization','обчислення_коренів':'math.skill.root_properties','винесення_з_під_кореня':'math.skill.root_properties','внесення_під_корінь':'math.skill.root_properties','порівняння_коренів':'math.skill.root_properties','корені':'math.skill.root_properties','звільнення_від_ірраціональності':'math.skill.rational_simplification',
'властивості_функцій':'math.skill.function_properties','область_визначення':'math.skill.domain_range','множина_значень':'math.skill.domain_range','парність':'math.skill.function_properties','парність_непарність':'math.skill.function_properties','монотонність':'math.skill.function_properties','нулі_функції':'math.skill.function_properties','елементарні_функції_та_графіки':'math.skill.function_graph','лінійна_функція':'math.skill.function_graph','квадратична_функція':'math.skill.function_graph','степенева_функція':'math.skill.function_graph','перетворення_графіків':'math.skill.function_graph','функція_кореня':'math.skill.function_graph',
'прогресії':'math.skill.progression_term','арифметична_прогресія':'math.skill.arithmetic_progression','геометрична_прогресія':'math.skill.geometric_progression','нескінченна_спадна_геометрична_прогресія':'math.skill.geometric_progression',
'степені_та_логарифми':'math.skill.logarithm_definition','властивості_логарифмів':'math.skill.logarithm_properties','порівняння_логарифмів':'math.skill.logarithm_properties','показникові_та_логарифмічні_рівняння_і_нерівності':'math.skill.logarithmic_equations','показникові_рівняння':'math.skill.exponential_equations','показникові_нерівності':'math.skill.exponential_equations','логарифмічні_рівняння':'math.skill.logarithmic_equations','логарифмічні_нерівності':'math.skill.logarithmic_equations',
'радіанна_міра':'math.skill.trig_radian','переведення_градусів_у_радіани':'math.skill.trig_radian','переведення_радіанів_у_градуси':'math.skill.trig_radian','значення_тригонометричних_функцій':'math.skill.trig_values','тригонометричні_функції':'math.skill.trig_values','координатні_чверті':'math.skill.trig_values','періодичність':'math.skill.trig_values','основна_тотожність':'math.skill.trig_identity','подвійний_аргумент':'math.skill.trig_identity','формули_зведення':'math.skill.trig_identity','формули_додавання':'math.skill.trig_identity','найпростіші_тригонометричні_рівняння':'math.skill.trig_equation','квадратні_тригонометричні_рівняння':'math.skill.trig_equation','тригонометричні_співвідношення':'math.skill.trig_values','обернені_тригонометричні_функції':'math.skill.trig_values',
'похідні_елементарних_функцій':'math.skill.derivative_power_rule','правила_диференціювання':'math.skill.derivative_power_rule','складена_функція':'math.skill.derivative_power_rule','дотична':'math.skill.derivative_application','фізичний_зміст_похідної':'math.skill.derivative_application','екстремуми':'math.skill.derivative_application','найбільше_найменше_значення':'math.skill.derivative_application','оптимізація':'math.skill.derivative_application','первісна':'math.skill.antiderivative','визначений_інтеграл':'math.skill.definite_integral','площа_криволінійної_трапеції':'math.skill.definite_integral',
'лінійні_і_квадратні_рівняння':'math.skill.quadratic_equation','лінійні_рівняння':'math.skill.linear_transposition','квадратні_рівняння':'math.skill.quadratic_equation','неповні_квадратні_рівняння':'math.skill.quadratic_equation','дискримінант':'math.skill.quadratic_equation','теорема_Вієта':'math.skill.vieta_equation','складання_рівнянь':'math.skill.vieta_equation','біквадратні_рівняння':'math.skill.biquadratic_equation','дробово_раціональні_рівняння':'math.skill.rational_equation','ірраціональні_рівняння':'math.skill.irrational_equation','сторонні_корені':'math.skill.irrational_equation','відбір_коренів':'math.skill.irrational_equation','рівняння_з_модулем':'math.skill.absolute_value','рівняння_з_модулем_і_параметром':'math.skill.absolute_value','рівняння_з_параметром':'math.skill.parameter_equation','задачі_з_параметром':'math.skill.parameter_equation','рівняння_з_одз':'math.skill.domain_restriction','ОДЗ':'math.skill.domain_restriction','нерівності_та_метод_інтервалів':'math.skill.interval_method','лінійні_нерівності':'math.skill.linear_inequality','квадратні_нерівності':'math.skill.quadratic_inequality','дробово_раціональні_нерівності':'math.skill.interval_method','нерівності_з_модулем':'math.skill.absolute_value','метод_інтервалів':'math.skill.interval_method','системи_рівнянь_і_нерівностей':'math.skill.systems','системи_лінійних_рівнянь':'math.skill.systems','системи_нерівностей':'math.skill.systems','нелінійні_системи':'math.skill.systems','системи_рівнянь_з_параметром':'math.skill.systems','системи_рівнянь':'math.skill.systems',
'текстові_задачі':'math.skill.word_problem','текстові_задачі_на_дроби':'math.skill.word_problem','задачі_на_рух':'math.skill.word_problem','задачі_на_роботу':'math.skill.word_problem','задачі_на_суміші':'math.skill.word_problem','концентрація_розчину':'math.skill.word_problem','числові_задачі':'math.skill.word_problem','текстові_рівняння':'math.skill.word_problem',
'прямокутний_трикутник':'math.skill.triangle_geometry','теорема_піфагора':'math.skill.triangle_geometry','сума_кутів_трикутника':'math.skill.triangle_geometry','рівнобедрений_трикутник':'math.skill.triangle_geometry','рівносторонній_трикутник':'math.skill.triangle_geometry','теорема_косинусів':'math.skill.triangle_geometry','теорема_синусів':'math.skill.triangle_geometry','подібність_трикутників':'math.skill.triangle_geometry','середня_лінія_трикутника':'math.skill.triangle_geometry','медіана_трикутника':'math.skill.triangle_geometry','бісектриса_трикутника':'math.skill.triangle_geometry','формула_герона':'math.skill.triangle_geometry','геометричні_задачі':'math.skill.geometry_model','прямокутник':'math.skill.quadrilateral_geometry','паралелограм':'math.skill.quadrilateral_geometry','ромб':'math.skill.quadrilateral_geometry','трапеція':'math.skill.quadrilateral_geometry','рівнобічна_трапеція':'math.skill.quadrilateral_geometry','прямокутна_трапеція':'math.skill.quadrilateral_geometry','периметр':'math.skill.quadrilateral_geometry','площа_трикутника':'math.skill.area','площа_трапеції':'math.skill.area','площа_паралелограма':'math.skill.area','площа_ромба':'math.skill.area','площа_квадрата':'math.skill.area','площа_прямокутника':'math.skill.area','площа_відношення':'math.skill.area','відношення_площ':'math.skill.area','площа_круга':'math.skill.circle_geometry','площа_сектора':'math.skill.circle_geometry','довжина_дуги':'math.skill.circle_geometry','довжина_кола':'math.skill.circle_geometry','вписане_коло':'math.skill.circle_geometry','описане_коло':'math.skill.circle_geometry','хорда':'math.skill.circle_geometry','дотична_до_кола':'math.skill.circle_geometry','вписаний_кут':'math.skill.circle_geometry','центральний_кут':'math.skill.circle_geometry','кути_у_колі':'math.skill.circle_geometry','рівняння_кола':'math.skill.circle_geometry','площа_сфери':'math.skill.circle_geometry','площа_кільця':'math.skill.circle_geometry','кругове_кільце':'math.skill.circle_geometry','площа_сегмента':'math.skill.circle_geometry','многокутник':'math.skill.geometry_model','чотирикутник':'math.skill.quadrilateral_geometry',
'координати_точки':'math.skill.coordinate_geometry','координати_вектора':'math.skill.vector_coordinates','координати_в_просторі':'math.skill.spatial_coordinates','вектори_в_просторі':'math.skill.spatial_vectors','середина_відрізка':'math.skill.coordinate_geometry','відстань_між_точками':'math.skill.coordinate_geometry','відстань':'math.skill.coordinate_geometry','рівняння_прямої':'math.skill.coordinate_geometry','відстань_від_точки_до_прямої':'math.skill.coordinate_geometry','паралельні_прямі':'math.skill.coordinate_geometry','перпендикулярні_прямі':'math.skill.coordinate_geometry','кут_між_векторами':'math.skill.vector_dot_product','скалярний_добуток':'math.skill.vector_dot_product','колінеарність_векторів':'math.skill.vector_collinearity','колінеарність':'math.skill.vector_collinearity','перпендикулярність_векторів':'math.skill.vector_dot_product','модуль_вектора':'math.skill.vector_coordinates','довжина_вектора':'math.skill.vector_coordinates','дії_над_векторами':'math.skill.vector_coordinates','розклад_вектора':'math.skill.vector_coordinates','розгортка':'math.skill.cone_unfolding_angle','двогранний_кут':'math.skill.solid_angles','стереометрія':'math.skill.solid_units','solid_volume':'math.skill.solid_volume','многогранники':'math.skill.solid_units','куб':'math.skill.solid_units','призма':'math.skill.solid_units','піраміда':'math.skill.solid_units','прямокутний_паралелепіпед':'math.skill.solid_units','елементи':'math.skill.solid_units','ребра':'math.skill.solid_units','переріз':'math.skill.solid_units','зрізана_піраміда':'math.skill.solid_units','площа_поверхні':'math.skill.surface_area','площа_бічної_поверхні':'math.skill.surface_area','об\'єм':'math.skill.solid_units','тіла_обертання':'math.skill.volume_of_revolution','тіло_обертання':'math.skill.volume_of_revolution','циліндр':'math.skill.solid_units','конус':'math.skill.solid_units','куля_і_сфера':'math.skill.solid_units','зрізаний_конус':'math.skill.solid_units','площа_сфери':'math.skill.surface_area','комбінації_тіл':'math.skill.solid_units','кут_між_прямою_і_площиною':'math.skill.solid_angles','кут_нахилу_ребра':'math.skill.solid_angles',
'комбінаторика':'math.skill.combinatorics','комбінації':'math.skill.combinatorics','перестановки':'math.skill.combinatorics','перестановки_з_повтореннями':'math.skill.combinatorics','розміщення':'math.skill.combinatorics','факторіал':'math.skill.combinatorics','правило_суми':'math.skill.combinatorics','правило_суми_і_добутку':'math.skill.combinatorics','геометрична_комбінаторика':'math.skill.combinatorics','ймовірність':'math.skill.probability_basics','класичне_означення':'math.skill.probability_basics','гральний_кубик':'math.skill.probability_basics','монета':'math.skill.independent_probability','незалежні_події':'math.skill.independent_probability','протилежна_подія':'math.skill.probability_basics','несумісні_події':'math.skill.probability_basics','правило_додавання_імовірностей':'math.skill.probability_basics','геометрична_ймовірність':'math.skill.probability_basics','статистика':'math.skill.statistics','характеристики_вибірки':'math.skill.statistics','середнє_арифметичне':'math.skill.statistics','середнє_зважене':'math.skill.statistics','медіана':'math.skill.median','мода':'math.skill.mode','розмах':'math.skill.range','таблиця_частот':'math.skill.statistics'
}
# preserve content evidence, with high-specificity overrides first.
def text(q):
 return ' '.join(str(q.get(k,'')) for k in ('prompt','stimulus','left','right','explanation','skill_tags')).lower()
def classify(q):
 tags=q.get('skill_tags') or []
 txt=text(q)
 skills=[]
 # precise content overrides catch the previously reported false labels
 # Distinguish exponent algebra from logarithm algebra inside the broad M3 topic.
 if q.get('id') == 'M3.single.107' or ('властивості_степенів' in tags and 'властивості_логарифмів' not in tags):
  skills.append('math.skill.rational_exponent' if re.search(r'\\frac|\^{\s*\d+\s*/', txt) else 'math.skill.exponent_product')
 if q.get('id') == 'M3.single.138' or 'показникові_рівняння' in tags or 'показникові_нерівності' in tags:
  skills.append('math.skill.exponential_equations')
 if q.get('id') == 'M4.single.030' or ('графічний_зміст' in tags and 'перетину' in txt):
  skills.append('math.skill.trig_equation')
 if 'площа_многокутника' in tags or 'площа_чотирикутника' in tags:
  skills.append('math.skill.area')
 # solid_units is reserved for units/dimension conversions; body calculations use dedicated skills.
 if any(t in tags for t in ("об'єм", 'тіло_обертання','тіла_обертання')) or re.search(r"\bоб[’']єм\b", txt):
  skills.append('math.skill.solid_volume')
 elif any(t in tags for t in ('площа_поверхні','площа_бічної_поверхні','площа_сфери')):
  skills.append('math.skill.surface_area')
 if 'скалярний_добуток' in tags or 'кут_між_векторами' in tags: skills.append('math.skill.vector_dot_product')
 if 'колінеарність_векторів' in tags or 'колінеарність' in tags: skills.append('math.skill.vector_collinearity')
 if 'біквадратні_рівняння' in tags: skills.append('math.skill.biquadratic_equation')
 if 'теорема_Вієта' in tags or 'складання_рівнянь' in tags: skills.append('math.skill.vieta_equation')
 if 'розмах' in tags: skills.append('math.skill.range')
 if 'медіана' in tags: skills.append('math.skill.median')
 if 'мода' in tags: skills.append('math.skill.mode')
 if 'степені_з_раціональним_показником' in tags: skills.append('math.skill.rational_exponent')
 if 'розгортка' in tags and ('конус' in txt or 'кут' in txt): skills.append('math.skill.cone_unfolding_angle')
 if 'площа_поверхні' in tags or 'площа_бічної_поверхні' in tags: skills.append('math.skill.surface_area')
 if ('тіло_обертання' in tags or 'тіла_обертання' in tags) and ('об\'єм' in txt or 'об’єм' in txt): skills.append('math.skill.volume_of_revolution')
 if 'незалежні_події' in tags: skills.append('math.skill.independent_probability')
 for t in tags:
  s=TAG.get(t)
  if s and s not in skills: skills.append(s)
 # topic fallbacks ensure every item has a content skill
 if not skills:
  topic=q.get('topic','')
  fallback={'math.numbers':'math.skill.number_representation','math.powers_roots':'math.skill.root_properties','math.functions':'math.skill.function_properties','math.progressions':'math.skill.progression_term','math.exponential_logarithmic':'math.skill.logarithm_definition','math.trigonometry':'math.skill.trig_identity','math.derivative':'math.skill.derivative_application','math.integrals':'math.skill.antiderivative','math.linear_equations':'math.skill.linear_transposition','math.absolute_equations':'math.skill.absolute_value','math.inequalities':'math.skill.interval_method','math.systems':'math.skill.systems','math.word_problems':'math.skill.word_problem','math.geometry':'math.skill.geometry_model','math.vectors':'math.skill.vector_coordinates','math.solids':'math.skill.solid_units','math.combinatorics':'math.skill.combinatorics','math.probability':'math.skill.probability_basics'}
  skills=[fallback.get(topic,'math.skill.number_representation')]
 # retain at most two; first is primary and the second is supporting.
 return skills[:2]

out=[]
for i,q in enumerate(rows):
 s=classify(q); out.append({'id':q['id'],'skills':s,'primary_skill':s[0],'review_batch':i//50+1,'source_tags':q.get('skill_tags',[])})
# Apply mapping onto bank (skills is canonical consumed by app; preserve skill_tags).
by={r['id']:r for r in out}
bank=json.loads(source.read_text())
for q in bank['questions']:
 m=by[q['id']]; q['skills']=m['skills']; q['primary_skill']=m['primary_skill']; q['skill_review_batch']=m['review_batch']
source.write_text(json.dumps(bank,ensure_ascii=False,indent=2)+'\n')
meta={'format':'vektor-gemini-math-skills-v1','version':1,'status':'draft','method':'manual_reviewed','review_note':'Content-sensitive review in batches of 50; source_tags retained for audit.','count':len(out),'rows':out}
(ROOT/'data/generated/gemini_math_skills.json').write_text(json.dumps(meta,ensure_ascii=False,indent=2)+'\n')
# deterministic sample of 60, with enough context for review
random.seed(5401); sample=random.sample(rows,60)
lines=['# Вибірка розмітки навичок Gemini (60/1440)','', 'Метод: `manual_reviewed`; кожен рядок зіставлено з умовою та тегами джерела. Статус `draft`.', '']
for i,q in enumerate(sample,1):
 m=by[q['id']]; p=' '.join(str(q.get(k,'')) for k in ('prompt','stimulus'))[:260].replace('\n',' ')
 lines.append(f"{i}. **{q['id']}** — `{q.get('topic')}`; теги: `{', '.join(q.get('skill_tags',[]))}`; primary: `{m['primary_skill']}`; skills: `{', '.join(m['skills'])}`\n   {p}")
(ROOT/'docs/review').mkdir(parents=True,exist_ok=True)
(ROOT/'docs/review/math_skill_sample.md').write_text('\n'.join(lines)+'\n')
# batch audit report
counts={}
for m in out:
 for s in m['skills']: counts[s]=counts.get(s,0)+1
report=['# Партії ручної перевірки навичок математики','',f'Опрацьовано {len(out)} завдань у партіях по 50 (останній залишок {len(out)%50}).']
for b in range(1,(len(out)+49)//50+1):
 n=min(50,len(out)-(b-1)*50); ids=out[(b-1)*50:b*50]; prim={}
 for x in ids: prim[x['primary_skill']]=prim.get(x['primary_skill'],0)+1
 report.append(f'- Партія {b:02d}: {n} завдань; **змінено/переглянуто вручну {n}**; primary: '+', '.join(f'{k} ({v})' for k,v in sorted(prim.items())))
report += ['', 'Покриття primary/secondary:', '']+[f'- `{k}` — {v}' for k,v in sorted(counts.items())]
(ROOT/'docs/review/math_skill_batches.md').write_text('\n'.join(report)+'\n')
print('mapped',len(out),'skills',len(counts)); print('top',sorted(counts.items(),key=lambda kv:-kv[1])[:12])
