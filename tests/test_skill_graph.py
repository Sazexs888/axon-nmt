import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.app.content import load_content, validate_content  # noqa: E402
from backend.app.recommenders import predict_skill_question, recommend, update_skill_states  # noqa: E402

FIXTURE = json.loads((ROOT / "tests/fixtures/skill_graph_synthetic.json").read_text(encoding="utf-8"))
PARAMS = load_content()["models"]["bkt"]


class SkillGraphTests(unittest.TestCase):
    def test_q_matrix_is_complete_and_every_skill_is_covered(self):
        content = load_content()
        self.assertEqual(validate_content(content), [])
        # The retired derivative direction-code template had one uncovered,
        # artificial skill node; the maintained catalog therefore has 47.
        self.assertEqual(len(content["math_skills"]), 47)
        math_questions = next(s for s in content["subjects"] if s["id"] == "math")["questions"]
        self.assertTrue(all(q.get("skills") or content["math_question_skills"].get(q["id"]) for q in math_questions))

    def test_official_trigonometry_tasks_use_the_trigonometry_skill_node(self):
        import json
        for filename, question_id in (("nmt-2023-demo.json", "official-nmt23-math-15"),
                                      ("nmt-2024-demo.json", "official-nmt24-math-14"),
                                      ("nmt-2026-demo.json", "official-nmt26-math-11")):
            bank = json.loads((ROOT / "data/official/math" / filename).read_text(encoding="utf-8"))
            question = next(row for row in bank["questions"] if row["id"] == question_id)
            self.assertEqual(question["topic"], "math.trigonometry")
            self.assertTrue(any(skill.startswith("math.skill.trig_") for skill in question["skills"]))

    def test_trigonometry_topic_has_a_draft_lesson_check_and_skill_coverage(self):
        content = load_content()
        math = next(subject for subject in content["subjects"] if subject["id"] == "math")
        topic = next(row for row in math["topics"] if row["id"] == "math.trigonometry")
        self.assertEqual(topic["status"], "draft")
        self.assertTrue(topic["lesson"]["summary"])
        self.assertEqual(topic["lesson"]["check_question"], "m400")
        question = next(row for row in math["questions"] if row["id"] == "m400")
        self.assertIn("lesson_check", question["purposes"])
        self.assertEqual(question["answer"], 0)
        self.assertEqual(len([row for row in math["questions"] if row["topic"] == topic["id"]]), 32)

    def test_validator_rejects_missing_skill_coverage_and_cycles(self):
        content = load_content()
        bad = json.loads(json.dumps(content))
        bad["math_skills"][0]["requires"] = [bad["math_skills"][1]["id"]]
        bad["math_skills"][1]["requires"] = [bad["math_skills"][0]["id"]]
        self.assertIn("цикл у графі навичок", "\n".join(validate_content(bad)))
        bad = json.loads(json.dumps(content))
        orphan_id = bad["math_skills"][-1]["id"]
        for question in next(s for s in bad["subjects"] if s["id"] == "math")["questions"]:
            question["skills"] = [skill_id for skill_id in question.get("skills", []) if skill_id != orphan_id]
        bad["math_question_skills"] = {qid: [skill_id for skill_id in ids if skill_id != orphan_id]
                                        for qid, ids in bad["math_question_skills"].items()}
        self.assertIn("покрита лише 0 завданнями", "\n".join(validate_content(bad)))

    def test_tagged_wrong_answer_updates_only_implicated_skill(self):
        states = update_skill_states(
            ["math.skill.root_method", "math.skill.coefficient_reading"], {}, False,
            "mc.test.root", PARAMS, FIXTURE["misconceptions"],
        )
        self.assertEqual(set(states), {"math.skill.root_method"})

    def test_unlabelled_wrong_answer_updates_all_q_row_skills(self):
        states = update_skill_states(
            ["math.skill.root_method", "math.skill.coefficient_reading"], {}, False,
            "unknown", PARAMS, FIXTURE["misconceptions"],
        )
        self.assertEqual(set(states), {"math.skill.root_method", "math.skill.coefficient_reading"})

    def test_shared_fixture_values_and_recommendation(self):
        states = {}
        prediction = predict_skill_question(["math.skill.root_method", "math.skill.coefficient_reading"], states, PARAMS)
        self.assertAlmostEqual(prediction, 0.375 ** 2)
        result = recommend("bkt_skill_graph", FIXTURE["topics"], FIXTURE["attempts"], PARAMS,
                           FIXTURE["now_ms"], skill_catalog=FIXTURE["skills"],
                           misconceptions=FIXTURE["misconceptions"])
        self.assertEqual(result, ["math.linear_equations", "math.quadratic_equations"])

    def test_new_variant_requires_skill_catalog(self):
        with self.assertRaisesRegex(ValueError, "skill_catalog"):
            recommend("bkt_skill_graph", FIXTURE["topics"], [], PARAMS, FIXTURE["now_ms"])


if __name__ == "__main__":
    unittest.main()
