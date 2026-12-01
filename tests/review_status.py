"""Shared review-status checks for regression tests.

Official tasks (data/official/**) can be marked ``reviewed`` only by a named
teacher via scripts/import_official_review.py; math pilot lessons and their
check questions only via scripts/import_pilot_review.py. Tests for such items
therefore accept exactly two states (same rule as
scripts/check_official_languages.py):

* ``status == "draft"`` and ``reviewed_at is None`` (no ``reviewed_by``);
* ``status == "reviewed"`` with an ISO ``reviewed_at`` (YYYY-MM-DD) and a
  non-empty ``reviewed_by``.

``reviewed`` without a teacher name or date is always rejected: that is the
guard against AI self-review and must not be weakened.
"""
from __future__ import annotations

import re
from datetime import date

_ISO_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")


def _valid_iso_date(value) -> bool:
    if not isinstance(value, str) or not _ISO_DATE.fullmatch(value):
        return False
    try:
        return date.fromisoformat(value).isoformat() == value
    except ValueError:
        return False


def review_status_problem(item: dict) -> str | None:
    """Return a description of what is wrong, or None if the state is allowed."""
    status = item.get("status")
    reviewed_at = item.get("reviewed_at")
    reviewed_by = item.get("reviewed_by")
    if status == "draft":
        if reviewed_at is not None:
            return f"draft із reviewed_at={reviewed_at!r}"
        if reviewed_by not in (None, ""):
            return f"draft із reviewed_by={reviewed_by!r}"
        return None
    if status == "reviewed":
        if not _valid_iso_date(reviewed_at):
            return f"reviewed без коректної дати reviewed_at (={reviewed_at!r})"
        if not isinstance(reviewed_by, str) or not reviewed_by.strip():
            return "reviewed без імені вчителя в reviewed_by"
        return None
    return f"недопустимий status={status!r}"


def assert_draft_or_teacher_reviewed(testcase, item: dict, msg=None) -> None:
    """Fail unless ``item`` is draft, or reviewed by a named teacher on a valid date."""
    problem = review_status_problem(item)
    if problem is not None:
        label = item.get("id", "<без id>")
        testcase.fail(f"{label}: {problem}" + (f" ({msg})" if msg else ""))


def pilot_lesson_check_ids(content: dict) -> set[str]:
    """IDs of math check questions that scripts/import_pilot_review.py may mark reviewed.

    Mirrors the importer: lessons of math topics with ``pilot_scope`` not False.
    """
    math = next(subject for subject in content["subjects"] if subject["id"] == "math")
    return {topic["lesson"]["check_question"] for topic in math["topics"]
            if topic.get("lesson") and topic.get("pilot_scope") is not False
            and topic["lesson"].get("check_question")}


def pilot_lesson_topic_ids(content: dict) -> set[str]:
    """Math topic IDs whose lessons scripts/import_pilot_review.py may mark reviewed."""
    math = next(subject for subject in content["subjects"] if subject["id"] == "math")
    return {topic["id"] for topic in math["topics"]
            if topic.get("lesson") and topic.get("pilot_scope") is not False}
