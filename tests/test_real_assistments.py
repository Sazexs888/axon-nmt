"""Unit checks for the real-data study (scripts/research_real_assistments.py) on a tiny hand-made dataset."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import research_real_assistments as study  # noqa: E402


def learner(prereq: list[int], dependent: list[int], dependent_first: bool = False) -> list[tuple[int, str, int]]:
    a = [("A", c) for c in prereq]
    b = [("B", c) for c in dependent]
    ordered = b + a if dependent_first else a + b
    return [(i, skill, c) for i, (skill, c) in enumerate(ordered)]


class PairDeltaTests(unittest.TestCase):
    def test_delta_compares_strong_and_weak_prerequisite_groups(self):
        users = {f"s{i}": learner([1, 1, 1], [1, 1, 0]) for i in range(30)}        # strong in A: B accuracy 2/3
        users |= {f"w{i}": learner([0, 0, 1], [0, 0, 1]) for i in range(30)}      # weak in A (1/3 < 0.6): B accuracy 1/3
        result = study.pair_delta(users, "A", "B")
        self.assertAlmostEqual(result["delta"], 1 / 3)
        self.assertEqual((result["n_strong"], result["n_weak"]), (30, 30))

    def test_prerequisite_answers_after_first_dependent_attempt_do_not_count(self):
        users = {f"s{i}": learner([1, 1, 1], [1, 1, 1], dependent_first=True) for i in range(40)}
        users |= {f"w{i}": learner([0, 0, 0], [0, 0, 0]) for i in range(40)}
        self.assertIsNone(study.pair_delta(users, "A", "B"))  # strong group is empty → not enough learners

    def test_small_groups_are_rejected(self):
        users = {f"s{i}": learner([1, 1, 1], [1, 1, 1]) for i in range(29)}
        users |= {f"w{i}": learner([0, 0, 0], [0, 0, 0]) for i in range(30)}
        self.assertIsNone(study.pair_delta(users, "A", "B"))

    def test_edges_are_the_preregistered_ones(self):
        # PROTOCOL.md fixes seven pairs before any analysis; adding pairs afterwards would be p-hacking.
        self.assertEqual(len(study.EDGES), 7)
        protocol = (ROOT / "docs/research/real-assistments/PROTOCOL.md").read_text(encoding="utf-8")
        for _, prereq, dependent in study.EDGES:
            self.assertIn(f"| {prereq} | {dependent} |", protocol)


if __name__ == "__main__":
    unittest.main()
