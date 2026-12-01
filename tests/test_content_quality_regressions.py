import unittest

import json
from pathlib import Path

from scripts.audit_content import duplicate_official_hint_warnings, official_quality_errors, vocabulary_card_errors


class OfficialContentRegressionTests(unittest.TestCase):
    def base_question(self):
        return {
            "id": "official-test",
            "type": "single_choice",
            "prompt": "Яке твердження правильно відповідає на запитання?",
            "choices": ["Перший варіант відповіді", "Другий варіант відповіді"],
            "answer": 0,
            "hint": "Зістав ключову ознаку умови з кожним варіантом.",
            "explanation": "Правильний варіант — А: перше твердження відповідає умові.",
            "detailed_explanation": {"steps": ["Перший крок розбору.", "Другий крок розбору."], "answer": "А. Перший варіант."},
        }

    def test_explicit_learner_facing_answer_letter_must_match_key(self):
        question = self.base_question()
        question["explanation"] = "Правильний варіант — Б: друге твердження."
        self.assertIn("official-answer-key-mismatch", official_quality_errors(question))
        question["explanation"] = "Correct answer is B."
        self.assertIn("official-answer-key-mismatch", official_quality_errors(question))
        question["explanation"] = "Правильний варіант — А: перше твердження."
        self.assertNotIn("official-answer-key-mismatch", official_quality_errors(question))

    def test_explicit_letter_in_detailed_answer_is_checked_too(self):
        question = self.base_question()
        question["detailed_explanation"]["answer"] = "Б) Другий варіант."
        self.assertIn("official-answer-key-mismatch", official_quality_errors(question))

    def test_service_phrases_are_hard_errors_in_explanation_fields(self):
        for phrase in ("За офіційним ключем правильна відповідь — А.",
                       "Зображення потрібно повторно переглянути.",
                       "Це правильно, як пояснено у варіанті."):
            with self.subTest(phrase=phrase):
                question = self.base_question()
                question["explanation"] = phrase
                self.assertIn("official-placeholder", official_quality_errors(question))

    def test_external_excerpt_or_cartoon_requires_a_stimulus(self):
        question = self.base_question()
        question["prompt"] = "Кого критикує автор наведеного уривка джерела?"
        self.assertIn("official-missing-visual", official_quality_errors(question))
        question["stimulus_id"] = "source-1"
        self.assertNotIn("official-missing-visual", official_quality_errors(question))
        question["stimulus_id"] = None
        question["prompt"] = "Яке поняття передає карикатура?"
        self.assertIn("official-missing-visual", official_quality_errors(question))

    def test_matching_mapping_letter_must_match_machine_key(self):
        question = {
            "id": "official-matching-test", "type": "matching",
            "prompt": "Установіть відповідність між трьома твердженнями та варіантами.",
            "answer": {"0": 3, "1": 1, "2": 0},
            "detailed_explanation": {"steps": ["Крок один.", "Крок два."], "answer": "1–Г, 2–Б, 3–А."},
            "explanation": "Відповідності: 1–Г, 2–Б, 3–А.",
        }
        self.assertNotIn("official-answer-key-mismatch", official_quality_errors(question))
        question["explanation"] = "Відповідності: 1–А, 2–Б, 3–А."
        self.assertIn("official-answer-key-mismatch", official_quality_errors(question))

    def test_official_short_answer_requires_canonical_accepted_form(self):
        question = {
            "id": "official-short-test", "type": "short_answer", "prompt": "Обчисліть значення виразу та запишіть відповідь.",
            "answer": "1650", "accepted_answers": ["1 650"], "hint": "Спрощуй вираз за діями та стеж за розрядами.",
            "explanation": "Після обчислення отримуємо 1650.",
            "detailed_explanation": {"steps": ["Обчисли першу дію.", "Виконай останню дію."], "answer": "1650"},
        }
        self.assertIn("official-short-answer-accepted-missing", official_quality_errors(question))
        question["accepted_answers"] = ["1650", "1 650"]
        self.assertNotIn("official-short-answer-accepted-missing", official_quality_errors(question))

    def test_three_identical_official_hints_are_warned_without_flagging_two(self):
        content = {"subjects": [{"questions": [
            {"id": f"official-{i}", "hint": "  Зістав   ознаку з правилом. "} for i in range(3)
        ] + [{"id": "practice-1", "hint": "Зістав ознаку з правилом."}]}]}
        warnings = duplicate_official_hint_warnings(content)
        self.assertEqual(len(warnings), 1)
        self.assertIn("official-hint-duplicate[3]", warnings[0])
        content["subjects"][0]["questions"].pop(0)
        self.assertEqual(duplicate_official_hint_warnings(content), [])

    def test_official_banks_have_no_known_quality_errors(self):
        root = Path(__file__).resolve().parents[1]
        findings = []
        for path in (root / "data/official").rglob("*.json"):
            try:
                bank = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            for question in bank.get("questions", []):
                findings.extend((question.get("id"), code) for code in official_quality_errors(question))
        self.assertEqual(findings, [])

    def test_vocabulary_card_requires_an_example_sentence(self):
        self.assertEqual(vocabulary_card_errors({"id": "eng-vocab-001", "example_sentence": "The policy changed."}), [])
        self.assertIn("vocabulary-card-example-missing", vocabulary_card_errors({"id": "eng-vocab-001", "example_sentence": ""}))
        self.assertEqual(vocabulary_card_errors({"id": "history-card-1"}), [])


if __name__ == "__main__":
    unittest.main()
