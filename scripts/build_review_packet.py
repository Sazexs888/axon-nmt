#!/usr/bin/env python3
"""Build docs/LESSON_REVIEW_PACKET.md from data/seed_content.json.

The packet is a printable document for subject teachers, not a data source: the app
keeps reading data/seed_content.json only. Regenerate after any lesson or task edit:

    python3 scripts/build_review_packet.py          # write the packet
    python3 scripts/build_review_packet.py --check  # exit 1 if the packet is outdated
"""
import argparse
import base64
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.app.content import load_content, validate_content  # noqa: E402
from scripts.generate_items import generate  # noqa: E402

OUT = ROOT / "docs" / "LESSON_REVIEW_PACKET.md"
LETTERS = "АБВГДЕ"
OPTION_LETTERS = "АБВГҐДЕЄЖЗИІЇЙКЛМНОПРСТУФХЦЧШЩЬЮЯ"
PURPOSE_UK = {"practice": "звичайне тренування", "extra_practice": "додаткові приклади за бажанням", "lesson_check": "перевірка в уроці", "diagnostic": "діагностика", "exam": "демо-варіант НМТ"}
STATUS = {"draft": "чернетка (не перевірено)", "reviewed": "перевірено", "stale": "застаріло"}
TYPE_UK = {"single_choice": "одна відповідь", "cloze_choice": "вибір для пропуску", "multiple_choice": "кілька відповідей", "matching": "відповідність", "ordering": "послідовність", "short_answer": "коротка відповідь"}
TEMPLATE_DOC = ROOT / "data" / "templates" / "math_templates.json"
TEMPLATE_PACKET = ROOT / "docs" / "pilot" / "math_templates_review.md"
TEMPLATE_CSV = ROOT / "docs" / "pilot" / "math_templates_review.csv"
TEMPLATE_HTML = ROOT / "docs" / "pilot" / "math_templates_review.html"


def question_key_text(q: dict) -> str:
    kind = q.get("type", "single_choice")
    if kind in {"single_choice", "cloze_choice"}:
        return f"{OPTION_LETTERS[q['answer']]}) {q['choices'][q['answer']]}"
    if kind == "multiple_choice":
        return ", ".join(f"{OPTION_LETTERS[i]}) {q['choices'][i]}" for i in q["answer"])
    if kind == "matching":
        return "; ".join(f"{q['left'][int(i)]} → {q['right'][answer]}" for i, answer in q["answer"].items())
    if kind == "ordering":
        return " → ".join(q["items"][i] for i in q["answer"])
    return str(q.get("answer", ""))


def question_body_lines(q: dict, stimuli: dict) -> list[str]:
    kind = q.get("type", "single_choice")
    lines = [f"- **Тип:** {TYPE_UK.get(kind, kind)}"]
    stimulus = stimuli.get(q.get("stimulus_id"))
    if stimulus:
        lines += ["", f"**Матеріал:** {stimulus['title']}", "", stimulus["body"], ""]
    lines += [f"**Умова:** {q['prompt']}", ""]
    if kind in {"single_choice", "cloze_choice", "multiple_choice"}:
        selected = set(q["answer"] if isinstance(q["answer"], list) else [q["answer"]])
        lines += [f"- {OPTION_LETTERS[n]}) {choice}{'  ← **ключ**' if n in selected else ''}" for n, choice in enumerate(q.get("choices", []))]
    elif kind == "matching":
        lines += ["| Рядок | Елемент | Правильна відповідність |", "|---:|---|---|"]
        lines += [f"| {i + 1} | {left} | {q['right'][q['answer'][str(i)]]} |" for i, left in enumerate(q["left"])]
        lines += ["", "**Варіанти праворуч:** " + "; ".join(q["right"])]
    elif kind == "ordering":
        lines += ["**Елементи:**"] + [f"- {item}" for item in q["items"]]
        lines += ["", f"**Правильна послідовність:** {question_key_text(q)}", f"**Максимум:** {q.get('max_score', 3 if q.get('scoring') == 'history_endpoints_2026' else len(q['items']))} бал(и)."]
    elif kind == "short_answer":
        lines += [f"**Ключ:** `{q['answer']}`; максимум {q.get('max_score', 2)} бали."]
    lines += ["", f"**Підказка:** {q['hint']}", "", f"**Пояснення:** {q['explanation']}"]
    detail = q.get("detailed_explanation") or {}
    if detail.get("steps"):
        lines += ["", "**Покроковий розбір:**"] + [f"{i}. {step}" for i, step in enumerate(detail["steps"], 1)]
    notes = detail.get("distractor_notes", {})
    if notes:
        lines += ["", "**Типові неправильні ходи:**"]
        for key, note in notes.items():
            kind_label = q.get("left", q.get("items", []))
            label = kind_label[int(key)] if key.isdigit() and int(key) < len(kind_label) else q.get("choices", [])[int(key)] if key.isdigit() and int(key) < len(q.get("choices", [])) else "Типова помилка"
            lines.append(f"- **{label}:** {note}")
    return lines

FEEDBACK = """#### Зауваження рецензента

| Критерій | Оцінка (так / частково / ні) | Коментар |
|---|---|---|
| Точність і відповідність програмі НМТ | | |
| Зрозумілість для учня без базових знань | | |
| Коректність розібраного прикладу | | |
| Коректність перевірочного завдання, ключа й пояснення | | |

**Що виправити (конкретно: блок, речення, як має бути):**

1.
2.
3.

**Рецензент (ім’я, роль / предмет):** ______________________

**Дата перевірки:** ____________  **Рішення:** ☐ можна використовувати ☐ після виправлень ☐ переробити
"""

SIGN_OFF = """**Рецензент (ім’я, роль / предмет):** ______________________

**Дата перевірки:** ____________  **Рішення:** ☐ можна використовувати ☐ після виправлень ☐ переробити
"""

DIAG_FEEDBACK = """#### Зауваження рецензента

| Критерій | Оцінка (так / частково / ні) | Коментар |
|---|---|---|
| Точність і відповідність програмі НМТ | | |
| Перевіряє саме базову тему «{base}», а не іншу навичку чи неуважність | | |
| Рівно одна правильна відповідь; ключ, хибні варіанти й пояснення коректні | | |
| Умова й підказка не підказують відповідь | | |
| Учень, який володіє базовою темою, розв’яже його швидко й без додаткових знань | | |

**Що виправити (конкретно: умова, варіант, ключ, підказка, пояснення — як має бути):**

1.
2.

""" + SIGN_OFF


def pair_feedback(base: str, ids: list[str]) -> str:
    """Form for a base topic as a whole: the two probes must be different and comparable."""
    joined = " і ".join(f"`{i}`" for i in ids)
    return f"""#### Зауваження до пари завдань {joined} (тема «{base}»)

| Критерій | Оцінка (так / частково / ні) | Коментар |
|---|---|---|
| Завдання не повторюють одне одного (різні приклади або різні сторони навички) | | |
| Завдання порівнянні за складністю | | |
| Разом вони достатні, щоб обережно сказати «є повторний сигнал» або «сигналу не виявлено» | | |

**Що змінити в парі (замінити, ускладнити, спростити одне із завдань):**

1.

""" + SIGN_OFF


def build(content: dict, subject_id: str | None = None) -> str:
    # Generated examples are reviewed through their template packet, not repeated as
    # hundreds of near-identical individual teacher forms.
    content = {**content, "subjects": [
        {**subject, "questions": [q for q in subject["questions"] if not q.get("template_id")]}
        for subject in content["subjects"]
    ]}
    if subject_id:
        selected = [subject for subject in content["subjects"] if subject["id"] == subject_id]
        if not selected:
            raise ValueError(f"Невідомий предмет: {subject_id}")
        content = {**content, "subjects": selected}
    sources = {s["id"]: s for s in content["sources"]}
    stimuli = {s["id"]: s for s in content.get("stimuli", [])}
    error_types = {e["id"]: e for e in content.get("error_types", [])}
    topics = {t["id"]: t for s in content["subjects"] for t in s["topics"]}
    lines = [
        "# Пакет для експертної перевірки уроків і діагностичних завдань «Вектор»",
        "",
        f"> Згенеровано скриптом `scripts/build_review_packet.py` з `data/seed_content.json` "
        f"(`content_version` {content['content_version']}, `schema_version` {content['schema_version']}). "
        "Не редагуйте текст уроків і завдань у цьому файлі — пишіть зауваження в поля нижче. "
        "Виправлення вносить власник проєкту в `data/seed_content.json`.",
        "",
        "## Як перевіряти",
        "",
        "- Усі матеріали — авторські чернетки прототипу (статус `draft`, дата перевірки не заповнена). Їх ще не перевіряв жоден учитель чи редактор.",
        "- Пакет має три частини. **Частина А — уроки:** оцініть кожен урок за чотирма критеріями: точність і відповідність програмі НМТ; зрозумілість для учня, який починає з нуля; коректність прикладу; коректність завдання, правильної відповіді (ключа) й пояснення. Урок має п’ять блоків: пояснення з нуля → повне пояснення → розібраний приклад → типові помилки → перевірочне завдання.",
        "- **Частина Б — діагностичні завдання.** Коли учень помиляється у складнішій темі, система припускає, що могла заважати базова тема, і дає дві різні короткі задачі саме з неї. Дві правильні відповіді — сигналу про прогалину не виявлено; дві неправильні — повторний сигнал про можливу прогалину; різні результати — система утримується від висновку. Тому для кожного завдання важливо, чи воно перевіряє саме базову тему, а для кожної пари — чи завдання справді різні й порівнянні за складністю. Окремих блоків пояснення в цих завдань немає: учень бачить лише умову, варіанти, підказку й пояснення після відповіді.",
        "- Якщо щось неточно, напишіть, як має бути, і за можливості — джерело (програма НМТ, підручник, правопис).",
        "- **Частина В — інші тренувальні завдання:** перевірте точність, однозначність ключа, дистрактори, підказку й пояснення.",
        "- Статус «перевірено» й дату перевірки власник проєкту встановить лише після отримання ваших заповнених зауважень.",
        "",
        "## Зміст",
        "",
    ]
    lessons = [(s, t) for s in content["subjects"] for t in s["topics"] if "lesson" in t
               and (s.get("id") != "math" or t.get("pilot_scope") is not False)]
    # diagnostic tasks grouped by the base (prerequisite) topic they test
    groups = []
    for subject in content["subjects"]:
        for topic in subject["topics"]:
            items = [q for q in subject["questions"] if q["topic"] == topic["id"] and "diagnostic" in q.get("purposes", [])]
            if items:
                dependents = [t for t in subject["topics"] if topic["id"] in t.get("requires", [])]
                active_dependents = [t for t in dependents if any(
                    q["topic"] == t["id"] and ("practice" in q.get("purposes", []) or "lesson_check" in q.get("purposes", []))
                    for q in subject["questions"]
                )]
                groups.append((subject, topic, items, dependents, active_dependents))
    lines.append("**Частина А. Уроки**")
    lines.append("")
    for i, (subject, topic) in enumerate(lessons, 1):
        lines.append(f"{i}. {subject['title']} — «{topic['title']}»")
    lines += ["", "**Частина Б. Діагностичні завдання (за базовими темами)**", ""]
    for i, (subject, topic, items, _, _) in enumerate(groups, 1):
        task_ids = ", ".join("`" + q["id"] + "`" for q in items)
        lines.append(f"{i}. {subject['title']} — «{topic['title']}»: {task_ids}")
    training = [(s, q) for s in content["subjects"] for q in s["questions"]
                if "practice" in q.get("purposes", [])
                and "diagnostic" not in q.get("purposes", [])
                and "lesson_check" not in q.get("purposes", [])
                and "exam" not in q.get("purposes", [])]
    lines += ["", "**Частина В. Інші тренувальні завдання**", ""]
    for i, (subject, question) in enumerate(training, 1):
        lines.append(f"{i}. {subject['title']} — `{question['id']}` ({topics[question['topic']]['title']})")
    lines += ["", "---", "", "# Частина А. Уроки"]
    for i, (subject, topic) in enumerate(lessons, 1):
        lesson = topic["lesson"]
        check = next(q for q in subject["questions"] if q["id"] == lesson["check_question"])
        requires = [topics[r]["title"] for r in topic.get("requires", [])]
        src = sources[lesson["source"]]
        refs = [sources[r] for r in lesson.get("references", [])]
        lines += [
            "",
            "---",
            "",
            f"## {i}. {subject['title']}: «{topic['title']}»",
            "",
            f"- **Ідентифікатор теми:** `{topic['id']}`; рівень: {topic['level']}",
            f"- **Тема-передумова:** {', '.join(requires) if requires else 'немає'}",
            f"- **Статус уроку:** {STATUS.get(lesson['status'], lesson['status'])}; дата перевірки: {lesson['reviewed_at'] or 'не заповнена'}",
            f"- **Джерело тексту:** {src.get('title', lesson['source'])} — {src.get('author', 'авторський матеріал проєкту')}, {src.get('year', 'без року')}; права: {src.get('rights', 'статус використання слід підтвердити')}",
        ]
        for ref in refs:
            lines.append(f"- **Нормативне джерело:** {ref.get('title', 'джерело')} — {ref.get('author', 'автор не вказаний')}; {ref.get('rights', 'права/статус потребують уточнення')}")
        lines += ["", "### Блок 1. Пояснення з нуля", ""]
        lines += [p + "\n" for p in lesson["explain_from_zero"]]
        lines += ["### Блок 2. Повне пояснення", ""]
        lines += [p + "\n" for p in lesson["full_explanation"]]
        examples = [lesson["worked_example"], *(lesson.get("worked_examples") or [])]
        lines += ["### Блок 3. Розібрані приклади", ""]
        for example_no, ex in enumerate(examples, 1):
            lines += [f"#### Приклад {example_no}", "", f"**Завдання:** {ex['prompt']}", ""]
            lines += [f"{n}. {step}" for n, step in enumerate(ex["steps"], 1)]
            lines += ["", f"**Відповідь:** {ex['answer']}", ""]
        lines += ["### Блок 4. Типові помилки", ""]
        lines += [f"- **Помилка:** {e['mistake']}<br>\n  **Пояснення:** {e['why']}" for e in lesson["common_errors"]]
        lines += [
            "",
            "### Блок 5. Перевірочне завдання",
            "",
            f"- **Ідентифікатор:** `{check['id']}`; статус: {STATUS.get(check['status'], check['status'])}; дата перевірки: {check['reviewed_at'] or 'не заповнена'}",
            f"- **Джерело:** {sources[check['source']]['title']}",
            "",
            f"**Умова:** {check['prompt']}",
            "",
        ]
        lines += [f"- {LETTERS[n]}) {c}{'  ← **ключ**' if n == check['answer'] else ''}" for n, c in enumerate(check["choices"])]
        lines += [
            "",
            f"**Правильна відповідь (ключ):** {LETTERS[check['answer']]}) {check['choices'][check['answer']]}",
            "",
            f"**Підказка учню:** {check['hint']}",
            "",
            f"**Пояснення після відповіді:** {check['explanation']}",
            "",
            f"**Можлива причина помилки (мітка для журналу помилок):** {check['error']}",
            f"**Тип помилки:** `{check['error_type']}` — {error_types[check['error_type']]['title']}",
            "",
            FEEDBACK,
        ]
    lines += ["", "---", "", "# Частина Б. Діагностичні завдання", "",
              "> Ці чернетки використовуються як дві різні перевірки базової навички. Перша помилка в складнішій темі є лише приводом поставити гіпотезу і не рахується пробою. Дві узгоджені відповіді дають повторний сигнал, а суперечливі відповіді означають, що система утримується від висновку. Це не формальний діагноз.", ""]
    for gi, (subject, topic, items, dependents, active_dependents) in enumerate(groups, 1):
        base = topic["title"]
        lines += ["---", "", f"## Б{gi}. {subject['title']}: базова тема «{base}»", ""]
        if dependents:
            lines.append(f"- **Залежні теми (після помилки в них система може почати перевірку):** {', '.join('«' + t['title'] + '»' for t in dependents)}")
        inactive = [t for t in dependents if t not in active_dependents]
        if inactive:
            lines.append(f"- **Зараз перевірка не запускається після помилки в:** {', '.join('«' + t['title'] + '»' for t in inactive)} — для цих тем ще немає завдань тренування або перевірки уроку.")
        if len(items) < 2 and active_dependents:
            lines.append("- **Увага:** для цієї теми є лише одне діагностичне завдання. Якщо учень помилиться в активній залежній темі, після першої проби система скаже, що даних недостатньо. Для двох проб запропонуйте ще одне завдання.")
        elif len(items) < 2:
            lines.append("- **Увага:** завдання позначене як діагностичне, але поки недоступне для запуску: у залежних темах немає завдань тренування або перевірки уроку, з яких можна почати перевірку. Якщо такі завдання додадуть, для обережного висновку потрібні дві різні діагностичні проби, тобто ще одне завдання з цієї теми.")
        else:
            lines.append(f"- **Завдань у парі:** {len(items)}; система бере два різні, спершу те, яке учень давніше розв’язував.")
        lines.append("")
        for q in items:
            lines += [f"### `{q['id']}`", "",
                      f"- **Статус:** {STATUS.get(q['status'], q['status'])}; дата перевірки: {q['reviewed_at'] or 'не заповнена'}; джерело: {sources[q['source']]['title']}",
                      f"- **Де використовується:** {', '.join(PURPOSE_UK[x] for x in q['purposes'])}",
                      "", f"**Умова:** {q['prompt']}", ""]
            for ref in q.get("references", []):
                source = sources[ref]
                lines.append(f"- **Додаткове джерело:** {source['title']} — {source.get('author', 'офіційне джерело')}; {source.get('url', '')}")
                if source.get("review_note"):
                    lines.append(f"  - **Примітка щодо джерела:** {source['review_note']}")
            if q.get("references"):
                lines.append("")
            lines += [f"- {LETTERS[n]}) {c}{'  ← **ключ**' if n == q['answer'] else ''}" for n, c in enumerate(q['choices'])]
            lines += ["", f"**Ключ:** {LETTERS[q['answer']]}) {q['choices'][q['answer']]}", "",
                      f"**Підказка:** {q['hint']}", "", f"**Пояснення після відповіді:** {q['explanation']}", "",
                      f"**Можлива причина помилки (мітка для журналу помилок):** {q['error']}",
                      f"**Тип помилки:** `{q['error_type']}` — {error_types[q['error_type']]['title']}", "",
                      DIAG_FEEDBACK.format(base=base)]
        if len(items) >= 2:
            lines += [pair_feedback(base, [q["id"] for q in items])]
    lines += ["", "---", "", "# Частина В. Тренувальні завдання", "",
              "> Для кожного завдання оцініть точність умови, однозначність ключа, правдоподібність дистракторів, підказку й пояснення.", ""]
    for i, (subject, q) in enumerate(training, 1):
        et = error_types[q["error_type"]]
        lines += ["---", "", f"## В{i}. {subject['title']}: «{topics[q['topic']]['title']}» (`{q['id']}`)", "",
                  f"- **Статус:** {STATUS.get(q['status'], q['status'])}; джерело: {sources[q['source']]['title']}",
                  f"- **Тип помилки:** `{q['error_type']}` — {et['title']}", ""]
        for ref in q.get("references", []):
            source = sources[ref]
            lines.append(f"- **Додаткове джерело:** {source['title']} — {source.get('author', 'офіційне джерело')}; {source.get('url', '')}")
            if source.get("review_note"):
                lines.append(f"  - **Примітка щодо джерела:** {source['review_note']}")
        if q.get("references"):
            lines.append("")
        lines += question_body_lines(q, stimuli) + ["", FEEDBACK]
    lines += ["", "---", "", "# Частина Г. Шпаргалки, докладні пояснення й картки", "",
              "> Нові структуровані матеріали також лишаються чернетками. Перевірте точність кожного пункту та джерело перед тим, як позначати reviewed.", ""]
    for subject, topic in lessons:
        lesson = topic["lesson"]
        lines += [f"## Шпаргалка: {subject['title']} — {topic['title']} (`{topic['id']}`)", ""]
        lines += [f"- {point}" for point in lesson.get("summary", [])]
        lines.append("")
    detailed = [(s, q) for s in content["subjects"] for q in s["questions"] if q.get("detailed_explanation")]
    for subject, q in detailed:
        lines += [f"## Докладний розбір: {subject['title']} — `{q['id']}`", ""]
        lines += question_body_lines(q, stimuli) + ["", FEEDBACK]
    for card in content.get("cards", []):
        source = sources[card["source"]]
        lines += [f"## Картка `{card['id']}` — {topics[card['topic']]['title']}", "",
                  f"- **Предмет:** {next(s['title'] for s in content['subjects'] if s['id'] == card['subject'])}",
                  f"- **Статус:** {STATUS.get(card['status'], card['status'])}; джерело: {source['title']} — {source.get('url', 'власні матеріали автора')}",
                  f"- **Лицьовий бік:** {card['front']}", f"- **Зворотний бік:** {card['back']}", "", FEEDBACK]
    lines += ["# Пам’ятки з розв’язування типів завдань", "",
              "> Авторські методичні чернетки. Просимо оцінити точність кроків і порад.", ""]
    for guide_id, guide in sorted(content.get("task_guides", {}).items()):
        lines += [f"## {guide['title']} (`{guide_id}`)", "", "**Алгоритм**", ""]
        lines += [f"{index}. {step}" for index, step in enumerate(guide.get("steps", []), 1)]
        lines += ["", "**Типові пастки**", ""]
        lines += [f"- {trap}" for trap in guide.get("traps", [])]
        lines += ["", f"**Порада щодо часу:** {guide.get('time_tip', '')}", "", FEEDBACK]
    return "\n".join(lines).rstrip() + "\n"


def build_subject_review_packet(content: dict, subject_id: str) -> str:
    subject = next((s for s in content["subjects"] if s["id"] == subject_id), None)
    if subject is None:
        raise ValueError(f"Невідомий предмет: {subject_id}")
    topics = {topic["id"]: topic for topic in subject["topics"]}
    stimuli = {item["id"]: item for item in content.get("stimuli", [])}
    skills = {row["id"]: row for row in content.get("math_skills", [])}
    questions = [q for q in subject["questions"] if "exam" not in q.get("purposes", []) and not q.get("template_id")]
    lines = [
        f"# Пакет предметної перевірки: {subject['title']}", "",
        "> **Чернетка — погодити з керівником роботи / школою.** Це матеріал для рецензування, а не підтвердження його якості. Усі записи мають статус `draft`.", "",
        f"Версія контенту: `{content['content_version']}`. У пакет включено {len(questions)} недемозавдань; зафіксований демонабір із 8 завдань сюди не копіюється.", "",
        "Для кожного завдання відмітьте **ОК** або **Виправити**. Якщо ключ чи умову треба змінити, зафіксуйте конкретну правку; самі зміни вносить власник проєкту після рецензії.", "",
    ]
    for index, question in enumerate(questions, 1):
        topic = topics.get(question["topic"], {"title": question["topic"]})
        kind = question.get("type", "single_choice")
        lines += [f"---", "", f"## {index}. {topic['title']} · `{question['id']}`", "", f"**Умова:** {question['prompt']}", ""]
        stimulus = stimuli.get(question.get("stimulus_id"))
        if stimulus:
            lines += [f"**Матеріал:** {stimulus['title']} — {stimulus['body']}", ""]
        if subject_id == "math" and question.get("skills"):
            names = [skills[sid]["title_uk"] if sid in skills else sid for sid in question["skills"]]
            lines += ["**Навички Q-матриці:** " + "; ".join(names), ""]
        if kind in {"single_choice", "cloze_choice", "multiple_choice"}:
            key = question["answer"] if isinstance(question["answer"], list) else [question["answer"]]
            lines.extend(f"- {OPTION_LETTERS[i]}) {choice}{' — ключ' if i in key else ''}" for i, choice in enumerate(question.get("choices", [])))
        elif kind == "matching":
            lines += ["**Варіанти:** " + "; ".join(question.get("right", [])), "**Ключ:** " + "; ".join(f"{question['left'][int(i)]} → {question['right'][answer]}" for i, answer in question["answer"].items())]
        elif kind == "ordering":
            lines += ["**Елементи:** " + "; ".join(question["items"]), f"**Ключ:** {question_key_text(question)}"]
        else:
            lines.append(f"**Ключ:** {question.get('answer', '')}")
        lines += ["", f"**Пояснення:** {question['explanation']}", "", "**Рішення:** ☐ ОК  ☐ Виправити", "", "**Зауваження:** __________________________________________________", ""]
    lines += ["---", "", "**Рецензент (ім’я, роль / предмет):** ______________________________", "", "**Дата:** ____________  **Підсумок:** ☐ можна використовувати ☐ після правок ☐ переробити", ""]
    return "\n".join(lines)


def build_template_review_packet() -> tuple[str, str]:
    doc = json.loads(TEMPLATE_DOC.read_text(encoding="utf-8"))
    templates = [row for row in doc["templates"] if row.get("pilot_scope") is not False]
    content = load_content()
    skills = {row["id"]: row for row in content.get("math_skills", [])}
    misconceptions = {row["id"]: row for row in doc["misconceptions"]}
    letters = "АБВГҐД"
    lines = [
        "# Перевірка математичних шаблонів «Вектора»", "",
        "**Інструкція рецензенту (5 кроків):**", "1. Перевірте умову й правильність розв’язання словами.",
        "2. Для кожного дистрактора звірте приклад і зазначене типове хибне уявлення.",
        "3. Позначте шаблон: `ok` або `fix`; зауваження коротко опишіть.",
        "4. Перевірте таблицю навичок і обґрунтування передумов.",
        "5. Поверніть заповнений `docs/pilot/math_templates_review.csv` автору; неперевірене залишиться `draft`.", "",
        f"Обсяг: {len(templates)} шаблонів; {len(doc['misconceptions'])} типових хибних уявлень. Перевірка формули не є психометричною валідацією міток.", "",
        "## Карта навичок і передумов", "",
        "| Навичка | Передумови | Чому потрібні |", "|---|---|---|",
    ]
    in_scope_topics = {row["id"] for subject in content["subjects"] if subject["id"] == "math" for row in subject["topics"] if row.get("pilot_scope") is not False}
    for skill in (row for row in content.get("math_skills", []) if row.get("topic") in in_scope_topics):
        parents = skill.get("requires", [])
        parent_names = [skills[parent]["title_uk"] if parent in skills else parent for parent in parents]
        reasons = [skill.get("rationale_uk", {}).get(parent, "") for parent in parents]
        lines.append(f"| {skill['title_uk']} | {'; '.join(parent_names) if parent_names else '—'} | {'; '.join(reasons) if reasons else 'Базова навичка у графі.'} |")
    csv_rows = ["template_id,verdict,comment"]
    for index, template in enumerate(templates, 1):
        samples = generate(2026 + index, 2, {"templates": [template], "misconceptions": doc["misconceptions"]})["questions"]
        topic_title = template["topic"].replace("math.", "").replace("_", " ")
        skill_names = "; ".join(skills[sid]["title_uk"] if sid in skills else sid for sid in template.get("skills", []))
        lines += ["---", "", f"## {index}. {template['id']}", "",
                  f"**Тема:** {topic_title} · **Тип:** {template['type']} · **Рівень-оцінка автора:** {template['difficulty_hint']}",
                  f"**Навички:** {skill_names}", f"**Умова:** {template['stem_uk']}",
                  f"**Розв’язання словами:** {template['explanation_uk']}", "",
                  "**Два приклади (ключ позначено):**", ""]
        for sample_index, sample in enumerate(samples, 1):
            lines.append(f"- {sample_index}. {sample['prompt']}")
            if sample["type"] == "short_answer":
                lines.append(f"  Ключ: {sample['answer']}; відомі дистрактори: " + "; ".join(str(wrong["value"]) for wrong in sample["known_wrong_values"]))
            else:
                lines.append("  " + " · ".join(f"{letters[i]}) {choice}{' [ключ]' if i == sample['answer'] else ''}" for i, choice in enumerate(sample["choices"])))
        lines += ["", "| Дистрактор (приклад 1) | Типове хибне уявлення | Приклад помилки |", "|---|---|---|"]
        first = samples[0]
        if first["type"] == "short_answer":
            for wrong in first["known_wrong_values"]:
                misconception = misconceptions[wrong["misconception_id"]]
                lines.append(f"| {wrong['value']} | {misconception['title_uk']} | {misconception['description_uk']} |")
        else:
            for choice_index, tag in enumerate(first["choice_misconceptions"]):
                if tag:
                    misconception = misconceptions[tag]
                    lines.append(f"| {first['choices'][choice_index]} | {misconception['title_uk']} | {misconception['description_uk']} |")
        lines += ["", "**Рішення:** ☐ ок  ☐ виправити · **Коментар:** __________________________________________", ""]
        csv_rows.append(f"{template['id']},,")
    return "\n".join(lines), "\n".join(csv_rows) + "\n"


def markdown_to_print_html(markdown: str) -> str:
    """Render the generated review markdown to a self-contained A4 print page."""
    import html
    out = []
    in_list = False
    in_table = False
    in_card = False
    for raw in markdown.splitlines():
        line = raw.strip()
        if line.startswith("## "):
            if in_list:
                out.append("</ul>"); in_list = False
            if in_table:
                out.append("</tbody></table>"); in_table = False
            if in_card:
                out.append("</section>")
            title = html.escape(line[3:])
            class_name = "skills-section" if title == "Карта навичок і передумов" else "template-card"
            out.append(f'<section class="{class_name}"><h2>{title}</h2>')
            in_card = class_name == "template-card"
            continue
        if line.startswith("# "):
            out.append(f"<h1>{html.escape(line[2:])}</h1>"); continue
        if not line or line == "---":
            if in_list:
                out.append("</ul>"); in_list = False
            if in_table:
                out.append("</tbody></table>"); in_table = False
            continue
        if line.startswith("|---") or line.startswith("| ---"):
            continue
        if line.startswith("|"):
            cells = [html.escape(cell.strip().replace("`", "")) for cell in line.strip("|").split("|")]
            if not in_table:
                out.append("<table><thead><tr>" + "".join(f"<th>{cell}</th>" for cell in cells) + "</tr></thead><tbody>")
                in_table = True
            else:
                out.append("<tr>" + "".join(f"<td>{cell}</td>" for cell in cells) + "</tr>")
            continue
        if line.startswith("- "):
            if not in_list:
                out.append("<ul>"); in_list = True
            out.append(f"<li>{html.escape(line[2:])}</li>"); continue
        if line[:1].isdigit() and ". " in line[:4]:
            out.append(f"<p class=\"instruction\">{html.escape(line)}</p>"); continue
        if in_list:
            out.append("</ul>"); in_list = False
        out.append(f"<p>{html.escape(line).replace('`', '')}</p>")
    if in_list:
        out.append("</ul>")
    if in_table:
        out.append("</tbody></table>")
    if in_card:
        out.append("</section>")
    body = "\n".join(out)
    page = """<!doctype html><html lang="uk"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Перевірка математичних шаблонів</title><style>
@page{size:A4;margin:11mm}*{box-sizing:border-box}body{font:9pt/1.28 Arial,Helvetica,sans-serif;color:#17202a;max-width:190mm;margin:0 auto}h1{font-size:17pt;margin:0 0 6pt}h2{font-size:11pt;margin:0 0 4pt}p{margin:2pt 0 4pt}.instruction{margin:1pt 0}table{width:100%;border-collapse:collapse;margin:3pt 0 5pt;font-size:8pt}th,td{border:0.5pt solid #aab2bd;padding:2.5pt 3pt;text-align:left;vertical-align:top}th{background:#eef1f4}.template-card{border-top:1pt solid #6f7d8c;padding:5pt 0 6pt;break-inside:avoid-page}.skills-section{break-before:page}.template-card ul{margin:2pt 0 4pt;padding-left:14pt}.template-card li{margin:1.5pt 0}strong{font-weight:bold}@media screen{body{padding:16px}.template-card{margin-top:10px}}
</style></head><body>""" + body + "</body></html>"
    katex_dir = ROOT / "app" / "vendor" / "katex"
    css = (katex_dir / "katex.min.css").read_text(encoding="utf-8")
    def inline_font(match: re.Match[str]) -> str:
        font_name = match.group(1)
        data = base64.b64encode((katex_dir / "fonts" / font_name).read_bytes()).decode("ascii")
        return f"url(data:font/woff2;base64,{data})"
    css = re.sub(r"url\((?:\./)?fonts/([^)'\"]+\.woff2)\)", inline_font, css)
    page = page.replace("</head>", f"<style>{css}.katex-display{{overflow-x:auto}}@media print{{.katex{{color:#000!important}}}}</style></head>")
    renderer = r'''const katex=require('./app/vendor/katex/katex.min.js');let s='';process.stdin.setEncoding('utf8');process.stdin.on('data',x=>s+=x);process.stdin.on('end',()=>{const a=s.indexOf('<body>')+6,b=s.indexOf('</body>');const body=s.slice(a,b).replace(/\$\$([\s\S]+?)\$\$|\$([^$\n]+?)\$/g,(_,display,inline)=>{const formula=(display??inline).replace(/&lt;/g,'<').replace(/&gt;/g,'>').replace(/&amp;/g,'&').replace(/&quot;/g,'"').replace(/&#x27;/g,"'");return katex.renderToString(formula,{displayMode:display!==undefined,throwOnError:true,output:'htmlAndMathml'})});process.stdout.write(s.slice(0,a)+body+s.slice(b));});'''
    # encoding is explicit: on Windows text=True means cp1251, the stdin writer thread dies on «−»
    # and node then waits for stdin forever (found 25.11.2026, task 65). The timeout is a backstop.
    result = subprocess.run(["node", "-e", renderer], input=page, text=True, encoding="utf-8",
                            capture_output=True, cwd=ROOT, timeout=300)
    if result.returncode:
        details = next((line.strip() for line in reversed(result.stderr.splitlines()) if "ParseError" in line or "Error:" in line), "перевірте формули шаблонів")
        raise ValueError(f"KaTeX не зміг побудувати автономний пакет: {details}")
    return result.stdout


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--subject", choices=("math", "english", "ukrainian", "history"))
    parser.add_argument("--templates", choices=("math",))
    parser.add_argument("--format", choices=("md", "html"), default="md")
    parser.add_argument("--out", type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    content = load_content()
    problems = validate_content(content)
    if problems:
        print("Контент не пройшов перевірку:\n- " + "\n- ".join(problems))
        return 1
    try:
        text, csv_text = build_template_review_packet() if args.templates else (None, None)
        if text is None:
            if args.format != "md":
                parser.error("--format html доступний лише разом із --templates math")
            text = build_subject_review_packet(content, args.subject) if args.subject else build(content)
        elif args.format == "html":
            text = markdown_to_print_html(text)
    except ValueError as error:
        print(error)
        return 1
    default_output = (TEMPLATE_HTML if args.format == "html" else TEMPLATE_PACKET) if args.templates else OUT
    output = (ROOT / args.out).resolve() if args.out and not args.out.is_absolute() else (args.out.resolve() if args.out else default_output)
    if args.check:
        current = output.read_text(encoding="utf-8") if output.exists() else ""
        if current != text:
            try:
                display = output.relative_to(ROOT)
            except ValueError:
                display = output
            print(f"{display} застарів: запустіть python3 scripts/build_review_packet.py")
            return 1
        try:
            display = output.relative_to(ROOT)
        except ValueError:
            display = output
        if args.templates and (not TEMPLATE_CSV.exists() or TEMPLATE_CSV.read_text(encoding="utf-8") != csv_text):
            print(f"{TEMPLATE_CSV.relative_to(ROOT)} застарів")
            return 1
        print(f"{display}: актуальний")
        return 0
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(text, encoding="utf-8")
    if args.templates:
        TEMPLATE_CSV.parent.mkdir(parents=True, exist_ok=True)
        TEMPLATE_CSV.write_text(csv_text, encoding="utf-8")
    try:
        display = output.relative_to(ROOT)
    except ValueError:
        display = output
    print(f"Записано {display}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
