import json
import math
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class Nmt25FirstBankItem18Tests(unittest.TestCase):
    def test_transcription_key_and_geometry_match_the_official_page(self):
        bank = json.loads((ROOT / "data/official/math/nmt-2025-lrc-math-1.json").read_text(encoding="utf-8"))
        question = next(row for row in bank["questions"] if row["id"] == "official-nmt25-math-1-18")
        self.assertIn("Прямокутник $ABKM$ складається з квадрата $ABCD$", question["prompt"])
        self.assertIn("CM$ — $26$ см", question["prompt"])
        self.assertEqual(question["transcription"]["pdf_page"], 6)
        self.assertEqual(len(question["left"]), 3)
        self.assertEqual(len(question["right"]), 5)
        self.assertEqual(question["answer"], {"0": 2, "1": 3, "2": 1})
        self.assertIn("$CM$ — діагональ", question["detailed_explanation"]["steps"][1])
        self.assertIn("1–В; 2–Г; 3–Б", question["detailed_explanation"]["answer"])
        self.assertIn("CKMD", question["illustration_alt"])
        self.assertIn("CM = 26 см", question["illustration_svg"])

        side = 40 / 4
        width = math.sqrt(26**2 - side**2)
        center_distance = (side + width - side) / 2
        self.assertEqual(side, 10)
        self.assertEqual(width, 24)
        self.assertEqual(center_distance, 12)
        self.assertEqual([question["right"][question["answer"][str(i)]] for i in range(3)], ["10 см", "24 см", "12 см"])


if __name__ == "__main__":
    unittest.main()
