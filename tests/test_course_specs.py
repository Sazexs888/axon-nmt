"""Task 66, stage 4: lessons written from data/course_specs/*.py must match their built JSON.

The builder (scripts/build_course_lessons.py) enforces the AGENTS.md lesson standard: 6–10 theory sections,
three worked examples, 5–8 mini-test questions with a balanced, non-periodic key order, one explanation per
wrong option, and no key that clearly stands out as the longest. Editing a built JSON by hand would bypass
those checks, so the built files must equal a fresh build.
"""
from __future__ import annotations

import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class CourseSpecTests(unittest.TestCase):
    def test_built_lessons_match_specs(self):
        specs = sorted(str(p) for p in (ROOT / "data" / "course_specs").glob("*.py"))
        self.assertTrue(specs, "no lesson specs found")
        result = subprocess.run([sys.executable, "scripts/build_course_lessons.py", "--check", *specs], cwd=ROOT,
                                capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
