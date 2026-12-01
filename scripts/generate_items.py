#!/usr/bin/env python3
"""Deterministically generate math practice items from reviewed-by-code templates.

Expressions are parsed with Python's AST and evaluated by a deliberately tiny
Fraction interpreter.  No Python expression is ever executed with eval/exec.
"""
from __future__ import annotations

import argparse
import ast
import json
from math import gcd
import random
import re
import sys
from fractions import Fraction
from pathlib import Path
try:  # Support both ``python scripts/generate_items.py`` and module imports.
    from migrate_math_markup import visit as convert_math_markup
except ImportError:  # pragma: no cover - exercised by test/module invocation
    from scripts.migrate_math_markup import visit as convert_math_markup

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE_PATH = ROOT / "data" / "templates" / "math_templates.json"
DEFAULT_OUT = ROOT / "data" / "generated" / "math_items.json"


class ExpressionError(ValueError):
    pass


def evaluate(expression: str, variables: dict[str, int | Fraction]) -> Fraction:
    """Evaluate +, -, *, /, integer powers, unary signs and parentheses exactly."""
    try:
        tree = ast.parse(expression, mode="eval")
    except (SyntaxError, TypeError) as exc:
        raise ExpressionError("некоректний арифметичний вираз") from exc

    def visit(node):
        if isinstance(node, ast.Expression):
            return visit(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, int) and not isinstance(node.value, bool):
            return Fraction(node.value)
        if isinstance(node, ast.Name) and node.id in variables:
            value = variables[node.id]
            return value if isinstance(value, Fraction) else Fraction(value)
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
            value = visit(node.operand)
            return value if isinstance(node.op, ast.UAdd) else -value
        if isinstance(node, ast.BinOp):
            left, right = visit(node.left), visit(node.right)
            if isinstance(node.op, ast.Add): return left + right
            if isinstance(node.op, ast.Sub): return left - right
            if isinstance(node.op, ast.Mult): return left * right
            if isinstance(node.op, ast.Div):
                if right == 0: raise ExpressionError("ділення на нуль")
                return left / right
            if isinstance(node.op, ast.Pow):
                if right.denominator != 1 or abs(right.numerator) > 8:
                    raise ExpressionError("степінь має бути цілим числом від −8 до 8")
                if left == 0 and right < 0: raise ExpressionError("ділення на нуль")
                return left ** right.numerator
        raise ExpressionError("дозволено лише числа, змінні та арифметику +, −, ×, ÷, **, дужки")

    return visit(tree)


def format_fraction(value: Fraction) -> str:
    if value.denominator == 1:
        return str(value.numerator).replace("-", "−")
    return f"{str(value.numerator).replace('-', '−')}/{value.denominator}"


def format_fraction_option(value: Fraction) -> str:
    """Render every choice as a fraction when a fraction item needs that notation.
    A whole number stays a whole number: «1», not «1/1» (found in the live pilot check, 25.11.2026)."""
    if value.denominator == 1:
        return value_text(value.numerator)
    return rf"\dfrac{{{str(value.numerator).replace('-', '−')}}}{{{value.denominator}}}"


def format_nmt(value: Fraction, allow_fraction: bool = False) -> str:
    """Format an integer/finite decimal (up to 2 digits), except fraction tasks."""
    if value.denominator == 1:
        return value_text(value.numerator)
    if allow_fraction:
        return format_fraction(value)
    denominator, twos, fives = value.denominator, 0, 0
    while denominator % 2 == 0: denominator //= 2; twos += 1
    while denominator % 5 == 0: denominator //= 5; fives += 1
    places = max(twos, fives)
    if denominator != 1 or places > 2:
        raise ValueError("відповідь не є скінченним десятковим дробом до двох знаків")
    scaled = value.numerator * (10 ** places) // value.denominator
    sign = "−" if scaled < 0 else ""
    digits = str(abs(scaled)).zfill(places + 1)
    if places == 0: return sign + digits
    whole, decimal = digits[:-places], digits[-places:].rstrip("0")
    return sign + whole + (("," + decimal) if decimal else "")


def format_values(values: list[Fraction], allow_fraction: bool = False) -> list[str]:
    """Keep every option in one notation; use ordinary fractions only when needed."""
    try:
        return [format_nmt(value, False) for value in values]
    except ValueError:
        if not allow_fraction:
            raise
        return [format_fraction_option(value) for value in values]


def value_text(value: int) -> str:
    return str(value).replace("-", "−")


def sample_value(spec: dict, rng: random.Random) -> int:
    if "int" in spec:
        lo, hi = spec["int"]
        choices = [x for x in range(lo, hi + 1) if not spec.get("nonzero") or x != 0]
        return rng.choice(choices)
    if "values" in spec:
        return rng.choice(spec["values"])
    raise ValueError(f"невідомий опис параметра: {spec}")


def conditions_hold(expressions: list[str], values: dict[str, int | Fraction]) -> bool:
    operators = {"<": lambda a, b: a < b, "<=": lambda a, b: a <= b,
                 ">": lambda a, b: a > b, ">=": lambda a, b: a >= b,
                 "==": lambda a, b: a == b, "!=": lambda a, b: a != b}
    for expression in expressions:
        if isinstance(expression, dict) and "sum_divisible" in expression:
            spec = expression["sum_divisible"]
            if sum(int(values[name]) for name in spec["variables"]) % int(spec["divisor"]):
                return False
            continue
        match = re.fullmatch(r"\s*([A-Za-z_]\w*|-?\d+)\s*(<=|>=|==|!=|<|>)\s*([A-Za-z_]\w*|-?\d+)\s*", expression)
        if not match:
            raise ValueError(f"некоректна умова шаблону: {expression}")
        left, op, right = match.groups()
        left_value = values[left] if left in values else int(left)
        right_value = values[right] if right in values else int(right)
        if not operators[op](left_value, right_value):
            return False
    return True


def instantiate(template: dict, rng: random.Random, index: int, misconceptions: dict[str, dict]) -> dict:
    values = {name: sample_value(spec, rng) for name, spec in template["params"].items()}
    if not conditions_hold(template.get("conditions", []), values):
        raise ValueError("параметри не задовольняють обмеження шаблону")
    for name, expr in template.get("derived", {}).items():
        if isinstance(expr, dict) and set(expr) == {"lcm"}:
            factors = expr["lcm"]
            if not isinstance(factors, list) or not factors or any(key not in values for key in factors):
                raise ValueError(f"{template['id']}.{name}: некоректний список аргументів lcm")
            common_multiple = 1
            for key in factors:
                factor = int(values[key])
                if factor == 0:
                    raise ValueError(f"{template['id']}.{name}: lcm не приймає нуль")
                common_multiple = abs(common_multiple * factor) // gcd(common_multiple, factor)
            values[name] = Fraction(common_multiple)
        else:
            values[name] = evaluate(expr, values)
    answer_value = evaluate(template["answer_expr"], values)
    def render_text(text: str, extra_values: dict[str, int | Fraction] | None = None) -> str:
        interpolation_values = {**values, **(extra_values or {})}
        for name, value in interpolation_values.items():
            if isinstance(value, str):
                shown = value
            else:
                shown = value_text(value) if isinstance(value, int) else format_fraction(value)
            # Templates use triple braces for values embedded inside math mode
            # and single braces in prose/notes. Replace the longest token first.
            text = text.replace("{{{" + name + "}}}", shown)
            text = text.replace("{{" + name + "}}", shown)
            text = text.replace("{" + name + "}", shown)
        # Triple-brace interpolation in templates may leave the first
        # numerator brace adjacent to ``\dfrac`` (``\dfrac40{100}``).
        # Normalize that numeric form before the KaTeX migration pass.
        text = re.sub(r"\\dfrac(−?\d+)\{(\d+)\}", r"\\dfrac{\1}{\2}", text)
        text = re.sub(r"\\sqrt(\[\d+\])?(\d+)", lambda m: f"\\sqrt{m.group(1) or ''}{{{m.group(2)}}}", text)
        return text

    def render_note(note: str, wrong_answer: int | Fraction) -> str:
        if template.get("verify") == "percent":
            shown_wrong_answer = format_nmt(wrong_answer)
        elif isinstance(wrong_answer, Fraction) and wrong_answer.denominator != 1:
            shown_wrong_answer = f"\\dfrac{{{wrong_answer.numerator}}}{{{wrong_answer.denominator}}}"
        else:
            shown_wrong_answer = value_text(int(wrong_answer))
        return render_text(note, {"wrong_answer": shown_wrong_answer, "answer": answer_value})

    distractor_rows = []
    for row in template["distractors"]:
        wrong_value = evaluate(row["expr"], values)
        distractor_rows.append((wrong_value, row["misconception_id"], row["expr"], render_note(row["note_uk"], wrong_value)))
    candidates = [answer_value, *(v for v, _, _, _ in distractor_rows)]
    if len(set(candidates)) != len(candidates):
        raise ValueError("повторні варіанти")
    if template.get("integer_answer") and any(v.denominator != 1 for v in candidates):
        raise ValueError("очікувалися цілі значення")
    allow_fraction = template.get("verify") == "fraction_add"
    displayed = format_values(candidates, allow_fraction)
    if any(value == "0" and template.get("reject_zero_distractor", False) for value in candidates):
        raise ValueError("нульовий тривіальний дистрактор")
    if template.get("verify") == "rectangle_perimeter" and values.get("a") == values.get("b"):
        raise ValueError("сторони прямокутника мають бути різними (інакше це квадрат)")
    if template.get("verify") == "box_volume" and len({values.get(k) for k in ("a", "b", "c")}) != 3:
        raise ValueError("розміри паралелепіпеда мають бути різними")
    if template.get("verify") == "triangle_angle" and any(value <= 0 or value >= 180 for value in candidates):
        raise ValueError("кут має бути в межах 0°–180°")

    # Map interpolates identifiers only; every replacement is a display-safe number.
    prompt = render_text(template["stem_uk"])
    explanation = render_text(template["explanation_uk"])
    hint = render_text(template["hint_uk"])
    explanation = explanation.replace("{answer}", format_nmt(answer_value, allow_fraction))

    kind = template.get("type", "single_choice")
    if kind == "short_answer":
        if any(value.denominator != 1 for value, _, _, _ in distractor_rows) or answer_value.denominator != 1:
            raise ValueError("коротка числова відповідь має бути цілим числом")
        answer = format_nmt(answer_value, allow_fraction)
        wrong_values = format_values([value for value, _, _, _ in distractor_rows], allow_fraction)
        known_wrong_values = [{"value": shown, "misconception_id": mid, "note_uk": note}
                              for shown, (_, mid, _, note) in zip(wrong_values, distractor_rows)]
        answer_index, choices, choice_misconceptions = None, [], []
        distractor_notes = {"common_errors": "; ".join(f"{row['value']}: {row['note_uk']}" for row in known_wrong_values)}
    elif kind == "single_choice":
        options = [(answer_value, None, None, None), *distractor_rows]
        rng.shuffle(options)
        choices = format_values([value for value, _, _, _ in options], allow_fraction)
        if allow_fraction:
            choices = [f"${value}$" for value in choices]
        answer_index = next(i for i, row in enumerate(options) if row[1] is None)
        choice_misconceptions = [mid for _, mid, _, _ in options]
        distractor_notes = {str(i): note for i, (_, mid, _, note) in enumerate(options) if mid is not None}
        answer, known_wrong_values = answer_index, []
    else:
        raise ValueError(f"тип шаблону поки не підтримується: {kind}")
    item = {
        "id": f"gen.{template['id']}.{index:03d}",
        "template_id": template["id"], "topic": template["topic"],
        "pilot_scope": template.get("pilot_scope") is not False,
        "prompt": prompt, "type": kind, "choices": choices,
        "answer": answer, "hint": hint,
        "explanation": explanation,
        "error": "Перевір арифметичну дію та її зміст.",
        "error_type": template["error_type"], "purposes": ["practice"],
        "source": "author-template", "status": template["status"], "reviewed_at": template.get("reviewed_at"),
        **({"reviewed_by": template["reviewed_by"]} if template.get("reviewed_by") else {}),
        "skills": template["skills"], "choice_misconceptions": choice_misconceptions,
        **({"max_score": 1, "known_wrong_values": known_wrong_values} if kind == "short_answer" else {}),
        "params": {name: (value.numerator if value.denominator == 1 else format_fraction(value))
                   if isinstance(value, Fraction) else value for name, value in values.items()},
        "detailed_explanation": {"steps": [template["hint_uk"], explanation], "distractor_notes": distractor_notes},
    }
    return item


def verify_instance(template: dict, item: dict) -> bool:
    """Independent checks use each template's declared mathematical relation."""
    p = item["params"]
    result = evaluate(template["answer_expr"], p)
    if template["verify"] == "same_base_product":
        return result == p["a"] ** (p["m"] + p["n"])
    if template["verify"] == "principal_square_root":
        return result >= 0 and result * result == p["square"]
    if template["verify"] == "cube_root_perfect_cube":
        return result * result * result == p["cube"]
    if template["verify"] == "strict_inequality_candidate":
        return result == p["bound"] + 1
    if template["verify"] == "nonstrict_inequality_candidate":
        return result <= p["bound"]
    if template["verify"] == "linear_ax_plus_b":
        return p["a"] * result + p["b"] == p["c"]
    if template["verify"] == "linear_a_times_x_plus_b":
        return p["a"] * (result + p["b"]) == p["c"]
    if template["verify"] == "linear_function":
        return result == p["m"] * p["x"] + p["b"]
    if template["verify"] == "slope":
        return result * (p["x2"] - p["x1"]) == p["y2"] - p["y1"]
    if template["verify"] == "triangle_angle":
        return result + p["a"] + p["b"] == 180
    if template["verify"] == "tangent_ratio":
        return p["opposite"] > 0 and p["adjacent"] > 0 and result * p["adjacent"] == p["opposite"]
    if template["verify"] == "sine_zero_count":
        return p["k"] > 0 and result == p["k"] + 1
    if template["verify"] == "cosine_zero_count":
        return p["k"] > 0 and result == p["k"]
    if template["verify"] == "rectangle_perimeter":
        return result == 2 * (p["a"] + p["b"])
    if template["verify"] == "cube_volume":
        return result == p["a"] * p["a"] * p["a"]
    if template["verify"] == "box_volume":
        return result == p["a"] * p["b"] * p["c"]
    if template["verify"] == "percent":
        return result * 100 == p["n"] * p["percent"]
    if template["verify"] == "fraction_add":
        return result == Fraction(p["a"], p["b"]) + Fraction(p["c"], p["d"])
    if template["verify"] == "vieta_sum":
        return result == p["r1"] + p["r2"]
    if template["verify"] == "vieta_product":
        return result == p["r1"] * p["r2"]
    if template["verify"] == "progression_term":
        return result == p["a1"] + (p["n"] - 1) * p["d"]
    if template["verify"] == "progression_sum":
        return result == p["n"] * (p["a1"] + p["an"]) / 2
    if template["verify"] == "independent_probability":
        return result == Fraction(p["a"], p["b"]) * Fraction(p["c"], p["d"])
    if template["verify"] == "mean":
        return result == Fraction(p["a"] + p["b"] + p["c"], 3)
    if template["verify"] == "logarithm_definition":
        return p["a"] > 1 and result >= 0 and p["a"] ** result == p["value"]
    if template["verify"] == "logarithm_product":
        return p["a"] > 1 and result == p["m"] + p["n"] and p["left"] * p["right"] == p["a"] ** result
    if template["verify"] == "power_rule":
        return result == p["n"] * p["x"] ** (p["n"] - 1)
    if template["verify"] == "derivative_polynomial":
        return result == 2 * p["x"] + p["b"]
    if template["verify"] == "exponential_equation":
        return p["a"] > 1 and result == p["n"] and p["a"] ** result == p["value"]
    if template["verify"] == "derivative_sign_code":
        return p["b"] in (-1, 1) and result == p["b"]
    if template["verify"] == "derivative_sine_at_zero":
        return result == p["c"] and p["c"] > 0
    if template["verify"] == "combinatorics_product_rule":
        return result == p["a"] * p["b"]
    if template["verify"] == "combination_choose_two":
        return p["n"] >= 2 and result == Fraction(p["n"] * (p["n"] - 1), 2)
    raise ValueError(f"немає незалежного verify для {template['verify']}")


def generate(seed: int, per_template: int, template_doc: dict) -> dict:
    rng = random.Random(seed)
    templates = template_doc["templates"]
    misconceptions = {row["id"]: row for row in template_doc["misconceptions"]}
    questions = []
    for template in templates:
        if template.get("enabled", True) is False:
            if not template.get("disabled_reason"):
                raise ValueError(f"{template['id']}: disabled template needs disabled_reason")
            continue
        generated, fingerprints, attempts = [], set(), 0
        while len(generated) < per_template and attempts < per_template * 100:
            attempts += 1
            try:
                row = instantiate(template, rng, len(generated) + 1, misconceptions)
            except (ValueError, ZeroDivisionError):
                continue
            # Avoid algebraically identical tasks that differ only by the
            # commutative order of factors (a^m·a^n versus a^n·a^m).
            if template.get("verify") == "same_base_product":
                params = row["params"]
                fingerprint = (template["id"], params["a"], *sorted((params["m"], params["n"])))
            elif template.get("verify") == "combinatorics_product_rule":
                params = row["params"]
                fingerprint = (template["id"], *sorted((params["a"], params["b"])))
            else:
                fingerprint = (row["prompt"], tuple(sorted(row["choices"])))
            if fingerprint in fingerprints or not verify_instance(template, row):
                continue
            fingerprints.add(fingerprint)
            generated.append(row)
        if len(generated) != per_template:
            raise ValueError(f"{template['id']}: згенеровано {len(generated)}/{per_template}; перевірте параметри")
        for i, row in enumerate(generated, 1):
            row["purposes"] = ["practice"] if i <= min(3, per_template) else ["extra_practice"]
            if template.get("diagnostic_ok") and i <= min(2, per_template):
                row["purposes"].append("diagnostic")
            questions.append(row)
    result = {"format": "vektor-generated-math", "version": 1, "seed": seed, "per_template": per_template,
              "misconceptions": template_doc["misconceptions"], "questions": questions}
    # Keep generated output deterministic while rendering mathematical fractions
    # in the same KaTeX notation as hand-authored and official questions.
    convert_math_markup(result)
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=2026)
    parser.add_argument("--per-template", type=int, default=8)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    doc = json.loads(TEMPLATE_PATH.read_text(encoding="utf-8"))
    data = json.dumps(generate(args.seed, args.per_template, doc), ensure_ascii=False, indent=2) + "\n"
    if args.check:
        if not args.out.exists() or args.out.read_text(encoding="utf-8") != data:
            print(f"{args.out}: відрізняється від детермінованої генерації", file=sys.stderr)
            return 1
        print(f"{args.out}: актуальний")
        return 0
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(data, encoding="utf-8")
    print(f"Створено {len(json.loads(data)['questions'])} завдань: {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
