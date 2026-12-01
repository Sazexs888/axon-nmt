"""Checks for the graph-sensitivity study (MAN paper §3.3) and the simulator constants it overrides."""
from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import simulate as sim  # noqa: E402
import research_graph_sensitivity as study  # noqa: E402


class GraphSensitivityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.config = json.loads((ROOT / "docs/sim/config.json").read_text(encoding="utf-8"))
        content, cls.skills, cls.questions = sim.prepare_content()
        cls.params = dict(content["models"]["bkt"], p_init=cls.config["baseline_p_init"])
        cls.config["misconceptions"] = content.get("misconceptions", [])

    def tearDown(self):
        sim.GRAPH_DECAY, sim.GRAPH_WEIGHT, sim.MISCONCEPTION_TRUTHFUL = 0.68, 0.25, False

    def run_learner(self, variant: str, learner: int) -> dict:
        return sim.learning_run(variant, 1000003 + learner * 97, self.skills, self.questions, self.params, self.config,
                                0.6, 0.0, 0.0, 0.8, 0.0)

    def test_defaults_are_protocol_v31_values(self):
        # Protocol v3.1 results were produced with these literals; changing them silently would change v3.1.
        self.assertEqual((sim.GRAPH_DECAY, sim.GRAPH_WEIGHT, sim.TOPIC_STATE_WEIGHT, sim.MISCONCEPTION_TRUTHFUL),
                         (0.68, 0.25, 0.75, False))
        self.assertEqual(study.DEFAULT, {"decay": 0.68, "weight": 0.25, "misconceptions": "random"})

    def test_zero_graph_weight_is_exactly_the_bkt_strategy(self):
        sim.GRAPH_WEIGHT = 0.0
        for learner in range(5):
            self.assertEqual(self.run_learner("bkt_skill_graph", learner), self.run_learner("bkt", learner))

    def test_truthful_tags_only_change_runs_with_misconceptions(self):
        baseline = [self.run_learner("bkt_skill_graph", learner) for learner in range(5)]
        sim.MISCONCEPTION_TRUTHFUL = True
        truthful = [self.run_learner("bkt_skill_graph", learner) for learner in range(5)]
        for a, b in zip(baseline, truthful):
            if a["misconception_updates"] == 0:
                self.assertEqual(a, b)

    def test_settings_vary_one_factor_at_a_time(self):
        for row in study.settings():
            changed = [k for k in ("decay", "weight", "misconceptions") if row[k] != study.DEFAULT[k]]
            self.assertLessEqual(len(changed), 1, row)


if __name__ == "__main__":
    unittest.main()
