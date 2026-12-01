#!/usr/bin/env python3
"""Validate data/seed_content.json. Usage: python3 scripts/check_content.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backend.app.content import CONTENT_PATH, all_topics, load_content, validate_content  # noqa: E402

content = load_content()
problems = validate_content(content)
questions = sum(len(s["questions"]) for s in content["subjects"])
drafts = sum(1 for s in content["subjects"] for q in s["questions"] if q.get("status") == "draft")
lessons = sum(1 for t in all_topics(content) if "lesson" in t)
error_types = content.get("error_types", [])
print(f"{CONTENT_PATH.relative_to(CONTENT_PATH.parents[1])}: {len(content['subjects'])} предмети, "
      f"{len(all_topics(content))} тем, {lessons} уроки, {questions} завдань ({drafts} у статусі draft), "
      f"{len(error_types)} типів помилок")
if problems:
    print("ПРОБЛЕМИ:\n- " + "\n- ".join(problems))
    sys.exit(1)
for purpose in ("practice", "extra_practice", "lesson_check", "diagnostic", "exam"):
    ids = [q["id"] for sub in content["subjects"] for q in sub["questions"] if purpose in q.get("purposes", [])]
    print(f"  {purpose}: {len(ids)} ({', '.join(ids)})")
print("OK")
