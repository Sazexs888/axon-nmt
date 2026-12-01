import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.item_difficulty import item_params_from_pvalue
from scripts.simulate_item_difficulty import _official_parameter_proposals


class ItemDifficultyTests(unittest.TestCase):
    def test_higher_pvalue_maps_to_higher_guess_and_lower_slip(self):
        easy = item_params_from_pvalue(.8, .6)
        hard = item_params_from_pvalue(.4, .6)
        self.assertGreater(easy["guess"], hard["guess"])
        self.assertLess(easy["slip"], hard["slip"])
        self.assertLess(easy["relative_difficulty"], hard["relative_difficulty"])

    def test_center_item_keeps_baseline_parameters(self):
        params = item_params_from_pvalue(.6, .6)
        self.assertAlmostEqual(params["guess"], .2)
        self.assertAlmostEqual(params["slip"], .1)
        self.assertAlmostEqual(params["relative_difficulty"], 0)

    def test_invalid_pvalue_is_rejected(self):
        with self.assertRaises(ValueError):
            item_params_from_pvalue(1.0, .5)

    def test_official_values_are_exports_only_not_evaluation_rows(self):
        proposals = _official_parameter_proposals()
        self.assertEqual(len(proposals), 22)
        self.assertTrue(all(row["used_in_synthetic_evaluation"] is False for row in proposals))
        easy = next(row for row in proposals if row["p_correct_percent"] == 84.9)
        hard = next(row for row in proposals if row["p_correct_percent"] == 20.3)
        self.assertGreater(easy["guess_i"], hard["guess_i"])
        self.assertLess(easy["slip_i"], hard["slip_i"])


if __name__ == "__main__":
    unittest.main()
