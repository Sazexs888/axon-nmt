import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from review_status import assert_draft_or_teacher_reviewed  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]


class Zno2019AddedItemsTests(unittest.TestCase):
    def test_selected_2019_items_match_pdf_keys_and_pages(self):
        path = ROOT / "data/official/math/zno-2019-math-main.json"
        bank = json.loads(path.read_text(encoding="utf-8"))
        additions = {q["original_number"]: q for q in bank["questions"] if q["id"].endswith("-add")}
        self.assertEqual(set(additions), {13, 15, 16, 17, 18, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30})
        self.assertEqual({n: additions[n]["transcription"]["pdf_page"] for n in additions},
                         {13: 6, 15: 6, 16: 7, 17: 7, 18: 7, 21: 9, 22: 10, 23: 10,
                          24: 11, 25: 12, 26: 13, 27: 14, 28: 14, 29: 15, 30: 16})
        self.assertEqual({n: additions[n]["answer"] for n in (13, 15, 16, 17, 18)},
                         {13: 2, 15: 4, 16: 3, 17: 0, 18: 3})
        self.assertEqual(additions[21]["answer"], {"0": 3, "1": 2, "2": 4, "3": 0})
        self.assertEqual(additions[22]["answer"], {"0": 1, "1": 4, "2": 3, "3": 0})
        self.assertEqual(additions[23]["answer"], {"0": 1, "1": 0, "2": 3, "3": 2})
        self.assertEqual(additions[24]["answer"], {"0": 2, "1": 1, "2": 4, "3": 0})
        self.assertEqual({n: additions[n]["answer"] for n in (25, 26, 27, 28, 29, 30)},
                         {25: "210", 26: "10", 27: "-8", 28: "72", 29: "144", 30: "19"})
        # Офіційні завдання: draft або reviewed іменованим учителем (import_official_review.py).
        for q in additions.values():
            assert_draft_or_teacher_reviewed(self, q)
        self.assertTrue(all(q["verified"] in {"computed", "key_only"} for q in additions.values()))


if __name__ == "__main__":
    unittest.main()
