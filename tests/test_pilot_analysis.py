import json
import random
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.app.content import load_content  # noqa: E402
from backend.app.recommenders import bkt_update  # noqa: E402
from scripts.analyze_pilot import analyze_misconceptions, analyze_prerequisite_edges  # noqa: E402
from scripts.evaluate_recommenders import compare_fitted_bkt, fit_bkt_parameters, read_pilot_json  # noqa: E402


class PilotAnalysisTests(unittest.TestCase):
    def test_invalid_correct_value_is_not_silently_counted_as_wrong(self):
        payload = {"format": "vektor-pilot", "version": 1, "participantId": "P01",
                   "attempts": [{"timestamp_utc": "2026-11-23T00:00:00Z", "correct": None,
                                 "subject_id": "math", "topic_id": "math.topic"}]}
        with tempfile.TemporaryDirectory(dir=ROOT / "tmp") as folder:
            path = Path(folder) / "vektor-pilot-P01.json"
            path.write_text(json.dumps(payload), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "очікується true/false"):
                read_pilot_json(path)

    def test_parameter_fit_recovers_matched_synthetic_bkt_process(self):
        truth = {"p_init": 0.4, "slip": 0.1, "guess": 0.2, "learn": 0.15}
        content = load_content()
        base = content["models"]["bkt"]
        rng = random.Random(41)
        rows = []
        for user in range(150):
            mastered = rng.random() < truth["p_init"]
            state = truth["p_init"]
            for attempt in range(20):
                correct = rng.random() < (1 - truth["slip"] if mastered else truth["guess"])
                rows.append({"participant_id": f"u{user}", "topic": "math.topic", "timestamp": attempt,
                             "id": f"{user}-{attempt}", "correct": correct})
                state = bkt_update(state, correct, truth)
                if not mastered and rng.random() < truth["learn"]:
                    mastered = True
        fitted = fit_bkt_parameters(rows, base)
        self.assertEqual(fitted["status"], "fitted")
        for name, value in truth.items():
            self.assertLessEqual(abs(fitted["parameters"][name] - value), 0.1, name)

    def test_parameter_fit_reports_insufficient_data(self):
        content = load_content()
        result = fit_bkt_parameters([{"participant_id": "u1", "topic": "t", "timestamp": 0,
                                      "id": "a", "correct": True}], content["models"]["bkt"])
        self.assertEqual(result["status"], "insufficient_data")
        self.assertIsNone(result["parameters"])

    def test_parameter_comparison_uses_explicit_insufficient_status(self):
        content = load_content()
        topic = content["subjects"][0]["topics"][0]["id"]
        rows = [{"id": str(i), "participant_id": f"u{i//10}", "subject": "math", "topic": topic,
                 "mode": "learn", "timestamp": i, "correct": bool(i % 2)} for i in range(40)]
        result = compare_fitted_bkt(rows, content, min_attempts=300)
        self.assertEqual(result["fitted_parameters_by_subject"]["math"]["status"], "insufficient_data")

    def test_fewer_than_five_participants_has_no_pairwise_improvement_estimate(self):
        content = load_content()
        topic = content["subjects"][0]["topics"][0]["id"]
        rows = [{"id": f"{user}-{attempt}", "participant_id": f"u{user}", "subject": "math",
                 "topic": topic, "skills": ["synthetic-skill"], "mode": "learn",
                 "timestamp": attempt, "correct": bool((user + attempt) % 2)}
                for user in range(4) for attempt in range(10)]
        result = compare_fitted_bkt(rows, content, seed=2, min_attempts=300)
        self.assertEqual(result["data_sufficiency"]["status"], "insufficient_data")
        self.assertEqual(result["data_sufficiency"]["participants_with_test_attempts"], 4)
        self.assertTrue(all(row["brier"] is None for row in result["pairwise_differences"].values()))

    def test_misconception_repetition_is_compared_to_random_distractors(self):
        content = load_content()
        question = next(q for s in content["subjects"] for q in s["questions"]
                        if q.get("choice_misconceptions") and any(q["choice_misconceptions"]))
        tag = next(tag for tag in question["choice_misconceptions"] if tag)
        rows = [{"participant_id": "P01", "question": question["id"], "correct": False,
                 "misconception_id": tag} for _ in range(3)]
        summary = analyze_misconceptions(rows, content, seed=3, repeats=25)
        self.assertEqual(summary["tagged_wrong_attempts"], 3)
        self.assertEqual(summary["repeat_attempts_same_participant_misconception"], 3)
        self.assertEqual(summary["randomization_replicates"], 25)
        self.assertIsNotNone(summary["random_distractor_repeat_attempts_mean"])

    def test_true_prerequisite_edge_is_supported_more_than_independent_false_edge(self):
        content = load_content()
        content["subjects"] = [{"id": "math", "topics": [
            {"id": "parent", "requires": []}, {"id": "child", "requires": ["parent", "decoy"]},
            {"id": "decoy", "requires": []}]}]
        rng = random.Random(7)
        rows = []
        for user in range(60):
            parent_mastered = user < 30
            decoy_mastered = (user % 4) < 2
            timestamp = 0
            for topic, mastered, n in (("parent", parent_mastered, 10), ("decoy", decoy_mastered, 10)):
                for _ in range(n):
                    rows.append({"id": f"{user}-{timestamp}", "participant_id": f"u{user}", "topic": topic,
                                 "timestamp": timestamp, "correct": mastered})
                    timestamp += 1
            for _ in range(5):
                correct = rng.random() < (0.9 if parent_mastered else 0.2)
                rows.append({"id": f"{user}-{timestamp}", "participant_id": f"u{user}", "topic": "child",
                             "timestamp": timestamp, "correct": correct})
                timestamp += 1
        results = analyze_prerequisite_edges(rows, content, seed=7, bootstrap_iterations=300)
        by_edge = {(row["prerequisite"], row["dependent"]): row for row in results}
        self.assertEqual(by_edge[("parent", "child")]["status"], "підтверджується даними")
        self.assertNotEqual(by_edge[("decoy", "child")]["status"], "підтверджується даними")


if __name__ == "__main__":
    unittest.main()
