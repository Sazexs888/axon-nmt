#!/usr/bin/env python3
"""Deterministic sample of learner-visible questions for a manual check (task 66, stage 1).

    py scripts/sample_content.py --seed 66 --per-subject 10 --out tmp/audit25/sample.md

Collects questions from every bank the client loads (seed subjects, generated banks, Gemini/vektor1
packages, official banks), drops hidden ids and the demo baseline, and prints the full question,
choices, key and explanation so a person can check each one against its solution or source.
"""
from __future__ import annotations

import argparse
import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
SUBJECTS = ("math", "ukrainian", "history", "english")
BASELINE = {"m1", "m2", "e1", "e2", "u1", "u2", "h1", "h2"}


def load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def subject_of(question: dict, fallback: str | None) -> str | None:
    value = question.get("subject_id") or question.get("subject") or fallback
    return value if value in SUBJECTS else fallback


def items_of(payload) -> list[dict]:
    if isinstance(payload, list):
        return [q for q in payload if isinstance(q, dict)]
    for key in ("questions", "items"):
        if isinstance(payload.get(key), list):
            return [q for q in payload[key] if isinstance(q, dict)]
    return []


def collect() -> list[tuple[str, str, dict]]:
    """Return (subject, source file, question) for every learner-visible question."""
    found: list[tuple[str, str, dict]] = []
    hidden: set[str] = set()

    def add(path: Path, fallback: str | None):
        for q in items_of(load(path)):
            subject = subject_of(q, fallback)
            if subject and (q.get("choices") is not None or q.get("answer") is not None):
                found.append((subject, str(path.relative_to(ROOT)).replace("\\", "/"), q))

    seed = load(DATA / "seed_content.json")
    for subject in seed["subjects"]:
        for q in subject.get("questions", []):
            found.append((subject["id"], "data/seed_content.json", q))
    for name in ("math_items.json", "gemini_bank.json", "gemini_bank2.json"):
        add(DATA / "generated" / name, "math" if name == "math_items.json" else None)
    for package in ("gemini", "vektor1"):
        manifest = load(DATA / "generated" / package / "manifest.json")
        hidden |= set(manifest.get("hidden_ids", []))
        for subject, entry in manifest.get("subjects", {}).items():
            if isinstance(entry, str):
                add(DATA / "generated" / package / entry, subject)
            else:
                index = load(DATA / "generated" / package / entry["index"])
                files = [v for v in (index.values() if isinstance(index, dict) else index) if isinstance(v, str)]
                topics = index.get("chunks") or index.get("topics") if isinstance(index, dict) else None
                if isinstance(topics, (list, dict)):
                    files = [t.get("file") for t in (topics.values() if isinstance(topics, dict) else topics) if isinstance(t, dict) and t.get("file")]
                for file in files:
                    path = DATA / "generated" / package / file
                    if path.is_file():
                        add(path, subject)
    for subject in SUBJECTS:
        index = DATA / "official" / subject / "index.json"
        for bank in load(index)["banks"]:
            add(index.parent / bank["file"], subject)
    seen: set[str] = set()
    visible = []
    for subject, source, q in found:
        qid = str(q.get("id", ""))
        if not qid or qid in BASELINE or qid in hidden or q.get("hidden") or qid in seen:
            continue
        seen.add(qid)
        visible.append((subject, source, q))
    return visible


def render(q: dict) -> list[str]:
    lines = [f"**Умова:** {q.get('prompt') or q.get('question') or q.get('text')}"]
    if q.get("stimulus"):
        stimulus = q["stimulus"] if isinstance(q["stimulus"], str) else json.dumps(q["stimulus"], ensure_ascii=False)
        lines.append(f"**Стимул:** {stimulus[:1500]}")
    for i, choice in enumerate(q.get("choices") or []):
        lines.append(f"- [{i}] {choice if isinstance(choice, str) else json.dumps(choice, ensure_ascii=False)}")
    lines.append(f"**Ключ:** `{json.dumps(q.get('answer'), ensure_ascii=False)}`")
    if q.get("explanation"):
        lines.append(f"**Пояснення:** {q['explanation'] if isinstance(q['explanation'], str) else json.dumps(q['explanation'], ensure_ascii=False)}")
    if q.get("wrong_options"):
        lines.append(f"**wrong_options:** {json.dumps(q['wrong_options'], ensure_ascii=False)}")
    if q.get("page_image"):
        lines.append(f"**page_image:** {q['page_image']}")
    return lines


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--seed", type=int, default=66)
    parser.add_argument("--per-subject", type=int, default=10)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    visible = collect()
    rng = random.Random(args.seed)
    out = [f"# Вибірка контенту (seed {args.seed}, {args.per_subject} на предмет)", ""]
    for subject in SUBJECTS:
        pool = sorted((x for x in visible if x[0] == subject), key=lambda x: str(x[2].get("id")))
        out.append(f"## {subject} — у пулі {len(pool)}")
        for _, source, q in rng.sample(pool, min(args.per_subject, len(pool))):
            out += ["", f"### {q.get('id')} · `{source}` · тип {q.get('type')} · {q.get('status')}"] + render(q)
        out.append("")
    text = "\n".join(out) + "\n"
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text, encoding="utf-8", newline="\n")
        print(f"{args.out}: {sum(1 for x in visible)} видимих питань у пулі")
    else:
        sys.stdout.reconfigure(encoding="utf-8")
        print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
