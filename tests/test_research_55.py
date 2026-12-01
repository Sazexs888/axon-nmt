import json, unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
class Research55Test(unittest.TestCase):
 def test_truth_model_split_and_paired_ci(self):
  d=json.loads((ROOT/'docs/research/gemini_graph_55.json').read_text(encoding="utf-8"))
  self.assertTrue(d['method']['identity_check_at_0_percent'])
  self.assertEqual(d['method']['paired_seeds'],list(range(1,21)))
  self.assertEqual(d['method']['learners_per_seed'],100)
  self.assertEqual({r['rate'] for r in d['results']},{0,.05,.1,.25})
  self.assertEqual({r['strategy'] for r in d['results'] if r['rate']==0},{'random','fixed','frequency','bkt','bkt_graph','bkt_skill_graph'})
  for r in d['results']:
   if r['rate']:
    self.assertIn('paired_delta_ci95',r)
    self.assertIn('root_precision_at_3_mean',r['paired_delta_ci95'])
 def test_old_result_marked_invalid(self):
  self.assertIn('методично неприйнятно'.lower(), (ROOT/'docs/research/gemini_graph_54.md').read_text(encoding="utf-8").lower())
