#!/usr/bin/env python3
"""Build a reproducible skill-by-skill inventory from indexed official math banks."""
from __future__ import annotations
import json
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INDEX = ROOT / "data/official/math/index.json"
OUT = ROOT / "docs/NMT_PROGRAM_COVERAGE.md"


def render() -> str:
    content = json.loads((ROOT / "data/seed_content.json").read_text(encoding="utf-8"))
    index = json.loads(INDEX.read_text(encoding="utf-8"))
    banks, counts, identifiers = [], Counter(), defaultdict(list)
    for bank in index["banks"]:
        data = json.loads((INDEX.parent / bank["file"]).read_text(encoding="utf-8"))
        banks.append((bank["file"], len(data["questions"])))
        for question in data["questions"]:
            for skill in question.get("skills", []):
                counts[skill] += 1
                identifiers[skill].append(question["id"])
    skills = {row["id"]: row for row in content.get("math_skills", [])}
    lines = [
        "# Покриття математичних навичок офіційними завданнями НМТ/ЗНО", "",
        "> Автоматично зібрана інвентаризація, а не твердження про повне покриття програми. Кількість означає число завдань у поточному індексі, де авторська розмітка вказує навичку. Метадані draft не є експертно підтвердженою Q-матрицею.", "",
        "Джерело структури програми: [сторінка УЦОЯО «Математика — НМТ-2026»](https://testportal.gov.ua/matematyka-2026/), де зміст НМТ пов’язаний із програмою ЗНО з математики. Цей файл вимірює внесений набір відкритих банків, а не перелік усіх пунктів програми; перед заявою про програмне покриття теми треба звірити з конкретною чинною редакцією програми.", "",
        "## Склад банку", "", "| Файл | Завдань |", "|---|---:|",
    ]
    lines.extend(f"| `{name}` | {count} |" for name, count in banks)
    lines.extend([f"| **Разом** | **{sum(count for _, count in banks)}** |", "", "## Навичка × офіційні завдання", "", "| Навичка | Тема | К-сть | Ідентифікатори | Статус покриття |", "|---|---|---:|---|---|"])
    for skill_id, skill in sorted(skills.items()):
        ids = identifiers.get(skill_id, [])
        lines.append(f"| {skill.get('title_uk', skill_id)} (`{skill_id}`) | `{skill.get('topic', '')}` | {len(ids)} | {', '.join(ids) if ids else '—'} | {'є в банку' if ids else 'немає офіційних завдань'} |")
    lines.extend([
        "", "## Межі інтерпретації", "",
        "- Розмітку `skills` створював укладач транскрипції (`skills_source: codex_estimate` у відповідних записах), а не УЦОЯО; предметна перевірка вчителя потрібна.",
        "- Наявність завдання не доводить достатньої кількості, рівномірності складності чи повного покриття компетентності.",
        "- Нульове покриття означає, що навичку не позначено у поточному офіційному банку; це не доводить відсутність її в інших навчальних матеріалах.",
        "- Перегенерувати: `python3 scripts/build_math_coverage.py`; перевірити актуальність: `python3 scripts/build_math_coverage.py --check`.", "",
    ])
    return "\n".join(lines)


def main() -> None:
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    expected = render()
    if args.check:
        if not OUT.exists() or OUT.read_text(encoding="utf-8") != expected:
            raise SystemExit("Покриття застаріло; запустіть генератор")
        print("NMT_PROGRAM_COVERAGE.md: актуальний")
        return
    OUT.write_text(expected, encoding="utf-8")
    print(f"Оновлено {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
