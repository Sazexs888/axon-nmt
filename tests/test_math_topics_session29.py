"""Regression checks for the draft logarithm and derivative topic packages."""
import json
import re
import sys
import unittest
from fractions import Fraction
from math import lcm
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.generate_items import generate, verify_instance  # noqa: E402
from scripts.freeze_pilot import pilot_review_items  # noqa: E402
sys.path.insert(0, str(Path(__file__).resolve().parent))
from review_status import assert_draft_or_teacher_reviewed, pilot_lesson_check_ids  # noqa: E402


class Session29TopicTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.content = json.loads((ROOT / "data/seed_content.json").read_text(encoding="utf-8"))
        cls.templates_doc = json.loads((ROOT / "data/templates/math_templates.json").read_text(encoding="utf-8"))
        cls.catalog = {row["id"]: row for row in cls.templates_doc["misconceptions"]}
        cls.templates = {row["id"]: row for row in cls.templates_doc["templates"]}
        cls.targets = {
            "tpl.math.logarithm.definition", "tpl.math.logarithm_product",
            "tpl.math.exponential.same_base_equation", "tpl.math.derivative.power_rule",
            "tpl.math.derivative.polynomial_at_point",
            "tpl.math.derivative.sine_at_zero",
        }
        cls.pilot_check_ids = pilot_lesson_check_ids(cls.content)

    def assert_seed_question_status(self, question):
        # Лише перевірочне питання пілотного уроку вчитель може позначити reviewed через
        # scripts/import_pilot_review.py (з датою та іменем); усі інші seed-питання — тільки draft.
        if question["id"] in self.pilot_check_ids:
            assert_draft_or_teacher_reviewed(self, question)
        else:
            self.assertEqual(question["status"], "draft", question["id"])

    def test_new_templates_verify_for_200_seeds_with_distinct_distractors(self):
        self.assertTrue(self.targets.issubset(self.templates))
        for template_id in self.targets:
            template = self.templates[template_id]
            for seed in range(200):
                with self.subTest(template=template_id, seed=seed):
                    item = generate(seed, 1, {"templates": [template], "misconceptions": list(self.catalog.values())})["questions"][0]
                    self.assertTrue(verify_instance(template, item))
                    self.assertEqual(len(item["choices"]), 5)
                    self.assertEqual(len(set(item["choices"])), 5)
                    tags = [tag for tag in item["choice_misconceptions"] if tag]
                    self.assertEqual(len(tags), 4)
                    self.assertEqual(len(set(tags)), 4)
                    notes = " ".join(item["detailed_explanation"]["distractor_notes"].values())
                    self.assertIsNone(re.search(r"\{[a-z_]+\}", notes))

    def test_generated_function_and_triangle_batches_have_computed_keys(self):
        generated = json.loads((ROOT / "data/generated/math_items.json").read_text(encoding="utf-8"))
        for template_id in (
            "tpl.math.functions.evaluate_linear", "tpl.math.functions.slope",
            "tpl.math.geometry.triangle_angle", "tpl.math.geometry.rectangle_perimeter",
            "tpl.math.solids.cube_volume", "tpl.math.solids.box_volume",
            "tpl.math.numbers.fraction_add", "tpl.math.quadratic.vieta_sum",
            "tpl.math.quadratic.vieta_product", "tpl.math.progressions.nth_term",
            "tpl.math.progressions.sum", "tpl.math.probability.independent",
            "tpl.math.probability.mean", "tpl.math.linear.solve_short",
            "tpl.math.numbers.percent_short",
        ):
            rows = [row for row in generated["questions"] if row["template_id"] == template_id and row["id"].endswith((".001", ".002", ".003", ".004", ".005"))]
            self.assertEqual(len(rows), 5, template_id)
            for row in rows:
                with self.subTest(question=row["id"]):
                    params = row["params"]
                    if template_id == "tpl.math.functions.evaluate_linear":
                        expected = params["m"] * params["x"] + params["b"]
                    elif template_id == "tpl.math.functions.slope":
                        expected = Fraction(params["y2"] - params["y1"], params["x2"] - params["x1"])
                        notes = list(row["detailed_explanation"]["distractor_notes"].values())
                        self.assertEqual(len(notes), 3)
                        for note in notes:
                            self.assertIn("$", note)
                            self.assertIsNone(re.search(r"\{[a-z_]+\}", note))
                    elif template_id == "tpl.math.geometry.triangle_angle":
                        expected = 180 - params["a"] - params["b"]
                    elif template_id == "tpl.math.geometry.rectangle_perimeter":
                        expected = 2 * (params["a"] + params["b"])
                    elif template_id == "tpl.math.solids.cube_volume":
                        expected = params["a"] ** 3
                    elif template_id == "tpl.math.numbers.fraction_add":
                        expected = Fraction(params["a"], params["b"]) + Fraction(params["c"], params["d"])
                        self.assertEqual(params["common_denominator"], lcm(params["b"], params["d"]))
                        self.assertEqual(params["left_multiplier"], params["common_denominator"] // params["b"])
                        self.assertEqual(params["right_multiplier"], params["common_denominator"] // params["d"])
                        self.assertNotRegex(row["explanation"], r"\\dfrac\d{2,}")
                    elif template_id == "tpl.math.quadratic.vieta_sum":
                        expected = params["r1"] + params["r2"]
                    elif template_id == "tpl.math.quadratic.vieta_product":
                        expected = params["r1"] * params["r2"]
                    elif template_id == "tpl.math.progressions.nth_term":
                        expected = params["a1"] + (params["n"] - 1) * params["d"]
                    elif template_id == "tpl.math.progressions.sum":
                        expected = params["n"] * (params["a1"] + params["an"]) // 2
                    elif template_id == "tpl.math.probability.independent":
                        expected = Fraction(params["a"] * params["c"], params["b"] * params["d"])
                    elif template_id == "tpl.math.probability.mean":
                        expected = Fraction(params["a"] + params["b"] + params["c"], 3)
                        notes = list(row["detailed_explanation"]["distractor_notes"].values())
                        self.assertEqual(len(notes), len(set(notes)))
                    elif template_id == "tpl.math.linear.solve_short":
                        expected = params["x"]
                        self.assertNotRegex(row["explanation"], r"\\dfrac\d{2,}")
                        for note in row["known_wrong_values"]:
                            self.assertIsNone(re.search(r"\{[a-z_]+\}", note["note_uk"]))
                    elif template_id == "tpl.math.numbers.percent_short":
                        expected = Fraction(params["percent"] * params["n"], 100)
                    else:
                        expected = params["a"] * params["b"] * params["c"]
                    for note in row["detailed_explanation"]["distractor_notes"].values():
                        self.assertIsNone(re.search(r"\{[a-z_]+\}", note))
                    if row["type"] == "short_answer":
                        displayed = Fraction(str(row["answer"]).replace("−", "-").replace(",", "."))
                    else:
                        shown = row["choices"][row["answer"]].strip("$").replace(",", ".")
                        latex_fraction = re.fullmatch(r"\\dfrac\{(-?\d+)\}\{(\d+)\}", shown)
                        displayed = Fraction(int(latex_fraction.group(1)), int(latex_fraction.group(2))) if latex_fraction else Fraction(shown)
                    self.assertEqual(displayed, expected)
                    self.assertEqual(len(row["choices"]), len(set(row["choices"])))

    def test_generated_templates_limit_regular_practice_to_three_instances(self):
        generated = json.loads((ROOT / "data/generated/math_items.json").read_text(encoding="utf-8"))
        by_template = {}
        for row in generated["questions"]:
            by_template.setdefault(row["template_id"], []).append(row)
        for template_id, rows in by_template.items():
            with self.subTest(template=template_id):
                regular = sum("practice" in row["purposes"] for row in rows)
                extra = sum("extra_practice" in row["purposes"] for row in rows)
                self.assertGreaterEqual(regular, 2)
                self.assertLessEqual(regular, 3)
                self.assertEqual(regular + extra, len(rows))

    def test_non_nmt_derivative_coding_template_is_removed(self):
        # The arbitrary numeric encoding had no meaningful NMT-style response format.
        self.assertNotIn("tpl.math.derivative.sign_interpretation", self.templates)
        self.assertNotIn("math.skill.derivative_slope_interpretation", {row["id"] for row in self.content["math_skills"]})

    def test_both_topics_have_draft_zero_first_lessons_and_lesson_checks(self):
        math = next(row for row in self.content["subjects"] if row["id"] == "math")
        topics = {row["id"]: row for row in math["topics"]}
        questions = {row["id"]: row for row in math["questions"]}
        for topic_id, qid in (("math.exponential_logarithmic", "m402"), ("math.derivative", "m403")):
            with self.subTest(topic=topic_id):
                topic = topics[topic_id]
                self.assertFalse(topic["pilot_scope"])
                self.assertEqual(topic["status"], "draft")
                self.assertGreaterEqual(len(topic["lesson"]["explain_from_zero"]), 3)
                self.assertGreaterEqual(len(topic["lesson"]["summary"]), 4)
                self.assertEqual(topic["lesson"]["check_question"], qid)
                self.assertIn("lesson_check", questions[qid]["purposes"])
                self.assertEqual(questions[qid]["status"], "draft")

    def test_new_topics_do_not_expand_math_pilot_review_blockers(self):
        _, lessons, templates, graph, _, _ = pilot_review_items()
        self.assertEqual((len(lessons), len(templates), graph["format"]), (11, 26, "vektor-math-skill-graph-review-v1"))

    def test_official_derivative_items_are_mapped_to_the_new_topic(self):
        nmt24 = json.loads((ROOT / "data/official/math/nmt-2024-demo.json").read_text(encoding="utf-8"))
        nmt25 = json.loads((ROOT / "data/official/math/nmt-2025-lrc-math-2.json").read_text(encoding="utf-8"))
        first = next(row for row in nmt24["questions"] if row["id"] == "official-nmt24-math-15")
        second = next(row for row in nmt25["questions"] if row["id"] == "official-nmt25-math-2-12")
        exponential = next(row for row in nmt25["questions"] if row["id"] == "official-nmt25-math-2-11")
        self.assertEqual(exponential["topic"], "math.exponential_logarithmic")
        self.assertIn("math.skill.exponential_equations", exponential["skills"])
        self.assertEqual(first["topic"], "math.derivative")
        self.assertIn("math.skill.derivative_power_rule", first["skills"])
        self.assertEqual(second["topic"], "math.derivative")
        self.assertIn("math.skill.derivative_trigonometric", second["skills"])

    def test_nmt24_math_items_1_to_5_match_checked_source_and_have_sound_keys(self):
        bank = json.loads((ROOT / "data/official/math/nmt-2024-demo.json").read_text(encoding="utf-8"))
        questions = {row["original_number"]: row for row in bank["questions"] if row.get("original_number") in range(1, 6)}
        self.assertEqual(set(questions), {1, 2, 3, 4, 5})
        self.assertEqual(questions[1]["answer"], 0)  # 145 + (145 + 17) = 307
        self.assertEqual(questions[2]["answer"], 3)  # weighted mean gives x=8
        self.assertEqual(questions[3]["answer"], 1)  # lateral faces of a right prism are rectangles
        self.assertEqual(questions[4]["answer"], 2)  # 7 - (n - 1) = 8 - n
        self.assertEqual(questions[5]["answer"], 3)  # internal tangency: 12 - 8 = 4
        self.assertEqual(questions[4]["prompt"], "Якщо $m=n-1$, знайдіть вираз, рівний $7-m$.")
        for number, question in questions.items():
            with self.subTest(number=number):
                self.assertEqual(question["transcription"]["pdf_page"], 2)
                # Офіційне завдання: draft або reviewed іменованим учителем (import_official_review.py).
                assert_draft_or_teacher_reviewed(self, question)
                self.assertEqual(question["detailed_explanation"]["steps"] and len(question["detailed_explanation"]["distractor_notes"]), 4)

    def test_nmt24_math_item_16_keeps_minus_four_under_the_root(self):
        # Змінено Claude 2026-11-17: попередній тест закріплював помилку оцифрування ($\sqrt{x}-4$, ключ 1–В).
        # Зображення с. 4 PDF НМТ-2024 показує $y=\sqrt{x-4}$, а таблиця відповідей УЦОЯО дає 16 — 1–Б, 2–Г, 3–Д.
        bank = json.loads((ROOT / "data/official/math/nmt-2024-demo.json").read_text(encoding="utf-8"))
        question = next(row for row in bank["questions"] if row["id"] == "official-nmt24-math-16")
        self.assertEqual(question["left"][0], "$y=\\sqrt{x-4}$")
        self.assertEqual(question["answer"], {"0": 1, "1": 3, "2": 4})
        self.assertIn("x\\ge4", question["detailed_explanation"]["steps"][0])
        self.assertEqual(set(question["detailed_explanation"]["distractor_notes"]), {"0", "1", "2"})

    def test_nmt24_math_items_11_to_17_keep_verified_derivations_and_figures(self):
        bank = json.loads((ROOT / "data/official/math/nmt-2024-demo.json").read_text(encoding="utf-8"))
        questions = {row["original_number"]: row for row in bank["questions"]}
        self.assertIn("$xy=(-2)\\cdot7=-14$", questions[11]["detailed_explanation"]["steps"][2])
        self.assertIn(r"\log_{\frac{1}{3}}9=-2", questions[13]["detailed_explanation"]["check"])
        q14 = questions[14]
        self.assertIn("див. рисунок", q14["prompt"])
        self.assertIn("CBD=45°", q14["illustration_alt"])
        self.assertIn("M55 168L125 128H235L165 168Z", q14["illustration_svg"])
        self.assertEqual(questions[16]["answer"], {"0": 1, "1": 3, "2": 4})  # офіційний ключ 1–Б (див. тест вище)
        self.assertEqual(questions[17]["answer"], {"0": 4, "1": 3, "2": 2})
        self.assertNotIn("illustration_svg", questions[16])

    def test_nmt24_math_items_18_to_22_have_complete_source_visuals_and_checks(self):
        bank = json.loads((ROOT / "data/official/math/nmt-2024-demo.json").read_text(encoding="utf-8"))
        questions = {row["original_number"]: row for row in bank["questions"]}
        q18 = questions[18]
        self.assertTrue(q18["illustration_svg"])
        self.assertEqual(q18["answer"], {"0": 3, "1": 4, "2": 0})
        q19 = questions[19]
        self.assertIn("на рисунку", q19["prompt"].lower())
        self.assertEqual(q19["illustration_svg"].count("<circle"), 182)  # 91 logs, each with a growth ring
        self.assertIn(r"\dfrac{13\cdot14}{2}=91", q19["explanation"])
        self.assertEqual(questions[20]["answer"], "12")
        self.assertEqual(questions[21]["answer"], "-111")
        q22 = questions[22]
        self.assertEqual(q22["answer"], "-3,5")
        self.assertIn(r"\sin(x+\dfrac{\pi}{3})=1", q22["detailed_explanation"]["check"])

    def test_nmt23_math_items_1_to_5_match_official_page_and_key(self):
        bank = json.loads((ROOT / "data/official/math/nmt-2023-demo.json").read_text(encoding="utf-8"))
        questions = {row["original_number"]: row for row in bank["questions"] if row.get("original_number") in range(1, 6)}
        self.assertEqual(set(questions), {1, 2, 3, 4, 5})
        self.assertEqual([questions[n]["answer"] for n in range(1, 6)], [4, 3, 2, 2, 3])
        self.assertEqual(len(questions[1]["choice_svg"]), 5)
        self.assertTrue(all("aria-label=" in svg for svg in questions[1]["choice_svg"]))
        self.assertIn("немає шкали", questions[1]["prompt"])
        # Changed by claude-agent 2026-11-18: choice_svg for item 1 was redrawn from the PDF (the old sketches Б, В, Г
        # differed from the official ones), and each distractor note now names the feature actually visible on its graph.
        self.assertIn("найвища точка припадає на 12-ту годину", questions[1]["detailed_explanation"]["distractor_notes"]["2"])
        self.assertEqual(questions[5]["answer"], 3)  # cube roots simplify to cube_root(64)=4
        for number, question in questions.items():
            self.assertEqual(question["transcription"]["pdf_page"], 2 if number < 5 else 3)
            # Офіційне завдання: draft або reviewed іменованим учителем (import_official_review.py).
            assert_draft_or_teacher_reviewed(self, question)

    def test_nmt23_math_items_6_to_10_match_official_page_and_key(self):
        bank = json.loads((ROOT / "data/official/math/nmt-2023-demo.json").read_text(encoding="utf-8"))
        questions = {row["original_number"]: row for row in bank["questions"] if row.get("original_number") in range(6, 11)}
        self.assertEqual([questions[n]["answer"] for n in range(6, 11)], [2, 0, 1, 4, 1])
        self.assertIn("\\dfrac{12}{5}=2{,}4", questions[6]["explanation"])
        self.assertEqual(questions[7]["choices"][questions[7]["answer"]], "$y=3$")
        self.assertIn("3+4=7", questions[8]["explanation"])
        self.assertIn("a\\ne4", questions[10]["detailed_explanation"]["steps"][-1])
        for question in questions.values():
            self.assertEqual(question["transcription"]["pdf_page"], 3)
            # Офіційне завдання: draft або reviewed іменованим учителем (import_official_review.py).
            assert_draft_or_teacher_reviewed(self, question)

    def test_nmt23_math_items_21_to_22_match_official_page_and_key(self):
        bank = json.loads((ROOT / "data/official/math/nmt-2023-demo.json").read_text(encoding="utf-8"))
        questions = {row["original_number"]: row for row in bank["questions"] if row.get("original_number") in (21, 22)}
        self.assertEqual(questions[21]["answer"], "8")
        self.assertIn("64\\cdot(\\dfrac{1}{2})^3=8", questions[21]["explanation"])
        self.assertEqual(questions[22]["answer"], "5")
        self.assertIn("2^4=16", questions[22]["detailed_explanation"]["steps"][-1])
        for question in questions.values():
            self.assertEqual(question["transcription"]["pdf_page"], 7)
            self.assertEqual(question["transcription"]["method"], "page_image")
            # Офіційне завдання: draft або reviewed іменованим учителем (import_official_review.py).
            assert_draft_or_teacher_reviewed(self, question)

    def test_zno2019_math_items_24_to_28_match_official_pages_and_keys(self):
        bank = json.loads((ROOT / "data/official/math/zno-2019-math-main.json").read_text(encoding="utf-8"))
        questions = {row["original_number"]: row for row in bank["questions"] if row.get("original_number") in range(24, 29)}
        self.assertEqual(questions[24]["answer"], {"0": 2, "1": 1, "2": 4, "3": 0})
        self.assertTrue(questions[24].get("illustration_svg"))
        self.assertEqual(questions[25]["answer"], "210")
        self.assertIn("Будь-яку кількість", questions[25]["original_prompt"])
        self.assertIn("Таблиця тарифів доставки", questions[25]["illustration_alt"])
        self.assertTrue(questions[25].get("illustration_svg"))
        self.assertIn("всі п’ять розбиттів", questions[25]["detailed_explanation"]["check"])
        self.assertIn("31+40=71", questions[25]["detailed_explanation"]["steps"][1])
        self.assertEqual(questions[26]["answer"], "10")
        # Changed by claude-agent 2026-11-18: plain-text formula in this ZNO-2019 item was rewritten as KaTeX ($…$); same content, checked in KaTeX form.
        self.assertIn(r"\dfrac12\cdot AD\cdot OK", questions[26]["detailed_explanation"]["steps"][0])
        self.assertEqual(questions[27]["answer"], "-8")
        # Changed by claude-agent 2026-11-18: plain-text formula in this ZNO-2019 item was rewritten as KaTeX ($…$); same content, checked in KaTeX form.
        self.assertIn("$(x-1)(x+8)=0$", questions[27]["detailed_explanation"]["steps"][-2])
        self.assertEqual(questions[28]["answer"], "72")
        self.assertIn("A→B на 8 км/год менша", questions[28]["prompt"])
        for question in questions.values():
            self.assertEqual(question["transcription"]["method"], "page_image")
            # Офіційне завдання: draft або reviewed іменованим учителем (import_official_review.py).
            assert_draft_or_teacher_reviewed(self, question)

    def test_seed_math_items_m1_to_m5_have_correct_keys(self):
        content = json.loads((ROOT / "data/seed_content.json").read_text(encoding="utf-8"))
        subject = next(row for row in content["subjects"] if row["id"] == "math")
        questions = {row["id"]: row for row in subject["questions"] if row["id"] in {f"m{i}" for i in range(1, 6)}}
        expected = {"m1": "5", "m2": "7", "m3": "5", "m4": "4", "m5": "20 см²"}
        for question_id, correct_value in expected.items():
            question = questions[question_id]
            self.assertEqual(question["choices"][question["answer"]], correct_value)
            # Перевірочні питання пілотних уроків може затвердити вчитель (import_pilot_review.py); решта — лише draft.
            self.assert_seed_question_status(question)
        self.assertEqual(questions["m4"]["prompt"], "Розв’яжіть рівняння $2(x+3)=14$.")

    def test_seed_vector11_and_combinatorics_check_match_their_skills(self):
        content = json.loads((ROOT / "data/seed_content.json").read_text(encoding="utf-8"))
        subject = next(row for row in content["subjects"] if row["id"] == "math")
        questions = {row["id"]: row for row in subject["questions"] if row["id"] in ("m-vector-11", "m-comb-check")}
        vector = questions["m-vector-11"]
        self.assertEqual(vector["choices"][vector["answer"]], "$(6;-5)$")
        self.assertIn("(5-(-1);-2-3)=(6;-5)", vector["explanation"])
        self.assertNotIn("√", vector["hint"])
        self.assertEqual(vector["error_type"], "math.number_reasoning")
        comb = questions["m-comb-check"]
        self.assertEqual(comb["choices"][comb["answer"]], "12")
        self.assertIn("4\\cdot3=12", " ".join(comb["detailed_explanation"]["steps"]))
        self.assertIn("правило добутку", comb["detailed_explanation"]["idea"])
        for question in questions.values():
            # Перевірочні питання пілотних уроків може затвердити вчитель (import_pilot_review.py); решта — лише draft.
            self.assert_seed_question_status(question)

    def test_vectors_6_to_10_use_dot_product_consistently(self):
        content = json.loads((ROOT / "data/seed_content.json").read_text(encoding="utf-8"))
        subject = next(row for row in content["subjects"] if row["id"] == "math")
        questions = {row["id"]: row for row in subject["questions"] if row["id"] in {f"m-vector-{i}" for i in range(6, 11)}}
        expected = {"m-vector-6": "5", "m-vector-7": "$(4;-2)$", "m-vector-8": "Ні", "m-vector-9": r"$a=(1;2)$ і $b=(2;-1)$", "m-vector-10": r"$a_1b_1+a_2b_2=0$"}
        for question_id, answer in expected.items():
            question = questions[question_id]
            self.assertEqual(question["choices"][question["answer"]], answer)
            # Перевірочні питання пілотних уроків може затвердити вчитель (import_pilot_review.py); решта — лише draft.
            self.assert_seed_question_status(question)
        self.assertIn("8+(-3)=5", " ".join(questions["m-vector-6"]["detailed_explanation"]["steps"]))
        self.assertIn("-11", " ".join(questions["m-vector-8"]["detailed_explanation"]["steps"]))
        self.assertIn("2-2=0", " ".join(questions["m-vector-9"]["detailed_explanation"]["steps"]))
        self.assertIn("визначник", questions["m-vector-10"]["detailed_explanation"]["distractor_notes"]["4"].lower())
        for question_id in ("m-vector-9", "m-vector-10"):
            self.assertNotIn("wrong_options", questions[question_id]["detailed_explanation"])

    def test_vector_5_and_12_are_distinct_and_have_correct_keys(self):
        content = json.loads((ROOT / "data/seed_content.json").read_text(encoding="utf-8"))
        subject = next(row for row in content["subjects"] if row["id"] == "math")
        questions = {row["id"]: row for row in subject["questions"] if row["id"] in ("m-vector-4", "m-vector-5", "m-vector-12")}
        self.assertEqual(questions["m-vector-5"]["choices"][questions["m-vector-5"]["answer"]], "−8")
        self.assertEqual(questions["m-vector-12"]["choices"][questions["m-vector-12"]["answer"]], r"$\sqrt{61}$")
        self.assertIn("$x<0$", questions["m-vector-5"]["prompt"])
        self.assertIn("$x^2=64$", " ".join(questions["m-vector-5"]["detailed_explanation"]["steps"]))
        self.assertIn("$4-(-2)=6$", " ".join(questions["m-vector-12"]["detailed_explanation"]["steps"]))
        self.assertNotEqual(questions["m-vector-4"]["prompt"], questions["m-vector-5"]["prompt"])
        for question in questions.values():
            # Перевірочні питання пілотних уроків може затвердити вчитель (import_pilot_review.py); решта — лише draft.
            self.assert_seed_question_status(question)

    def test_seed_math_items_m403_m404_and_vectors_1_to_3(self):
        content = json.loads((ROOT / "data/seed_content.json").read_text(encoding="utf-8"))
        subject = next(row for row in content["subjects"] if row["id"] == "math")
        wanted = ("m403", "m404", "m-vector-1", "m-vector-2", "m-vector-3")
        questions = {row["id"]: row for row in subject["questions"] if row["id"] in wanted}
        expected = {"m403": "0", "m404": "4", "m-vector-1": "5", "m-vector-2": "(3;4)", "m-vector-3": "(5;4)"}
        for question_id, answer in expected.items():
            question = questions[question_id]
            if question["type"] == "short_answer":
                self.assertEqual(str(question["answer"]), answer)
            else:
                self.assertEqual(question["choices"][question["answer"]], answer)
            # Перевірочні питання пілотних уроків може затвердити вчитель (import_pilot_review.py); решта — лише draft.
            self.assert_seed_question_status(question)
        self.assertIn(r"3\cos(\dfrac{\pi}{2})=0", questions["m403"]["explanation"])
        self.assertNotIn("512", questions["m403"]["detailed_explanation"]["distractor_notes"]["4"])
        self.assertIn("(4-1;6-2)=(3;4)", questions["m-vector-2"]["explanation"])
        self.assertIn("3-(-2)=5", " ".join(questions["m-vector-3"]["detailed_explanation"]["steps"]))

    def test_seed_math_items_m398_to_m402_have_correct_values(self):
        content = json.loads((ROOT / "data/seed_content.json").read_text(encoding="utf-8"))
        subject = next(row for row in content["subjects"] if row["id"] == "math")
        expected = {"m398": "$1$", "m399": "3", "m400": r"$\dfrac{5}{13}$", "m401": r"$\dfrac{\pi}{2}$", "m402": "5"}
        questions = {row["id"]: row for row in subject["questions"] if row["id"] in expected}
        for question_id, answer in expected.items():
            question = questions[question_id]
            self.assertEqual(question["choices"][question["answer"]], answer)
            # Перевірочні питання пілотних уроків може затвердити вчитель (import_pilot_review.py); решта — лише draft.
            self.assert_seed_question_status(question)
        self.assertIn(r"\tan 45^\circ=1", questions["m398"]["explanation"])
        self.assertIn("0", questions["m399"]["explanation"])
        self.assertIn(r"\dfrac{5}{13}", questions["m400"]["explanation"])
        self.assertIn(r"x=\dfrac{\pi}{2}", questions["m401"]["explanation"])
        self.assertIn("3+2=5", " ".join(questions["m402"]["detailed_explanation"]["steps"]))

    def test_seed_math_items_m393_to_m397_have_correct_intervals_and_values(self):
        content = json.loads((ROOT / "data/seed_content.json").read_text(encoding="utf-8"))
        subject = next(row for row in content["subjects"] if row["id"] == "math")
        expected = {
            "m393": r"$[-2;5)$",
            "m394": r"$(1;+\infty)$",
            "m395": r"$(-\infty;-4]\cup(2;+\infty)$",
            "m396": "5",
            "m397": r"$\dfrac{1}{2}$",
        }
        questions = {row["id"]: row for row in subject["questions"] if row["id"] in expected}
        for question_id, answer in expected.items():
            question = questions[question_id]
            self.assertEqual(question["choices"][question["answer"]], answer)
            # Перевірочні питання пілотних уроків може затвердити вчитель (import_pilot_review.py); решта — лише draft.
            self.assert_seed_question_status(question)
        self.assertIn(r"\le", questions["m393"]["prompt"])
        self.assertIn("<", questions["m393"]["prompt"])
        self.assertIn("−2", " ".join(questions["m393"]["detailed_explanation"]["steps"]))
        self.assertIn("x>1", questions["m394"]["prompt"])
        self.assertIn("або", questions["m395"]["prompt"])
        self.assertIn("5^3=125", questions["m396"]["explanation"])
        self.assertIn(r"\sin 30^\circ=\dfrac{1}{2}", questions["m397"]["explanation"])

    def test_seed_math_inequalities_m388_to_m392_respect_roots_and_endpoints(self):
        content = json.loads((ROOT / "data/seed_content.json").read_text(encoding="utf-8"))
        subject = next(row for row in content["subjects"] if row["id"] == "math")
        expected = {
            "m388": r"$(-\infty;2)\cup(3;+\infty)$",
            "m389": r"$[-2;2]$",
            "m390": r"$(-3;3)$",
            "m391": r"$[-4;1]$",
            "m392": r"$(-\infty;3)$",
        }
        questions = {row["id"]: row for row in subject["questions"] if row["id"] in expected}
        for question_id, answer in expected.items():
            question = questions[question_id]
            self.assertEqual(question["choices"][question["answer"]], answer)
            # Перевірочні питання пілотних уроків може затвердити вчитель (import_pilot_review.py); решта — лише draft.
            self.assert_seed_question_status(question)
            self.assertGreaterEqual(len(question["detailed_explanation"]["steps"]), 2)
        self.assertIn("строгий", " ".join(questions["m388"]["detailed_explanation"]["steps"]).lower())
        self.assertIn("межі", " ".join(questions["m389"]["detailed_explanation"]["steps"]))
        self.assertIn("x=3", " ".join(questions["m390"]["detailed_explanation"]["steps"]))
        self.assertIn("x=0", " ".join(questions["m391"]["detailed_explanation"]["steps"]))
        self.assertIn("3", " ".join(questions["m392"]["detailed_explanation"]["steps"]))

    def test_seed_math_items_m32_to_m34_and_m386_to_m387(self):
        content = json.loads((ROOT / "data/seed_content.json").read_text(encoding="utf-8"))
        subject = next(row for row in content["subjects"] if row["id"] == "math")
        wanted = ("m32", "m33", "m34", "m386", "m387")
        questions = {row["id"]: row for row in subject["questions"] if row["id"] in wanted}
        self.assertEqual(questions["m32"]["answer"], 10)
        self.assertEqual(questions["m33"]["choices"][questions["m33"]["answer"]], "$x = 5$")
        self.assertEqual(questions["m34"]["choices"][questions["m34"]["answer"]], "$y = 11$")
        self.assertEqual(questions["m386"]["choices"][questions["m386"]["answer"]], "$x\\le4$")
        self.assertEqual(questions["m387"]["choices"][questions["m387"]["answer"]], "41")
        self.assertIn("36+64=100", " ".join(questions["m32"]["detailed_explanation"]["steps"]))
        self.assertIn("7x = 35", questions["m33"]["explanation"])
        self.assertIn("15 - 4 = 11", questions["m34"]["explanation"])
        self.assertIn("x\\le4", " ".join(questions["m386"]["detailed_explanation"]["steps"]))
        self.assertIn("2^5=32", " ".join(questions["m387"]["detailed_explanation"]["steps"]))
        for question in questions.values():
            # Перевірочні питання пілотних уроків може затвердити вчитель (import_pilot_review.py); решта — лише draft.
            self.assert_seed_question_status(question)

    def test_seed_math_items_m27_to_m31_have_specific_solutions(self):
        content = json.loads((ROOT / "data/seed_content.json").read_text(encoding="utf-8"))
        subject = next(row for row in content["subjects"] if row["id"] == "math")
        questions = {row["id"]: row for row in subject["questions"] if row["id"] in {f"m{i}" for i in range(27, 32)}}
        expected = {"m27": "36 см³", "m28": "x = −3 або $x = 4$", "m29": "31", "m30": r"$\dfrac{3}{10}$", "m31": {"0": 2, "1": 1, "2": 3, "3": 0}}
        for question_id, correct_value in expected.items():
            question = questions[question_id]
            if question_id == "m31":
                self.assertEqual(question["answer"], correct_value)
            else:
                self.assertEqual(question["choices"][question["answer"]], correct_value)
            # Перевірочні питання пілотних уроків може затвердити вчитель (import_pilot_review.py); решта — лише draft.
            self.assert_seed_question_status(question)
            self.assertGreaterEqual(len(question["detailed_explanation"]["steps"]), 2)
        self.assertIn("6\\cdot3\\cdot2", " ".join(questions["m27"]["detailed_explanation"]["steps"]))
        self.assertIn("x^2-x-12=(x-4)(x+3)", " ".join(questions["m28"]["detailed_explanation"]["steps"]))
        self.assertIn("4+(10-1)", " ".join(questions["m29"]["detailed_explanation"]["steps"]))
        self.assertIn("4+3+3=10", " ".join(questions["m30"]["detailed_explanation"]["steps"]))
        self.assertIn("\\sqrt{49}=7", " ".join(questions["m31"]["detailed_explanation"]["steps"]))

    def test_seed_math_items_m21_to_m24_have_specific_solutions(self):
        content = json.loads((ROOT / "data/seed_content.json").read_text(encoding="utf-8"))
        subject = next(row for row in content["subjects"] if row["id"] == "math")
        questions = {row["id"]: row for row in subject["questions"] if row["id"] in {"m21", "m22", "m23", "m24"}}
        expected = {"m21": "27 см³", "m22": "2 і 5", "m23": "25", "m24": r"$\dfrac{3}{8}$"}
        for question_id, correct_value in expected.items():
            question = questions[question_id]
            self.assertEqual(question["choices"][question["answer"]], correct_value)
            # Перевірочні питання пілотних уроків може затвердити вчитель (import_pilot_review.py); решта — лише draft.
            self.assert_seed_question_status(question)
            self.assertGreaterEqual(len(question["detailed_explanation"]["steps"]), 2)
        self.assertIn("3\\cdot3\\cdot3=27", " ".join(questions["m21"]["detailed_explanation"]["steps"]))
        self.assertIn("a_6=5+(6-1)", " ".join(questions["m23"]["detailed_explanation"]["steps"]))
        self.assertIn("3+5=8", " ".join(questions["m24"]["detailed_explanation"]["steps"]))

    def test_seed_math_items_m16_to_m20_have_specific_solutions(self):
        content = json.loads((ROOT / "data/seed_content.json").read_text(encoding="utf-8"))
        subject = next(row for row in content["subjects"] if row["id"] == "math")
        questions = {row["id"]: row for row in subject["questions"] if row["id"] in {f"m{i}" for i in range(16, 21)}}
        expected = {"m16": "8", "m17": "$5x = 15$", "m18": "20 см", "m19": "200 грн", "m20": "5"}
        for question_id, correct_value in expected.items():
            question = questions[question_id]
            self.assertEqual(question["choices"][question["answer"]], correct_value)
            # Перевірочні питання пілотних уроків може затвердити вчитель (import_pilot_review.py); решта — лише draft.
            self.assert_seed_question_status(question)
        for question_id in ("m16", "m18", "m19", "m20"):
            question = questions[question_id]
            self.assertGreaterEqual(len(question["detailed_explanation"]["steps"]), 2)
            self.assertNotIn("Знайди в умові значення аргументу", " ".join(question["detailed_explanation"]["steps"]))
        self.assertIn(r"\dfrac{24}{3}=8", " ".join(questions["m16"]["detailed_explanation"]["steps"]))
        self.assertIn("0{,}85p=170", " ".join(questions["m19"]["detailed_explanation"]["steps"]))
        self.assertIn("2\\cdot4-3", " ".join(questions["m20"]["detailed_explanation"]["steps"]))

    def test_seed_math_items_m11_to_m15_have_specific_solutions(self):
        content = json.loads((ROOT / "data/seed_content.json").read_text(encoding="utf-8"))
        subject = next(row for row in content["subjects"] if row["id"] == "math")
        questions = {row["id"]: row for row in subject["questions"] if row["id"] in {f"m{i}" for i in range(11, 16)}}
        expected = {"m11": "16", "m12": "26", "m13": "30", "m14": "21", "m15": r"$\dfrac{2}{5}$"}
        for question_id, correct_value in expected.items():
            question = questions[question_id]
            self.assertEqual(question["choices"][question["answer"]], correct_value)
            # Перевірочні питання пілотних уроків може затвердити вчитель (import_pilot_review.py); решта — лише draft.
            self.assert_seed_question_status(question)
            self.assertGreaterEqual(len(question["detailed_explanation"]["steps"]), 2)
        for question_id in expected:
            self.assertNotIn("Знайди сталу різницю", " ".join(questions[question_id]["detailed_explanation"]["steps"]))
        self.assertIn("a_5=13+3=16", " ".join(questions["m11"]["detailed_explanation"]["steps"]))
        self.assertIn("200\\cdot0{,}15=30", " ".join(questions["m13"]["detailed_explanation"]["steps"]))
        self.assertIn("7\\cdot3=21", " ".join(questions["m14"]["detailed_explanation"]["steps"]))
        self.assertIn("3+2=5", " ".join(questions["m15"]["detailed_explanation"]["steps"]))

    def test_seed_math_items_m6_to_m10_have_specific_solutions(self):
        content = json.loads((ROOT / "data/seed_content.json").read_text(encoding="utf-8"))
        subject = next(row for row in content["subjects"] if row["id"] == "math")
        questions = {row["id"]: row for row in subject["questions"] if row["id"] in {f"m{i}" for i in range(6, 11)}}
        expected = {"m6": "13 см", "m7": "60 см³", "m8": "64 см³", "m9": "$x = 2$ або $x = 3$", "m10": "x = −3 або $x = 3$"}
        for question_id, correct_value in expected.items():
            question = questions[question_id]
            self.assertEqual(question["choices"][question["answer"]], correct_value)
            self.assertGreaterEqual(len(question["detailed_explanation"]["steps"]), 2)
            self.assertNotIn("З’ясуй, чи йдеться", " ".join(question["detailed_explanation"]["steps"]))
            # Перевірочні питання пілотних уроків може затвердити вчитель (import_pilot_review.py); решта — лише draft.
            self.assert_seed_question_status(question)
        self.assertIn("25+144=169", " ".join(questions["m6"]["detailed_explanation"]["steps"]))
        self.assertIn(r"4\cdot4\cdot4=64", " ".join(questions["m8"]["detailed_explanation"]["steps"]))
        self.assertIn("−3", " ".join(questions["m10"]["detailed_explanation"]["steps"]))

    def test_zno2021_math_items_3_to_6_and_9_match_official_pages_and_keys(self):
        bank = json.loads((ROOT / "data/official/math/zno-2021-math-main.json").read_text(encoding="utf-8"))
        wanted = (3, 4, 5, 6, 9, 10, 11)
        questions = {row["original_number"]: row for row in bank["questions"] if row.get("original_number") in wanted}
        self.assertEqual([questions[n]["answer"] for n in wanted], [3, 2, 0, 0, 3, 1, 4])
        self.assertIn("прямокутного паралелепіпеда", questions[3]["prompt"])
        self.assertIn(r"2\cdot6=12", questions[3]["detailed_explanation"]["steps"][0])
        self.assertTrue(questions[3].get("illustration_svg"))
        self.assertIn("h позначає внутрішню висоту", questions[3]["illustration_alt"])
        self.assertIn("x=\\dfrac{1}{5}", questions[4]["detailed_explanation"]["steps"][1])
        self.assertIn("360", questions[5]["detailed_explanation"]["steps"][0])
        self.assertIn("-\\dfrac{n}{4}", questions[6]["detailed_explanation"]["steps"][1])
        self.assertIn("лише II та III", questions[9]["detailed_explanation"]["answer"])
        self.assertIn("x=-3", questions[10]["detailed_explanation"]["steps"][1])
        self.assertIn(r"\dfrac{1}{3x^3}", questions[11]["choices"][questions[11]["answer"]])
        for number, question in questions.items():
            self.assertEqual(question["transcription"]["pdf_page"], 4 if number <= 5 else 5 if number == 6 else 6)
            self.assertEqual(question["transcription"]["method"], "page_image")
            # Офіційне завдання: draft або reviewed іменованим учителем (import_official_review.py).
            assert_draft_or_teacher_reviewed(self, question)

    def test_zno2020_math_items_4_to_9_match_official_pages_and_keys(self):
        bank = json.loads((ROOT / "data/official/math/zno-2020-math-main.json").read_text(encoding="utf-8"))
        questions = {row["original_number"]: row for row in bank["questions"] if row.get("original_number") in range(4, 10)}
        self.assertEqual([questions[n]["answer"] for n in range(4, 10)], [4, 0, 2, 1, 3, 4])
        self.assertIn("$x=-1$", questions[4]["detailed_explanation"]["steps"][1])
        self.assertIn("72}{12}=6", questions[5]["detailed_explanation"]["steps"][1])
        self.assertTrue(questions[6].get("illustration_svg"))
        self.assertEqual(questions[6]["illustration_alt"], "Графік перетинає вісь x при x = 1")
        self.assertIn("(x-1)(x-3)", questions[7]["detailed_explanation"]["steps"][0])
        self.assertIn("5\\cdot4=20", questions[8]["detailed_explanation"]["steps"][2])
        self.assertIn("лише I та III", questions[9]["detailed_explanation"]["answer"])
        for number, question in questions.items():
            self.assertEqual(question["transcription"]["pdf_page"], 3 if number <= 6 else 4)
            self.assertEqual(question["transcription"]["method"], "page_image")
            # Офіційне завдання: draft або reviewed іменованим учителем (import_official_review.py).
            assert_draft_or_teacher_reviewed(self, question)

    def test_zno2019_math_items_29_to_30_match_official_pages_and_keys(self):
        bank = json.loads((ROOT / "data/official/math/zno-2019-math-main.json").read_text(encoding="utf-8"))
        questions = {row["original_number"]: row for row in bank["questions"] if row.get("original_number") in (29, 30)}
        self.assertEqual(questions[29]["answer"], "144")
        self.assertIn("кожен фіналіст виступить", questions[29]["prompt"])
        # Changed by claude-agent 2026-11-18: plain-text formula in this ZNO-2019 item was rewritten as KaTeX ($…$); same content, checked in KaTeX form.
        self.assertIn(r"3!\cdot4!=144", questions[29]["detailed_explanation"]["check"])
        self.assertIn("7!", questions[29]["detailed_explanation"]["common_mistake"])
        self.assertEqual(questions[30]["answer"], "19")
        self.assertIn("$(x+3)^2", questions[30]["prompt"])
        # Changed by claude-agent 2026-11-18: plain-text formula in this ZNO-2019 item was rewritten as KaTeX ($…$); same content, checked in KaTeX form.
        self.assertIn("$B(-18;7)$", questions[30]["detailed_explanation"]["steps"][2])
        self.assertIn("x_B+y_B=12+7=19", questions[30]["detailed_explanation"]["steps"][3])
        for question in questions.values():
            self.assertEqual(question["transcription"]["pdf_page"], 15 if question["original_number"] == 29 else 16)
            self.assertEqual(question["transcription"]["method"], "page_image")
            # Офіційне завдання: draft або reviewed іменованим учителем (import_official_review.py).
            assert_draft_or_teacher_reviewed(self, question)

    def test_zno2019_math_items_17_18_21_to_23_match_official_pages_and_keys(self):
        bank = json.loads((ROOT / "data/official/math/zno-2019-math-main.json").read_text(encoding="utf-8"))
        wanted = (17, 18, 21, 22, 23)
        questions = {row["original_number"]: row for row in bank["questions"] if row.get("original_number") in wanted}
        self.assertEqual(questions[17]["answer"], 0)
        # Changed by claude-agent 2026-11-18: plain-text formula in this ZNO-2019 item was rewritten as KaTeX ($…$); same content, checked in KaTeX form.
        self.assertIn(r"\dfrac12\cdot24\cdot6=72", questions[17]["detailed_explanation"]["steps"][2])
        self.assertEqual(questions[18]["answer"], 3)
        # Changed by claude-agent 2026-11-18: plain-text formula in this ZNO-2019 item was rewritten as KaTeX ($…$); same content, checked in KaTeX form.
        self.assertIn("графік $f$ вище за графік $g$", questions[18]["explanation"])
        self.assertEqual(questions[21]["answer"], {"0": 3, "1": 2, "2": 4, "3": 0})
        # Changed by claude-agent 2026-11-18: plain-text formula in this ZNO-2019 item was rewritten as KaTeX ($…$); same content, checked in KaTeX form.
        self.assertIn(r"$\cos x=0$", questions[21]["explanation"])
        self.assertEqual(questions[22]["answer"], {"0": 1, "1": 4, "2": 3, "3": 0})
        self.assertIn(r"\dfrac{13}{6}", questions[22]["explanation"])
        self.assertEqual(questions[23]["answer"], {"0": 1, "1": 0, "2": 3, "3": 2})
        # Changed by claude-agent 2026-11-18: plain-text formula in this ZNO-2019 item was rewritten as KaTeX ($…$); same content, checked in KaTeX form.
        self.assertIn("$AB$ — висота", questions[23]["explanation"])
        for question in questions.values():
            self.assertEqual(question["transcription"]["method"], "page_image")
            # Офіційне завдання: draft або reviewed іменованим учителем (import_official_review.py).
            assert_draft_or_teacher_reviewed(self, question)

    def test_zno2019_math_items_12_to_16_match_official_pages_and_keys(self):
        bank = json.loads((ROOT / "data/official/math/zno-2019-math-main.json").read_text(encoding="utf-8"))
        questions = {row["original_number"]: row for row in bank["questions"] if row.get("original_number") in range(12, 17)}
        self.assertEqual([questions[n]["answer"] for n in range(12, 17)], [0, 2, 1, 4, 3])
        # Changed by claude-agent 2026-11-18: plain-text formula in this ZNO-2019 item was rewritten as KaTeX ($…$); same content, checked in KaTeX form.
        self.assertIn(r"$a\ne0$ і $a\ne b$", questions[12]["detailed_explanation"]["steps"][1])
        self.assertIn("I та II", questions[13]["choices"][questions[13]["answer"]])
        self.assertIn("(-3;-1)", questions[14]["explanation"])
        self.assertEqual(questions[15]["choices"][questions[15]["answer"]], "N")
        self.assertIn("40", questions[16]["explanation"])
        self.assertTrue(questions[15].get("illustration_svg"))
        for question in questions.values():
            self.assertEqual(question["transcription"]["method"], "page_image")
            # Офіційне завдання: draft або reviewed іменованим учителем (import_official_review.py).
            assert_draft_or_teacher_reviewed(self, question)

    def test_zno2019_math_items_7_to_11_match_official_pages_and_keys(self):
        bank = json.loads((ROOT / "data/official/math/zno-2019-math-main.json").read_text(encoding="utf-8"))
        questions = {row["original_number"]: row for row in bank["questions"] if row.get("original_number") in range(7, 12)}
        self.assertEqual([questions[n]["answer"] for n in range(7, 12)], [1, 4, 0, 3, 2])
        # Changed by claude-agent 2026-11-18: plain-text formula in this ZNO-2019 item was rewritten as KaTeX ($…$); same content, checked in KaTeX form.
        self.assertIn("перетину графіка з віссю", questions[7]["explanation"])
        self.assertEqual(questions[7]["transcription"]["pdf_page"], 4)
        self.assertIn("-8", questions[8]["explanation"])
        self.assertIn("невід’ємних", questions[9]["choices"][questions[9]["answer"]])
        self.assertIn("\\sin^2\\alpha", questions[10]["explanation"])
        self.assertEqual(questions[11]["choices"][questions[11]["answer"]], "120")
        self.assertIn("36+40+24+16+4=120", questions[11]["explanation"])
        self.assertTrue(questions[11].get("illustration_svg"))
        for question in questions.values():
            self.assertEqual(question["transcription"]["method"], "page_image")
            # Офіційне завдання: draft або reviewed іменованим учителем (import_official_review.py).
            assert_draft_or_teacher_reviewed(self, question)

    def test_zno2019_math_first_available_batch_matches_official_pages_and_keys(self):
        bank = json.loads((ROOT / "data/official/math/zno-2019-math-main.json").read_text(encoding="utf-8"))
        questions = {row["original_number"]: row for row in bank["questions"] if row.get("original_number") in (1, 2, 3, 4, 6)}
        self.assertEqual([questions[n]["answer"] for n in (1, 2, 3, 4, 6)], [0, 3, 4, 2, 4])
        self.assertEqual(questions[1]["choices"][questions[1]["answer"]], "$0{,}1b^6$")
        self.assertEqual(questions[2]["choices"][questions[2]["answer"]], "4 см")
        self.assertIn("x=-1", questions[3]["explanation"])
        self.assertIn("1{,}5", questions[3]["explanation"])
        self.assertIn("p-8", questions[4]["explanation"])
        self.assertEqual(questions[6]["choices"][questions[6]["answer"]], "$V=\\dfrac{Sh}{3}$")
        for question in questions.values():
            self.assertEqual(question["transcription"]["method"], "page_image")
            # Офіційне завдання: draft або reviewed іменованим учителем (import_official_review.py).
            assert_draft_or_teacher_reviewed(self, question)
        self.assertNotIn(5, questions)  # Source item 5 remains explicitly omitted, not silently reconstructed.

    def test_nmt23_math_items_16_to_20_match_official_page_and_key(self):
        bank = json.loads((ROOT / "data/official/math/nmt-2023-demo.json").read_text(encoding="utf-8"))
        questions = {row["original_number"]: row for row in bank["questions"] if row.get("original_number") in range(16, 21)}
        self.assertEqual(questions[16]["answer"], {"0": 3, "1": 4, "2": 0})
        # Changed by Claude 2026-11-16: the old labels ("Б — котангенс", "Г — тангенс") named the function and gave away
        # the key; on the official page options are bare sketches. Now: neutral labels + a redrawn sketch SVG.
        self.assertEqual(questions[16]["right"][1], "Ескіз Б")
        self.assertFalse(any(word in " ".join(questions[16]["right"]) for word in ("тангенс", "котангенс", "гіпербола", "експонента")))
        self.assertIn("<svg", questions[16]["illustration_svg"])
        self.assertFalse(questions[16].get("hidden"))
        self.assertIn("У завданнях 16–18", questions[16]["prompt"])
        self.assertIn("У завданнях 16–18", questions[17]["prompt"])
        self.assertEqual(questions[18]["answer"], {"0": 1, "1": 3, "2": 4})
        self.assertIn("y=3", questions[18]["detailed_explanation"]["check"])
        self.assertEqual(questions[19]["answer"], "38,5")
        self.assertIn("графік лінійної функції", questions[19]["original_prompt"])
        self.assertEqual(questions[20]["answer"], "12")
        self.assertIn("інших оцінок", questions[20]["original_prompt"])
        for question in questions.values():
            self.assertEqual(question["transcription"]["method"], "page_image")
            # Офіційне завдання: draft або reviewed іменованим учителем (import_official_review.py).
            assert_draft_or_teacher_reviewed(self, question)

    def test_nmt23_math_items_11_to_15_match_official_page_and_key(self):
        bank = json.loads((ROOT / "data/official/math/nmt-2023-demo.json").read_text(encoding="utf-8"))
        questions = {row["original_number"]: row for row in bank["questions"] if row.get("original_number") in range(11, 16)}
        self.assertEqual([questions[n]["answer"] for n in range(11, 16)], [3, 0, 0, 3, 4])
        self.assertEqual(questions[11]["choices"][questions[11]["answer"]], "$(-4;5]$")
        q12 = questions[12]
        self.assertIn("див. рисунок", q12["prompt"])
        self.assertIn("BAC=60°", q12["illustration_alt"])
        self.assertIn("M55 190H315V40H55Z M55 190L315 40", q12["illustration_svg"])
        self.assertIn("=10$", q12["detailed_explanation"]["steps"][1])
        self.assertIn("9-5n", questions[13]["explanation"])
        self.assertIn("=12$ см", questions[14]["explanation"])
        self.assertEqual(questions[15]["answer"], 4)  # four roots on [0,3π]
        for question in questions.values():
            self.assertEqual(question["transcription"]["pdf_page"], 4)


if __name__ == "__main__":
    unittest.main()
