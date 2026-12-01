"""Loading and validation of the single seed-content source (data/seed_content.json)."""
from __future__ import annotations

import json
import re
from datetime import date
from pathlib import Path

from .graph import edges_from_topics, find_cycle

ROOT = Path(__file__).resolve().parents[2]
CONTENT_PATH = ROOT / "data" / "seed_content.json"
GENERATED_MATH_PATH = ROOT / "data" / "generated" / "math_items.json"
OFFICIAL_MATH_PATH = ROOT / "data" / "official" / "math" / "nmt-2026-demo.json"
OFFICIAL_MATH_DIR = ROOT / "data" / "official" / "math"
OFFICIAL_LANGUAGE_DIRS = {
    "ukrainian": ROOT / "data" / "official" / "ukrainian",
    "history": ROOT / "data" / "official" / "history",
    "english": ROOT / "data" / "official" / "english",
}
REVIEW_STATUSES = {"draft", "reviewed", "stale"}
# Where a question may be used. A question is selected for a scenario only if it carries
# that purpose explicitly; lesson checks and diagnostics never reach the demo exam unless
# they are also marked "exam".
QUESTION_PURPOSES = {"practice", "extra_practice", "lesson_check", "diagnostic", "exam"}
PROTECTED_DEMO_QUESTION_IDS = {"m1", "m2", "e1", "e2", "u1", "u2", "h1", "h2"}


def load_content(path: Path = CONTENT_PATH) -> dict:
    with path.open(encoding="utf-8") as handle:
        content = json.load(handle)
    # Generated items are a separate, reproducible artifact. Merge them only for the
    # canonical project content; explicit test/temporary files stay self-contained.
    if path.resolve() == CONTENT_PATH.resolve() and GENERATED_MATH_PATH.is_file():
        bank = json.loads(GENERATED_MATH_PATH.read_text(encoding="utf-8"))
        if bank.get("format") != "vektor-generated-math" or bank.get("version") != 1:
            raise ValueError("Невідомий формат data/generated/math_items.json")
        math_subject = next((row for row in content["subjects"] if row.get("id") == "math"), None)
        if math_subject is None:
            raise ValueError("У seed_content.json немає предмета math")
        existing = {row.get("id") for row in math_subject["questions"]}
        duplicates = existing & {row.get("id") for row in bank.get("questions", [])}
        if duplicates:
            raise ValueError(f"ID згенерованих завдань дублюються: {sorted(duplicates)[:5]}")
        math_subject["questions"].extend(bank.get("questions", []))
        content["math_misconceptions"] = bank.get("misconceptions", [])
        skill_map = dict(content.get("math_question_skill_overrides", {}))
        for question in math_subject["questions"]:
            if question.get("skills"):
                skill_map[question["id"]] = question["skills"]
        content["math_question_skills"] = skill_map
        official_files = sorted(path for path in OFFICIAL_MATH_DIR.glob("*.json")
                                if path.name != "index.json") if OFFICIAL_MATH_DIR.is_dir() else []
        for official_path in official_files:
            official = json.loads(official_path.read_text(encoding="utf-8"))
            if official.get("format") != "vektor-official-math" or official.get("version") != 1:
                raise ValueError(f"Невідомий формат офіційного банку {official_path.name}")
            official_questions = official.get("questions", [])
            duplicates = {q.get("id") for q in math_subject["questions"]} & {q.get("id") for q in official_questions}
            if duplicates:
                raise ValueError(f"ID офіційних завдань дублюються: {sorted(duplicates)[:5]}")
            math_subject["questions"].extend(official_questions)
            official_source = official.get("source")
            if not isinstance(official_source, dict) or not official_source.get("id"):
                raise ValueError(f"В офіційному банку {official_path.name} немає опису джерела")
            if official_source["id"] not in {row.get("id") for row in content.get("sources", [])}:
                content.setdefault("sources", []).append(official_source)
        # Other official subject banks use the same provenance contract but are
        # kept outside the math index. They are merged only when their subject
        # exists in the canonical seed, and remain draft/pilot_scope=false.
        for subject_id, official_dir in OFFICIAL_LANGUAGE_DIRS.items():
            subject = next((row for row in content["subjects"] if row.get("id") == subject_id), None)
            if subject is None or not official_dir.is_dir():
                continue
            for official_path in sorted(official_dir.glob("*.json")):
                if official_path.name == "index.json":
                    continue
                official = json.loads(official_path.read_text(encoding="utf-8"))
                expected_format = f"vektor-official-{subject_id}"
                if official.get("format") != expected_format or official.get("version") != 1:
                    raise ValueError(f"Невідомий формат офіційного банку {official_path.name}")
                official_questions = official.get("questions", [])
                duplicates = {q.get("id") for q in subject["questions"]} & {q.get("id") for q in official_questions}
                if duplicates:
                    raise ValueError(f"ID офіційних завдань дублюються: {sorted(duplicates)[:5]}")
                subject["questions"].extend(official_questions)
                official_source = official.get("source")
                if not isinstance(official_source, dict) or not official_source.get("id"):
                    raise ValueError(f"У банку {official_path.name} немає опису джерела")
                if official_source["id"] not in {row.get("id") for row in content.get("sources", [])}:
                    content.setdefault("sources", []).append(official_source)
    return content


def all_topics(content: dict) -> list[dict]:
    return [topic for subject in content["subjects"] for topic in subject["topics"]]


def validate_content(content: dict) -> list[str]:
    """Return human-readable problems; an empty list means the content is usable."""
    problems: list[str] = []
    bkt = content.get("models", {}).get("bkt", {})
    for key in ("version", "p_init", "slip", "guess", "learn"):
        if key not in bkt:
            problems.append(f"models.bkt: немає поля {key}")
    for key in ("p_init", "slip", "guess", "learn"):
        value = bkt.get(key)
        if isinstance(value, (int, float)) and not 0 < value < 1:
            problems.append(f"models.bkt.{key} має бути в (0, 1)")
    if bkt.get("slip", 0) + bkt.get("guess", 0) >= 1:
        problems.append("models.bkt: slip + guess має бути < 1, інакше правильна відповідь не свідчить про знання")

    source_ids = {source["id"] for source in content.get("sources", [])}
    for source in content.get("sources", []):
        if source.get("status") not in REVIEW_STATUSES:
            problems.append(f"джерело {source['id']}: status має бути draft / reviewed / stale")
        problems.extend(_check_reviewed_at(f"джерело {source['id']}", source))
    math_skill_rows = content.get("math_skills", [])
    math_skill_by_id = {row.get("id"): row for row in math_skill_rows if isinstance(row, dict)}
    if not 20 <= len(math_skill_by_id) <= 50:
        problems.append(f"math_skills: має бути 20–50 унікальних навичок, отримано {len(math_skill_by_id)}")
    skill_edges: dict[str, list[str]] = {}
    for skill_id, skill in math_skill_by_id.items():
        if not skill_id.startswith("math.skill.") or not str(skill.get("title_uk", "")).strip():
            problems.append(f"навичка {skill_id}: потрібні id math.skill.* і title_uk")
        requires = skill.get("requires", [])
        rationale = skill.get("rationale_uk", {})
        if not isinstance(requires, list) or len(requires) != len(set(requires)):
            problems.append(f"навичка {skill_id}: requires має бути списком без повторів")
            requires = []
        if not isinstance(rationale, dict):
            problems.append(f"навичка {skill_id}: rationale_uk має бути словником за передумовою")
            rationale = {}
        for parent in requires:
            if parent not in math_skill_by_id:
                problems.append(f"навичка {skill_id}: невідома передумова {parent}")
            if not str(rationale.get(parent, "")).strip():
                problems.append(f"навичка {skill_id}: ребро до {parent} не має rationale_uk")
        if set(rationale) != set(requires):
            problems.append(f"навичка {skill_id}: rationale_uk має точно відповідати requires")
        if skill.get("status") != "draft":
            problems.append(f"навичка {skill_id}: status має бути draft")
        problems.extend(_check_reviewed_at(f"навичка {skill_id}", skill))
        skill_edges[skill_id] = list(requires)
    cycle = find_cycle(skill_edges)
    if cycle:
        problems.append("цикл у графі навичок: " + " -> ".join(cycle))
    stimulus_ids: set[str] = set()
    valid_subjects = {s.get("id") for s in content.get("subjects", [])}
    for stimulus in content.get("stimuli", []):
        sid = stimulus.get("id", "?")
        if sid in stimulus_ids:
            problems.append(f"повторний id стимулу: {sid}")
        stimulus_ids.add(sid)
        if stimulus.get("subject") not in valid_subjects:
            problems.append(f"стимул {sid}: невідомий предмет")
        if stimulus.get("kind") not in {"text", "table", "map_description", "source_excerpt"}:
            problems.append(f"стимул {sid}: невідомий kind")
        for field in ("title", "body"):
            if not str(stimulus.get(field, "")).strip():
                problems.append(f"стимул {sid}: порожнє поле {field}")
        if stimulus.get("source") not in source_ids:
            problems.append(f"стимул {sid}: невідоме джерело")
        if stimulus.get("status") != "draft":
            problems.append(f"стимул {sid}: status має бути draft")
        problems.extend(_check_reviewed_at(f"стимул {sid}", stimulus))
    task_guides = content.get("task_guides", {})
    if not isinstance(task_guides, dict):
        problems.append("task_guides має бути словником за ключем subject:type")
        task_guides = {}
    for guide_id, guide in task_guides.items():
        if not isinstance(guide, dict) or not str(guide.get("title", "")).strip():
            problems.append(f"task guide {guide_id}: потрібна назва")
            continue
        for field in ("steps", "traps"):
            values = guide.get(field)
            if not isinstance(values, list) or len(values) < 2 or any(not str(x).strip() for x in values):
                problems.append(f"task guide {guide_id}: {field} має містити щонайменше 2 непорожні пункти")
        if not str(guide.get("time_tip", "")).strip():
            problems.append(f"task guide {guide_id}: потрібна порада щодо часу")
    seen: set[str] = set()
    topic_ids = {topic["id"] for topic in all_topics(content)}
    math_topic_ids = {topic["id"] for subject in content.get("subjects", []) if subject.get("id") == "math" for topic in subject.get("topics", [])}
    for skill_id, skill in math_skill_by_id.items():
        if skill.get("topic") not in math_topic_ids:
            problems.append(f"навичка {skill_id}: невідома математична тема {skill.get('topic')}")
    skill_coverage = {skill_id: 0 for skill_id in math_skill_by_id}
    question_skill_map = content.get("math_question_skills", content.get("math_question_skill_overrides", {}))
    all_questions = [q for subject in content.get("subjects", []) for q in subject.get("questions", [])]
    error_types = content.get("error_types", [])
    misconception_rows = content.get("math_misconceptions", [])
    misconception_by_id = {row.get("id"): row for row in misconception_rows if isinstance(row, dict)}
    for misconception_id, misconception in misconception_by_id.items():
        if not misconception_id.startswith("misconception.math."):
            problems.append(f"типове хибне уявлення {misconception_id}: id має починатися з misconception.math.")
        for field in ("title_uk", "description_uk", "example_uk", "remediation_uk"):
            if not str(misconception.get(field, "")).strip():
                problems.append(f"типове хибне уявлення {misconception_id}: порожнє поле {field}")
        related = misconception.get("related_skills", [])
        if not isinstance(related, list) or not related:
            problems.append(f"типове хибне уявлення {misconception_id}: потрібні related_skills")
        else:
            for skill_id in related:
                if skill_id not in math_skill_by_id:
                    problems.append(f"типове хибне уявлення {misconception_id}: невідома пов’язана навичка {skill_id}")
        if misconception.get("status") != "draft":
            problems.append(f"типове хибне уявлення {misconception_id}: status має бути draft")
        problems.extend(_check_reviewed_at(f"типове хибне уявлення {misconception_id}", misconception))
    error_type_by_id = {}
    for error_type in error_types:
        error_id = error_type.get("id", "?")
        if error_id in error_type_by_id:
            problems.append(f"повторний id типу помилки: {error_id}")
        error_type_by_id[error_id] = error_type
        if error_type.get("subject") not in {s.get("id") for s in content.get("subjects", [])}:
            problems.append(f"тип помилки {error_id}: невідомий предмет {error_type.get('subject')}")
        if not str(error_type.get("title", "")).strip() or not str(error_type.get("description", "")).strip():
            problems.append(f"тип помилки {error_id}: потрібні title і description")
        if error_type.get("status") != "draft":
            problems.append(f"тип помилки {error_id}: status має бути draft")
        for misconception_id in error_type.get("misconceptions", []):
            if misconception_id not in misconception_by_id:
                problems.append(f"тип помилки {error_id}: невідоме хибне уявлення {misconception_id}")
    used_error_types: set[str] = set()
    used_task_guides: set[str] = set()

    for subject in content.get("subjects", []):
        prompts: dict[str, str] = {}
        for topic in subject.get("topics", []):
            tid = topic["id"]
            if tid in seen:
                problems.append(f"повторний id: {tid}")
            seen.add(tid)
            if "mastery" in topic:
                problems.append(f"{tid}: поле mastery заборонене — освоєння рахується лише зі спроб")
            for req in topic.get("requires", []):
                if req not in topic_ids:
                    problems.append(f"{tid}: невідома передумова {req}")
                if req == tid:
                    problems.append(f"{tid}: тема не може вимагати саму себе")
            problems.extend(_check_meta(tid, topic, source_ids))
            if "lesson" in topic:
                problems.extend(_check_lesson(tid, topic["lesson"], subject, source_ids))
        for question in subject.get("questions", []):
            qid = question.get("id", "?")
            if qid in seen:
                problems.append(f"повторний id: {qid}")
            seen.add(qid)
            if subject.get("id") == "math" and re.search(r"нерівн", str(question.get("prompt", "")), re.IGNORECASE):
                if question.get("topic") != "math.inequalities":
                    problems.append(f"{qid}: умова про нерівність має належати темі math.inequalities")
                inequality_skills = question.get("skills") or question_skill_map.get(qid, [])
                if not any(math_skill_by_id.get(skill_id, {}).get("topic") == "math.inequalities" for skill_id in inequality_skills):
                    problems.append(f"{qid}: умова про нерівність має містити навичку теми math.inequalities")
            if question.get("topic") not in topic_ids:
                problems.append(f"{qid}: невідома тема {question.get('topic')}")
            elif not question["topic"].startswith(_prefix(subject["id"])):
                problems.append(f"{qid}: тема з іншого предмета")
            if subject.get("id") == "math":
                question_skills = question.get("skills") or question_skill_map.get(qid)
                if not isinstance(question_skills, list) or not 1 <= len(question_skills) <= 3:
                    problems.append(f"{qid}: математичне питання має містити 1–3 навички")
                    question_skills = []
                if len(question_skills) != len(set(question_skills)):
                    problems.append(f"{qid}: повторна навичка в Q-рядку")
                for skill_id in question_skills:
                    skill = math_skill_by_id.get(skill_id)
                    if not skill:
                        problems.append(f"{qid}: невідома навичка {skill_id}")
                    else:
                        skill_coverage[skill_id] += 1
                        if skill.get("topic") != question.get("topic"):
                            problems.append(f"{qid}: навичка {skill_id} належить темі {skill.get('topic')}, не {question.get('topic')}")
            qtype = question.get("type", "single_choice")
            choices = question.get("choices", [])
            answer = question.get("answer")
            if question.get("template_id"):
                if question.get("source") != "author-template":
                    problems.append(f"{qid}: згенероване завдання має source author-template")
                if not isinstance(question.get("skills"), list) or not question["skills"]:
                    problems.append(f"{qid}: згенероване завдання має перелік skills")
                if qtype in {"single_choice", "cloze_choice"}:
                    tags = question.get("choice_misconceptions")
                    if not isinstance(tags, list) or len(tags) != len(choices):
                        problems.append(f"{qid}: choice_misconceptions має відповідати варіантам")
                    else:
                        if not isinstance(answer, int) or not 0 <= answer < len(tags):
                            problems.append(f"{qid}: ключ не індексує choice_misconceptions")
                        elif sum(tag is None for tag in tags) != 1 or tags[answer] is not None:
                            problems.append(f"{qid}: рівно один choice_misconceptions має відповідати ключу")
                        for tag in tags:
                            if tag is not None and tag not in misconception_by_id:
                                problems.append(f"{qid}: невідоме хибне уявлення {tag}")
                elif qtype == "short_answer":
                    wrong_values = question.get("known_wrong_values")
                    if not isinstance(wrong_values, list) or not wrong_values:
                        problems.append(f"{qid}: коротка відповідь має містити known_wrong_values")
                    else:
                        vals = [str(row.get("value")) for row in wrong_values]
                        if len(vals) != len(set(vals)) or str(question.get("answer")) in vals:
                            problems.append(f"{qid}: відомі хибні значення мають бути різними від ключа")
                        for row in wrong_values:
                            if row.get("misconception_id") not in misconception_by_id:
                                problems.append(f"{qid}: невідоме хибне уявлення відомого хибного значення")
            used_task_guides.add(f"{subject.get('id')}:{qtype}")
            choices = question.get("choices", [])
            answer = question.get("answer")
            option_indices: set[int] = set()
            if qtype in {"single_choice", "cloze_choice"}:
                if not isinstance(choices, list) or len(choices) < 2:
                    problems.append(f"{qid}: менше двох варіантів")
                elif len(set(choices)) != len(choices):
                    problems.append(f"{qid}: однакові варіанти відповіді")
                if not isinstance(answer, int) or not isinstance(choices, list) or not 0 <= answer < len(choices):
                    problems.append(f"{qid}: індекс відповіді поза межами")
                elif isinstance(answer, int):
                    option_indices = set(range(len(choices))) - {answer}
            elif qtype == "multiple_choice":
                if not isinstance(choices, list) or len(choices) < 3 or len(set(choices)) != len(choices):
                    problems.append(f"{qid}: multiple_choice потребує щонайменше 3 різних варіантів")
                selected = question.get("select")
                if not isinstance(answer, list) or not isinstance(selected, int) or len(answer) != selected or len(set(answer)) != selected:
                    problems.append(f"{qid}: multiple_choice answer має бути списком з select різних ключів")
                elif any(not isinstance(i, int) or i < 0 or i >= len(choices) for i in answer):
                    problems.append(f"{qid}: multiple_choice ключ поза межами choices")
                else:
                    option_indices = set(range(len(choices))) - set(answer)
            elif qtype == "matching":
                left, right = question.get("left"), question.get("right")
                if not isinstance(left, list) or not 2 <= len(left) <= 5 or not isinstance(right, list) or len(right) < len(left) + 1:
                    problems.append(f"{qid}: matching потребує 2–5 елементів ліворуч і щонайменше один зайвий праворуч")
                if not isinstance(answer, dict) or (isinstance(left, list) and set(answer) != {str(i) for i in range(len(left))}):
                    problems.append(f"{qid}: matching answer має містити відповідність для кожного рядка")
                elif isinstance(right, list):
                    values = list(answer.values())
                    if len(set(values)) != len(values) or any(not isinstance(i, int) or i < 0 or i >= len(right) for i in values):
                        problems.append(f"{qid}: matching ключі мають бути різними індексами right у межах списку")
            elif qtype == "ordering":
                items = question.get("items")
                if not isinstance(items, list) or not 3 <= len(items) <= 5 or not isinstance(answer, list) or sorted(answer) != list(range(len(items))):
                    problems.append(f"{qid}: ordering answer має бути перестановкою всіх items")
                elif question.get("scoring") not in (None, "history_endpoints_2026"):
                    problems.append(f"{qid}: невідоме правило нарахування балів ordering")
            elif qtype == "short_answer":
                if subject.get("id") != "math" or not isinstance(answer, (str, int, float)) or isinstance(answer, bool):
                    problems.append(f"{qid}: short_answer дозволений лише для математики й потребує числового ключа")
            else:
                problems.append(f"{qid}: невідомий type {qtype}")
            for key in ("prompt", "explanation", "hint"):
                if not str(question.get(key, "")).strip():
                    problems.append(f"{qid}: порожнє поле {key}")
                problems.extend(_check_learner_text(f"{qid}.{key}", question.get(key, "")))
            # `error` is shown to the learner after a wrong answer ("Можливий тип помилки: …").
            if not re.search(r"[А-Яа-яІіЇїЄєҐґ]", str(question.get("error", ""))):
                problems.append(f"{qid}: мітка error має бути українською (її бачить учень), зараз «{question.get('error')}»")
            for index, choice in enumerate(choices if isinstance(choices, list) else []):
                problems.extend(_check_learner_text(f"{qid}.choices[{index}]", choice))
            for field in ("left", "right", "items"):
                values = question.get(field, [])
                if isinstance(values, list):
                    for index, value in enumerate(values):
                        problems.extend(_check_learner_text(f"{qid}.{field}[{index}]", value))
            prompt_key = " ".join(str(question.get("prompt", "")).casefold().split())
            if prompt_key in prompts:
                problems.append(f"{qid}: повторне формулювання prompt у предметі (також {prompts[prompt_key]})")
            else:
                prompts[prompt_key] = qid
            problems.extend(_check_meta(qid, question, source_ids))
            references = question.get("references", [])
            if not isinstance(references, list):
                problems.append(f"{qid}: references мають бути списком id джерел")
            else:
                problems.extend(f"{qid}: невідоме джерело в references {ref}" for ref in references if ref not in source_ids)
            problems.extend(_check_purposes(qid, question))
            if question.get("stimulus_id") and question.get("stimulus_id") not in stimulus_ids:
                problems.append(f"{qid}: stimulus_id не посилається на наявний стимул")
            purposes = question.get("purposes") or []
            if "lesson_check" in purposes and "diagnostic" in purposes:
                problems.append(f"{qid}: lesson_check і diagnostic взаємовиключні")
            error_type_id = question.get("error_type")
            if not error_type_id:
                problems.append(f"{qid}: немає обов’язкового error_type")
            elif error_type_id not in error_type_by_id:
                problems.append(f"{qid}: невідомий тип помилки {error_type_id}")
            elif error_type_by_id[error_type_id].get("subject") != subject.get("id"):
                problems.append(f"{qid}: тип помилки {error_type_id} належить іншому предмету")
            else:
                used_error_types.add(error_type_id)
            detail = question.get("detailed_explanation")
            if question.get("id") not in PROTECTED_DEMO_QUESTION_IDS and detail is None:
                problems.append(f"{qid}: потрібен детальний розбір до кожного недемозавдання")
            if detail is not None:
                if not isinstance(detail, dict) or not isinstance(detail.get("steps"), list) or not isinstance(detail.get("distractor_notes"), dict):
                    problems.append(f"{qid}: detailed_explanation має містити steps і distractor_notes")
                else:
                    if not 2 <= len(detail["steps"]) <= 5:
                        problems.append(f"{qid}: detailed_explanation.steps мають містити 2–5 кроків")
                    if qtype in {"single_choice", "cloze_choice", "multiple_choice"}:
                        expected = {str(i) for i in option_indices}
                    elif qtype == "matching" and isinstance(question.get("left"), list):
                        expected = {str(i) for i in range(len(question["left"]))}
                    elif qtype == "ordering" and isinstance(question.get("items"), list):
                        expected = {str(i) for i in range(len(question["items"]))}
                    elif qtype == "short_answer":
                        expected = {"common_errors"}
                    else:
                        expected = set()
                    notes = detail["distractor_notes"]
                    if set(notes) != expected:
                        problems.append(f"{qid}: потрібна окрема нотатка для кожного дистрактора")
                    for index, note in notes.items():
                        if not isinstance(note, str) or not note.strip():
                            problems.append(f"{qid}: порожня нотатка до варіанта {index}")
                        else:
                            problems.extend(_check_learner_text(f"{qid}.detailed_explanation[{index}]", note))
        lesson_checks = {t["lesson"].get("check_question") for t in subject.get("topics", []) if isinstance(t.get("lesson"), dict)}
        for question in subject.get("questions", []):
            purposes = question.get("purposes") or []
            if "lesson_check" in purposes and question.get("id") not in lesson_checks:
                problems.append(f"{question.get('id')}: purpose lesson_check, але жоден урок не посилається на це завдання")
        if subject.get("id") == "math" and any(q.get("template_id") for q in subject.get("questions", [])):
            for topic in subject.get("topics", []):
                generated = [q for q in subject["questions"] if q.get("template_id") and q.get("topic") == topic["id"]]
                if not generated:
                    continue
                practice = sum("practice" in (q.get("purposes") or []) for q in generated)
                extra = sum("extra_practice" in (q.get("purposes") or []) for q in generated)
                diagnostic = sum("diagnostic" in (q.get("purposes") or []) for q in generated)
                if practice < 3 or practice + extra < 12 or diagnostic < 3:
                    problems.append(f"{topic['id']}: генераторне покриття {practice} звичайних / {extra} додаткових / {diagnostic} діагностичних; потрібно ≥3 / ≥12 загалом / ≥3")

    card_ids: set[str] = set()
    for guide_id in sorted(used_task_guides - set(task_guides)):
        problems.append(f"немає task guide для {guide_id}")
    for skill_id, count in skill_coverage.items():
        if count < 4:
            problems.append(f"навичка {skill_id}: покрита лише {count} завданнями; потрібно щонайменше 4")
    for card in content.get("cards", []):
        cid = card.get("id", "?")
        if cid in card_ids or cid in seen:
            problems.append(f"повторний id картки: {cid}")
        card_ids.add(cid)
        if card.get("subject") not in {s.get("id") for s in content.get("subjects", [])}:
            problems.append(f"картка {cid}: невідомий предмет")
        if card.get("topic") not in topic_ids:
            problems.append(f"картка {cid}: невідома тема {card.get('topic')}")
        if card.get("source") not in source_ids:
            problems.append(f"картка {cid}: невідоме джерело {card.get('source')}")
        for key in ("front", "back"):
            if not str(card.get(key, "")).strip():
                problems.append(f"картка {cid}: порожнє поле {key}")
            elif key == "back" and card.get("subject") != "english":
                problems.extend(_check_learner_text(f"картка {cid}.{key}", card[key]))
        if card.get("status") != "draft":
            problems.append(f"картка {cid}: status має бути draft")
        problems.extend(_check_reviewed_at(f"картка {cid}", card))

    cycle = find_cycle(edges_from_topics(all_topics(content)))
    if cycle:
        problems.append("цикл у графі передумов: " + " -> ".join(cycle))
    for error_type in error_types:
        if error_type.get("id") not in used_error_types and not error_type.get("allow_unused"):
            problems.append(f"тип помилки {error_type.get('id')}: не використовується жодним завданням")
    questions_by_topic = {}
    for question in all_questions:
        questions_by_topic.setdefault(question.get("topic"), []).append(question)
    prerequisite_ids = {req for topic in all_topics(content) for req in topic.get("requires", [])}
    for topic in all_topics(content):
        if topic.get("requires"):
            practice_count = sum("practice" in (q.get("purposes") or []) for q in questions_by_topic.get(topic["id"], []))
            if practice_count < 2:
                problems.append(f"{topic['id']}: тема з requires має лише {practice_count} завдань practice; потрібно щонайменше 2")
        practice_count = sum("practice" in (q.get("purposes") or []) for q in questions_by_topic.get(topic["id"], []))
        if practice_count < 4 and not topic.get("external_only"):
            problems.append(f"{topic['id']}: лише {practice_count} завдань practice; потрібно щонайменше 4")
        if topic["id"] in prerequisite_ids:
            diagnostic_count = sum("diagnostic" in (q.get("purposes") or []) for q in questions_by_topic.get(topic["id"], []))
            if diagnostic_count < 2:
                problems.append(f"{topic['id']}: тема-передумова має лише {diagnostic_count} завдань diagnostic; потрібно щонайменше 2 різні")
    # Check the full subject-practice pool, including fixed demo questions that are also
    # tagged practice. The demo items themselves remain unchanged.
    for subject in content.get("subjects", []):
        pool = [q for q in subject.get("questions", []) if "practice" in (q.get("purposes") or [])]
        if pool:
            counts = [sum(q.get("answer") == i for q in pool) for i in range(4)]
            limit = int(len(pool) * 0.40)
            if max(counts) > limit:
                problems.append(f"{subject.get('id')}: позиція правильної відповіді перевищує 40% ({counts}; межа {limit})")
    return problems


LESSON_KEYS = {
    "explain_from_zero", "full_explanation", "worked_example", "worked_examples", "common_errors",
    "check_question", "references", "status", "source", "reviewed_at", "summary",
    # Set by scripts/import_pilot_review.py together with status «reviewed» (teacher's name).
    "reviewed_by",
}


def _texts(value) -> bool:
    """A non-empty list of non-empty strings."""
    return isinstance(value, list) and bool(value) and all(isinstance(x, str) and x.strip() for x in value)


def _check_lesson(topic_id: str, lesson, subject: dict, source_ids: set[str]) -> list[str]:
    """Lesson blocks: from-zero text, full text, worked example, common errors, check question."""
    where = f"{topic_id}.lesson"
    if not isinstance(lesson, dict):
        return [f"{where}: має бути об’єктом"]
    problems = [f"{where}: невідоме поле {key}" for key in sorted(set(lesson) - LESSON_KEYS)]
    for key in ("explain_from_zero", "full_explanation", "worked_example", "common_errors"):
        problems.extend(_check_learner_text(f"{where}.{key}", lesson.get(key, "")))
    for key in ("explain_from_zero", "full_explanation"):
        if not _texts(lesson.get(key)):
            problems.append(f"{where}.{key}: потрібен непорожній список абзаців")
    if "summary" in lesson:
        summary = lesson["summary"]
        if not isinstance(summary, list) or not 3 <= len(summary) <= 7:
            problems.append(f"{where}.summary: потрібно від 3 до 7 пунктів")
        else:
            for i, item in enumerate(summary):
                problems.extend(_check_learner_text(f"{where}.summary[{i}]", item))
    examples = [lesson.get("worked_example")]
    additional = lesson.get("worked_examples", [])
    if not isinstance(additional, list):
        problems.append(f"{where}.worked_examples: очікується список прикладів")
        additional = []
    examples.extend(additional)
    for i, example in enumerate(examples):
        label = f"{where}.worked_example" if i == 0 else f"{where}.worked_examples[{i-1}]"
        if not isinstance(example, dict):
            problems.append(f"{label}: потрібен об’єкт з prompt, steps, answer")
            continue
        for key in ("prompt", "answer"):
            if not str(example.get(key, "")).strip():
                problems.append(f"{label}: порожнє поле {key}")
        if not _texts(example.get("steps")):
            problems.append(f"{label}.steps: потрібен непорожній список кроків")
    errors = lesson.get("common_errors")
    if not isinstance(errors, list) or not errors:
        problems.append(f"{where}.common_errors: потрібна хоча б одна типова помилка")
    else:
        for i, item in enumerate(errors):
            if not isinstance(item, dict) or not all(str(item.get(k, "")).strip() for k in ("mistake", "why")):
                problems.append(f"{where}.common_errors[{i}]: потрібні поля mistake і why")
    check_id = lesson.get("check_question")
    check = next((q for q in subject.get("questions", []) if q.get("id") == check_id), None)
    if check is None:
        problems.append(f"{where}.check_question: немає завдання {check_id} у предметі {subject.get('id')}")
    elif check.get("topic") != topic_id:
        problems.append(f"{where}.check_question: завдання {check_id} належить до теми {check.get('topic')}, а не {topic_id}")
    elif "lesson_check" not in (check.get("purposes") or []):
        problems.append(f"{where}.check_question: завдання {check_id} не позначене purpose lesson_check")
    references = lesson.get("references", [])
    if not isinstance(references, list):
        problems.append(f"{where}.references: має бути списком id джерел")
    else:
        problems.extend(f"{where}: невідоме джерело в references {ref}" for ref in references if ref not in source_ids)
    problems.extend(_check_meta(where, lesson, source_ids))
    return problems


_INTERNAL_LEARNER_TERMS = re.compile(r"конспект\w*|у\s+джерелі\s+автора|gemini", re.IGNORECASE)


def _check_learner_text(where: str, value) -> list[str]:
    """Reject author workflow notes from text shown to learners."""
    if isinstance(value, str):
        return [f"{where}: службова згадка не може бути в тексті для учня"] if _INTERNAL_LEARNER_TERMS.search(value) else []
    if isinstance(value, dict):
        return [problem for key, item in value.items() for problem in _check_learner_text(f"{where}.{key}", item)]
    if isinstance(value, list):
        return [problem for index, item in enumerate(value) for problem in _check_learner_text(f"{where}[{index}]", item)]
    return []


def _prefix(subject_id: str) -> str:
    return {"math": "math.", "english": "eng.", "ukrainian": "ukr.", "history": "hist."}.get(subject_id, subject_id + ".")


def _check_meta(item_id: str, item: dict, source_ids: set[str]) -> list[str]:
    problems = []
    if item.get("status") not in REVIEW_STATUSES:
        problems.append(f"{item_id}: status має бути draft / reviewed / stale")
    if item.get("source") not in source_ids:
        problems.append(f"{item_id}: невідоме джерело {item.get('source')}")
    problems.extend(_check_reviewed_at(item_id, item))
    return problems


def _check_purposes(item_id: str, question: dict) -> list[str]:
    purposes = question.get("purposes")
    if not isinstance(purposes, list) or not purposes:
        return [f"{item_id}: потрібен непорожній список purposes ({', '.join(sorted(QUESTION_PURPOSES))})"]
    problems = [f"{item_id}: невідоме призначення {p}" for p in purposes if p not in QUESTION_PURPOSES]
    if len(set(purposes)) != len(purposes):
        problems.append(f"{item_id}: повторне призначення в purposes")
    return problems


def _check_reviewed_at(item_id: str, item: dict) -> list[str]:
    """`reviewed_at` is mandatory: null only for draft, otherwise a real ISO date (YYYY-MM-DD)."""
    if "reviewed_at" not in item:
        return [f"{item_id}: немає поля reviewed_at (для draft допускається null)"]
    value = item["reviewed_at"]
    if value is None:
        if item.get("status") == "draft":
            return []
        return [f"{item_id}: reviewed_at = null дозволено лише для draft, а статус {item.get('status')}"]
    if not isinstance(value, str):
        return [f"{item_id}: reviewed_at має бути датою YYYY-MM-DD або null"]
    try:
        parsed = date.fromisoformat(value)
    except ValueError:
        return [f"{item_id}: reviewed_at «{value}» не є коректною датою YYYY-MM-DD"]
    if parsed.isoformat() != value:
        return [f"{item_id}: reviewed_at «{value}» має бути у форматі YYYY-MM-DD"]
    if parsed > date.today():
        return [f"{item_id}: reviewed_at {value} у майбутньому"]
    # «reviewed» is set only by import scripts run with a named teacher; never without a name (guard against AI self-review).
    if item.get("status") == "reviewed" and not (isinstance(item.get("reviewed_by"), str) and item["reviewed_by"].strip()):
        return [f"{item_id}: статус reviewed потребує імені рецензента в reviewed_by"]
    return []
