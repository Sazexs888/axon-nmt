import csv
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.import_pilot_review import apply_review


class MathPilotScopeTests(unittest.TestCase):
    def test_freeze_preview_counts_only_38_math_review_blockers(self):
        result = subprocess.run([sys.executable, 'scripts/freeze_pilot.py', '--dry-run'], cwd=ROOT,
                                capture_output=True, text=True, encoding="utf-8", check=True)
        self.assertIn('Пілотний обсяг: математика; уроків: 11; шаблонів: 26; граф навичок: 1', result.stdout)
        self.assertIn('неперевірених блокерів: 38', result.stdout)
        self.assertFalse((ROOT / 'data/pilot/freeze_manifest.json').exists())

    def test_review_packet_has_11_lessons_and_one_graph_decision_row(self):
        subprocess.run([sys.executable, 'scripts/build_math_pilot_review.py'], cwd=ROOT,
                       capture_output=True, text=True, encoding="utf-8", check=True)
        csv_path = ROOT / 'docs/pilot/math_lessons_graph_review.csv'
        with csv_path.open(encoding='utf-8', newline='') as stream:
            rows = list(csv.DictReader(stream))
        self.assertEqual(sum(row['item_type'] == 'lesson' for row in rows), 11)
        self.assertEqual([row['item_id'] for row in rows if row['item_type'] == 'skill_graph'], ['math-skill-graph-v1'])
        self.assertIn('math_templates_review.html', (ROOT / 'docs/pilot/math_lessons_review.html').read_text(encoding='utf-8'))

    def test_review_import_rejects_missing_items_before_mutation(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'review.csv'
            path.write_text('item_type,item_id,verdict,comment\nlesson,math.functions,ok,\n', encoding='utf-8')
            before_content = (ROOT / 'data/seed_content.json').read_bytes()
            before_graph = (ROOT / 'data/pilot/math_skill_graph_review.json').read_bytes()
            with self.assertRaisesRegex(ValueError, 'рівно всі математичні уроки'):
                apply_review(path, 'test', '2026-11-01')
            self.assertEqual((ROOT / 'data/seed_content.json').read_bytes(), before_content)
            self.assertEqual((ROOT / 'data/pilot/math_skill_graph_review.json').read_bytes(), before_graph)


if __name__ == '__main__':
    unittest.main()
