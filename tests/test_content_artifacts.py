"""Regression tests for defect classes found by the manual content sample (task 66, stage 1).

* Authoring remarks leaked into learner-visible text: «(замінимо на …)», «…? Ні — …», «у скрипті».
* Vocabulary gap items whose wrong-option explanations shared one long phrase (AGENTS.md §5).
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONTENT_DIRS = [ROOT / "data/generated", ROOT / "data/course", ROOT / "data/official"]
# «Ділення замінимо множенням…» is ordinary solution wording, so only the editing form «(замінимо на …» counts.
ARTIFACT = re.compile(r"\(замінимо|замінимо на «|\?\s+Ні\s+—|у скрипті")
# Reviewer notes are not shown to learners and may quote the removed artifact.
SERVICE_KEYS = ("note", "review")


def strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for key, item in value.items():
            if not any(part in key for part in SERVICE_KEYS):
                yield from strings(item)
    elif isinstance(value, list):
        for item in value:
            yield from strings(item)


def visible_records(payload):
    """Questions/lessons/entries the learner can see (hidden reference rows keep their audit notes)."""
    if isinstance(payload, dict):
        if payload.get("hidden") or payload.get("hidden_reason"):
            return
        yield payload
    elif isinstance(payload, list):
        for item in payload:
            yield from visible_records(item)


def shared_phrase(texts: list[str], words: int = 6) -> str | None:
    """Return a phrase of `words` words present in three or more texts, if any."""
    grams = []
    for text in texts:
        tokens = re.findall(r"\w+", text.lower())
        grams.append({" ".join(tokens[i:i + words]) for i in range(len(tokens) - words + 1)})
    for gram in set().union(*grams) if grams else ():
        if sum(gram in g for g in grams) >= 3:
            return gram
    return None


class ContentArtifactTests(unittest.TestCase):
    def test_no_authoring_remarks_in_visible_content(self):
        found = []
        for folder in CONTENT_DIRS:
            for path in folder.rglob("*.json"):
                payload = json.loads(path.read_text(encoding="utf-8"))
                records = payload.get("questions") or payload.get("lessons") or payload.get("entries") or payload \
                    if isinstance(payload, dict) else payload
                for record in visible_records(records):
                    for text in strings(record):
                        if ARTIFACT.search(text):
                            found.append(f"{path.relative_to(ROOT)}: {text[:90]}")
        self.assertEqual(found, [])

    def test_vocab_gap_items_have_distinct_wrong_option_explanations(self):
        bank = json.loads((ROOT / "data/generated/vektor1/english.json").read_text(encoding="utf-8"))
        for q in bank["questions"]:
            if not (q["id"].startswith("E5.vocab") and "complete the sentence" in q["prompt"]):
                continue
            with self.subTest(q["id"]):
                wrong = [c for i, c in enumerate(q["choices"]) if i != q["answer"]]
                texts = q["explanation"]["wrong_options"]
                self.assertEqual(len(texts), len(q["choices"]) - 1)
                for choice, text in zip(wrong, texts):
                    self.assertIn(f"„{choice}“", text)
                self.assertIsNone(shared_phrase(texts))

    def test_vocab_fix_script_is_applied(self):
        result = subprocess.run([sys.executable, "scripts/fix_vocab_gap_items.py", "--check"], cwd=ROOT,
                                capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
