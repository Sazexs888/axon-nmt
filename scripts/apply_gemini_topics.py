#!/usr/bin/env python3
"""Apply the hand-authored Gemini→Vektor topic/skill map; no learner text is generated."""
from __future__ import annotations
import json,re
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]; IN=ROOT/'data/generated/gemini_pack2.json'; MAP=ROOT/'data/generated/gemini_topic_map.json'
APP_TOPICS={
 'math':{'math.linear_equations','math.functions','math.geometry','math.solids','math.numbers','math.quadratic_equations','math.progressions','math.probability','math.inequalities','math.powers_roots','math.trigonometry','math.exponential_logarithmic','math.derivative','math.vectors','math.combinatorics','math.systems','math.absolute_equations','math.integrals'},
 'ukrainian':{'ukr.spelling','ukr.morphology','ukr.syntax','ukr.punctuation','ukr.phonetics','ukr.lexis','ukr.word_formation','ukr.text'},
 'history':{'hist.chronology','hist.people','hist.maps','hist.causes','hist.periods','hist.culture','hist.sources','hist.statehood'},
 'english':{'eng.tenses','eng.reading','eng.vocabulary','eng.conditionals','eng.articles','eng.passive_voice','eng.word_formation','eng.countability'} }
MATH={
 'дроби_порівняння_наближення':('math.numbers','math.skill.fraction_operations'),'відсотки_пропорції':('math.numbers','math.skill.percent'),'степені':('math.powers_roots','math.skill.exponent_product'),'корені':('math.powers_roots','math.skill.root_properties'),'раціональні_вирази':('math.numbers','math.skill.rational_simplification'),'властивості_функцій':('math.functions','math.skill.function_properties'),'елементарні_функції_та_графіки':('math.functions','math.skill.function_graph'),'прогресії':('math.progressions','math.skill.progression_term'),'степені_та_логарифми':('math.exponential_logarithmic','math.skill.logarithm_definition'),'показникові_та_логарифмічні_рівняння_і_нерівності':('math.exponential_logarithmic','math.skill.logarithmic_equations'),'радіанна_міра_і_тригонометричні_функції':('math.trigonometry','math.skill.trig_radian'),'тотожності_зведення_подвійний_аргумент':('math.trigonometry','math.skill.trig_identity'),'тригонометричні_рівняння':('math.trigonometry','math.skill.trig_equation'),'похідна_і_дослідження_функцій':('math.derivative','math.skill.derivative_application'),'первісна_і_інтеграл':('math.integrals','math.skill.antiderivative'),'трикутники':('math.geometry','math.skill.geometry_model'),'чотирикутники':('math.geometry','math.skill.geometry_model'),'коло_і_круг':('math.geometry','math.skill.circle_geometry'),'площі_фігур':('math.geometry','math.skill.area'),'координати_і_вектори':('math.vectors','math.skill.vector_coordinates'),'стереометрія_многогранники':('math.solids','math.skill.solid_units'),'стереометрія_тіла_обертання':('math.solids','math.skill.solid_units'),'комбінації_тіл_і_вектори':('math.solids','math.skill.solid_units'),'комбінаторика':('math.combinatorics','math.skill.combinatorics'),'ймовірність_і_статистика':('math.probability','math.skill.probability_basics'),'лінійні_і_квадратні_рівняння':('math.linear_equations','math.skill.linear_transposition'),'дробово_раціональні_й_ірраціональні_рівняння':('math.powers_roots','math.skill.rational_simplification'),'рівняння_з_модулем_і_параметром':('math.absolute_equations','math.skill.absolute_value'),'нерівності_та_метод_інтервалів':('math.inequalities','math.skill.linear_inequality'),'системи_рівнянь_і_нерівностей':('math.systems','math.skill.systems'),'текстові_задачі':('math.numbers','math.skill.word_problem')}
UKR_RULES=[('наголос','ukr.phonetics','ukr.skill.stress'),('звуки','ukr.phonetics','ukr.skill.sound_analysis'),('класифікація_звуків','ukr.phonetics','ukr.skill.sound_classification'),('склад_і','ukr.phonetics','ukr.skill.syllables'),('уподібнення','ukr.phonetics','ukr.skill.phonetic_change'),('орфоепіч','ukr.phonetics','ukr.skill.orthoepy'),('апостроф','ukr.spelling','ukr.skill.apostrophe'),('м’який знак','ukr.spelling','ukr.skill.soft_sign'),('чергування','ukr.spelling','ukr.skill.alternation'),('спрощення','ukr.spelling','ukr.skill.consonant_simplification'),('подвоєння','ukr.spelling','ukr.skill.double_consonants'),('префікс','ukr.spelling','ukr.skill.prefix_spelling'),('суфікс','ukr.word_formation','ukr.skill.suffixes'),('правопис','ukr.spelling','ukr.skill.orthography'),('відмін','ukr.morphology','ukr.skill.declension'),('іменник','ukr.morphology','ukr.skill.noun'),('прикметник','ukr.morphology','ukr.skill.adjective'),('дієслово','ukr.morphology','ukr.skill.verb'),('числівник','ukr.morphology','ukr.skill.numeral'),('займенник','ukr.morphology','ukr.skill.pronoun'),('лексич','ukr.lexis','ukr.skill.lexical_norm'),('синонім','ukr.lexis','ukr.skill.synonyms'),('фразеолог','ukr.lexis','ukr.skill.phraseology'),('стиліст','ukr.lexis','ukr.skill.stylistics'),('словосполуч','ukr.syntax','ukr.skill.word_combination'),('реченн','ukr.syntax','ukr.skill.sentence_structure'),('пунктуац','ukr.punctuation','ukr.skill.punctuation'),('тире','ukr.punctuation','ukr.skill.dash'),('кома','ukr.punctuation','ukr.skill.comma'),('текст','ukr.text','ukr.skill.text_structure')]
ENG_RULES=[('reading','eng.reading','eng.skill.reading'),('cloze','eng.reading','eng.skill.cloze'),('vocabulary','eng.vocabulary','eng.skill.context_vocabulary'),('false friends','eng.vocabulary','eng.skill.false_friends'),('tenses','eng.tenses','eng.skill.tenses'),('passive','eng.passive_voice','eng.skill.passive'),('conditionals','eng.conditionals','eng.skill.conditionals'),('articles','eng.articles','eng.skill.articles'),('quantifiers','eng.countability','eng.skill.quantifiers'),('comparatives','eng.tenses','eng.skill.comparison'),('relative clauses','eng.syntax' if False else 'eng.reading','eng.skill.relative_clauses'),('word formation','eng.word_formation','eng.skill.word_formation')]
def hist_map(topic):
 t=topic.lower()
 if any(w in t for w in ('культура','пам’ят','архітект','мистец','літератур')): return 'hist.culture','hist.skill.culture'
 if any(w in t for w in ('княз','гетьман','петро','володимир','сагайдач','персон')): return 'hist.people','hist.skill.people'
 if any(w in t for w in ('битв','військ','повстан','договір','окупац','голокост','рада','приєднан')): return 'hist.causes','hist.skill.causes'
 if any(w in t for w in ('карта','територ','місто','колон')): return 'hist.maps','hist.skill.maps'
 if any(w in t for w in ('джерел','літопис','універсал','статт')): return 'hist.sources','hist.skill.sources'
 if any(w in t for w in ('період','доба','палеоліт','неоліт','мезоліт','залізн','бронз','трипіл')): return 'hist.periods','hist.skill.periods'
 if any(w in t for w in ('дата','р.','хронолог','послідов')): return 'hist.chronology','hist.skill.chronology'
 return 'hist.statehood','hist.skill.statehood'
def map_one(q):
 subject=q['subject']; raw=str(q.get('topic','')).strip(); src=q.get('source_package','')
 if subject=='math':
  if raw in MATH:return MATH[raw]
  low=raw.lower()
  for k,v in MATH.items():
   if k in low:return v
  return ('math.numbers','math.skill.number_representation')
 if subject=='ukrainian':
  low=raw.lower()
  for needle,t,sk in UKR_RULES:
   if needle in low:return t,sk
  return ('ukr.syntax','ukr.skill.sentence_structure')
 if subject=='history':return hist_map(raw)
 low=raw.lower()
 for needle,t,sk in ENG_RULES:
  if needle in low:return t,sk
 return ('eng.vocabulary','eng.skill.context_vocabulary')
def main():
 data=json.loads(IN.read_text()); rows=[]; pairs={}
 for q in data['questions']:
  topic,skill=map_one(q); pairs[(q.get('source_package',''),q.get('topic',''),q['subject'])]=(topic,[skill]); q['topic']=topic; q['skills']=[skill]
  if q.get('hidden'): continue
  if topic not in APP_TOPICS[q['subject']]: raise SystemExit(f'bad topic {topic} {q["id"]}')
  rows.append(q['id'])
 for (src,raw,sub),(topic,skills) in sorted(pairs.items()): rows.append({'source_package':src,'gemini_topic':raw,'subject':sub,'vektor_topic':topic,'skills':skills})
 # separate row list from ids to retain explicit complete map
 maprows=[{'source_package':src,'gemini_topic':raw,'subject':sub,'vektor_topic':topic,'skills':skills} for (src,raw,sub),(topic,skills) in sorted(pairs.items())]
 MAP.write_text(json.dumps({'format':'vektor-gemini-topic-map-v1','status':'draft','method':'ручна семантична таблиця, застосована технічним скриптом','rows':maprows},ensure_ascii=False,indent=2)+'\n')
 IN.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n')
 print(f'mapped {len(data["questions"])} questions; {len(maprows)} source/topic rows; visible {len(rows)}')
if __name__=='__main__':main()
