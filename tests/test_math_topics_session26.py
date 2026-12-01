import json
import random
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from generate_items import ExpressionError, instantiate, verify_instance
sys.path.insert(0, str(Path(__file__).resolve().parent))
from review_status import assert_draft_or_teacher_reviewed  # noqa: E402


class MathTopicPackageTests(unittest.TestCase):
    def test_power_and_root_templates_verify_for_200_seeds_each(self):
        doc = json.loads((ROOT / "data/templates/math_templates.json").read_text(encoding="utf-8"))
        catalog = {row["id"]: row for row in doc["misconceptions"]}
        targets = {
            "tpl.math.powers.product_same_base",
            "tpl.math.roots.principal_square",
            "tpl.math.roots.cube_root_perfect_cube",
            "tpl.math.inequalities.strict_candidate",
            "tpl.math.inequalities.nonstrict_candidate",
        }
        templates = [row for row in doc["templates"] if row["id"] in targets]
        self.assertEqual({row["id"] for row in templates}, targets)
        for template in templates:
            for seed in range(200):
                rng = random.Random(seed)
                for attempt in range(100):
                    try:
                        item = instantiate(template, rng, seed + 1, catalog)
                        break
                    except ValueError as exc:
                        # The production generator intentionally rejects sampled
                        # parameter sets that make two distractors equal, then
                        # retries with the next random draw.
                        if not isinstance(exc, ExpressionError) and not any(reason in str(exc) for reason in (
                            "параметри не задовольняють",
                            "повторні варіанти",
                        )):
                            raise
                else:
                    self.fail(f"{template['id']} не має допустимих параметрів для seed {seed}")
                self.assertTrue(verify_instance(template, item), (template["id"], seed))
                self.assertEqual(len(item["choices"]), 5)
                self.assertEqual(len(set(item["choices"])), 5)
                self.assertEqual(len(item["detailed_explanation"]["distractor_notes"]), 4)

    def test_new_topics_have_draft_lessons_cards_and_question_checks(self):
        data = json.loads((ROOT / "data/seed_content.json").read_text(encoding="utf-8"))
        math = next(row for row in data["subjects"] if row["id"] == "math")
        for topic_id in ("math.inequalities", "math.powers_roots"):
            topic = next(row for row in math["topics"] if row["id"] == topic_id)
            # Статус самої теми жоден імпорт не змінює — лишається draft.
            self.assertEqual(topic["status"], "draft")
            # Урок пілотної теми вчитель може затвердити через scripts/import_pilot_review.py
            # (reviewed + дата + ім'я); reviewed без імені/дати тест і далі відхиляє.
            assert_draft_or_teacher_reviewed(self, topic["lesson"], topic_id)
            self.assertTrue(any(card["topic"] == topic_id for card in data["cards"]))
            self.assertTrue(any(question["topic"] == topic_id for question in math["questions"]))


if __name__ == "__main__":
    unittest.main()
