#!/usr/bin/env python3
"""Build the 15-lesson teacher review packet (task 65, stage 5).

Outputs (all generated, never edited by hand):
  docs/review/TEACHER_PACKET_15.md            readable packet
  docs/review/TEACHER_PACKET_15.docx          the same packet for Word / printing
  docs/review/TEACHER_PACKET_15_answers.csv   blank answer sheet for scripts/import_review.py --lessons

    py scripts/build_teacher_packet.py           # write
    py scripts/build_teacher_packet.py --check   # exit 1 if any output is outdated

Formulas are shown as plain Unicode text (a teacher reads Word, not LaTeX). A LaTeX command
the converter does not know is left as is, so nothing is silently dropped.
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import re
import sys
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "docs" / "review"
MD_PATH = OUT_DIR / "TEACHER_PACKET_15.md"
DOCX_PATH = OUT_DIR / "TEACHER_PACKET_15.docx"
CSV_PATH = OUT_DIR / "TEACHER_PACKET_15_answers.csv"
CSV_HEADER = ["lesson_id", "item_id", "verdict", "comment"]
LETTERS = "АБВГДЕ"
SUBJECT_DIR = {"math": "math", "ukrainian": "ukrainian", "history": "history", "eng": "english"}

# Selection: 6 math + 3 per other subject. Topics that appear in every NMT programme/demo and,
# for the three humanities subjects, mostly the new lessons of 25.11.2026. The reason is shown
# to the teacher. This is the author's judgement, not a frequency count over past tests.
LESSONS: list[tuple[str, str]] = [
    ("math.equations.03", "квадратні рівняння — основа багатьох завдань НМТ"),
    ("math.numbers_expressions.05", "відсотки й пропорції — практичні задачі щороку"),
    ("math.numbers_expressions.07", "степені й корені — перетворення виразів"),
    ("math.planimetry.04", "теорема Піфагора й тригонометрія прямокутного трикутника"),
    ("math.functions.09", "арифметична й геометрична прогресії"),
    ("math.combinatorics_probability_statistics.03", "класична ймовірність"),
    ("ukrainian.phonetics.03", "наголос — перше завдання тесту з української"),
    ("ukrainian.lexicology.04", "пароніми (новий урок 25.11)"),
    ("ukrainian.syntax.08", "складнопідрядне речення (новий урок 25.11)"),
    ("history.rus.03", "Русь у добу розквіту (новий урок 25.11)"),
    ("history.early_modern.06", "Національно-визвольна війна XVII ст. (новий урок 25.11)"),
    ("history.twentieth.03", "Українська революція 1917–1921 рр. (новий урок 25.11)"),
    ("eng.reading.01", "читання: головна думка — найбільша частина тесту"),
    ("eng.grammar_b1.04", "Present Perfect (новий урок 25.11)"),
    ("eng.grammar_b1.06", "артиклі (новий урок 25.11)"),
]

_SYMBOLS = {
    r"\cdot": "·", r"\times": "×", r"\pm": "±", r"\ne": "≠", r"\neq": "≠", r"\ge": "≥", r"\geq": "≥",
    r"\le": "≤", r"\leq": "≤", r"\approx": "≈", r"\dots": "…", r"\ldots": "…", r"\cdots": "…",
    r"\alpha": "α", r"\beta": "β", r"\gamma": "γ", r"\pi": "π", r"\varphi": "φ", r"\infty": "∞",
    r"\sin": "sin", r"\cos": "cos", r"\tan": "tan", r"\tg": "tg", r"\ctg": "ctg", r"\log": "log",
    r"\lg": "lg", r"\ln": "ln", r"\in": "∈", r"\Rightarrow": "⇒", r"\to": "→", r"\angle": "∠",
    r"\triangle": "△", r"\%": "%", r"\,": " ", r"\;": " ", r"\ ": " ", r"\quad": " ", r"\left": "", r"\right": "",
}
_SUP = str.maketrans("0123456789+−nmkx", "⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻ⁿᵐᵏˣ")
_SUB = str.maketrans("0123456789n", "₀₁₂₃₄₅₆₇₈₉ₙ")  # a comma stays: x₁,₂


def _group(text: str, start: int) -> tuple[str, int]:
    """Return the {...} group (or single char) at `start` and the index after it."""
    while start < len(text) and text[start] == " ":  # \sqrt D, rac ab
        start += 1
    if start < len(text) and text[start] == "{":
        depth, i = 0, start
        while i < len(text):
            depth += {"{": 1, "}": -1}.get(text[i], 0)
            if depth == 0:
                return text[start + 1:i], i + 1
            i += 1
        return text[start + 1:], len(text)
    if start < len(text) and text[start] == "\\":  # x^\circ, \sqrt\pi: a bare command is one group
        command = re.match(r"\\([A-Za-z]+|.?)", text[start:]).group(0)
        return command, start + len(command)
    return (text[start], start + 1) if start < len(text) else ("", start)


def _wrap(part: str) -> str:
    """Parenthesise anything but one symbol or a plain number: (−b±√D)/(2a), √(x²), 6/√3."""
    return part if len(part) <= 1 or re.fullmatch(r"\d+(?:,\d+)?[⁰¹²³⁴⁵⁶⁷⁸⁹]*|√(?:\d+|\w)", part) else f"({part})"


def tex_to_text(tex: str) -> str:
    """Convert the LaTeX subset used in lessons to readable Unicode."""
    out, i = [], 0
    while i < len(tex):
        if tex.startswith(r"\frac", i) or tex.startswith(r"\dfrac", i) or tex.startswith(r"\tfrac", i):
            i = tex.index("frac", i) + 4
            num, i = _group(tex, i)
            den, i = _group(tex, i)
            out.append(f"{_wrap(tex_to_text(num))}/{_wrap(tex_to_text(den))}")
        elif tex.startswith(r"\sqrt", i):
            i += 5
            root = ""
            if i < len(tex) and tex[i] == "[":
                end = tex.index("]", i); root = tex[i + 1:end].translate(_SUP); i = end + 1
            arg, i = _group(tex, i)
            out.append(f"{root}√{_wrap(tex_to_text(arg))}")
        elif tex.startswith(r"\text", i) or tex.startswith(r"\operatorname", i) or tex.startswith(r"\mathrm", i):
            named = tex.startswith(r"\operatorname", i)
            i = tex.index("{", i)
            arg, i = _group(tex, i)
            out.append(tex_to_text(arg) + (" " if named and i < len(tex) and tex[i].isalnum() else ""))
        elif tex.startswith(r"\overline", i):
            i += 9
            arg, i = _group(tex, i)
            out.append("".join(ch + "̅" for ch in tex_to_text(arg)))
        elif tex[i] in "^_":
            mark = tex[i]
            arg, i = _group(tex, i + 1)
            if arg.strip() == r"\circ":
                out.append("°"); continue
            plain = tex_to_text(arg)
            table = _SUP if mark == "^" else _SUB
            converted = plain.translate(table)
            if converted and all(ch in "⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻ⁿᵐᵏˣ₀₁₂₃₄₅₆₇₈₉ₙ" or (ch == "," and mark == "_") for ch in converted):
                out.append(converted)
            else:
                out.append(f"{mark}({plain})" if len(plain) > 1 else f"{mark}{plain}")
        elif tex[i] == "\\":
            match = re.match(r"\\([A-Za-z]+|.?)", tex[i:])
            command = match.group(0)
            out.append(_SYMBOLS.get(command, command))
            i += len(command)
            if command[1:].isalpha() and command in _SYMBOLS and i < len(tex) and tex[i] == " ":
                out.append(" "); i += 1
        elif tex[i] in "{}":
            i += 1
        elif tex[i] == "-":
            out.append("−"); i += 1
        else:
            out.append(tex[i]); i += 1
    return re.sub(r"[ ]{2,}", " ", "".join(out)).strip()


def plain(text) -> str:
    """Replace every $...$ segment of a content string with readable text."""
    return re.sub(r"\$([^$]+)\$", lambda m: tex_to_text(m.group(1)), str(text or ""))


def load_lesson(lesson_id: str, root: Path = ROOT) -> dict:
    subject = SUBJECT_DIR[lesson_id.split(".")[0]]
    return json.loads((root / "data" / "course" / subject / f"{lesson_id}.json").read_text(encoding="utf-8"))


def blocks_for(lesson: dict, reason: str, number: int) -> list[tuple[str, object]]:
    """Ordered document blocks: ('h1'|'h2'|'h3'|'p'|'li'|'table', payload)."""
    b: list[tuple[str, object]] = [("h1", f"{number}. {lesson['title']}"),
                                   ("p", f"ID: {lesson['id']} · статус: {lesson['status']} · ≈{lesson.get('estimated_minutes', 30)} хв · чому в пакеті: {reason}")]
    b += [("p", f"Мета: {plain(lesson.get('goal'))}")]
    if lesson.get("why_this_matters"):
        b.append(("p", f"Навіщо: {plain(lesson['why_this_matters'])}"))
    if lesson.get("stimulus"):
        b += [("h2", f"Текст для читання: {lesson['stimulus'].get('title', '')}"), ("p", plain(lesson["stimulus"].get("text", "")))]
    b.append(("h2", "Теорія"))
    for part in lesson.get("theory", []):
        b += [("h3", plain(part.get("heading"))), ("p", plain(part.get("text")))]
    if lesson.get("visualization", {}).get("caption"):
        b.append(("p", f"Ілюстрація в застосунку: {plain(lesson['visualization']['caption'])} (див. урок у застосунку)."))
    b.append(("h2", "Розібрані приклади"))
    for k, example in enumerate(lesson.get("worked_examples", []), 1):
        b.append(("h3", f"Приклад {k}. {plain(example.get('title'))}"))
        b += [("li", plain(step)) for step in example.get("steps", [])]
        b.append(("p", f"Відповідь: {plain(example.get('answer'))}" + (f" · Перевірка: {plain(example['check'])}" if example.get("check") else "")))
    if lesson.get("common_traps"):
        b.append(("h2", "Типові помилки"))
        b += [("li", f"{plain(t.get('trap'))} → {plain(t.get('fix'))}") for t in lesson["common_traps"]]
    if lesson.get("summary"):
        b.append(("h2", "Підсумок"))
        b += [("li", plain(s)) for s in lesson["summary"]]
    b.append(("table", [["Урок (теорія, приклади, помилки)", "Вірно ☐", "Виправити ☐", "Коментар: ____________"]]))
    b.append(("h2", "Мінітест (ключ позначено)"))
    for q in lesson.get("mini_test", []):
        b.append(("h3", f"{q['id']}: {plain(q['prompt'])}"))
        b += [("li", f"{LETTERS[n]}) {plain(choice)}{'   ← КЛЮЧ' if n == q['answer'] else ''}") for n, choice in enumerate(q.get("choices", []))]
        explanation = q.get("explanation") or {}
        if isinstance(explanation, dict):
            steps = " ".join(plain(s) for s in explanation.get("steps", []))
            b.append(("p", f"Пояснення: {plain(explanation.get('idea'))} {steps} {plain(explanation.get('answer'))}".strip()))
            b += [("li", f"Хибний варіант {plain(w)}") for w in explanation.get("wrong_options", [])]
        else:
            b.append(("p", f"Пояснення: {plain(explanation)}"))
        if q.get("hint"):
            b.append(("p", f"Підказка: {plain(q['hint'])}"))
        b.append(("table", [[q["id"], "Вірно ☐", "Виправити ☐", "Коментар: ____________"]]))
    return b


def build_blocks(root: Path = ROOT) -> tuple[list[tuple[str, object]], list[list[str]]]:
    intro: list[tuple[str, object]] = [
        ("title", "Пакет для перевірки 15 уроків AXON учителем"),
        ("p", "Згенеровано скриптом scripts/build_teacher_packet.py з data/course/*. Не редагуйте текст уроків тут: "
              "позначайте «Вірно» або «Виправити» й пишіть коментар. Усі уроки мають статус draft (чернетка)."),
        ("p", "Як повернути відповіді: заповніть TEACHER_PACKET_15_answers.csv (verdict = ok або fix, comment — що виправити) "
              "або позначте поля в цьому документі, і автор перенесе їх у CSV. Імпорт: scripts/import_review.py --lessons "
              "(див. docs/TEACHER_REVIEW_GUIDE.md). Статус «перевірено» з’являється лише після імпорту ваших підписаних відповідей."),
        ("p", "Формули показано звичайним текстом: a/b — дріб, √x — корінь, x² — степінь, · — множення."),
        ("h1", "Зміст"),
    ]
    rows: list[list[str]] = []
    lessons = [(load_lesson(lesson_id, root), reason) for lesson_id, reason in LESSONS]
    intro += [("li", f"{n}. {lesson['title']} ({lesson['id']})") for n, (lesson, _) in enumerate(lessons, 1)]
    body: list[tuple[str, object]] = []
    for n, (lesson, reason) in enumerate(lessons, 1):
        body += blocks_for(lesson, reason, n)
        rows.append([lesson["id"], "lesson", "", ""])
        rows += [[lesson["id"], q["id"], "", ""] for q in lesson.get("mini_test", [])]
    return intro + body, rows


def render_md(blocks) -> str:
    out = []
    for kind, payload in blocks:
        if kind == "title": out += [f"# {payload}", ""]
        elif kind == "h1": out += [f"## {payload}", ""]
        elif kind == "h2": out += [f"### {payload}", ""]
        elif kind == "h3": out += [f"#### {payload}", ""]
        elif kind == "li": out.append(f"- {payload}")
        elif kind == "p": out += ["", str(payload), ""]
        elif kind == "table":
            out += ["", "| Що | Вірно | Виправити | Коментар |", "|---|---|---|---|"]
            out += [f"| {r[0]} | ☐ | ☐ | |" for r in payload] + [""]
    text = "\n".join(out)
    return re.sub(r"\n{3,}", "\n\n", text).strip() + "\n"


_DOCX_STYLES = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:styles xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
<w:docDefaults><w:rPrDefault><w:rPr><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri" w:cs="Calibri"/><w:sz w:val="22"/><w:lang w:val="uk-UA"/></w:rPr></w:rPrDefault>
<w:pPrDefault><w:pPr><w:spacing w:after="120" w:line="276" w:lineRule="auto"/></w:pPr></w:pPrDefault></w:docDefaults>
<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/></w:style>
<w:style w:type="paragraph" w:styleId="Title"><w:name w:val="Title"/><w:basedOn w:val="Normal"/><w:pPr><w:spacing w:after="240"/></w:pPr><w:rPr><w:b/><w:sz w:val="36"/></w:rPr></w:style>
<w:style w:type="paragraph" w:styleId="Heading1"><w:name w:val="heading 1"/><w:basedOn w:val="Normal"/><w:pPr><w:keepNext/><w:pageBreakBefore/><w:spacing w:before="240" w:after="120"/><w:outlineLvl w:val="0"/></w:pPr><w:rPr><w:b/><w:sz w:val="30"/></w:rPr></w:style>
<w:style w:type="paragraph" w:styleId="Heading2"><w:name w:val="heading 2"/><w:basedOn w:val="Normal"/><w:pPr><w:keepNext/><w:spacing w:before="200" w:after="80"/><w:outlineLvl w:val="1"/></w:pPr><w:rPr><w:b/><w:sz w:val="26"/></w:rPr></w:style>
<w:style w:type="paragraph" w:styleId="Heading3"><w:name w:val="heading 3"/><w:basedOn w:val="Normal"/><w:pPr><w:keepNext/><w:spacing w:before="120" w:after="60"/><w:outlineLvl w:val="2"/></w:pPr><w:rPr><w:b/></w:rPr></w:style>
<w:style w:type="paragraph" w:styleId="ListBullet"><w:name w:val="List Bullet"/><w:basedOn w:val="Normal"/><w:pPr><w:ind w:left="360" w:hanging="240"/><w:spacing w:after="40"/></w:pPr></w:style>
<w:style w:type="table" w:styleId="TableGrid"><w:name w:val="Table Grid"/><w:tblPr><w:tblBorders>
<w:top w:val="single" w:sz="4" w:space="0" w:color="000000"/><w:left w:val="single" w:sz="4" w:space="0" w:color="000000"/>
<w:bottom w:val="single" w:sz="4" w:space="0" w:color="000000"/><w:right w:val="single" w:sz="4" w:space="0" w:color="000000"/>
<w:insideH w:val="single" w:sz="4" w:space="0" w:color="000000"/><w:insideV w:val="single" w:sz="4" w:space="0" w:color="000000"/>
</w:tblBorders></w:tblPr></w:style>
</w:styles>"""

_CONTENT_TYPES = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
<Default Extension="xml" ContentType="application/xml"/>
<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>
<Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>
</Types>"""

_RELS = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>
</Relationships>"""

_DOC_RELS = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>
</Relationships>"""


def _para(text: str, style: str | None = None) -> str:
    style_xml = f'<w:pPr><w:pStyle w:val="{style}"/></w:pPr>' if style else ""
    prefix = "• " if style == "ListBullet" else ""
    return f'<w:p>{style_xml}<w:r><w:t xml:space="preserve">{escape(prefix + text)}</w:t></w:r></w:p>'


def _table(rows: list[list[str]]) -> str:
    widths = [3600, 1300, 1500, 3000]
    grid = "".join(f'<w:gridCol w:w="{w}"/>' for w in widths)
    cells = lambda row: "".join(f'<w:tc><w:tcPr><w:tcW w:w="{w}" w:type="dxa"/></w:tcPr>{_para(c)}</w:tc>' for c, w in zip(row, widths))
    body = "".join(f"<w:tr>{cells(r)}</w:tr>" for r in rows)
    return f'<w:tbl><w:tblPr><w:tblStyle w:val="TableGrid"/><w:tblW w:w="0" w:type="auto"/></w:tblPr><w:tblGrid>{grid}</w:tblGrid>{body}</w:tbl>{_para("")}'


def render_docx(blocks) -> bytes:
    styles = {"title": "Title", "h1": "Heading1", "h2": "Heading2", "h3": "Heading3", "li": "ListBullet", "p": None}
    parts = [_table(payload) if kind == "table" else _para(str(payload), styles[kind]) for kind, payload in blocks]
    document = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>'
                + "".join(parts) +
                '<w:sectPr><w:pgSz w:w="11906" w:h="16838"/><w:pgMar w:top="1134" w:right="850" w:bottom="1134" w:left="1134" w:header="708" w:footer="708" w:gutter="0"/></w:sectPr>'
                "</w:body></w:document>")
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, data in (("[Content_Types].xml", _CONTENT_TYPES), ("_rels/.rels", _RELS),
                           ("word/_rels/document.xml.rels", _DOC_RELS), ("word/styles.xml", _DOCX_STYLES),
                           ("word/document.xml", document)):
            info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))  # fixed time: reproducible bytes for --check
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, data.encode("utf-8"))
    return buffer.getvalue()


def render_csv(rows: list[list[str]]) -> str:
    stream = io.StringIO()
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(CSV_HEADER); writer.writerows(rows)
    return stream.getvalue()


def outputs(root: Path = ROOT) -> dict[Path, bytes]:
    blocks, rows = build_blocks(root)
    return {MD_PATH: render_md(blocks).encode("utf-8"), DOCX_PATH: render_docx(blocks),
            CSV_PATH: ("﻿" + render_csv(rows)).encode("utf-8")}  # BOM: Excel opens Cyrillic correctly


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    files = outputs()
    if args.check:
        stale = [p.relative_to(ROOT).as_posix() for p, data in files.items() if not p.exists() or p.read_bytes() != data]
        if stale:
            print("Застарілі файли пакета вчителя: " + ", ".join(stale) + ". Запусти py scripts/build_teacher_packet.py")
            return 1
        print("teacher packet: OK")
        return 0
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    if CSV_PATH.exists() and CSV_PATH.read_bytes() != files[CSV_PATH]:
        filled = [r for r in csv.DictReader(io.StringIO(CSV_PATH.read_text(encoding="utf-8-sig"))) if (r.get("verdict") or "").strip()]
        if filled:
            print(f"У {CSV_PATH.name} уже є рішення вчителя ({len(filled)}). Не перезаписую: спершу імпортуй або збережи копію.")
            return 1
    for path, data in files.items():
        path.write_bytes(data)
    print(f"teacher packet: {len(LESSONS)} уроків → {', '.join(p.name for p in files)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
