import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from check_vocab import validate_vocab


class VocabularyQualityTests(unittest.TestCase):
    def setUp(self):
        self.vocab = json.loads((ROOT / 'data/english/vocab_1000.json').read_text(encoding='utf-8'))
        seed = json.loads((ROOT / 'data/seed_content.json').read_text(encoding='utf-8'))
        self.source_ids = {source['id'] for source in seed['sources']}

    def test_current_vocabulary_has_unique_complete_draft_records(self):
        self.assertEqual(validate_vocab(self.vocab, self.source_ids), [])
        self.assertEqual(len(self.vocab['words']), 1000)
        self.assertTrue(all(word['status'] == 'draft' for word in self.vocab['words']))

    def test_owner_material_source_is_explicitly_attributed(self):
        self.assertTrue(all(row.get('also_in_owner_material') is True for row in self.vocab['words'] if row['source'] == 'owner-hmt-notes-2026'))
        bad = json.loads(json.dumps(self.vocab))
        owner_row = next(row for row in bad['words'] if row['source'] == 'owner-hmt-notes-2026')
        owner_row.pop('also_in_owner_material')
        self.assertTrue(any('also_in_owner_material' in error for error in validate_vocab(bad, self.source_ids)))

    def test_validator_rejects_topics_without_a_localized_card_deck(self):
        bad = json.loads(json.dumps(self.vocab))
        bad['words'][0]['topic'] = 'history'
        self.assertTrue(any('невідома тема колоди' in error for error in validate_vocab(bad, self.source_ids)))

    def test_validator_catches_duplicate_word_and_missing_example_translation(self):
        bad = json.loads(json.dumps(self.vocab))
        bad['words'][1]['word'] = bad['words'][0]['word']
        bad['words'][1]['example_ua'] = ''
        errors = validate_vocab(bad, self.source_ids)
        self.assertTrue(any('повтор леми' in error for error in errors))
        self.assertTrue(any('немає перекладу прикладу' in error for error in errors))

    def test_validator_rejects_reused_example_or_translation(self):
        bad = json.loads(json.dumps(self.vocab))
        bad['words'][1]['example_en'] = bad['words'][0]['example_en']
        bad['words'][1]['example_ua'] = bad['words'][0]['example_ua']
        errors = validate_vocab(bad, self.source_ids)
        self.assertTrue(any('повтор англійського прикладу' in error for error in errors))
        self.assertTrue(any('повтор українського перекладу прикладу' in error for error in errors))


if __name__ == '__main__':
    unittest.main()
