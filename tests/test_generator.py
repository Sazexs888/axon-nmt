import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.generate_items import ExpressionError, evaluate, format_fraction, format_values, generate, verify_instance  # noqa: E402
from scripts.audit_content import audit_template_bank, audit_template_instance  # noqa: E402
from scripts.migrate_math_markup import convert  # noqa: E402

DOC = json.loads((ROOT / "data/templates/math_templates.json").read_text(encoding="utf-8"))


class SafeExpressionTests(unittest.TestCase):
    def test_exact_arithmetic_and_fraction(self):
        self.assertEqual(evaluate("(a + b) / 4", {"a": 2, "b": 1}).numerator, 3)
        self.assertEqual(evaluate("(a + b) / 4", {"a": 2, "b": 1}).denominator, 4)
        self.assertEqual(evaluate("a**3 - 2*a", {"a": 3}), 21)

    def test_fraction_migration_handles_grouped_terms_and_decimal_comma(self):
        self.assertEqual(convert(r"$k=(9-3)/(4-1)$"), r"$k=\dfrac{(9-3)}{(4-1)}$")
        self.assertEqual(convert(r"$170/0{,}85=200$"), r"$\dfrac{170}{0{,}85}=200$")

    def test_zero_division_is_clear(self):
        with self.assertRaisesRegex(ExpressionError, "ділення на нуль"):
            evaluate("a / b", {"a": 1, "b": 0})

    def test_rejects_python_execution_and_unknown_syntax(self):
        for expression in ("__import__('os').system('true')", "a[0]", "a//2", "a**99"):
            with self.subTest(expression=expression), self.assertRaises(ExpressionError):
                evaluate(expression, {"a": 2})


class GeneratedBankTests(unittest.TestCase):
    def test_template_and_misconception_catalog_sizes(self):
        self.assertEqual(len(DOC["templates"]), 34)
        self.assertEqual(len(DOC["misconceptions"]), 112)
        self.assertEqual(len({row["id"] for row in DOC["templates"]}), 34)

    def test_each_template_is_independently_verified_for_200_seeds(self):
        misconceptions = {row["id"]: row for row in DOC["misconceptions"]}
        all_misconceptions = list(misconceptions.values())
        for template in DOC["templates"]:
            if template.get("enabled", True) is False:
                self.assertTrue(template.get("disabled_reason"))
                continue
            one = {"templates": [template], "misconceptions": all_misconceptions}
            with self.subTest(template=template["id"]):
                # 200 seeds per template (restored 02.12.2026: the suite runs in ~3 min after the audit speed-ups,
                # so the earlier cut to 60 seeds is no longer needed and would weaken coverage).
                for seed in range(200):
                    item = generate(seed, 1, one)["questions"][0]
                    self.assertTrue(verify_instance(template, item))
                    expected = evaluate(template["answer_expr"], item["params"])
                    if template.get("type") == "short_answer":
                        self.assertEqual(item["answer"], str(expected.numerator).replace("-", "−"))
                        self.assertEqual(len(item["known_wrong_values"]), 3)
                    else:
                        self.assertEqual(len(item["choices"]), len(template["distractors"]) + 1)
                        self.assertEqual(len(set(item["choices"])), len(item["choices"]))
                        values = [expected, *(evaluate(row["expr"], item["params"]) for row in template["distractors"])]
                        expected_rendered = format_values(values, template.get("verify") == "fraction_add")
                        if template.get("verify") == "fraction_add":
                            expected_rendered = [convert(f"${value}$") for value in expected_rendered]
                        expected_options = set(expected_rendered)
                        self.assertEqual(set(item["choices"]), expected_options)
                        self.assertEqual(item["choices"][item["answer"]], expected_rendered[0])
                        has_fraction_notation = [r"\dfrac{" in value for value in item["choices"]]
                        # Rule changed 27.11.2026 (task 65 live pilot finding): a whole number is shown as «5»,
                        # not «5/1», so one fraction item may mix \dfrac options and integers. The check stays
                        # strict: every option must use its own natural notation, and \dfrac only in fraction items.
                        if any(has_fraction_notation):
                            self.assertEqual(template.get("verify"), "fraction_add")
                        # All-decimal items («1,5», «0,75») stay all-decimal; once ordinary fractions are used,
                        # each non-whole value must be a \dfrac and each whole value a plain number.
                        if template.get("verify") == "fraction_add" and any(has_fraction_notation):
                            for value, rendered in zip(values, expected_rendered):
                                whole = getattr(value, "denominator", 1) == 1
                                self.assertEqual(r"\dfrac{" in rendered, not whole, rendered)
                            self.assertTrue(all("/" not in re.sub(r"\\dfrac\{[^{}]+\}\{[^{}]+\}", "", value) for value in item["choices"]))
                        self.assertEqual(sum(mid is None for mid in item["choice_misconceptions"]), 1)

    def test_seed_is_reproducible_and_each_topic_meets_minimums(self):
        a = generate(2026, 8, DOC)
        b = generate(2026, 8, DOC)
        self.assertEqual(json.dumps(a, ensure_ascii=False, sort_keys=True), json.dumps(b, ensure_ascii=False, sort_keys=True))
        by_topic = {}
        for row in a["questions"]:
            bucket = by_topic.setdefault(row["topic"], {"practice": 0, "extra_practice": 0, "diagnostic": 0})
            bucket["practice"] += "practice" in row["purposes"]
            bucket["extra_practice"] += "extra_practice" in row["purposes"]
            bucket["diagnostic"] += "diagnostic" in row["purposes"]
        self.assertEqual(len(by_topic), 14)
        for counts in by_topic.values():
            self.assertGreaterEqual(counts["practice"], 3)
            self.assertGreaterEqual(counts["practice"] + counts["extra_practice"], 12)
            self.assertGreaterEqual(counts["diagnostic"], 3)

    def test_same_base_products_do_not_duplicate_when_factors_are_swapped(self):
        bank = generate(2026, 8, DOC)
        rows = [q for q in bank["questions"] if q["template_id"] == "tpl.math.powers.product_same_base"]
        signatures = [(q["params"]["a"], *sorted((q["params"]["m"], q["params"]["n"]))) for q in rows]
        self.assertEqual(len(signatures), 8)
        self.assertEqual(len(signatures), len(set(signatures)))
        for question in rows:
            params = question["params"]
            self.assertEqual(evaluate("a**(m+n)", params), evaluate("a**m*a**n", params))
            self.assertIn(f"{params['m']}+{params['n']}={params['m'] + params['n']}", question["explanation"])

    def test_strict_inequality_question_has_one_minimal_valid_option(self):
        bank = generate(2026, 8, DOC)
        rows = [q for q in bank["questions"] if q["template_id"] == "tpl.math.inequalities.strict_candidate"]
        for question in rows:
            bound = question["params"]["bound"]
            self.assertIn("найменше", question["prompt"].lower())
            self.assertEqual(question["choices"][question["answer"]], str(bound + 1).replace("-", "−"))
            self.assertTrue(any("не є найменшим" in note for note in question["detailed_explanation"]["distractor_notes"].values()))

    def test_logarithm_product_explanation_renders_one_exponent_group(self):
        bank = generate(2026, 8, DOC)
        rows = [q for q in bank["questions"] if q["template_id"] == "tpl.math.logarithm_product"]
        for question in rows:
            self.assertNotIn("{{", question["explanation"])
            self.assertNotIn("}}", question["explanation"])
            self.assertIn(f"{question['params']['m']}+{question['params']['n']}", question["explanation"])

    def test_product_rule_examples_are_not_swapped_twins_and_name_wrong_counts(self):
        bank = generate(2026, 8, DOC)
        rows = [q for q in bank["questions"] if q["template_id"] == "tpl.math.combinatorics.product_rule"]
        signatures = [tuple(sorted((q["params"]["a"], q["params"]["b"]))) for q in rows]
        self.assertEqual(len(signatures), len(set(signatures)))
        for question in rows:
            notes = question["detailed_explanation"]["distractor_notes"]
            for index, note in notes.items():
                self.assertIn(question["choices"][int(index)], note)

    def test_polynomial_derivative_template_avoids_awkward_unit_coefficient(self):
        bank = generate(2026, 8, DOC)
        rows = [q for q in bank["questions"] if q["template_id"] == "tpl.math.derivative.polynomial_at_point"]
        self.assertTrue(all("+1x" not in q["prompt"] for q in rows))

    def test_percent_distractor_notes_use_each_generated_value_without_placeholders(self):
        bank = generate(2026, 8, DOC)
        rows = [q for q in bank["questions"] if q["template_id"] == "tpl.math.numbers.percent"]
        for question in rows:
            notes = question["detailed_explanation"]["distractor_notes"]
            for index, note in notes.items():
                self.assertIn(question["choices"][int(index)], note)
                self.assertNotRegex(note, r"\{(?:percent|n|wrong_answer|percent_plus_one|complement_percent)\}")

    def test_same_base_products_do_not_duplicate_when_factors_are_swapped(self):
        bank = generate(2026, 8, DOC)
        rows = [q for q in bank["questions"] if q["template_id"] == "tpl.math.powers.product_same_base"]
        signatures = [(q["params"]["a"], *sorted((q["params"]["m"], q["params"]["n"]))) for q in rows]
        self.assertEqual(len(signatures), 8)
        self.assertEqual(len(signatures), len(set(signatures)))
        for question in rows:
            params = question["params"]
            self.assertEqual(evaluate("a**(m+n)", params), evaluate("a**m*a**n", params))
            self.assertIn(f"{params['m']}+{params['n']}={params['m'] + params['n']}", question["explanation"])

    def test_distributed_bank_has_at_most_three_practice_examples_per_template(self):
        bank = json.loads((ROOT / "data/generated/math_items.json").read_text(encoding="utf-8"))
        counts = {}
        for row in bank["questions"]:
            counts[row["template_id"]] = counts.get(row["template_id"], 0) + 1
        self.assertEqual(bank["per_template"], 8)
        practice_counts = {}
        for row in bank["questions"]:
            if "practice" in row["purposes"]:
                practice_counts[row["template_id"]] = practice_counts.get(row["template_id"], 0) + 1
        self.assertLessEqual(max(practice_counts.values()), 3)
        self.assertEqual(min(practice_counts.values()), 3)
        self.assertNotIn("tpl.math.derivative.sign_interpretation", counts)

    def test_linear_template_distractor_notes_include_the_actual_wrong_value(self):
        bank = json.loads((ROOT / "data/generated/math_items.json").read_text(encoding="utf-8"))
        for template_id in ("tpl.math.linear.ax_b_c", "tpl.math.linear.a_x_plus_b"):
            questions = [q for q in bank["questions"] if q["template_id"] == template_id]
            self.assertEqual(len(questions), 8)
            for question in questions:
                notes = question["detailed_explanation"]["distractor_notes"]
                for index, note in notes.items():
                    self.assertIn(question["choices"][int(index)], note)
                    self.assertNotRegex(note, r"\{(?:wrong_answer|a|b|c)\}")

    def test_answer_position_is_not_overrepresented(self):
        bank = generate(2026, 8, DOC)["questions"]
        counts = [sum(row["answer"] == index for row in bank) for index in range(max(len(row["choices"]) for row in bank))]
        self.assertLessEqual(max(counts), len(bank) * 0.4)

    def test_every_template_distractor_tag_matches_one_of_its_q_skills(self):
        misconception = {row["id"]: set(row["related_skills"]) for row in DOC["misconceptions"]}
        for template in DOC["templates"]:
            for row in template["distractors"]:
                self.assertTrue(set(template["skills"]) & misconception[row["misconception_id"]],
                                (template["id"], row["misconception_id"]))

    def test_auditor_rejects_duplicate_or_unknown_misconception_tags(self):
        import copy
        broken = copy.deepcopy(DOC)
        broken["templates"][0]["distractors"][1]["misconception_id"] = broken["templates"][0]["distractors"][0]["misconception_id"]
        broken["templates"][1]["distractors"][0]["misconception_id"] = "misconception.unknown"
        errors = audit_template_bank(broken)
        self.assertTrue(any("template-duplicate-misconception" in e for e in errors))
        self.assertTrue(any("template-unknown-misconception" in e for e in errors))

    def test_auditor_rejects_generated_value_that_disagrees_with_expression(self):
        template = DOC["templates"][0]
        item = generate(44, 1, {"templates": [template], "misconceptions": DOC["misconceptions"]})["questions"][0]
        wrong_index = next(i for i, mid in enumerate(item["choice_misconceptions"]) if mid)
        item["choices"][wrong_index] = "999"
        self.assertTrue(any("template-distractor-value" in e for e in audit_template_instance(template, item)))

    def test_auditor_accepts_fraction_choices_rendered_as_math(self):
        template = next(row for row in DOC["templates"] if row.get("verify") == "fraction_add")
        item = generate(90214, 1, {"templates": [template], "misconceptions": DOC["misconceptions"]})["questions"][0]
        self.assertTrue(all(value.startswith("$") and value.endswith("$") for value in item["choices"]))
        self.assertEqual(audit_template_instance(template, item), [])


if __name__ == "__main__":
    unittest.main()
