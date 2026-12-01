import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SEED = json.loads((ROOT / "data/seed_content.json").read_text(encoding="utf-8"))
TEMPLATES = json.loads((ROOT / "data/templates/math_templates.json").read_text(encoding="utf-8"))


def question_map():
    return {q["id"]: q for subject in SEED["subjects"] for q in subject.get("questions", [])}


class Session26ReviewTests(unittest.TestCase):
    def test_manual_distractor_notes_match_the_intended_calculation(self):
        qs = question_map()
        q = qs["m8"]
        self.assertEqual(q["choices"][3], "32 см³")
        self.assertEqual(2 * 4**2, 32)
        self.assertIn("2·4²", q["detailed_explanation"]["distractor_notes"]["3"])

        q = qs["m12"]
        self.assertEqual(q["choices"][0], "15")
        self.assertEqual(sum([2, 5, 8]), 15)
        self.assertIn("перших трьох", q["detailed_explanation"]["distractor_notes"]["0"])

        q = qs["m19"]
        self.assertEqual(q["choices"][1], "195,5 грн")
        self.assertAlmostEqual(170 * 1.15, 195.5)
        self.assertEqual(q["choices"][q["answer"]], "200 грн")

    def test_linear_lesson_check_uses_a_new_instance_not_the_worked_example(self):
        qs = question_map()
        q = qs["m17"]
        self.assertEqual(q["purposes"].count("lesson_check"), 1)
        self.assertEqual(q["choices"][q["answer"]], "$5x = 15$")
        self.assertNotIn("3x + 4 = 19", q["prompt"])
        self.assertEqual(len(q["detailed_explanation"]["distractor_notes"]), 3)

    def test_vieta_templates_provide_equation_and_apply_roots_relations(self):
        rows = {t["id"]: t for t in TEMPLATES["templates"]}
        for tid, expected_expr in (
            ("tpl.math.quadratic.vieta_sum", "s"),
            ("tpl.math.quadratic.vieta_product", "p"),
        ):
            with self.subTest(template=tid):
                t = rows[tid]
                self.assertIn("x^2", t["stem_uk"])
                self.assertIn("+ {p}=0", t["stem_uk"])
                self.assertEqual(t["answer_expr"], expected_expr)
                self.assertEqual(t["derived"], {"s": "r1+r2", "p": "r1*r2"})

    def test_template_misconception_labels_name_the_computed_error(self):
        rows = {t["id"]: t for t in TEMPLATES["templates"]}
        by_id = {m["id"]: m for m in TEMPLATES["misconceptions"]}
        expected = {
            "tpl.math.geometry.rectangle_perimeter": {"misconception.math.area_as_perimeter", "misconception.math.half_perimeter"},
            "tpl.math.progressions.nth_term": {"misconception.math.progression_multiply_first_term"},
            "tpl.math.numbers.percent": {"misconception.math.percent_off_by_one_point"},
            "tpl.math.probability.independent": {"misconception.math.probability_add_numerators"},
        }
        for tid, mids in expected.items():
            actual = {d["misconception_id"] for d in rows[tid]["distractors"]}
            self.assertTrue(mids <= actual, (tid, mids - actual))
            for mid in mids:
                self.assertTrue(by_id[mid]["related_skills"])


if __name__ == "__main__":
    unittest.main()
