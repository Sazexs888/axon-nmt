"""Synthetic diagnostic simulation invariants; no learner data is used."""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.simulate import (classify_run, learning_run, matched_bkt_calibration,
                              estimate_population_mastery_prior, prepare_content, probability_correct,
                              propagate_graph_states, rank_skill_ids, true_states, update)  # noqa: E402


class SimulationTests(unittest.TestCase):
    def setUp(self):
        self.content, self.skills, self.questions = prepare_content()
        self.config = json.loads((ROOT / "docs/sim/config.json").read_text(encoding="utf-8"))
        self.config["misconceptions"] = self.content["misconceptions"]

    def test_seeded_truth_and_diagnostic_run_are_deterministic(self):
        first = classify_run("information_gain", 17, self.skills, self.questions,
                             self.content["models"]["bkt"], self.config)
        second = classify_run("information_gain", 17, self.skills, self.questions,
                              self.content["models"]["bkt"], self.config)
        self.assertEqual(first, second)
        self.assertEqual(first["n_questions"], 15)
        truth_a = true_states(self.skills, __import__("random").Random(29), 0.1, 2)
        truth_b = true_states(self.skills, __import__("random").Random(29), 0.1, 2)
        self.assertEqual(truth_a, truth_b)

    def test_trivial_no_root_gap_case_has_defined_metrics(self):
        config = {**self.config, "root_gaps_min": 0, "root_gaps_max": 0,
                  "prior_mastery": 1.0, "prior_mastery_child": 1.0, "q_leak": 1.0}
        row = classify_run("topological", 31, self.skills, self.questions,
                           self.content["models"]["bkt"], config)
        self.assertEqual(row["precision_at_3"], 0)
        self.assertIsNone(row["recall_at_3"])
        self.assertEqual(row["questions_to_first_root_hit"], 16)

    def test_learning_run_without_forced_gaps_has_defined_recall(self):
        config = {**self.config, "root_gaps_min": 0, "root_gaps_max": 0}
        row = learning_run("bkt", 31, self.skills, self.questions,
                           self.content["models"]["bkt"], config, 0.6)
        self.assertIsNone(row["recall_at_3"])

    def test_misconception_channel_is_exercised_and_changes_skill_graph_run(self):
        params = self.content["models"]["bkt"]
        with_tags = learning_run("bkt_skill_graph", 0, self.skills, self.questions, params,
                                 self.config, 0.6, misconception_match=0.8)
        without_tags = learning_run("bkt_skill_graph", 0, self.skills, self.questions, params,
                                    self.config, 0.6, misconception_match=0.0)
        self.assertGreater(with_tags["misconception_updates"], 0)
        self.assertNotEqual(with_tags["brier"], without_tags["brier"])
        # Root ranking can stay unchanged for a single seeded learner even
        # when misconception updates alter the probabilistic calibration.
        self.assertGreater(with_tags["misconception_updates"], without_tags["misconception_updates"])

    def test_oracle_detects_root_gaps_before_random_in_seeded_sanity_sample(self):
        params = self.content["models"]["bkt"]
        oracle = [classify_run("oracle", seed, self.skills, self.questions, params, self.config)
                  for seed in range(30)]
        random_rows = [classify_run("random", seed, self.skills, self.questions, params, self.config)
                       for seed in range(30)]
        self.assertLess(sum(row["questions_to_first_root_hit"] for row in oracle),
                        sum(row["questions_to_first_root_hit"] for row in random_rows))
        self.assertGreater(sum(row["precision_at_3"] for row in oracle),
                           sum(row["precision_at_3"] for row in random_rows))
        self.assertGreater(sum(row["recall_at_3"] for row in oracle),
                           sum(row["recall_at_3"] for row in random_rows))
        self.assertEqual(sum(row["questions_to_first_root_probe"] for row in oracle), len(oracle))

    def test_nonprobabilistic_variants_have_no_probability_metrics(self):
        params = self.content["models"]["bkt"]
        for variant in ("fixed", "random", "recent"):
            row = learning_run(variant, 23, self.skills, self.questions, params, self.config, 0.6)
            self.assertIsNone(row["brier"])
            self.assertIsNone(row["auc_roc"])
        bkt = learning_run("bkt", 23, self.skills, self.questions, params, self.config, 0.6)
        self.assertIsNotNone(bkt["brier"])
        self.assertIsNotNone(bkt["constant_base_rate_brier"])

    def test_learning_primary_metrics_cover_all_steps_and_root_truth(self):
        params = self.content["models"]["bkt"]
        row = learning_run("bkt_graph", 123, self.skills, self.questions, params,
                           self.config, 0.6)
        self.assertGreaterEqual(row["root_precision_at_3_mean"], 0)
        self.assertLessEqual(row["root_precision_at_3_mean"], 1)
        self.assertEqual(set(row["mastery_by_tasks"]), {0, 5, 10, 15, 20, 25, 30})
        self.assertGreaterEqual(row["mastery_by_tasks"][15], 0)
        self.assertLessEqual(row["mastery_by_tasks"][30], 1)
        self.assertGreaterEqual(row["tasks_to_first_root_mastery"], 0)
        self.assertLessEqual(row["tasks_to_first_root_mastery"], 31)

    def test_root_mastery_time_is_censored_when_learning_is_zero(self):
        graph = [{"id": "root", "requires": []}]
        questions = [{"id": "q", "skills": ["root"]}]
        config = {**self.config, "learning_tasks": 4, "learning_checkpoints": [0, 2, 4],
                  "root_gaps_min": 1, "root_gaps_max": 1, "prior_mastery": 1.0,
                  "prior_mastery_child": 1.0, "q_leak": 0.0, "misconceptions": []}
        params = {"p_init": 0.5, "slip": 0.1, "guess": 0.2, "learn": 0.0}
        row = learning_run("bkt", 7, graph, questions, params, config, 1.0)
        self.assertEqual(row["tasks_to_first_root_mastery"], 5)
        self.assertEqual(row["mastery_by_tasks"][0], 0.0)
        self.assertEqual(row["mastery_by_tasks"][4], 0.0)

    def test_graph_information_gain_propagates_parent_uncertainty(self):
        own = {row["id"]: 0.5 for row in self.skills}
        original = own.copy()
        effective = propagate_graph_states(self.skills, own, 0.1)
        self.assertLess(effective["math.skill.linear_division"], own["math.skill.linear_division"])
        self.assertEqual(own, original, "derived graph probabilities must not mutate own BKT states")
        self.assertEqual(effective, propagate_graph_states(self.skills, own, 0.1))

    def test_graph_probabilities_do_not_collapse_after_repeated_root_answers(self):
        graph = [{"id": "root", "requires": []}, {"id": "child", "requires": ["root"]}]
        own = {"root": 0.5, "child": 0.8}
        params = {"slip": 0.1, "guess": 0.2, "learn": 0.16}
        for _ in range(50):
            own["root"] = update(own["root"], True, params)
            effective = propagate_graph_states(graph, own, 0.1)
        self.assertGreater(effective["child"], 0.5)
        self.assertEqual(own["child"], 0.8)

    def test_graph_information_gain_can_recommend_root_gap_on_toy_graph(self):
        graph = [{"id": "root", "requires": []}, {"id": "child", "requires": ["root"]}]
        questions = [{"id": "q-root", "skills": ["root"]}, {"id": "q-child", "skills": ["child"]}]
        config = {**self.config, "diagnostic_max_questions": 1, "root_gaps_min": 1,
                  "root_gaps_max": 1, "prior_mastery": 1.0, "prior_mastery_child": 1.0,
                  "q_leak": 0.0, "misconceptions": []}
        params = {"p_init": 0.6, "slip": 0.1, "guess": 0.2, "learn": 0.16}
        row = classify_run("information_gain_graph", 42, graph, questions, params, config)
        self.assertGreater(row["precision_at_3"], 0)
        self.assertEqual(row["questions_to_first_root_probe"], 1)

    def test_graph_information_gain_selects_with_effective_state_but_ranks_with_own_state(self):
        config = {**self.config, "diagnostic_max_questions": 8,
                  "root_gaps_min": 1, "root_gaps_max": 2,
                  "graph_ranking": {"selection_state": "p_eff", "top_k_ranking_state": "p_own",
                                    "use_own_state_for_top_k": True}}
        params = self.content["models"]["bkt"]
        default = classify_run("information_gain_graph", 808, self.skills, self.questions, params, config)
        own = classify_run("information_gain_graph", 808, self.skills, self.questions, params, config,
                           rank_graph_own_state=True)
        propagated = classify_run("information_gain_graph", 808, self.skills, self.questions, params, config,
                                  rank_graph_own_state=False)
        self.assertEqual(default, own)
        self.assertEqual(default["questions_to_first_root_probe"], propagated["questions_to_first_root_probe"])
        graph = [{"id": "root", "requires": []}, {"id": "child", "requires": ["root"]},
                 {"id": "other-a", "requires": []}, {"id": "other-b", "requires": []}]
        own_states = {"root": 0.55, "child": 0.9, "other-a": 0.4, "other-b": 0.45}
        effective = propagate_graph_states(graph, own_states, 0.1)
        self.assertNotEqual(rank_skill_ids(own_states, {"root"}), rank_skill_ids(effective, {"root"}))

    def test_truth_uses_configured_mastery_priors_and_empirical_prior_is_reproducible(self):
        graph = [{"id": "root", "requires": []}, {"id": "child", "requires": ["root"]}]
        fully_known = {**self.config, "prior_mastery_seed": 99, "mastery_prior_sample": 100,
                       "root_gaps_min": 0, "root_gaps_max": 0, "prior_mastery": 1.0,
                       "prior_mastery_child": 1.0, "q_leak": 0.0}
        self.assertEqual(estimate_population_mastery_prior(graph, fully_known), 1.0)

    def test_probability_for_multi_skill_item_matches_documented_product(self):
        params = {"slip": 0.1, "guess": 0.2}
        actual = probability_correct(["a", "b"], {"a": True, "b": False}, params)
        self.assertAlmostEqual(actual, 0.9 * 0.2)

    def test_true_parameter_bkt_beats_base_rate_on_matched_process(self):
        # A held-out single-skill process uses exactly the BKT response and
        # transition model; it guards forecast/update timing and 0/1 labels.
        params = self.content["models"]["bkt"]
        brier, base_rate_brier = matched_bkt_calibration(14, 10000, 20, params)
        self.assertLessEqual(brier, base_rate_brier)


if __name__ == "__main__":
    unittest.main()
