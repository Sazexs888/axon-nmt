#!/usr/bin/env python3
"""Heuristic search for defective practice items in the learner-visible banks (task 67).

Manual samples in task 66 found ~4 % defective items in the Gemini/vektor1 banks. The defects fall into a few
classes that a script can *suspect* (a person still decides):

* ``remark``        — an authoring remark leaked into a choice/prompt/explanation («як? ні — …», «А помилка: …»);
* ``dup-choice``    — two identical choices (or matching labels): two correct answers or a broken item;
* ``count-reveal``  — a «скільки …» question whose option lists the very parts it asks to count;
* ``key-gloss``     — (language subjects) only the key carries a parenthetical gloss/reason, so it stands out;
* ``wo-template``   — a wrong-option explanation that only translates the option («„x“ — означає «…».»)
                      or is shorter than four words, i.e. it never says why the option fails here;
* ``wo-shape``      — wrong_options count/order does not match the wrong choices, or an entry speaks about the key;
* ``match-overlap`` — two right-hand labels of a matching item share most content words, so both may fit.

Every flagged item is either fixed or listed in ``data/qa/item_defects_reviewed.json`` with a reason
(``id`` → ``{"rule": …, "reason": …}``). ``--unreviewed`` prints only flags that nobody has decided on yet;
``tests/test_item_defects.py`` keeps that list empty.

    py scripts/find_item_defects.py                 # every flag
    py scripts/find_item_defects.py --unreviewed    # flags without a decision
    py scripts/find_item_defects.py --rule remark --full
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
import sample_content  # noqa: E402  (shared collector of learner-visible questions)

REVIEWED = ROOT / "data" / "qa" / "item_defects_reviewed.json"
# Inside a *choice* even a quiet verdict («— правильно (…)») is an authoring remark: the learner sees it.
CHOICE_REMARK = re.compile(r"—\s*правильн\w*\s*[(!]|\bнеправильн\w*\s*[(!]|[Пп]омилка\s*:")
RULES = ("remark", "dup-choice", "count-reveal", "key-gloss", "wo-template", "wo-shape", "match-overlap")

REMARK = re.compile(
    r"\?\s*[Нн]і\b\s*[—–,-]"                # «як? ні — у «сіллю» є!», «…? Ні, візьмемо …»
    r"|[Вв]ізьмемо\b|[Пп]равильніше\s+(?:було|буде)|[Кк]раще\s+(?:взяти|замінити|явна)"
    r"|\bА помилка:"
    r"|\(замінимо|замінимо на «|у скрипті"
    r"|\b(?:TODO|FIXME|TBD)\b"
    r"|(?<![А-Яа-яІіЇїЄєҐґ])[Сс]топ[,!]"
    r"|насправді\s+ні\b"
    r"|перепишемо|виправимо\s+(?:умову|варіант)"
    r"|(?:умову|варіант)\s+треба\s+(?:змінити|виправити)"
)
COUNT = re.compile(r"скільки|кількіст", re.I)
GLOSS = re.compile(r"\([^()$]{2,}\)")
WO_TEMPLATE = re.compile(r"^[„«\"][^“»\"]+[“»\"]\s*[—–-]\s*(?:це\s+)?означає\s+«[^»]*»\.?$")
SHORT_OK = re.compile(r"правильн|нормативн|навпаки|анахронізм")
QUOTED = re.compile(r"[„«\"][^“»\"]*[“»\"]")
WORD = re.compile(r"[A-Za-zА-Яа-яІіЇїЄєҐґ’']{4,}")
STOP = {"який", "яка", "яке", "які", "того", "цього", "його", "їхній", "також", "лише", "тільки", "через",
        "після", "перед", "між", "щодо", "внаслідок", "часів", "року", "роки", "років", "with", "that", "this",
        "from", "have", "will", "there", "their", "about", "слово", "слова", "речення", "частина", "частини"}
LANG = {"ukrainian", "english"}


def norm(text, fold: bool = True) -> str:
    text = re.sub(r"\s+", " ", str(text)).strip().rstrip(".")
    return text.casefold() if fold else text


def strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for key, item in value.items():
            if "note" not in key and "review" not in key:
                yield from strings(item)
    elif isinstance(value, list):
        for item in value:
            yield from strings(item)


def wrong_options(q: dict) -> list:
    exp = q.get("explanation")
    return exp.get("wrong_options") or [] if isinstance(exp, dict) else []


def stems(text: str) -> set[str]:
    return {w.casefold()[:5] for w in WORD.findall(str(text)) if w.casefold() not in STOP}


def check(subject: str, q: dict) -> list[tuple[str, str]]:
    """Return (rule, detail) flags for one question."""
    flags: list[tuple[str, str]] = []
    choices = q.get("choices") or []
    answer = q.get("answer")
    text_choices = all(isinstance(c, str) for c in choices)
    learner_text = [q.get("prompt"), q.get("stimulus"), choices, q.get("left"), q.get("right"), q.get("items"),
                    q.get("explanation"), q.get("hint")]
    for value in learner_text:
        for text in strings(value):
            hit = REMARK.search(text)
            if hit:
                flags.append(("remark", text[max(0, hit.start() - 40): hit.end() + 40]))
                break
    for value in (choices, q.get("left"), q.get("right"), q.get("items")):
        for text in strings(value):
            if CHOICE_REMARK.search(text) and not any(f[0] == "remark" for f in flags):
                flags.append(("remark", text[:160]))
    for field in ("choices", "left", "right", "items"):
        # Case matters: capitalisation items offer «Чорне море» against «чорне море» on purpose.
        values = [norm(c, fold=False) for c in q.get(field) or [] if isinstance(c, str)]
        dups = [c for c, n in Counter(values).items() if n > 1 and c]
        if dups:
            flags.append(("dup-choice", f"{field}: {dups}"))
    if COUNT.search(str(q.get("prompt", ""))) and text_choices:
        loud = [c for c in choices if re.search(r"[;:(«„]", re.sub(r"\$[^$]*\$", "", c))]
        if loud:
            flags.append(("count-reveal", str(loud)))
    single = q.get("type") in (None, "single_choice", "cloze_choice")
    if single and subject in LANG and text_choices and isinstance(answer, int) and 0 <= answer < len(choices):
        key = re.sub(r"\$[^$]*\$", "", choices[answer])
        others = [re.sub(r"\$[^$]*\$", "", c) for i, c in enumerate(choices) if i != answer]
        if GLOSS.search(key) and not any(GLOSS.search(o) for o in others) and not GLOSS.search(str(q.get("prompt", ""))):
            flags.append(("key-gloss", choices[answer]))
    wos = wrong_options(q)
    for note in wos:
        if not isinstance(note, str):
            continue
        head = QUOTED.match(note.strip())
        rest = note.strip()[head.end():] if head else note
        # «not used here» / a bare translation says nothing about *this* sentence.
        # A short verdict that the option itself is correct («утворено правильно») or reversed («бо навпаки») is
        # terse but specific to the item; manual samples (task 66) did not count it as a defect.
        short = len(rest.split()) < 5 and not SHORT_OK.search(rest)
        if WO_TEMPLATE.match(note.strip()) or short:
            flags.append(("wo-template", note))
            break
    if single and text_choices and isinstance(answer, int) and 0 <= answer < len(choices) and wos:
        wrong = [c for i, c in enumerate(choices) if i != answer]
        if len(wos) != len(wrong):
            flags.append(("wo-shape", f"{len(wos)} пояснень на {len(wrong)} неправильних варіантів"))
        else:
            for choice, note in zip(wrong, wos):
                head = norm(QUOTED.match(str(note).strip()).group(0)[1:-1]) if QUOTED.match(str(note).strip()) else ""
                if head and head != norm(choice) and norm(choice) not in head and head not in norm(choice):
                    flags.append(("wo-shape", f"пояснення «{note[:60]}» стоїть навпроти варіанта «{choice[:60]}»"))
                    break
            key = norm(choices[answer])
            for note in wos:
                match = QUOTED.match(str(note).strip())
                if match and norm(match.group(0)[1:-1]) == key and key not in map(norm, wrong):
                    flags.append(("wo-shape", f"пояснення неправильного варіанта говорить про ключ: {note[:80]}"))
                    break
    if q.get("type") == "matching" and isinstance(q.get("right"), list):
        right = [r for r in q["right"] if isinstance(r, str)]
        for i, first in enumerate(right):
            for second in right[i + 1:]:
                a, b = stems(first), stems(second)
                common = a & b
                if len(common) >= 2 and len(common) / max(1, min(len(a), len(b))) >= 0.6:
                    flags.append(("match-overlap", f"«{first}» / «{second}»"))
                    break
            else:
                continue
            break
    return flags


def scan() -> list[dict]:
    rows = []
    for subject, source, q in sample_content.collect():
        if source.startswith("data/official/"):
            continue  # official items keep the original wording and keys (AGENTS.md §5)
        for rule, detail in check(subject, q):
            rows.append({"id": str(q.get("id")), "subject": subject, "source": source, "rule": rule, "detail": detail})
    return rows


def reviewed() -> dict:
    if not REVIEWED.exists():
        return {}
    return json.loads(REVIEWED.read_text(encoding="utf-8")).get("items", {})


def unreviewed(rows: list[dict]) -> list[dict]:
    decided = reviewed()
    return [r for r in rows if r["rule"] not in (decided.get(r["id"], {}).get("rules") or [])]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--rule", choices=RULES)
    parser.add_argument("--unreviewed", action="store_true", help="лише прапорці без рішення в reviewed-файлі")
    parser.add_argument("--full", action="store_true", help="друкувати все завдання JSON-ом")
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    rows = scan()
    if args.unreviewed:
        rows = unreviewed(rows)
    if args.rule:
        rows = [r for r in rows if r["rule"] == args.rule]
    full = {}
    if args.full:
        full = {str(q.get("id")): q for _, _, q in sample_content.collect()}
    for row in rows:
        print(f"{row['rule']}\t{row['id']}\t{row['source']}\t{row['detail']}")
        if args.full:
            print(json.dumps(full[row["id"]], ensure_ascii=False))
    print(f"# {len(rows)} прапорців: {dict(Counter(r['rule'] for r in rows))}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
