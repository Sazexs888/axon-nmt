import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.research_stats import average_ranks, bootstrap_spearman_ci, pvalue_level, spearman


class ResearchStatsTests(unittest.TestCase):
    def test_spearman_handles_monotone_order_and_ties(self):
        self.assertAlmostEqual(spearman([1, 2, 3, 4], [10, 20, 30, 40]), 1.0)
        self.assertAlmostEqual(spearman([1, 1, 3], [2, 2, 1]), -1.0)
        self.assertEqual(average_ranks([3, 1, 1]), [3.0, 1.5, 1.5])

    def test_bootstrap_is_seeded_and_reports_ordered_interval(self):
        first = bootstrap_spearman_ci([1, 2, 3, 4, 5], [2, 4, 1, 5, 3], iterations=1000)
        second = bootstrap_spearman_ci([1, 2, 3, 4, 5], [2, 4, 1, 5, 3], iterations=1000)
        self.assertEqual(first, second)
        self.assertLessEqual(first[0], first[1])

    def test_pvalue_thresholds(self):
        self.assertEqual(pvalue_level(70), "низький")
        self.assertEqual(pvalue_level(40), "середній")
        self.assertEqual(pvalue_level(39.99), "високий")


if __name__ == "__main__":
    unittest.main()
