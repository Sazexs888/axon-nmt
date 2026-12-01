import json
from pathlib import Path
R=Path(__file__).resolve().parents[1]
gp=R/'data/generated/gemini_skill_graph.json'
g=json.loads(gp.read_text()); old={n['id']:n for n in g['nodes']}
# Every new content skill gets a semantic prerequisite. Roots are deliberately explicit.
new_ids=set()
for x in json.loads((R/'data/generated/gemini_math_skills.json').read_text())['rows']:
 new_ids.update(x['skills'])
for sid in sorted(new_ids):
 old.setdefault(sid,{'id':sid,'subject':'math','prerequisites':[]})
# add descriptive titles for graph readability
names={
'number_representation':'числові записи','proportion':'пропорції','rational_exponent':'раціональний показник','factorization':'розклад на множники','domain_range':'область визначення й значень','arithmetic_progression':'арифметична прогресія','geometric_progression':'геометрична прогресія','logarithm_properties':'властивості логарифмів','exponential_equations':'показникові рівняння й нерівності','trig_values':'значення тригонометричних функцій','derivative_power_rule':'правила диференціювання','definite_integral':'визначений інтеграл','quadratic_equation':'квадратні рівняння','vieta_equation':'теорема Вієта','biquadratic_equation':'біквадратні рівняння','rational_equation':'дробово-раціональні рівняння','irrational_equation':'ірраціональні рівняння','parameter_equation':'рівняння з параметром','domain_restriction':'ОДЗ','interval_method':'метод інтервалів','quadratic_inequality':'квадратні нерівності','triangle_geometry':'геометрія трикутника','quadrilateral_geometry':'геометрія чотирикутника','coordinate_geometry':'координатна геометрія','spatial_coordinates':'координати в просторі','spatial_vectors':'вектори в просторі','vector_dot_product':'скалярний добуток векторів','vector_collinearity':'колінеарність векторів','cone_unfolding_angle':'кут розгортки конуса','surface_area':'площа поверхні тіл','solid_volume':'об’єм тіл','volume_of_revolution':'об’єм тіл обертання','solid_angles':'кути в стереометрії','statistics':'статистичні характеристики','median':'медіана','mode':'мода','range':'розмах'}
# parent table, all edges point to already more basic skills
P={
'math.skill.proportion':['math.skill.number_representation'],'math.skill.fraction_operations':['math.skill.number_representation'],'math.skill.rational_simplification':['math.skill.fraction_operations'],'math.skill.percent':['math.skill.number_representation'],'math.skill.exponent_product':['math.skill.number_representation'],'math.skill.rational_exponent':['math.skill.exponent_product'],'math.skill.root_properties':['math.skill.exponent_product'],'math.skill.factorization':['math.skill.number_representation'],
'math.skill.function_properties':['math.skill.number_representation'],'math.skill.domain_range':['math.skill.function_properties'],'math.skill.function_graph':['math.skill.function_properties'],'math.skill.progression_term':['math.skill.number_representation'],'math.skill.arithmetic_progression':['math.skill.progression_term'],'math.skill.geometric_progression':['math.skill.progression_term'],'math.skill.logarithm_definition':['math.skill.exponent_product'],'math.skill.logarithm_properties':['math.skill.logarithm_definition'],'math.skill.exponential_equations':['math.skill.logarithm_definition'],'math.skill.logarithmic_equations':['math.skill.logarithm_definition'],
'math.skill.trig_radian':['math.skill.number_representation'],'math.skill.trig_values':['math.skill.trig_radian'],'math.skill.trig_identity':['math.skill.trig_values'],'math.skill.trig_equation':['math.skill.trig_identity'],'math.skill.derivative_power_rule':['math.skill.function_properties'],'math.skill.derivative_application':['math.skill.derivative_power_rule'],'math.skill.antiderivative':['math.skill.derivative_power_rule'],'math.skill.definite_integral':['math.skill.antiderivative'],
'math.skill.linear_transposition':['math.skill.number_representation'],'math.skill.quadratic_equation':['math.skill.linear_transposition'],'math.skill.vieta_equation':['math.skill.quadratic_equation'],'math.skill.biquadratic_equation':['math.skill.quadratic_equation'],'math.skill.rational_equation':['math.skill.linear_transposition'],'math.skill.irrational_equation':['math.skill.root_properties'],'math.skill.absolute_value':['math.skill.number_representation'],'math.skill.parameter_equation':['math.skill.linear_transposition'],'math.skill.domain_restriction':['math.skill.function_properties'],'math.skill.interval_method':['math.skill.linear_inequality'],'math.skill.linear_inequality':['math.skill.linear_transposition'],'math.skill.quadratic_inequality':['math.skill.quadratic_equation'],'math.skill.systems':['math.skill.linear_transposition'],'math.skill.word_problem':['math.skill.number_representation'],
'math.skill.geometry_model':['math.skill.number_representation'],'math.skill.area':['math.skill.geometry_model'],'math.skill.triangle_geometry':['math.skill.geometry_model'],'math.skill.quadrilateral_geometry':['math.skill.geometry_model'],'math.skill.circle_geometry':['math.skill.geometry_model'],'math.skill.coordinate_geometry':['math.skill.geometry_model'],'math.skill.spatial_coordinates':['math.skill.coordinate_geometry'],'math.skill.vector_coordinates':['math.skill.coordinate_geometry'],'math.skill.spatial_vectors':['math.skill.spatial_coordinates'],'math.skill.vector_dot_product':['math.skill.vector_coordinates'],'math.skill.vector_collinearity':['math.skill.vector_coordinates'],'math.skill.solid_units':['math.skill.geometry_model'],'math.skill.surface_area':['math.skill.solid_units'],'math.skill.solid_volume':['math.skill.solid_units'],'math.skill.volume_of_revolution':['math.skill.solid_units'],'math.skill.cone_unfolding_angle':['math.skill.solid_units'],'math.skill.solid_angles':['math.skill.solid_units'],'math.skill.combinatorics':['math.skill.number_representation'],'math.skill.probability_basics':['math.skill.number_representation'],'math.skill.independent_probability':['math.skill.probability_basics'],'math.skill.statistics':['math.skill.number_representation'],'math.skill.median':['math.skill.statistics'],'math.skill.mode':['math.skill.statistics'],'math.skill.range':['math.skill.statistics']}
# Keep independent mathematical foundations; one common root made the
# root-gap simulation degenerate and encoded false cross-topic prerequisites.
MATH_ROOTS={
 'math.skill.number_representation','math.skill.proportion','math.skill.percent',
 'math.skill.function_properties','math.skill.geometry_model','math.skill.probability_basics',
 'math.skill.statistics','math.skill.combinatorics','math.skill.trig_radian',
 'math.skill.linear_transposition'
}
# Existing non-math graph: explicit foundations, then semantic progression.
roots={'eng.skill.reading','eng.skill.context_vocabulary','hist.skill.chronology','ukr.skill.orthography','ukr.skill.stress','ukr.skill.sound_analysis'}
for sid,n in old.items():
 subj=n.get('subject')
 if sid in MATH_ROOTS: req=[]
 elif sid in P: req=P[sid]
 elif sid in roots: req=[]
 elif subj=='eng': req=['eng.skill.reading'] if sid in {'eng.skill.cloze','eng.skill.comparison','eng.skill.relative_clauses','eng.skill.passive','eng.skill.conditionals'} else ['eng.skill.context_vocabulary']
 elif subj=='hist': req=['hist.skill.chronology']
 elif subj=='ukr': req=['ukr.skill.orthography'] if sid in {'ukr.skill.apostrophe','ukr.skill.alternation','ukr.skill.double_consonants','ukr.skill.prefix_spelling','ukr.skill.soft_sign'} else ['ukr.skill.sound_analysis'] if sid in {'ukr.skill.orthoepy','ukr.skill.phonetic_change','ukr.skill.sound_classification','ukr.skill.syllables'} else ['ukr.skill.orthography']
 elif subj=='math': req=['math.skill.number_representation'] if sid not in roots and sid!='math.skill.number_representation' else []
 else: req=[]
 # remove absent/self and preserve max 3
 n['prerequisites']=[x for x in req if x in old and x!=sid][:3]
 n['title_uk']=n.get('title_uk') or names.get(sid.split('.')[-1],sid)
 n['status']='draft'
 n['rationale_uk']=('Базова навичка для цієї предметної операції.' if not n['prerequisites'] else 'Потрібна передумова: '+', '.join(n['prerequisites']))
# ensure all subject roots listed and no accidental root omissions
roots=sorted([sid for sid,n in old.items() if not n['prerequisites']])
obj={'format':'vektor-gemini-skill-graph-v2','status':'draft','reviewed_at':None,'roots':roots,'nodes':sorted(old.values(),key=lambda n:n['id'])}
gp.write_text(json.dumps(obj,ensure_ascii=False,indent=2)+'\n')
# cycle check
adj={n['id']:n['prerequisites'] for n in obj['nodes']}; visiting=set(); done=set()
def dfs(x):
 if x in visiting: raise RuntimeError('cycle '+x)
 if x in done:return
 visiting.add(x)
 for y in adj[x]: dfs(y)
 visiting.remove(x); done.add(x)
for x in adj: dfs(x)
# documentation
from collections import Counter
c=Counter(n['subject'] for n in obj['nodes']); edges=sum(len(n['prerequisites']) for n in obj['nodes'])
lines=['# Граф навичок із пререквізитами (пункт 45 B)','',f'Версія: `{obj["format"]}`; вузлів: **{len(obj["nodes"])}**, ребер: **{edges}**; граф перевірено DFS на цикли: OK.','', '## Корені','']+[f'- `{x}` — фундаментальна операція предмета, для якої немає внутрішньої передумови.' for x in roots]+['','## Покриття за предметами','']+[f'- `{s}` — {n} вузлів' for s,n in sorted(c.items())]+['','## Правило','', 'Нові математичні вузли отримують 1–2 передумови від базової операції (наприклад, скалярний добуток ← координати вектора, інтеграл ← правила диференціювання). Для історії, української та англійської збережено предметні корені й додано залежності від фундаментального читання, хронології, орфографії або звукового аналізу. Усі вузли мають `draft`; reviewed ставить лише вчитель.','', '## Приклади','', '- `math.skill.vector_dot_product` ← `math.skill.vector_coordinates`', '- `math.skill.cone_unfolding_angle` ← `math.skill.solid_units`', '- `math.skill.biquadratic_equation` ← `math.skill.quadratic_equation`', '- `math.skill.antiderivative` ← `math.skill.derivative_power_rule`', '- `hist.skill.causes` ← `hist.skill.chronology`']
(R/'docs/tech').mkdir(parents=True,exist_ok=True); (R/'docs/tech/skill_graph.md').write_text('\n'.join(lines)+'\n')
print('nodes',len(obj['nodes']),'edges',edges,'roots',len(roots))
