"""Regression tests for the data-fitted BKT research module."""
import random
import unittest

from scripts.fit_bkt import fit_em, fit_hierarchy, project, _synthetic_sequences
from scripts.evaluate_recommenders import split_bkt_rows


class FitBktTests(unittest.TestCase):
    def test_constraints_and_monotone_likelihood(self):
        truth = {"p_init": .45, "learn": .28, "slip": .08, "guess": .16}
        result = fit_em(_synthetic_sequences(truth, 160, 20, 77), seed=4, starts=3)
        params = result["parameters"]
        self.assertLess(params["slip"], .3)
        self.assertLess(params["guess"], .3)
        self.assertLess(params["slip"] + params["guess"], 1)
        trajectory = result["ll_trajectory"]
        self.assertTrue(all(b + 1e-7 >= a for a, b in zip(trajectory, trajectory[1:])))

    def test_deterministic(self):
        truth = {"p_init": .5, "learn": .2, "slip": .1, "guess": .2}
        seq = _synthetic_sequences(truth, 80, 12, 12)
        a = fit_em(seq, seed=9, starts=3)
        b = fit_em(seq, seed=9, starts=3)
        self.assertEqual(a, b)

    def test_large_recovery_is_reasonable(self):
        truth = {"p_init": .5, "learn": .25, "slip": .1, "guess": .2}
        result = fit_em(_synthetic_sequences(truth, 700, 25, 33), seed=3, starts=5)
        self.assertLess(max(abs(result["parameters"][key] - truth[key]) for key in truth), .05)

    def test_projection(self):
        result = project({"p_init": -1, "learn": 3, "slip": .9, "guess": .9})
        self.assertLess(result["slip"], .3)
        self.assertLess(result["guess"], .3)
        self.assertLess(result["slip"] + result["guess"], 1)

    def test_held_out_ids_never_enter_training_rows(self):
        rows = [{"id": f"row-{index}", "participant_id": f"p{participant}",
                 "timestamp": index, "mode": "learn", "correct": bool(index % 2)}
                for participant in range(5) for index in range(10)]
        train, test_ids = split_bkt_rows(rows, .7)
        train_ids = {(row["participant_id"], row["id"]) for row in train}
        self.assertTrue(train_ids)
        self.assertTrue(test_ids)
        self.assertTrue(train_ids.isdisjoint(test_ids))
        self.assertEqual(train_ids | test_ids, {(row["participant_id"], row["id"]) for row in rows})

    def test_shrinkage_k_is_selected_inside_training_data(self):
        truth = {"p_init": .5, "learn": .25, "slip": .1, "guess": .2}
        rows = []
        for participant in range(10):
            sequence = _synthetic_sequences(truth, 1, 10, participant + 80)[0]
            for index, correct in enumerate(sequence):
                rows.append({"id": f"{participant}-{index}", "participant_id": str(participant),
                             "subject": "math", "topic": "linear", "skills": ["linear-skill"],
                             "correct": correct, "mode": "learn", "timestamp": index})
        fitted = fit_hierarchy(rows, {"p_init": .4, "learn": .15, "slip": .1, "guess": .2},
                               min_attempts=20, seed=3)
        validation = fitted["shrink_k_validation"]
        self.assertEqual(validation["method"], "chronological inner validation within outer train")
        self.assertEqual(validation["n"], 20)
        self.assertIn(fitted["shrink_k"], (10.0, 25.0, 50.0, 100.0))


if __name__ == "__main__":
    unittest.main()
