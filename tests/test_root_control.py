"""Checks for the post-review control strategy `bkt_roots_only` (scripts/research_root_control.py)."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import simulate as sim  # noqa: E402
import research_root_control as control  # noqa: E402


class RootsOnlyTests(unittest.TestCase):
    def tearDown(self):
        sim.rank_skills = control.rf._original_rank

    def test_roots_come_first_and_are_ordered_by_weakness(self):
        control.install(0.0, 2.0)
        graph = [{"id": "a", "requires": []}, {"id": "b", "requires": []}, {"id": "c", "requires": ["a"]}]
        states = {"a": 0.9, "b": 0.2, "c": 0.01}
        ranked = sim.rank_skills("bkt_roots_only", graph, states, {}, {}, graph, ["a", "b", "c"], None, [])
        self.assertEqual(ranked, ["b", "a", "c"])  # c is weakest but not a root, so it comes after the roots

    def test_other_variants_are_untouched(self):
        control.install(0.0, 2.0)
        graph = [{"id": "a", "requires": []}, {"id": "b", "requires": ["a"]}]
        states = {"a": 0.3, "b": 0.1}
        self.assertEqual(sim.rank_skills("bkt", graph, states, {}, {}, graph, ["a", "b"], None, []),
                         control.rf._original_rank("bkt", graph, states, {}, {}, graph, ["a", "b"], None, []))


if __name__ == "__main__":
    unittest.main()
