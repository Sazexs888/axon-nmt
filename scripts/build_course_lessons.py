#!/usr/bin/env python3
"""Build full course lessons from compact authored specs (task 66, stage 4).

    py scripts/build_course_lessons.py data/course_specs/history_batch01.py   # writes data/course/<subject>/<id>.json
    py scripts/build_course_lessons.py --check data/course_specs/*.py          # exit 1 if a built file is stale

A spec module defines LESSONS = [ {...}, ... ]. Each lesson spec gives only authored content:

    {"id": "history.rus.01",
     "why": "…",                                   # why_this_matters
     "theory": [("Заголовок", "Текст"), …],         # 6–10 sections
     "examples": [("Умова", "Розв'язок", "Пояснення"), …],   # exactly 3, growing difficulty
     "traps": [("Пастка", "Як уникнути"), …],
     "tests": [{"q": "…", "right": "…", "wrong": ["…", "…", "…"], "hint": "…",
                "idea": "…", "steps": ["…", "…"], "why_wrong": ["…", "…", "…"]}, …],  # 5–8
     "summary": ["…", …], "cards": [("питання", "відповідь"), …]}

Title, goal, prerequisites and module come from the subject syllabus, so the lesson can never drift from
the plan. The correct option's position is spread over all positions by a fixed per-lesson rotation (no
randomness, so rebuilding gives the same file). Every wrong option gets its own explanation, written in
the spec in the order of `wrong`; the builder prefixes it with the option text as AGENTS.md §5 requires.
Status is always draft; `reviewed` is never set here.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import random
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
COURSE = ROOT / "data" / "course"
SUBJECT_OF = {"history": "history", "ukrainian": "ukrainian", "eng": "english"}


def load_specs(path: Path) -> list[dict]:
    spec = importlib.util.spec_from_file_location(path.stem, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.LESSONS


def syllabus_entry(subject: str, lesson_id: str) -> tuple[dict, str]:
    syllabus = json.loads((COURSE / subject / "syllabus.json").read_text(encoding="utf-8"))
    entry = next((row for row in syllabus["lessons"] if row["id"] == lesson_id), None)
    if entry is None:
        raise ValueError(f"{lesson_id}: not in {subject} syllabus")
    module = next(m["id"] for m in syllabus["modules"] if lesson_id in m["lessons"])
    return entry, module


def existing_key_orders(skip_id: str) -> set[tuple[int, ...]]:
    orders = set()
    for path in COURSE.glob("*/*.json"):
        if path.name in {"syllabus.json", "index.json"} or path.stem == skip_id:
            continue
        lesson = json.loads(path.read_text(encoding="utf-8"))
        keys = tuple(q.get("answer") for q in lesson.get("mini_test", []))
        if len(keys) >= 5:
            orders.add(keys)
    return orders


def positions(lesson_id: str, count: int, options: int = 4) -> list[int]:
    """Balanced, non-periodic key positions seeded by the lesson id.

    Every position is used (no position more than ceil(count/options) times); the order is a seeded shuffle.
    A cyclic order (k, k+1, k+2, …) or one identical to another lesson's would let a learner guess the key
    from the pattern (audit_course flags both), so the salt is bumped until the order is neither.
    """
    taken = existing_key_orders(lesson_id)
    for salt in range(1000):
        rng = random.Random(int(hashlib.sha256(f"{lesson_id}#{salt}".encode()).hexdigest(), 16))
        pool = [i % options for i in range(count)]
        rng.shuffle(pool)
        cyclic = all(pool[i] == (pool[0] + i) % options for i in range(count))
        if not cyclic and tuple(pool) not in taken:
            return pool
    raise ValueError(f"{lesson_id}: could not find a unique key order")


def without_echo(choice: str, why: str) -> str:
    """«Каракорум» — Каракорум — столиця… reads as a stutter (and audit_course flags «X — X —»):
    drop the option text when the explanation starts with it, keeping «Каракорум» — столиця…"""
    if why.lower().startswith(choice.lower()):
        rest = why[len(choice):].lstrip()
        if rest.startswith("—"):
            rest = rest[1:].lstrip()
        if rest:
            return rest
    return why


def build(spec: dict) -> tuple[str, dict]:
    lesson_id = spec["id"]
    subject = SUBJECT_OF[lesson_id.split(".")[0]]
    entry, module = syllabus_entry(subject, lesson_id)
    problems = []
    if not 6 <= len(spec["theory"]) <= 10: problems.append(f"theory {len(spec['theory'])} sections")
    if len(spec["examples"]) != 3: problems.append(f"{len(spec['examples'])} worked examples")
    if not 5 <= len(spec["tests"]) <= 8: problems.append(f"{len(spec['tests'])} tests")
    # An unfinished draft (empty summary, «…» explanations, copied notes) must never reach a learner.
    if len(spec["summary"]) < 4 or len(spec["cards"]) < 4: problems.append("summary and cards need at least 4 items each")
    if sum(len(text.split()) for _, text in spec["theory"]) < 120: problems.append("theory has fewer than 120 words (audit_course minimum)")
    for n, t in enumerate(spec["tests"], start=1):
        notes = [x.strip(" .…") for x in t.get("why_wrong", [])]
        if any(not x for x in notes) or len(set(notes)) != len(notes):
            problems.append(f"test {n}: empty or repeated wrong-option explanation")
    keys = positions(lesson_id, len(spec["tests"]))
    tests = []
    for n, (t, key) in enumerate(zip(spec["tests"], keys), start=1):
        if len(t["wrong"]) != 3 or len(t["why_wrong"]) != 3:
            problems.append(f"test {n}: need 3 wrong options and 3 explanations")
            continue
        # Same normalisation as tests/course_content.test.mjs: options differing only by spaces, colons,
        # quotes or apostrophes count as duplicates, so such a punctuation item must change something visible.
        def same(value: str) -> str:
            return re.sub(r"[\s;:!«»\"'’]+", "", value.lower()).rstrip(".")
        if len({same(x) for x in (t["right"], *t["wrong"])}) != 4:
            problems.append(f"test {n}: duplicate choices (after the Node test normalisation)")
        choices = list(t["wrong"])
        choices.insert(key, t["right"])
        tests.append({
            "id": f"{lesson_id}.check.{n:02d}",
            "prompt": t["q"],
            "choices": choices,
            "answer": key,
            "hint": t["hint"],
            "explanation": {
                "idea": t["idea"],
                "steps": t["steps"],
                # Gap items («інтерв..ю») give the filled word in "full"; «…н. е.» already ends with a full stop.
                "answer": f"Правильна відповідь: {t.get('full', t['right'])}" + ("" if t.get("full", t["right"]).endswith(".") else "."),
                "wrong_options": [f"«{w}» — {without_echo(w, why)}" for w, why in zip(t["wrong"], t["why_wrong"])],
            },
        })
    # AGENTS.md §5: the key must not stand out as the longest, most detailed option. A key that is clearly
    # longer than every distractor (≥ 25 % and ≥ 8 characters over the runner-up) is a guessing cue;
    # allow at most one such question per lesson (names of different length are not a cue).
    standout = [t["q"] for t in spec["tests"]
                if len(t["right"]) >= 1.25 * max(map(len, t["wrong"])) and len(t["right"]) - max(map(len, t["wrong"])) >= 8]
    if len(standout) > 1:
        problems.append(f"key clearly longest in {len(standout)} questions: {standout[0][:50]}")
    if problems:
        raise ValueError(f"{lesson_id}: " + "; ".join(problems))
    lesson = {
        "id": lesson_id,
        "subject_id": subject,
        "module_id": module,
        "title": entry["title"],
        "status": "draft",
        "source_refs": entry.get("program_refs", []),
        "estimated_minutes": entry.get("estimated_minutes", 30),
        "goal": entry["goal"],
        "why_this_matters": spec["why"],
        "theory": [{"heading": h, "text": x} for h, x in spec["theory"]],
        "worked_examples": [{"prompt": p, "solution": s, "explanation": e} for p, s, e in spec["examples"]],
        "common_traps": [{"trap": a, "fix": b} for a, b in spec["traps"]],
        "mini_test": tests,
        "summary": spec["summary"],
        "cards": [{"front": f, "back": b} for f, b in spec["cards"]],
        "review_note": "Claude Code 28.11.2026 (задача 66): урок написано за планом курсу; статус draft — потребує перевірки вчителем.",
        "prerequisites": entry.get("prerequisites", []),
        "course_quality": "claude_written",
    }
    return subject, lesson


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("specs", nargs="+", type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    stale = []
    for spec_path in args.specs:
        for spec in load_specs(spec_path):
            subject, lesson = build(spec)
            target = COURSE / subject / f"{lesson['id']}.json"
            text = json.dumps(lesson, ensure_ascii=False, indent=2) + "\n"
            if args.check:
                if not target.is_file() or target.read_text(encoding="utf-8") != text:
                    stale.append(str(target.relative_to(ROOT)))
                continue
            target.write_text(text, encoding="utf-8", newline="\n")
            print(f"wrote {target.relative_to(ROOT)} (keys {[t['answer'] for t in lesson['mini_test']]})")
    if args.check:
        print(f"{len(stale)} stale lesson files" + (": " + ", ".join(stale) if stale else ""))
        return 1 if stale else 0
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
