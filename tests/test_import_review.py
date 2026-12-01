import csv
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.import_review import apply_review  # noqa: E402


class TemplateReviewImportTests(unittest.TestCase):
    def test_human_decisions_apply_to_template_and_regenerated_items(self):
        with tempfile.TemporaryDirectory() as folder:
            temp = Path(folder)
            templates = temp / "templates.json"
            shutil.copy2(ROOT / "data/templates/math_templates.json", templates)
            bank = temp / "math_items.json"
            fixes = temp / "REVIEW_FIXES.md"
            doc = json.loads(templates.read_text(encoding="utf-8"))
            review = temp / "teacher.csv"
            with review.open("w", encoding="utf-8", newline="") as stream:
                writer = csv.DictWriter(stream, fieldnames=["template_id", "verdict", "comment"])
                writer.writeheader()
                for index, template in enumerate(doc["templates"]):
                    writer.writerow({"template_id": template["id"], "verdict": "ok" if index == 0 else "fix",
                                     "comment": "Перевірити формулювання" if index else ""})
            approved, needs_fix = apply_review(review, "І.М.", "2026-11-06", template_path=templates,
                                               bank_path=bank, fixes_path=fixes)
            self.assertEqual((approved, needs_fix), (1, len(doc["templates"]) - 1))
            after = json.loads(templates.read_text(encoding="utf-8"))
            self.assertEqual(after["templates"][0]["status"], "reviewed")
            self.assertEqual(after["templates"][0]["reviewed_by"], "І.М.")
            generated = json.loads(bank.read_text(encoding="utf-8"))
            first_template_items = [q for q in generated["questions"] if q["template_id"] == after["templates"][0]["id"]]
            other_template_items = [q for q in generated["questions"] if q["template_id"] == after["templates"][1]["id"]]
            self.assertTrue(all(q["status"] == "reviewed" and q["reviewed_at"] == "2026-11-06" for q in first_template_items))
            self.assertTrue(all(q["status"] == "draft" for q in other_template_items))
            self.assertIn("Перевірити формулювання", fixes.read_text(encoding="utf-8"))

    def test_future_date_and_missing_template_decisions_are_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "template.json"
            shutil.copy2(ROOT / "data/templates/math_templates.json", path)
            review = Path(folder) / "review.csv"
            review.write_text("template_id,verdict,comment\ntpl.math.linear.ax_b_c,ok,\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "майбутньому"):
                apply_review(review, "Рецензент", "2099-01-01", template_path=path, bank_path=Path(folder)/"bank.json")
            with self.assertRaisesRegex(ValueError, "всіх шаблонів"):
                apply_review(review, "Рецензент", "2026-11-06", template_path=path, bank_path=Path(folder)/"bank.json")


if __name__ == "__main__":
    unittest.main()
