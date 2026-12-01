import json
import math
import sys
import unittest
from pathlib import Path

from scripts.build_nmt25_bank_2 import build
from scripts.audit_content import official_quality_errors

sys.path.insert(0, str(Path(__file__).resolve().parent))
from review_status import assert_draft_or_teacher_reviewed  # noqa: E402


ROOT = Path(__file__).resolve().parents[1]
PDF_PAGE_BY_ITEM = {
    **{n: 1 for n in range(1, 5)},
    **{n: 2 for n in range(5, 10)},
    **{n: 3 for n in range(10, 15)},
    **{n: 4 for n in range(15, 18)},
    **{n: 5 for n in range(18, 21)},
    **{n: 6 for n in range(21, 23)},
}
OFFICIAL_SINGLE_KEYS = [3, 0, 2, 3, 2, 1, 1, 4, 4, 1, 4, 1, 1, 1, 2]
OFFICIAL_MATCH_KEYS = [
    {"0": 3, "1": 0, "2": 1},
    {"0": 2, "1": 3, "2": 1},
    {"0": 2, "1": 0, "2": 3},
]
OFFICIAL_SHORT_KEYS = ["2,8", "42", "900", "-2,4"]


class Nmt2025SecondBankTests(unittest.TestCase):
    def test_generated_bank_matches_pdf_pages_official_keys_and_status(self):
        path = ROOT / "data/official/math/nmt-2025-lrc-math-2.json"
        actual = json.loads(path.read_text(encoding="utf-8"))
        # The checked-in bank may contain editorial corrections to wording and
        # explanations after the generator was run.  Compare immutable
        # provenance and answer data rather than requiring byte identity with
        # the builder's draft output.
        expected = build()
        questions = actual["questions"]
        actual_numbers = [q["original_number"] for q in questions]
        expected_numbers = [q["original_number"] for q in expected["questions"]]
        omitted_numbers = {row["original_number"] for row in actual.get("omitted", [])}
        self.assertEqual(set(actual_numbers) | omitted_numbers, set(expected_numbers))
        self.assertEqual(len(questions), 22)
        self.assertEqual(omitted_numbers, set())
        self.assertEqual([q["type"] for q in questions].count("single_choice"), 15)
        self.assertEqual([q["type"] for q in questions].count("matching"), 3)
        self.assertEqual([q["type"] for q in questions].count("short_answer"), 4)
        by_number = {q["original_number"]: q for q in questions}
        self.assertEqual([by_number[n]["answer"] for n in range(1, 16) if n in by_number],
                         [OFFICIAL_SINGLE_KEYS[n - 1] for n in range(1, 16) if n in by_number])
        self.assertEqual([by_number[n]["answer"] for n in range(16, 19)], OFFICIAL_MATCH_KEYS)
        self.assertEqual([by_number[n]["answer"] for n in range(19, 23)], OFFICIAL_SHORT_KEYS)
        for q in questions:
            self.assertEqual(q["transcription"]["pdf_page"], PDF_PAGE_BY_ITEM[q["original_number"]])
            self.assertEqual(q["transcription"]["method"], "page_image")
            # Офіційне завдання: draft або reviewed іменованим учителем (import_official_review.py).
            assert_draft_or_teacher_reviewed(self, q)
            self.assertNotIn("psychometrics", q)
            self.assertTrue(q["detailed_explanation"]["steps"])
        self.assertTrue({1, 2, 5, 8, 15, 18, 20}.issubset(
            {q["original_number"] for q in questions if q.get("illustration_svg")}
        ))

    def test_all_question_strings_have_balanced_math_delimiters(self):
        bank = build()

        def visit(value, location):
            if isinstance(value, str):
                self.assertEqual(value.count("$") % 2, 0, location)
            elif isinstance(value, dict):
                for key, child in value.items():
                    visit(child, f"{location}.{key}")
            elif isinstance(value, list):
                for i, child in enumerate(value):
                    visit(child, f"{location}[{i}]")

        visit(bank["questions"], "questions")

    def test_checked_cube_figure_has_all_vertex_labels_and_hidden_edges(self):
        path = ROOT / "data/official/math/nmt-2025-lrc-math-2.json"
        actual = json.loads(path.read_text(encoding="utf-8"))
        question = next(q for q in actual["questions"] if q["original_number"] == 5)
        svg = question["illustration_svg"]
        for label in ("A₁", "B₁", "C₁", "D₁", ">A</text>", ">B</text>", ">C</text>", ">D</text>"):
            self.assertIn(label, svg)
        self.assertIn("stroke-dasharray", svg)
        self.assertIn("штриховими", question["illustration_alt"])

    def test_negative_decimal_choices_use_minus_sign_and_decimal_comma(self):
        path = ROOT / "data/official/math/nmt-2025-lrc-math-2.json"
        actual = json.loads(path.read_text(encoding="utf-8"))
        question = next(q for q in actual["questions"] if q["original_number"] == 3)
        self.assertIn("$−1{,}9$", question["choices"])
        self.assertNotIn("$-1{,}9$", question["choices"])

    def test_conceptual_graph_question_does_not_require_an_attached_figure(self):
        question = next(q for q in build()["questions"] if q["original_number"] == 6)
        errors = official_quality_errors(question)
        self.assertNotIn("official-missing-visual", errors)
        question["prompt"] = "За графіком функції визначте значення в точці x=1."
        errors = official_quality_errors(question)
        self.assertIn("official-missing-visual", errors)

    def test_rectangle_30_degree_figure_geometry_matches_condition(self):
        path = ROOT / "data/official/math/nmt-2025-lrc-math-2.json"
        actual = json.loads(path.read_text(encoding="utf-8"))
        question = next(q for q in actual["questions"] if q["original_number"] == 15)
        svg = question["illustration_svg"]
        self.assertIn("M30 35L105 165L330 35", svg)
        # B=(30,35), K=(105,165), C=(330,35), A=(30,165)
        kb = (-75, -130)
        kc = (225, -130)
        self.assertLessEqual(abs(kb[0] * kc[0] + kb[1] * kc[1]), 50)
        ba = (0, 130)
        bk = (75, 130)
        angle = math.degrees(math.acos(
            (ba[0] * bk[0] + ba[1] * bk[1]) /
            (math.hypot(*ba) * math.hypot(*bk))
        ))
        self.assertAlmostEqual(angle, 30, delta=0.1)
        self.assertIn("Прямокутник ABCD", question["illustration_alt"])

    def test_items_18_to_20_have_item_specific_verified_checks(self):
        path = ROOT / "data/official/math/nmt-2025-lrc-math-2.json"
        bank = json.loads(path.read_text(encoding="utf-8"))
        questions = {q["original_number"]: q for q in bank["questions"]}
        q18 = questions[18]
        self.assertIn("s=16", q18["detailed_explanation"]["check"])
        self.assertIn("MP=16−6=10", q18["detailed_explanation"]["check"])
        self.assertNotIn("сторона 10", q18["detailed_explanation"]["check"])
        self.assertIn("KC = 4 см", q18["illustration_svg"])
        self.assertIn("NM = 6 см", q18["illustration_svg"])

        q19 = questions[19]
        self.assertIn("g(-x_0)=-g(x_0)=3", q19["detailed_explanation"]["steps"][0])
        self.assertIn("−2", q19["detailed_explanation"]["distractor_notes"]["common_errors"])
        self.assertNotIn("наприклад 2,8", q19["detailed_explanation"]["distractor_notes"]["common_errors"])

        q20 = questions[20]
        self.assertEqual(q20["illustration_svg"].count("<rect x=\""), 24)
        self.assertIn("шість крісел", q20["illustration_alt"])
        self.assertIn("18/252", q20["detailed_explanation"]["check"])
        self.assertNotIn("наприклад 42", q20["detailed_explanation"]["distractor_notes"]["common_errors"])


if __name__ == "__main__":
    unittest.main()
