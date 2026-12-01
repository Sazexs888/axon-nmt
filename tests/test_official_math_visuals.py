import json
import re
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class OfficialMathVisualTests(unittest.TestCase):
    def test_nmt26_parabola_sketches_match_their_descriptions(self):
        bank = json.loads((ROOT / "data/official/math/nmt-2026-demo.json").read_text(encoding="utf-8"))
        question = next(row for row in bank["questions"] if row["id"] == "official-nmt26-math-06")
        self.assertEqual(question["answer"], 4)
        self.assertEqual(len(question["choice_svg"]), 5)
        sketches = question["choice_svg"]
        # Changed by claude-agent 2026-11-18: the old check compared the Bézier
        # *control* point with the axis, so sketch A (control y=70) was really
        # drawn with its vertex above the axis and three sketches looked like
        # correct answers.  The sketches now sit on a grid with shifted axes, so
        # the test computes the true vertex ((endpoint + control) / 2) and
        # compares it with the drawn x-axis, which is a stricter check.
        shapes = []
        for svg in sketches:
            curve = re.search(r'<path d="M12 (-?\d+) Q60 (-?\d+) 108 (-?\d+)"', svg)
            axis = re.search(r'<path d="M0 (\d+)H120M\d+ 110V0"', svg)
            self.assertIsNotNone(curve, svg)
            self.assertIsNotNone(axis, svg)
            left_y, control_y, right_y = map(int, curve.groups())
            self.assertEqual(left_y, right_y)
            vertex_y = (left_y + control_y) / 2
            opens_up = left_y < vertex_y  # smaller screen y is higher
            shapes.append((opens_up, vertex_y, int(axis.group(1))))
        # A opens upward and touches the x-axis.
        self.assertTrue(shapes[0][0])
        self.assertEqual(shapes[0][1], shapes[0][2])
        # D opens upward with its vertex strictly above the x-axis.
        self.assertTrue(shapes[4][0])
        self.assertLess(shapes[4][1], shapes[4][2])
        # Every distractor takes a non-positive value somewhere.
        for opens_up, vertex_y, axis_y in shapes[:4]:
            self.assertTrue((not opens_up) or vertex_y >= axis_y)
        self.assertIn("дотикається до осі x", sketches[0])
        self.assertIn("вершина над віссю x", sketches[4])

if __name__ == "__main__":
    unittest.main()
