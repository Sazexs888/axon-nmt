import json, unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
class GeminiGraph54Test(unittest.TestCase):
 def test_all_math_rows_have_reviewed_content_skill(self):
  bank=json.loads((ROOT/'data/generated/gemini/math.json').read_text(encoding="utf-8"))['questions']
  mapping=json.loads((ROOT/'data/generated/gemini_math_skills.json').read_text(encoding="utf-8"))
  # 1440 reviewed rows + 141 DM diagnostic ladders (Claude 2026-11-16: one skill per item by design, keys recomputed)
  self.assertEqual(len(bank),1581); self.assertEqual(mapping['count'],1581); self.assertEqual(mapping['method'],'manual_reviewed')
  by={x['id']:x for x in mapping['rows']}
  self.assertEqual(set(by),{x['id'] for x in bank})
  for q in bank: self.assertTrue(q['skills']); self.assertEqual(q['primary_skill'],q['skills'][0])
  def skills(tag): return {q['primary_skill'] for q in bank if tag in q.get('skill_tags',[])}
  self.assertIn('math.skill.vector_dot_product',skills('скалярний_добуток'))
  self.assertIn('math.skill.vector_collinearity',skills('колінеарність_векторів'))
  self.assertIn('math.skill.biquadratic_equation',skills('біквадратні_рівняння'))
  self.assertIn('math.skill.range',skills('розмах'))
  self.assertIn('math.skill.rational_exponent',skills('степені_з_раціональним_показником'))
  by_id={q['id']:q for q in bank}
  self.assertEqual(by_id['M3.single.107']['primary_skill'],'math.skill.rational_exponent')
  self.assertEqual(by_id['M3.single.138']['primary_skill'],'math.skill.exponential_equations')
  self.assertEqual(by_id['M4.single.030']['primary_skill'],'math.skill.trig_equation')
  self.assertEqual(by_id['M6.single.032']['primary_skill'],'math.skill.solid_volume')
 def test_graph_is_acyclic_and_nonroots_have_prerequisites(self):
  g=json.loads((ROOT/'data/generated/gemini_skill_graph.json').read_text(encoding="utf-8")); nodes={x['id']:x for x in g['nodes']}
  self.assertGreaterEqual(len(nodes),100); self.assertTrue(g['roots'])
  self.assertTrue(all(x['prerequisites'] or x['id'] in g['roots'] for x in nodes.values()))
  def visit(x, stack):
   self.assertNotIn(x,stack); return all(visit(y,stack|{x}) for y in nodes[x]['prerequisites'])
  for x in nodes: visit(x,set())
 def test_topic_indexes_are_small_and_complete(self):
  manifest=json.loads((ROOT/'data/generated/gemini/manifest.json').read_text(encoding="utf-8"))
  for subject in ('history','ukrainian'):
   entry=manifest['subjects'][subject]; self.assertIsInstance(entry,dict); idx=json.loads((ROOT/'data/generated/gemini'/entry['index']).read_text(encoding="utf-8"))
   self.assertEqual(sum(x['count'] for x in idx['chunks'].values()),idx['count']); self.assertLess((ROOT/'data/generated/gemini'/entry['index']).stat().st_size,10000)
