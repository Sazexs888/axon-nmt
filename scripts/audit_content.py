#!/usr/bin/env python3
"""Heuristic content audit. Hard errors block release; similarity/guessability are warnings."""
from __future__ import annotations

import argparse
import difflib
import json
import re
import sys
import unicodedata
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.app.content import load_content  # noqa: E402
from scripts.generate_items import evaluate, format_values, generate  # noqa: E402
from scripts.check_official_languages import strict_question_errors  # noqa: E402

ALLOWLIST_PATH = ROOT / "data" / "content_audit_allowlist.json"
CYRILLIC = re.compile(r"[А-Яа-яІіЇїЄєҐґ]")
LATIN = re.compile(r"[A-Za-z]")
MIXED_TOKEN = re.compile(r"(?=[A-Za-zА-Яа-яІіЇїЄєҐґ]*[A-Za-z])(?=[A-Za-zА-Яа-яІіЇїЄєҐґ]*[А-Яа-яІіЇїЄєҐґ])[A-Za-zА-Яа-яІіЇїЄєҐґ]+")
INTERNAL = re.compile(r"конспект\w*|gemini|у\s+джерелі\s+автора", re.I)
MATH_EXPLANATION_BOILERPLATE = re.compile(r"обчислимо\s+результат\s*\.|\(розбір\s+завдання\s+№\s*\d+\)\s*\.?\s*$", re.I)
CARD_SERVICE_PREFIX = re.compile(r"^\s*(?:українське\s+правило|картка\s+для\s+перевірки|матеріал\s+із\s+шаблону)\s*:", re.I)
UKRAINIAN_RULE_CUE = re.compile(
    r"правил(?:о|а|у|ом|і|ами|ах)\b|значенн\w*|означа\w*|пиш\w*|наголос\w*|відмін\w*|керув\w*|"
    r"літер\w*|префікс\w*|суфікс\w*|норматив\w*|утвор\w*|узгодж\w*|"
    r"апостроф\w*|синонім\w*|прийменник\w*|вимов\w*|лексич\w*|тавтолог\w*|"
    r"прям\w+\s+мов\w*|ком\w*|тире|сполученн\w*|ступен\w*",
    re.I,
)
DATE_LIKE = re.compile(r"\b(?:\d{1,2}[./-]\d{1,2}[./-]\d{2,4}|\d{3,4}\s*(?:р(?:оку)?\.?|до н\.?\s*е\.?))\b", re.I)
PROTECTED_DEMO_IDS = {"m1", "m2", "e1", "e2", "u1", "u2", "h1", "h2"}


def _fast_ratio(a: str, b: str, threshold: float = 0.0) -> float:
    sm = difflib.SequenceMatcher(None, a, b)
    if threshold > 0.0 and (sm.real_quick_ratio() < threshold or sm.quick_ratio() < threshold):
        return 0.0
    return sm.ratio()
GENERIC_DISTRACTOR_NOTE = re.compile(r"не\s+задовольняє\s+ключову\s+умову", re.I)
OFFICIAL_PLACEHOLDER = re.compile(
    r"за\s+умовою\s+офіційного\s+PDF|див\.?\s*PDF|відтворені\s+з\s+офіційного\s+PDF|"
    r"Виділи\s+ключову\s+ознаку|потрібно\s+додатково\s+перевірити\s+вчителю|пояснення\s+потрібно|"
    r"за\s+офіційним\s+ключем|повторно\s+переглянути|як\s+пояснено\s+у\s+варіанті",
    re.I,
)
GENERIC_OFFICIAL_EXPLANATION = re.compile(
    r"це\s+випливає\s+з\s+правила\s+або\s+факту|"
    r"знайди\s+ключову\s+ознаку\s+формулювання|"
    r"застосуй\s+відповідне\s+означення|застосувати\s+означення\s+або\s+формулу\s+до\s+даних\s+умови|"
    r"зістав\s+умову\s+з\s+варіантами|перевір,?\s+що\s+обраний\s+варіант\s+відповідає\s+всій\s+умові|"
    r"зміст\s+слід\s+підтвердити\s+предметним\s+рецензентом|"
    r"ключ\s+зіставлено\s+з\s+офіційною\s+таблицею\s+відповідей|"
    r"не\s+підтверджується\s+текстом\s+і\s+ключем\s+pdf|"
    r"ця\s+відповідь\s+звучить\s+правдоподібно,?\s+але\s+суперечить\s+ключовій\s+умові",
    re.I,
)
ANSWER_ONLY_WITH_POINTER = re.compile(r"^\s*відповідь\s*:.{1,80}\(розбір\s+завдання\s+№\s*\d+\)\s*\.?\s*$", re.I)
OFFICIAL_OPTION_MARKER = re.compile(r"(?:^|\s)[АБВГДA-E](?:\s{2,}|[.)])\S")
OFFICIAL_END = re.compile(r"(?:[?.:…»)]|_{2,})\s*$")
FORMULA_PLACEHOLDER = re.compile(r"\$\{[^}]+\}|\$\$|\b(?:arnothing|therefore)\b", re.I)
VISUAL_REFERENCE = re.compile(
    r"\b(?:на|у|в)\s+(?:наведен(?:ому|ій|ій)|подан(?:ому|ій)|зображен(?:ому|ій)\s+)?"
    r"(?:рисунку|малюнку|графіку|діаграмі|схемі|таблиці|карті|картосхемі)\b|"
    r"\bза\s+(?:наведен(?:ою|им)\s+|подан(?:ою|им)\s+)?"
    r"(?:рисунком|малюнком|графіком|діаграмою|схемою|таблицею|картою|картосхемою)\b|"
    r"\bдив(?:іться)?\.?\s*(?:рисунок|малюнок|мал\.)",
    re.I,
)

def official_quality_errors(question: dict) -> list[str]:
    """Strict checks for every official-bank item, independent of subject."""
    if not str(question.get("id", "")).startswith("official-"):
        return []
    errors = []
    prompt = str(question.get("prompt", "")).strip()
    choices = [str(x).strip() for x in question.get("choices", [])]
    if re.match(r"^\s*\d{1,2}[\s.)]", prompt): errors.append("official-prompt-number")
    if OFFICIAL_OPTION_MARKER.search(prompt): errors.append("official-option-marker")
    if any(len(choice) >= 8 and choice.casefold() in prompt.casefold() for choice in choices): errors.append("official-prompt-choice-leak")
    if OFFICIAL_PLACEHOLDER.search(prompt) or OFFICIAL_PLACEHOLDER.search(str(question.get("explanation", ""))): errors.append("official-placeholder")
    stem_ending = prompt.casefold().rstrip()
    if not question.get("stimulus") and not question.get("illustration_svg") and not re.search(r"<table|<u>|<b>", prompt, re.I) and not OFFICIAL_END.search(prompt) and not (question.get("type") == "single_choice" and stem_ending.endswith((" для", " щодо", " між", " з", " із", " заходів", " результатом")) and choices):
        errors.append("official-truncated-prompt")
    detail = question.get("detailed_explanation")
    if not isinstance(detail, dict) or not isinstance(detail.get("steps"), list) or len(detail.get("steps", [])) < 2:
        errors.append("official-short-detailed-steps")
    for field in ("prompt", "explanation", "hint"):
        if len(str(question.get(field, "")).strip()) < 25: errors.append(f"official-short-{field}")
    if OFFICIAL_PLACEHOLDER.search(json.dumps(detail or {}, ensure_ascii=False)): errors.append("official-placeholder-detail")
    # The answer shown in the explanation must agree with the machine-readable
    # key.  A stale key is especially dangerous in an official bank: the
    # student can receive a confident explanation for a different option.
    qtype = question.get("type", "single_choice")
    if isinstance(detail, dict) and qtype in {"single_choice", "cloze_choice"} and isinstance(question.get("answer"), int):
        index = question["answer"]
        if 0 <= index < len(choices):
            labels = "АБВГД"
            expected_label = labels[index] if index < len(labels) else ""
            latin_to_cyrillic = str.maketrans({"A": "А", "B": "Б", "C": "В", "D": "Г", "E": "Д"})
            # Check both learner-facing summaries. Only explicit claims that
            # name the correct option are checked; mentions of distractors in
            # the reasoning are deliberately ignored.
            for field in ("answer", "explanation"):
                shown = str(detail.get(field, "") if field == "answer" else question.get(field, "")).strip()
                explicit = re.search(r"^([АБВГДA-E])(?:\)|\.|\s+-)", shown, re.I) if field == "answer" else None
                explicit = explicit or re.search(
                    r"(?:правильн\w*\s+(?:відповід\w*|варіант\w*)|відповідь|correct\s+(?:answer|option))\s*(?:—|–|-|:|is)?\s*([АБВГДA-E])(?:\)|\.|\s|:|$)",
                    shown,
                    re.I,
                )
                if explicit and expected_label and explicit.group(1).upper().translate(latin_to_cyrillic) != expected_label:
                    errors.append("official-answer-key-mismatch")
                    break
    elif isinstance(detail, dict) and qtype == "matching" and isinstance(question.get("answer"), dict):
        # Matching keys are stored as zero-based right-column indices. Catch
        # explicit letter mappings in the explanation if they disagree.
        mapping_text = " ".join(str(detail.get(field, "")) for field in ("answer",)) + " " + str(question.get("explanation", ""))
        found = re.findall(r"(?:№\s*)?(\d{1,2})\s*[–-]\s*([А-ЯA-H])", mapping_text)
        labels = "АБВГДЕЖЗ"
        expected = {str(int(left) + 1): labels[int(target)] for left, target in question["answer"].items()
                    if str(left).isdigit() and str(target).isdigit() and int(target) < len(labels)}
        for item_no, label in found:
            normalized = label.upper().translate(str.maketrans({"A": "А", "B": "Б", "C": "В", "D": "Г", "E": "Д", "F": "Е", "G": "Ж", "H": "З"}))
            if item_no in expected and normalized != expected[item_no]:
                errors.append("official-answer-key-mismatch")
                break
    elif isinstance(detail, dict) and qtype == "short_answer" and question.get("answer") is not None:
        expected = _literal_norm(question.get("answer")).replace(",", ".")
        accepted = question.get("accepted_answers")
        accepted_normalized = {_literal_norm(value).replace(",", ".") for value in accepted} if isinstance(accepted, list) else set()
        if not accepted_normalized or expected not in accepted_normalized:
            errors.append("official-short-answer-accepted-missing")
        shown = str(detail.get("answer", ""))
        # Compare numeric/text tokens rather than units and prose.
        exp_tokens = re.findall(r"[-+]?\d+(?:[.,]\d+)?", expected)
        shown_tokens = re.findall(r"[-+]?\d+(?:[.,]\d+)?", _literal_norm(shown).replace(",", "."))
        if exp_tokens and (not shown_tokens or exp_tokens[0] != shown_tokens[-1]):
            errors.append("official-answer-key-mismatch")
    # Flag only a prompt that depends on a supplied visual. Merely asking about
    # transforming a function's graph is conceptual and does not imply a missing
    # attached image.
    external_stimulus_reference = re.search(r"(?:наведен\w*|подан\w*|зображен\w*)\s+(?:урив\w*|фрагмент\w*|джерел\w*|переказ\w*)|карикатур\w*", prompt, re.I)
    if (VISUAL_REFERENCE.search(prompt) or external_stimulus_reference) and not (
        question.get("stimulus") or question.get("stimulus_id") or question.get("illustration_svg")
        or question.get("choice_svg") or re.search(r"<table", prompt, re.I)
    ):
        errors.append("official-missing-visual")
    return errors


def audit_template_instance(template: dict, instance: dict) -> list[str]:
    """Verify generated distractor values against their declared expressions."""
    errors: list[str] = []
    tid = template.get("id", "?")
    distractors = template.get("distractors", [])
    try:
        params = instance["params"]
        allow_fraction = template.get("verify") == "fraction_add"
        rendered = format_values([evaluate(row["expr"], params) for row in distractors], allow_fraction)
        if allow_fraction and instance.get("type") != "short_answer":
            rendered = [f"${value}$" for value in rendered]
        computed = {row.get("misconception_id"): value for row, value in zip(distractors, rendered)}
        if instance.get("type") == "short_answer":
            actual = {row.get("misconception_id"): row.get("value") for row in instance.get("known_wrong_values", [])}
        else:
            actual = {mid: instance["choices"][i] for i, mid in enumerate(instance.get("choice_misconceptions", [])) if mid}
        def canonical_value(text: str) -> str:
            text = str(text).strip().replace("$", "")
            text = re.sub(r"\\frac\{([^{}]+)\}\{([^{}]+)\}", r"\1/\2", text)
            return re.sub(r"\s+", "", text)
        for mid, value in computed.items():
            if canonical_value(actual.get(mid, "")) != canonical_value(value):
                errors.append(f"template-distractor-value[{tid}]: {mid} має {actual.get(mid)!r}, формула дає {value!r}")
    except (KeyError, TypeError, ValueError, ZeroDivisionError) as exc:
        errors.append(f"template-instance[{tid}]: не вдалося перевірити формули/варіанти ({exc})")
    return errors


def audit_template_bank(template_doc: dict) -> list[str]:
    """Check misconception labels and the math-to-generated-choice mapping."""
    errors: list[str] = []
    catalog = {row.get("id"): row for row in template_doc.get("misconceptions", [])}
    for template in template_doc.get("templates", []):
        tid = template.get("id", "?")
        distractors = template.get("distractors", [])
        if template.get("enabled", True) is False:
            if not template.get("disabled_reason"):
                errors.append(f"template-disabled-reason[{tid}]: вимкнений шаблон має пояснювати причину")
            continue
        tags = [row.get("misconception_id") for row in distractors]
        if len(tags) != len(set(tags)):
            errors.append(f"template-duplicate-misconception[{tid}]: дистрактори мають повторні мітки")
        for row in distractors:
            mid = row.get("misconception_id")
            if mid not in catalog:
                errors.append(f"template-unknown-misconception[{tid}]: {mid}")
            elif not (set(template.get("skills", [])) & set(catalog[mid].get("related_skills", []))):
                errors.append(f"template-unrelated-misconception[{tid}]: {mid}")
        try:
            instance = generate(90214, 1, {"templates": [template], "misconceptions": list(catalog.values())})["questions"][0]
            errors.extend(audit_template_instance(template, instance))
            # A parameterized explanation must remain specific after rendering;
            # repeated generic prose hides whether the numbers were actually used.
            samples = generate(90214, 3, {"templates": [template], "misconceptions": list(catalog.values())})["questions"]
            rendered_explanations = [" ".join(str(row.get("explanation", "")).casefold().split()) for row in samples]
            if len(set(rendered_explanations)) < len(rendered_explanations) and len(set(str(row.get("params")) for row in samples)) > 1:
                errors.append(f"template-explanation-duplicate[{tid}]: однаковий розбір після підстановки різних параметрів")
        except (KeyError, TypeError, ValueError, ZeroDivisionError) as exc:
            errors.append(f"template-instance[{tid}]: не вдалося згенерувати перевірку ({exc})")
    return errors


def _norm(value: str, numbers: bool = False) -> str:
    value = unicodedata.normalize("NFKC", str(value)).casefold().replace("’", "'").replace("ё", "е")
    if numbers:
        value = re.sub(r"\d+(?:[.,]\d+)?", "#", value)
    return " ".join(re.findall(r"[\w#']+", value, re.UNICODE))


def _literal_norm(value: str) -> str:
    """Normalize spacing/case while preserving mathematical signs and punctuation."""
    value = unicodedata.normalize("NFKC", str(value)).casefold()
    value = value.replace("−", "-").replace("–", "-").replace("—", "-").replace("’", "'")
    return " ".join(value.split())


def _question_answer_text(question: dict) -> str:
    kind, answer = question.get("type", "single_choice"), question.get("answer")
    if kind in {"single_choice", "cloze_choice"} and isinstance(answer, int) and answer < len(question.get("choices", [])):
        return str(question["choices"][answer])
    if kind == "multiple_choice" and isinstance(answer, list):
        return " ".join(str(question.get("choices", [])[i]) for i in answer if isinstance(i, int) and i < len(question.get("choices", [])))
    if kind == "matching" and isinstance(answer, dict):
        return " ".join(f"{question.get('left', [])[int(i)]} {question.get('right', [])[j]}" for i, j in answer.items())
    if kind == "ordering" and isinstance(answer, list):
        return " ".join(str(question.get("items", [])[i]) for i in answer if isinstance(i, int) and i < len(question.get("items", [])))
    return str(answer) if kind == "short_answer" and answer is not None else ""


def _items(content: dict):
    for subject in content.get("subjects", []):
        for question in subject.get("questions", []):
            yield subject, question


def _allowlist(path: Path = ALLOWLIST_PATH) -> dict[frozenset[str], str]:
    if not path.exists():
        return {}
    raw = json.loads(path.read_text(encoding="utf-8"))
    return {frozenset(row["ids"]): row["reason"] for row in raw.get("exceptions", [])}


def duplicate_official_hint_warnings(content: dict) -> list[str]:
    """Return a warning for each exact official hint shared by at least 3 items."""
    grouped: dict[str, list[str]] = {}
    for _, question in _items(content):
        if not str(question.get("id", "")).startswith("official-"):
            continue
        hint = " ".join(str(question.get("hint", "")).casefold().split())
        if hint:
            grouped.setdefault(hint, []).append(str(question.get("id", "?")))
    return [f"official-hint-duplicate[{len(ids)}]: {', '.join(ids)}"
            for ids in grouped.values() if len(ids) >= 3]


def vocabulary_card_errors(card: dict) -> list[str]:
    """Vocabulary cards need an example learners can read in context."""
    if not str(card.get("id", "")).startswith("eng-vocab-"):
        return []
    example = str(card.get("example_sentence", "")).strip()
    if len(example) < 12 or not LATIN.search(example):
        return ["vocabulary-card-example-missing"]
    return []


def _lesson_text_allowlist(path: Path = ALLOWLIST_PATH) -> dict[tuple[str, str], str]:
    if not path.exists():
        return {}
    raw = json.loads(path.read_text(encoding="utf-8"))
    return {(row["topic"], row["question"]): row["reason"] for row in raw.get("lesson_text_exceptions", []) if row.get("topic") and row.get("question") and len(str(row.get("reason", "")).strip()) >= 20}


def _meaningful_tokens(value: str) -> set[str]:
    stop = {"який", "яка", "яке", "які", "що", "чи", "для", "про", "при", "цей", "ця", "це", "так", "як", "the", "and", "with", "from", "into", "were", "was", "are", "is", "has", "have"}
    # TeX control words such as ``frac`` are rendering syntax, not answer clues.
    plain = re.sub(r"\\[A-Za-z]+", " ", str(value))
    plain = re.sub(r"[${}]", " ", plain)
    return {token for token in _norm(plain).split() if (len(token) >= 4 or token == "пів") and token not in stop}


def _token_overlap(first: set[str], second: set[str]) -> set[str]:
    """Exact token match plus conservative Ukrainian inflection matching."""
    matches = set(first & second)
    for a in first:
        for b in second:
            if len(a) >= 6 and len(b) >= 6 and min(len(a), len(b)) >= 6:
                common = 0
                for ca, cb in zip(a, b):
                    if ca != cb:
                        break
                    common += 1
                if common >= 6:
                    matches.add(a)
                    matches.add(b)
    return matches


def audit_content(content: dict, allowlist_path: Path = ALLOWLIST_PATH) -> tuple[list[str], list[str]]:
    """Return (errors, warnings), with IDs included in every finding."""
    errors: list[str] = []
    warnings: list[str] = []
    template_path = ROOT / "data" / "templates" / "math_templates.json"
    if template_path.exists():
        template_doc = json.loads(template_path.read_text(encoding="utf-8"))
        errors.extend(audit_template_bank(template_doc))
    sources = {s.get("id"): s for s in content.get("sources", [])}
    stimuli = {s.get("id"): s for s in content.get("stimuli", [])}
    topics = {t.get("id"): t for sub in content.get("subjects", []) for t in sub.get("topics", [])}
    allow = _allowlist(allowlist_path)
    lesson_text_allow = _lesson_text_allowlist(allowlist_path)
    # A URL that opens a search/results page may help locate a source but does not
    # identify a stable normative entry. Keep it visible for human review.
    for sid, source in sources.items():
        url = str(source.get("url", "")).casefold()
        if re.search(r"(?:\?|&)(?:q|query|search|swrd|word)=", url):
            warnings.append(f"search-source[{sid}]: URL схожий на пошукову видачу; потрібне стабільне нормативне джерело")
    raw_allowlist = json.loads(allowlist_path.read_text(encoding="utf-8")) if allowlist_path.exists() else {}
    for row in raw_allowlist.get("lesson_text_exceptions", []):
        if (row.get("topic"), row.get("question")) not in lesson_text_allow:
            errors.append(f"audit-allowlist: для {row.get('topic')}/{row.get('question')} потрібне обґрунтування не коротше 20 символів")

    # 1b. Correct answer is strictly longest: a per-subject aggregate catches
    # systematic test-taking cues even if each individual gap looks moderate.
    for subject in content.get("subjects", []):
        qs = subject.get("questions", [])
        strict_longest = []
        for q in qs:
            # Formula delimiters are learner-facing data, not a free-form
            # template language.  Reject unfinished substitutions and display
            # delimiters before they reach KaTeX.
            for field in ("prompt", "hint", "explanation", "error", "choices"):
                values = q.get(field, []) if isinstance(q.get(field, []), list) else [q.get(field, "")]
                for value in values:
                    text = str(value)
                    if FORMULA_PLACEHOLDER.search(text):
                        errors.append(f"formula-placeholder[{q.get('id')}.{field}]")
                    if text.count("$") % 2:
                        errors.append(f"formula-unbalanced[{q.get('id')}.{field}]")
            choices, answer = q.get("choices", []), q.get("answer")
            if q.get("type", "single_choice") in {"single_choice", "cloze_choice"} and isinstance(answer, int) and 0 <= answer < len(choices):
                key_len = len(_literal_norm(choices[answer]))
                other_lens = [len(_literal_norm(choice)) for i, choice in enumerate(choices) if i != answer]
                if other_lens and key_len > max(other_lens):
                    strict_longest.append(q)
                    if key_len >= 18 and key_len > 1.25 * max(other_lens):
                        warnings.append(f"guessability[{q.get('id')}]: правильний варіант суттєво довший за всі дистрактори")
        key_qs = [q for q in qs if q.get("type", "single_choice") in {"single_choice", "cloze_choice"}]
        rate = len(strict_longest) / len(key_qs) if key_qs else 0
        if rate > 0.35:
            errors.append(f"key-length-rate[{subject.get('id')}]: ключ найдовший у {len(strict_longest)}/{len(key_qs)} завдань ({rate:.1%}); межа 35%")

    # 1. Answer position balance over each subject's explicit practice pool.
    for subject in content.get("subjects", []):
        qs = [q for q in subject.get("questions", []) if "practice" in q.get("purposes", []) and q.get("type", "single_choice") in {"single_choice", "cloze_choice"}]
        if not qs:
            continue
        counts = Counter(q.get("answer") for q in qs if q.get("type", "single_choice") in {"single_choice", "cloze_choice"})
        if not counts:
            continue
        limit = int(len(qs) * 0.40)
        if max(counts.values(), default=0) > limit:
            offenders = ", ".join(q.get("id", "?") for q in qs if counts.get(q.get("answer"), 0) > limit)
            errors.append(f"balance[{subject.get('id')}]: {counts}; limit={limit}; завдання: {offenders}")

    # 2. Near copies in the same topic: deliberately warnings, since topic templates can be valid.
    by_topic: dict[str, list[dict]] = {}
    for _, q in _items(content):
        by_topic.setdefault(q.get("topic", ""), []).append(q)
    for topic_id, qs in by_topic.items():
        for i, first in enumerate(qs):
            for second in qs[i + 1:]:
                # Parameterized items are reviewed at template level; normalizing
                # numbers makes any manual/generated pair look like a copy even
                # when their actual parameters and answers are distinct.
                if first.get("template_id") or second.get("template_id"):
                    continue
                pair = frozenset((first.get("id", "?"), second.get("id", "?")))
                if pair in allow:
                    continue
                a = _norm(first.get("prompt", ""), numbers=True)
                b = _norm(second.get("prompt", ""), numbers=True)
                similarity = _fast_ratio(a, b, 0.65)
                common = set(map(_norm, first.get("choices", []))) & set(map(_norm, second.get("choices", [])))
                first_answer, second_answer = first.get("answer"), second.get("answer")
                same_key = (isinstance(first_answer, int) and isinstance(second_answer, int)
                            and 0 <= first_answer < len(first.get("choices", []))
                            and 0 <= second_answer < len(second.get("choices", []))
                            and _norm(first["choices"][first_answer]) == _norm(second["choices"][second_answer]))
                if (similarity >= 0.85 and (len(common) >= 3 or same_key)) or (len(common) >= 3 and similarity >= 0.65):
                    warnings.append(f"near-copy[{topic_id}]: {first.get('id')} / {second.get('id')} similarity={similarity:.2f}, shared_choices={len(common)}")

    # 3. Answer leakage and overlap between lesson example/check/diagnostics.
    for subject, q in _items(content):
        qid = q.get("id", "?")
        explanation = str(q.get("explanation", ""))
        if subject.get("id") == "math" and str(qid).startswith("official-") and MATH_EXPLANATION_BOILERPLATE.search(explanation):
            errors.append(f"official-math-explanation-boilerplate[{qid}]: службовий вступ або хвіст у поясненні")
        if subject.get("id") == "ukrainian" and str(qid).startswith("official-") and len(explanation.strip()) < 90 and not UKRAINIAN_RULE_CUE.search(explanation):
            warnings.append(f"official-ukrainian-rule-vague[{qid}]: коротке пояснення не називає правила або значення")
        # Language-bank rewrite is the current stage; mathematical official banks
        # are audited by the separate Part D pass, and protected demo items retain
        # their legacy contract until that pass.
        if (qid.startswith("official-nmt24-ukrainian-") or qid.startswith("official-nmt24-history-")
                or qid.startswith("official-nmt26-ukr-") or qid.startswith("official-nmt26-hist-")
                or qid.startswith("official-nmt26-eng-") or qid.startswith("official-nmt24-english-")):
            for strict_code in strict_question_errors(q):
                errors.append(f"strict-official[{qid}]: {strict_code}")
        for quality_code in official_quality_errors(q):
            errors.append(f"{quality_code}[{qid}]")
        if str(q.get("id", "")).startswith("official-"):
            detail = q.get("detailed_explanation") or {}
            candidate_fields = {
                "explanation": str(q.get("explanation", "")),
                "idea": str(detail.get("idea", "")),
                "check": str(detail.get("check", "")),
                "steps": " ".join(map(str, detail.get("steps", []))),
                "distractor_notes": " ".join(map(str, (detail.get("distractor_notes") or {}).values())),
            }
            generic_fields = [field for field, value in candidate_fields.items()
                              if GENERIC_OFFICIAL_EXPLANATION.search(value)]
            if ANSWER_ONLY_WITH_POINTER.search(candidate_fields["explanation"]):
                generic_fields.append("answer_only_summary")
            if generic_fields:
                warnings.append(f"official-explanation-generic[{qid}]: узагальнений текст у {', '.join(generic_fields)}")
        choices = q.get("choices", [])
        answer = q.get("answer")
        detail = q.get("detailed_explanation")
        if str(q.get("source", "")).startswith(("zno-", "ucocyao-")) and re.search(r"рисун|графік|діаграм|схем|зображ", str(q.get("prompt", "")), re.I):
            if not q.get("illustration_svg") and not q.get("choice_svg") and not q.get("stimulus_id"):
                errors.append(f"official-missing-illustration[{qid}]: умова посилається на відсутню графіку")
        if qid not in PROTECTED_DEMO_IDS:
            if not isinstance(detail, dict):
                errors.append(f"detailed-explanation-missing[{qid}]: потрібен предметний розбір")
            else:
                steps = detail.get("steps", [])
                if not isinstance(steps, list) or not 2 <= len(steps) <= 5:
                    errors.append(f"detailed-steps[{qid}]: потрібно 2–5 кроків")
                notes = detail.get("distractor_notes", {})
                qtype = q.get("type", "single_choice")
                if qtype in {"single_choice", "cloze_choice"} and isinstance(answer, int):
                    expected = {str(i) for i in range(len(choices)) if i != answer}
                elif qtype == "multiple_choice" and isinstance(answer, list):
                    expected = {str(i) for i in range(len(choices)) if i not in answer}
                elif qtype == "matching" and isinstance(q.get("left"), list):
                    expected = {str(i) for i in range(len(q["left"]))}
                elif qtype == "ordering" and isinstance(q.get("items"), list):
                    expected = {str(i) for i in range(len(q["items"]))}
                elif qtype == "short_answer":
                    expected = {"common_errors"}
                else:
                    expected = set()
                if not isinstance(notes, dict) or set(notes) != expected:
                    errors.append(f"detailed-notes[{qid}]: потрібна окрема нотатка до кожного дистрактора")
                else:
                    values = list(notes.values())
                    for note in values:
                        if not isinstance(note, str) or not note.strip():
                            errors.append(f"detailed-note-empty[{qid}]")
                            continue
                        if GENERIC_DISTRACTOR_NOTE.search(note):
                            errors.append(f"detailed-note-template[{qid}]: шаблонна відмова замість пояснення помилки")
                        similarity = _fast_ratio(_norm(note), _norm(q.get("explanation", "")), 0.60)
                        if similarity > 0.60:
                            errors.append(f"detailed-note-repeats-solution[{qid}]: similarity={similarity:.2f}")
                    for i, first in enumerate(values):
                        for second in values[i + 1:]:
                            if _fast_ratio(_norm(first), _norm(second), 0.92) >= 0.92:
                                errors.append(f"detailed-notes-duplicate[{qid}]")
                                break
        if isinstance(answer, int) and 0 <= answer < len(choices):
            key = _literal_norm(choices[answer])
            if len(key) > 3:
                for field in ("hint", "prompt"):
                    if key in _literal_norm(q.get(field, "")):
                        errors.append(f"answer-leak[{qid}]: правильний варіант дослівно є в {field}")
        for field in ("prompt", "hint", "explanation", "error", "choices"):
            value = q.get(field, "")
            for text in value if isinstance(value, list) else [value]:
                if isinstance(text, str) and INTERNAL.search(text):
                    errors.append(f"internal-text[{qid}.{field}]: службова згадка для учня")

    for topic_id, topic in topics.items():
        lesson = topic.get("lesson")
        if not isinstance(lesson, dict):
            continue
        summary = lesson.get("summary", [])
        lesson_sentences = []
        for paragraph in [*lesson.get("explain_from_zero", []), *lesson.get("full_explanation", [])]:
            lesson_sentences.extend(_norm(s) for s in re.split(r"(?<=[.!?])\s+", str(paragraph)))
        for point in summary if isinstance(summary, list) else []:
            norm_point = _norm(point)
            for sentence in lesson_sentences:
                similarity = _fast_ratio(norm_point, sentence, 0.80)
                if similarity >= 0.80:
                    errors.append(f"summary-reuses-lesson[{topic_id}]: similarity={similarity:.2f}")
                    break
        subject = next((s for s in content.get("subjects", []) if any(t.get("id") == topic_id for t in s.get("topics", []))), None)
        if subject is None:
            continue
        check = next((q for q in subject.get("questions", []) if q.get("id") == lesson.get("check_question")), None)
        if check is None:
            continue
        example = lesson.get("worked_example", {})
        example_text = _norm(" ".join([str(example.get("prompt", "")), *map(str, example.get("steps", [])), str(example.get("answer", ""))]))
        check_key = _literal_norm(check.get("choices", [""])[check.get("answer", 0)])
        check_prompt = _norm(check.get("prompt", ""), numbers=True)
        example_literal = _literal_norm(" ".join([str(example.get("prompt", "")), *map(str, example.get("steps", [])), str(example.get("answer", ""))]))
        if check_prompt and (check_prompt in example_text or (len(check_key) > 3 and check_key in example_literal)):
            errors.append(f"lesson-answer-leak[{topic_id}/{check.get('id')}]: приклад підказує перевірку")
        for q in by_topic.get(topic_id, []):
            if q.get("id") == check.get("id") or "diagnostic" not in q.get("purposes", []):
                continue
            sim = _fast_ratio(_norm(check.get("prompt", ""), True), _norm(q.get("prompt", ""), True), 0.85)
            if sim >= 0.85:
                warnings.append(f"lesson-diagnostic-overlap[{topic_id}]: {check.get('id')} / {q.get('id')} similarity={sim:.2f}")
        # Any task of the topic must not be answered by the lesson text itself (found by Claude in 5.2:
        # "The invitations were sent" in the lesson vs e42/e58; box 5×4×3 = 60 vs m7; 3 and 5 tokens = 3/8 vs m24).
        lesson_literal = _literal_norm(" ".join([*map(str, lesson.get("explain_from_zero", [])), *map(str, lesson.get("full_explanation", [])),
                                                 str(example.get("prompt", "")), *map(str, example.get("steps", [])), str(example.get("answer", ""))]))
        lesson_segments = re.split(r"(?<=[.!?;])\s+", _literal_norm(" ".join([*map(str, lesson.get("explain_from_zero", [])), *map(str, lesson.get("full_explanation", [])),
                                                                                 str(example.get("prompt", "")), *map(str, example.get("steps", [])), str(example.get("answer", ""))])))
        example_numbers = set(re.findall(r"\d+", str(example.get("prompt", ""))))
        for q in by_topic.get(topic_id, []):
            if (topic_id, q.get("id", "")) in lesson_text_allow:
                continue
            choices = q.get("choices", [])
            key = _question_answer_text(q)
            if not key:
                continue
            prompt = str(q.get("prompt", ""))
            if q.get("type", "single_choice") in {"single_choice", "cloze_choice"} and "___" in prompt and len(key) >= 3:
                # the two words right before the gap + the key, e.g. "invitations were sent", "nora visits"
                words_before = re.findall(r"[\w']+", _literal_norm(prompt.split("___")[0]))
                for window in (2, 1):
                    before = words_before[-window:]
                    probe = " ".join([*before, _literal_norm(key)])
                    if before and len(probe) > 10 and re.search(r"(?<![\w'])" + re.escape(probe) + r"(?![\w'])", lesson_literal):
                        errors.append(f"lesson-text-answers[{topic_id}/{q.get('id')}]: «{probe}» уже є в тексті уроку")
                        break
            # Catch an answer given away by a distinctive phrase in one sentence.
            # Generic grammatical and historical vocabulary alone is insufficient.
            if len(_literal_norm(key)) >= 6:
                key_tokens, prompt_tokens = _meaningful_tokens(key), _meaningful_tokens(prompt)
                # Words already present in the task statement cannot be evidence
                # that the lesson reveals the answer; this especially matters
                # for matching items whose answer text repeats their stem.
                answer_only_tokens = key_tokens - _token_overlap(key_tokens, prompt_tokens)
                matched_segment = None
                for segment in lesson_segments:
                    segment_tokens = _meaningful_tokens(segment)
                    key_hits = _token_overlap(answer_only_tokens, segment_tokens)
                    prompt_hits = _token_overlap(prompt_tokens, segment_tokens)
                    # One shared word («року», «стоїть», «пів») is not evidence
                    # that a lesson gives away an answer. Require a distinctive
                    # answer phrase, plus at least two clues from the prompt.
                    distinctive_answer = len(key_hits) >= 2 or any(len(x) >= 4 for x in key_hits)
                    if distinctive_answer and len(prompt_hits) >= 2:
                        matched_segment = (key_hits, prompt_hits)
                        break
                if matched_segment:
                    errors.append(f"lesson-text-answers[{topic_id}/{q.get('id')}]: ключ і слова умови {sorted(matched_segment[0])}/{sorted(matched_segment[1])} вже підказані одним реченням уроку")
            q_numbers = set(re.findall(r"\d+", prompt))
            if len(q_numbers) >= 2 and q_numbers == example_numbers and _literal_norm(key) in lesson_literal:
                errors.append(f"lesson-text-answers[{topic_id}/{q.get('id')}]: ті самі числа й відповідь, що в розібраному прикладі")

    # 4. Answer distinguishability without subject knowledge: advisory heuristics only.
    for _, q in _items(content):
        choices = q.get("choices", [])
        answer = q.get("answer")
        if not isinstance(answer, int) or not 0 <= answer < len(choices) or len(choices) < 3:
            continue
        key = str(choices[answer])
        def lexical_text(value):
            # TeX command names are rendering syntax, not clues or explanatory length.
            return re.sub(r"\\[A-Za-z]+", " ", str(value))
        lengths = [len(_literal_norm(lexical_text(c))) for c in choices]
        other_lengths = [length for i, length in enumerate(lengths) if i != answer]
        prompt_words = {w for w in _norm(lexical_text(q.get("prompt", ""))).split() if len(w) >= 5}
        key_words = set(_norm(lexical_text(key)).split())
        distractor_words = set().union(*(set(_norm(lexical_text(c)).split()) for i, c in enumerate(choices) if i != answer))
        unique_prompt_match = (key_words & prompt_words) - distractor_words
        if unique_prompt_match:
            warnings.append(f"guessability[{q.get('id')}]: ключ повторює слова умови {sorted(unique_prompt_match)}")
        target_letter = re.search(r"букв[аиу]\s+[«\"“']?([а-яіїєґ])", str(q.get("prompt", "")), re.I)
        if target_letter:
            letter = target_letter.group(1).casefold()
            contains = [letter in str(choice).casefold() for choice in choices]
            if contains[answer] and sum(contains) == 1:
                warnings.append(f"guessability[{q.get('id')}]: лише правильний варіант містить потрібну літеру {letter}")
        absurd = re.compile(r"кольор|марсіан|інопланет|\b123456\b|\bніколи\b", re.I)
        bad = [str(c) for i, c in enumerate(choices) if i != answer and absurd.search(str(c))]
        if bad:
            warnings.append(f"guessability[{q.get('id')}]: можливий абсурдний дистрактор")

    # 5. Learner-facing language and mixed alphabets.
    for subject, q in _items(content):
        for field in ("hint", "explanation", "error"):
            if not CYRILLIC.search(str(q.get(field, ""))):
                errors.append(f"language[{q.get('id')}.{field}]: немає кирилиці")
        detail = q.get("detailed_explanation") or {}
        detail_texts = list(detail.get("steps", [])) + list((detail.get("distractor_notes") or {}).values())
        if q.get("id") not in PROTECTED_DEMO_IDS:
            for index, text in enumerate(detail_texts):
                if not CYRILLIC.search(str(text)):
                    errors.append(f"language[{q.get('id')}.detailed_explanation[{index}]]: немає кирилиці")
        for field in ("prompt", "hint", "explanation", "error", "choices"):
            value = q.get(field, "")
            for text in value if isinstance(value, list) else [value]:
                if isinstance(text, str):
                    for token in MIXED_TOKEN.findall(text):
                        errors.append(f"mixed-alphabet[{q.get('id')}.{field}]: підозрілий токен {token}")
        for field in ("left", "right", "items"):
            for text in q.get(field, []) if isinstance(q.get(field, []), list) else []:
                for token in MIXED_TOKEN.findall(str(text)):
                    errors.append(f"mixed-alphabet[{q.get('id')}.{field}]: підозрілий токен {token}")
        if q.get("stimulus_id") and q.get("stimulus_id") not in stimuli:
            errors.append(f"stimulus-missing[{q.get('id')}]: немає {q.get('stimulus_id')}")

    for guide_id, guide in content.get("task_guides", {}).items():
        for field in ("title", "steps", "traps", "time_tip"):
            value = guide.get(field, "")
            for index, text in enumerate(value if isinstance(value, list) else [value]):
                if not CYRILLIC.search(str(text)):
                    errors.append(f"language[task_guides.{guide_id}.{field}[{index}]]: немає кирилиці")

    # 6. Source integrity and history items needing an external citation.
    referenced: set[str] = set()
    for subject, q in _items(content):
        qid = q.get("id", "?")
        sid = q.get("source")
        if sid:
            referenced.add(sid)
            if sid not in sources:
                errors.append(f"source[{qid}]: невідоме джерело {sid}")
        stimulus = stimuli.get(q.get("stimulus_id"))
        if stimulus and stimulus.get("source"):
            referenced.add(stimulus["source"])
        if subject.get("id") == "history" and sid in {"owner-hmt-notes-2026", "vektor-demo"}:
            text = " ".join([str(q.get("prompt", "")), *map(str, q.get("choices", [])), str(q.get("explanation", ""))])
            named_entity = re.search(r"(Богдан Хмельницький|Пилип Орлик|Михайло Грушевський|Іван Виговський|Києво-Могилян|Перша світова|Друга світова|Акт Злуки|УНР|ЗУНР|Переяславськ\w*)", text, re.I)
            external_refs = [ref for ref in q.get("references", []) if ref in sources and sources[ref].get("url")]
            if (DATE_LIKE.search(text) or named_entity) and not external_refs:
                warnings.append(f"history-source-candidate[{qid}]: конкретна дата/ім’я з джерелом {sid}")
        for ref in q.get("references", []) if isinstance(q.get("references", []), list) else []:
            referenced.add(ref)
            if ref not in sources:
                errors.append(f"source[{qid}]: невідоме references {ref}")
    for topic_id, topic in topics.items():
        for item_type, item in [("topic", topic), ("lesson", topic.get("lesson", {}))]:
            if not isinstance(item, dict):
                continue
            sid = item.get("source")
            if sid:
                referenced.add(sid)
                if sid not in sources:
                    errors.append(f"source[{topic_id}.{item_type}]: невідоме джерело {sid}")
            for ref in item.get("references", []) if isinstance(item.get("references", []), list) else []:
                referenced.add(ref)
                if ref not in sources:
                    errors.append(f"source[{topic_id}.{item_type}]: невідоме references {ref}")
    for sid in referenced:
        source = sources.get(sid)
        if source and ("url" not in source or not str(source.get("url", "")).strip()) and sid not in {"vektor-demo", "owner-hmt-notes-2026"}:
            errors.append(f"source[{sid}]: для зовнішнього джерела потрібне поле url")

    for sid, stimulus in stimuli.items():
        body = f"{stimulus.get('title', '')} {stimulus.get('body', '')}"
        if stimulus.get("source") not in sources:
            errors.append(f"stimulus-source[{sid}]: невідоме джерело")
        if stimulus.get("subject") == "english" and not LATIN.search(body):
            errors.append(f"stimulus-language[{sid}]: англійський стимул без латиниці")
        if stimulus.get("subject") != "english" and not CYRILLIC.search(body):
            errors.append(f"stimulus-language[{sid}]: стимул потребує українського тексту")
        if INTERNAL.search(body):
            errors.append(f"stimulus-internal[{sid}]: службова згадка у матеріалі для учня")

    seen_cards: dict[str, str] = {}
    for card in content.get("cards", []):
        cid = card.get("id", "?")
        for quality_code in vocabulary_card_errors(card):
            errors.append(f"{quality_code}[{cid}]: англійській картці потрібне прикладне речення")
        front = _norm(card.get("front", ""))
        if front in seen_cards:
            errors.append(f"card-duplicate[{cid}]: повторює лицьовий бік {seen_cards[front]}")
        seen_cards[front] = cid
        for field in ("front", "back"):
            value = str(card.get(field, ""))
            if CARD_SERVICE_PREFIX.search(value):
                errors.append(f"card-service-prefix[{cid}.{field}]: службова вступна фраза")
            if field == "back" and card.get("subject") != "english" and not CYRILLIC.search(value):
                errors.append(f"card-language[{cid}.{field}]: немає українського тексту")
            if INTERNAL.search(value):
                errors.append(f"card-internal-text[{cid}.{field}]: службова згадка")
        if card.get("source") not in sources:
            errors.append(f"card-source[{cid}]: невідоме джерело {card.get('source')}")
        else:
            referenced.add(card["source"])

    for sid in referenced:
        source = sources.get(sid)
        if source and ("url" not in source or not str(source.get("url", "")).strip()) and sid not in {"vektor-demo", "owner-hmt-notes-2026"}:
            errors.append(f"source[{sid}]: для зовнішнього джерела потрібне поле url")

    # Exact duplicate official hints are often a sign that a generic prompt
    # was copied across items. Keep these as actionable warnings: a reviewer
    # must judge whether the wording is truly task-specific.
    warnings.extend(duplicate_official_hint_warnings(content))

    return errors, warnings


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--allowlist", type=Path, default=ALLOWLIST_PATH)
    args = parser.parse_args()
    content = load_content()
    errors, warnings = audit_content(content, args.allowlist)
    print(f"Аудит: {sum(len(s.get('questions', [])) for s in content.get('subjects', []))} завдань, {sum('lesson' in t for s in content.get('subjects', []) for t in s.get('topics', []))} уроків")
    print(f"Помилки: {len(errors)}; попередження-евристики: {len(warnings)}")
    for item in errors:
        print(f"ERROR {item}")
    for item in warnings:
        print(f"WARN  {item}")
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
