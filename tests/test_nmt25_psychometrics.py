import json
import unittest
from pathlib import Path

from scripts.build_nmt25_bank import PSYCHOMETRICS


ROOT = Path(__file__).resolve().parents[1]
PDF_PAGE_BY_ITEM = {
    **{n: 1 for n in range(1, 4)},
    **{n: 2 for n in range(4, 7)},
    **{n: 3 for n in range(7, 11)},
    **{n: 4 for n in range(11, 14)},
    **{n: 5 for n in range(14, 17)},
    **{n: 6 for n in range(17, 20)},
    **{n: 7 for n in range(20, 23)},
}


class Nmt2025PsychometricsTests(unittest.TestCase):
    def test_question_math_delimiters_are_balanced(self):
        path = ROOT / "data/official/math/nmt-2025-lrc-math-1.json"
        bank = json.loads(path.read_text(encoding="utf-8"))

        def visit(value, path):
            if isinstance(value, str):
                self.assertEqual(value.count("$") % 2, 0, f"unbalanced math delimiters at {path}")
            elif isinstance(value, dict):
                for key, child in value.items():
                    visit(child, f"{path}.{key}")
            elif isinstance(value, list):
                for index, child in enumerate(value):
                    visit(child, f"{path}[{index}]")

        visit(bank["questions"], "questions")

    def test_every_item_retains_published_statistics_and_pdf_page(self):
        path = ROOT / "data/official/math/nmt-2025-lrc-math-1.json"
        bank = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(len(bank["questions"]), 22)
        self.assertEqual(set(PSYCHOMETRICS), {q["original_number"] for q in bank["questions"]})
        for question in bank["questions"]:
            p_correct, d_index, rit, responses = PSYCHOMETRICS[question["original_number"]]
            stats = question["psychometrics"]
            self.assertEqual(stats["source_pdf_page"], PDF_PAGE_BY_ITEM[question["original_number"]])
            self.assertEqual(stats["source_pdf_page"], question["transcription"]["pdf_page"])
            self.assertEqual(stats["p_correct_percent"], p_correct)
            self.assertEqual(stats["discrimination_d_index_percent"], d_index)
            self.assertEqual(stats["item_total_correlation_rit"], rit)
            self.assertEqual(stats["response_distribution_percent"], responses)
            self.assertEqual(stats["as_published"]["P-value"], f"{p_correct:.1f}".replace(".", ","))
            self.assertEqual(stats["as_published"]["D-index"], f"{d_index:.1f}".replace(".", ","))
            self.assertEqual(stats["as_published"]["Rit"], f"{rit:.1f}".replace(".", ","))
            self.assertEqual(stats["as_published"]["responses"], responses)
            self.assertEqual(stats["response_distribution_percent"], responses)
            self.assertEqual(set(stats["as_published"]), {"P-value", "D-index", "Rit", "responses"})
            expected_level = "базовий" if p_correct >= 70 else ("середній" if p_correct >= 40 else "високий")
            self.assertEqual(question["difficulty"]["source"], "official_pvalue")
            self.assertEqual(question["difficulty"]["level"], expected_level)
            self.assertEqual(question["difficulty"]["source_pdf_page"], question["transcription"]["pdf_page"])


if __name__ == "__main__":
    unittest.main()
