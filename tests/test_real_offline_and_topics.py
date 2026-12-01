"""Automated integrity and reproducibility checks for R2-ext, R3 offline recs, and topic-level root_frontier."""
from __future__ import annotations

import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class TestRealOfflineAndTopics(unittest.TestCase):
    def test_r2_extended_artifact_integrity(self) -> None:
        path = ROOT / "docs/research/real-assistments/results_r2_extended.json"
        self.assertTrue(path.is_file(), "results_r2_extended.json must exist")
        data = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(data["protocol"], "docs/research/real-assistments/PROTOCOL_R2_EXT.md")
        self.assertEqual(
            data["input_csv_sha256"],
            "162ef8d2d28bcbfea6591a282994062bd8d5eaa00636544292a0d268dca6e5da",
        )
        summary = data["summary"]
        self.assertEqual(summary["n_prereg_edges_total"], 20)
        self.assertEqual(summary["n_prereg_edges_eligible"], 6)
        self.assertEqual(summary["n_significant_holm_005"], 6)
        self.assertEqual(summary["n_above_placebo_median"], 5)
        self.assertEqual(summary["placebo_n_pairs"], 42)
        eligible = [e for e in data["edges"] if e["eligible"]]
        self.assertEqual(len(eligible), 6)
        for e in eligible:
            self.assertGreaterEqual(e["n_mastered"], 30)
            self.assertGreaterEqual(e["n_unmastered"], 30)
            self.assertLessEqual(e["ci95"][0], e["delta"])
            self.assertLessEqual(e["delta"], e["ci95"][1])
            self.assertGreaterEqual(e["p_holm"], 0.0)
            self.assertLessEqual(e["p_holm"], 1.0)

    def test_r3_real_offline_artifact_integrity(self) -> None:
        path = ROOT / "docs/research/real-offline/results.json"
        self.assertTrue(path.is_file(), "real-offline/results.json must exist")
        data = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(data["protocol"], "docs/research/real-offline/PROTOCOL.md")
        self.assertEqual(data["dag"]["n_nodes"], 24)
        self.assertEqual(data["dag"]["n_edges"], 20)
        primary = data["task_a_prospective_axon_params"]
        self.assertEqual(primary["n_eligible_students"], 709)
        self.assertEqual(primary["n_students_with_unseen_weak_gap"], 601)
        self.assertTrue(primary["hypotheses"]["O1_bkt_gt_random_auc"])
        self.assertTrue(primary["hypotheses"]["O1_bkt_skill_graph_gt_random_auc"])
        self.assertFalse(primary["hypotheses"]["O2_bkt_skill_graph_gt_bkt_unseen_hit3"])
        em = data["task_a_prospective_em_global_params"]
        self.assertIsNotNone(em)
        self.assertEqual(em["params"]["p_init"], 0.8)
        self.assertGreater(
            em["results"]["summary"]["root_frontier"]["auc"]["mean"],
            primary["summary"]["root_frontier"]["auc"]["mean"],
        )
        rem = data["task_b_behavioral_replay"]["prerequisite_remediation_episodes"]
        self.assertEqual(rem["n_with_prereq_between"], 804)
        self.assertEqual(rem["n_without_prereq_between"], 1539)
        self.assertGreater(
            rem["mean_return_acc_with_prereq"]["mean"],
            rem["mean_return_acc_without_prereq"]["mean"],
        )

    def test_topic_level_root_frontier_artifact_integrity(self) -> None:
        path = ROOT / "docs/research/root-frontier/results_topics.json"
        self.assertTrue(path.is_file(), "results_topics.json must exist")
        data = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(data["protocol"], "docs/research/root-frontier/TOPIC_PREREG.md")
        self.assertEqual(data["dev_seeds"], [101, 110])
        self.assertEqual(data["test_seeds"], [401, 420])
        self.assertEqual(data["topic_graph"]["n_active_topics"], 15)
        self.assertEqual(data["topic_graph"]["n_topic_edges"], 13)
        self.assertTrue(data["hypotheses"]["T1_app_deployed_gt_bkt_graph_root_only"])
        self.assertTrue(data["hypotheses"]["T2_app_deployed_gt_fixed_gaps_anywhere"])
        root_s = data["scenarios"]["root_only"]["summary"]
        self.assertGreater(
            root_s["rf_topic_app_deployed"]["mastery_30"]["mean"],
            root_s["bkt_graph"]["mastery_30"]["mean"],
        )
        any_s = data["scenarios"]["gaps_anywhere"]["summary"]
        self.assertGreater(
            any_s["rf_topic_app_deployed"]["mastery_30"]["mean"],
            2.0 * any_s["fixed"]["mastery_30"]["mean"],
        )

    def test_new_figures_and_poster_exist(self) -> None:
        for name in ("fig_2_1.svg", "fig_3_1.svg", "fig_3_2.svg", "fig_d_1.svg", "fig_d_2.svg"):
            p = ROOT / "docs/man/figures" / name
            self.assertTrue(p.is_file() and "<svg" in p.read_text(encoding="utf-8"), name)
        poster = ROOT / "docs/man/poster/AXON_poster_A0.pdf"
        self.assertTrue(poster.is_file() and poster.stat().st_size > 10000)


if __name__ == "__main__":
    unittest.main()
