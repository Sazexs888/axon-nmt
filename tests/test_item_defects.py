"""Regression tests for the systematic defect pass over the learner-visible banks (task 67).

* every heuristic flag of scripts/find_item_defects.py is either fixed or carries a hand-review decision;
* the hand-review decisions have real reasons;
* all fixes from data/qa/item_fixes_67*.json are applied (scripts/apply_item_fixes.py --check);
* the heuristics still catch the concrete defects that were fixed (so a regression of the rule is visible).
"""
from __future__ import annotations

import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import find_item_defects as fd  # noqa: E402


class ItemDefectTests(unittest.TestCase):
    def test_no_unreviewed_flags(self):
        rows = fd.unreviewed(fd.scan())
        self.assertEqual([], [f"{r['rule']} {r['id']}: {r['detail'][:80]}" for r in rows])

    def test_review_decisions_have_reasons(self):
        items = json.loads(fd.REVIEWED.read_text(encoding="utf-8"))["items"]
        for qid, entry in items.items():
            for rule in entry["rules"]:
                self.assertIn(rule, fd.RULES, qid)
                self.assertGreaterEqual(len(entry["reason"].get(rule, "")), 40, f"{qid}/{rule}")

    def test_fixes_applied(self):
        result = subprocess.run([sys.executable, str(ROOT / "scripts/apply_item_fixes.py"), "--check"],
                                capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)

    def test_rules_catch_known_defects(self):
        cases = [
            ("remark", {"prompt": "Подовження НЕ відбувається у слові", "choices": ["ніччю", "сіллю (як? ні — у «сіллю» є! Візьмемо слово…)"], "answer": 1}),
            ("remark", {"prompt": "Помилку допущено в реченні", "choices": ["Ми поїдемо на Одещину — правильно (на Одещину)! А помилка: …", "x"], "answer": 0}),
            ("count-reveal", {"prompt": "Кількість основ у реченні становить", "choices": ["чотири", "три (складносурядне речення з трьома частинами)"], "answer": 1}),
            ("dup-choice", {"prompt": "?", "choices": ["сіллю", "сіллю", "тінню"], "answer": 2}),
            ("wo-template", {"prompt": "gap", "choices": ["*a", "b"], "answer": 0, "explanation": {"wrong_options": ["„b“ — означає «бе»."]}}),
            ("match-overlap", {"type": "matching", "left": ["а", "б"], "right": ["жодної літери (спрощення)", "жодної літери (спрощення д)"], "answer": [0, 1]}),
        ]
        for rule, question in cases:
            subject = "ukrainian"
            self.assertIn(rule, [flag for flag, _ in fd.check(subject, question)], question)

    def test_capitalisation_pairs_are_not_duplicates(self):
        question = {"prompt": "Велику літеру треба писати", "choices": ["Чорне море", "чорне море"], "answer": 0}
        self.assertNotIn("dup-choice", [flag for flag, _ in fd.check("ukrainian", question)])


if __name__ == "__main__":
    unittest.main()
