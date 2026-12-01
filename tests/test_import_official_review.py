import csv
import json
import shutil
import tempfile
import unittest
from pathlib import Path

from scripts.import_official_review import apply_review

ROOT = Path(__file__).resolve().parents[1]


class ImportOfficialReviewTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        target = self.tmp / 'data' / 'official' / 'history'
        target.mkdir(parents=True)
        for path in (ROOT / 'data' / 'official' / 'history').glob('*.json'):
            shutil.copy(path, target / path.name)
        self.bank = target / 'nmt-2026-demo.json'
        self.ids = [q['id'] for q in json.loads(self.bank.read_text(encoding='utf-8'))['questions'][:2]]

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def write_csv(self, rows):
        path = self.tmp / 'review.csv'
        with path.open('w', encoding='utf-8-sig', newline='') as stream:
            writer = csv.writer(stream)
            writer.writerow(['item_id', 'verdict', 'comment'])
            writer.writerows(rows)
        return path

    def questions(self):
        return {q['id']: q for q in json.loads(self.bank.read_text(encoding='utf-8'))['questions']}

    def test_ok_marks_reviewed_with_teacher_name_and_fix_stays_draft_with_comment(self):
        ok, fixes = apply_review('history', self.write_csv([[self.ids[0], 'ok', ''], [self.ids[1], 'fix', "'=Невірна дата в поясненні"]]), 'О. К.', '2026-11-17', root=self.tmp)
        self.assertEqual((ok, fixes), (1, 1))
        questions = self.questions()
        self.assertEqual(questions[self.ids[0]]['status'], 'reviewed')
        self.assertEqual(questions[self.ids[0]]['reviewed_at'], '2026-11-17')
        self.assertEqual(questions[self.ids[0]]['reviewed_by'], 'О. К.')
        self.assertEqual(questions[self.ids[1]]['status'], 'draft')
        self.assertIsNone(questions[self.ids[1]]['reviewed_at'])
        self.assertEqual(questions[self.ids[1]]['review_comment']['text'], '=Невірна дата в поясненні')
        self.assertIn(self.ids[1], (self.tmp / 'docs' / 'REVIEW_FIXES.md').read_text(encoding='utf-8'))

    def test_content_is_never_changed(self):
        before = self.questions()[self.ids[0]]
        apply_review('history', self.write_csv([[self.ids[0], 'ok', '']]), 'О. К.', '2026-11-17', root=self.tmp)
        after = self.questions()[self.ids[0]]
        for key in ('prompt', 'choices', 'answer', 'explanation', 'detailed_explanation', 'hint'):
            self.assertEqual(before.get(key), after.get(key), key)

    def test_rejects_missing_reviewer_future_date_bad_verdict_and_fix_without_comment(self):
        with self.assertRaisesRegex(ValueError, 'рецензента'):
            apply_review('history', self.write_csv([[self.ids[0], 'ok', '']]), ' ', '2026-11-17', root=self.tmp)
        with self.assertRaisesRegex(ValueError, 'майбутньому'):
            apply_review('history', self.write_csv([[self.ids[0], 'ok', '']]), 'О. К.', '2999-01-01', root=self.tmp)
        with self.assertRaisesRegex(ValueError, 'ok або fix'):
            apply_review('history', self.write_csv([[self.ids[0], 'maybe', '']]), 'О. К.', '2026-11-17', root=self.tmp)
        with self.assertRaisesRegex(ValueError, 'потрібен коментар'):
            apply_review('history', self.write_csv([[self.ids[0], 'fix', '']]), 'О. К.', '2026-11-17', root=self.tmp)
        self.assertEqual(self.questions()[self.ids[0]]['status'], 'draft')

    def test_unknown_id_is_reported(self):
        with self.assertRaisesRegex(ValueError, 'невідомі item_id'):
            apply_review('history', self.write_csv([['official-nonexistent', 'ok', '']]), 'О. К.', '2026-11-17', root=self.tmp)


if __name__ == '__main__':
    unittest.main()
