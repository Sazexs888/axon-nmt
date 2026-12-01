#!/usr/bin/env python3
"""Task 66, stage 1: repair the 200 vektor1 vocabulary gap-fill items (E5.vocab.*).

Problems found by the manual sample (docs/WORK_JOURNAL_66.md):
* every wrong option had the same explanation «… що не підходить за змістом речення» (AGENTS.md §5 forbids
  a shared phrase of more than 5 words in three options);
* 39 items had a distractor that also makes sense in the sentence (e.g. «expects everyone to be vegetarian»),
  i.e. two defensible answers.

The fix keeps the key and its position, swaps only the listed ambiguous distractors for words of the same part
of speech that cannot fit, and writes a specific explanation per wrong option (meaning + the sentence it
produces). Idempotent: running it twice gives the same file.

    py scripts/fix_vocab_gap_items.py          # rewrite data/generated/vektor1/english.json
    py scripts/fix_vocab_gap_items.py --check  # exit 1 if the file still needs the fix
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BANK = ROOT / "data/generated/vektor1/english.json"

# item id -> {ambiguous distractor: replacement that cannot fit}. Each replacement keeps the part of speech.
REPLACE = {
    "E5.vocab.009": {"vegetarian": "portable"},
    "E5.vocab.011": {"volunteering": "helmet"},
    "E5.vocab.015": {"frustrated": "medieval"},
    "E5.vocab.024": {"prepare": "graduate"},
    "E5.vocab.025": {"land": "upload"},
    "E5.vocab.029": {"skip": "land"},
    "E5.vocab.032": {"hurry": "pronounce"},
    "E5.vocab.038": {"brief": "extinct"},
    "E5.vocab.041": {"quiet": "durable", "cheerful": "checked"},
    "E5.vocab.048": {"cooperate": "broadcast"},
    "E5.vocab.050": {"deny": "bake", "warn": "upload", "argue": "melt"},
    "E5.vocab.065": {"accurate": "medieval"},
    "E5.vocab.068": {"efficient": "checked"},
    "E5.vocab.072": {"curious": "durable", "professional": "renewable"},
    "E5.vocab.073": {"cheerful": "northern"},
    "E5.vocab.075": {"stress": "drought"},
    "E5.vocab.077": {"argument": "fever"},
    "E5.vocab.083": {"lonely": "extinct"},
    "E5.vocab.090": {"upload": "bake"},
    "E5.vocab.092": {"pay attention": "overeat"},
    "E5.vocab.105": {"basement": "sunscreen"},
    "E5.vocab.109": {"conversation": "glacier"},
    "E5.vocab.118": {"folk": "renewable", "jealous": "checked"},
    "E5.vocab.122": {"postpone": "peel", "evaluate": "melt"},
    "E5.vocab.130": {"goal": "honey"},
    "E5.vocab.135": {"cash": "hood"},
    "E5.vocab.137": {"journey": "pottery"},
    "E5.vocab.150": {"resident": "glacier"},
    "E5.vocab.154": {"anxious": "waterproof"},
    "E5.vocab.155": {"rural": "pessimistic", "noisy": "vintage"},
    "E5.vocab.156": {"convenient": "scruffy", "mature": "extinct"},
    "E5.vocab.157": {"outgoing": "checked", "fresh": "renewable"},
    "E5.vocab.159": {"expense": "avalanche", "risk": "freckles"},
    "E5.vocab.160": {"pessimistic": "waterproof"},
    "E5.vocab.168": {"stamina": "pottery"},
    "E5.vocab.191": {"mist": "latitude"},
}
# Sentences rewritten because the original made a distractor plausible ("It takes me ten minutes to set off").
SENTENCES = {
    "E5.vocab.025": "After a busy day, it takes me only ten minutes to _____ in bed.",
    "E5.vocab.050": "When a friend says sorry, it is healthier to _____ them and move on.",
}
PREFIX = "Choose the correct word to complete the sentence: "
MEANING_RE = re.compile(r"«([^»]*)»")
# Three different frames, one per wrong option, so no phrase repeats across the options of one question.
FRAMES = (
    "„{w}“ означає «{m}»; речення «{s}» не має змісту.",
    "„{w}“ — це «{m}», а тут потрібне слово зі значенням «{km}».",
    "Із „{w}“ («{m}») вийде «{s}» — так англійською не кажуть.",
)


def fill(sentence: str, word: str) -> str:
    article = "an" if word[:1].lower() in "aeiou" else "a"
    return sentence.replace("a/an _____", f"{article} {word}").replace("_____", word)


def meanings(questions: list[dict]) -> dict[str, str]:
    """word -> Ukrainian meaning, taken from the existing explanations and the meaning items."""
    found: dict[str, str] = {}
    for q in questions:
        if not q["id"].startswith("E5.vocab"):
            continue
        explanation = q.get("explanation", {})
        if "complete the sentence" in q["prompt"]:
            key = q["choices"][q["answer"]]
            m = MEANING_RE.search(explanation.get("answer", "").split("означає", 1)[-1])
            if m:
                found.setdefault(key, m.group(1))
            wrong = [c for i, c in enumerate(q["choices"]) if i != q["answer"]]
            for word, text in zip(wrong, explanation.get("wrong_options", [])):
                m = MEANING_RE.search(text)
                if m:
                    found.setdefault(word, m.group(1))
        else:
            word = re.search(r"«([^»]*)»", q["prompt"])
            if word:
                found.setdefault(word.group(1), q["choices"][q["answer"]])
            for text in explanation.get("wrong_options", []):
                m = re.match(r"„([^“]*)“ — це переклад слова «([^»]*)»", text)
                if m:
                    found.setdefault(m.group(2), m.group(1))
    return found


def repair(questions: list[dict]) -> int:
    known = meanings(questions)
    changed = 0
    for q in questions:
        if not (q["id"].startswith("E5.vocab") and "complete the sentence" in q["prompt"]):
            continue
        before = json.dumps(q, ensure_ascii=False, sort_keys=True)
        swaps = REPLACE.get(q["id"], {})
        q["choices"] = [swaps.get(c, c) for c in q["choices"]]
        if q["id"] in SENTENCES:
            q["prompt"] = PREFIX + SENTENCES[q["id"]]
        sentence = q["prompt"][len(PREFIX):]
        key = q["choices"][q["answer"]]
        key_meaning = known[key]
        wrong = [c for i, c in enumerate(q["choices"]) if i != q["answer"]]
        if len(set(q["choices"])) != len(q["choices"]):
            raise ValueError(f"{q['id']}: duplicate choices after replacement")
        explanation = q["explanation"]
        explanation["wrong_options"] = [
            FRAMES[i % len(FRAMES)].format(w=w, m=known[w], s=fill(sentence, w), km=key_meaning)
            for i, w in enumerate(wrong)]
        explanation["answer"] = f"Правильний варіант «{key}» означає «{key_meaning}»: «{fill(sentence, key)}»."
        if json.dumps(q, ensure_ascii=False, sort_keys=True) != before:
            changed += 1
    return changed


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    payload = json.loads(BANK.read_text(encoding="utf-8"))
    questions = payload["questions"] if isinstance(payload, dict) else payload
    changed = repair(questions)
    if args.check:
        print(f"{changed} vocabulary items still need the fix")
        return 1 if changed else 0
    BANK.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(f"Updated {changed} vocabulary gap items in {BANK.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
