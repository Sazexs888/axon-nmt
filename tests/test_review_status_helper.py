"""Unit tests for tests/review_status.py (guard against AI self-review)."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from review_status import (assert_draft_or_teacher_reviewed, pilot_lesson_check_ids,  # noqa: E402
                           pilot_lesson_topic_ids, review_status_problem)


class ReviewStatusHelperTests(unittest.TestCase):
    def assert_rejected(self, item):
        self.assertIsNotNone(review_status_problem(item), item)
        with self.assertRaises(AssertionError):
            assert_draft_or_teacher_reviewed(self, item)

    def test_accepts_draft_without_review_fields(self):
        assert_draft_or_teacher_reviewed(self, {"id": "q", "status": "draft", "reviewed_at": None})
        assert_draft_or_teacher_reviewed(self, {"id": "q", "status": "draft", "reviewed_at": None, "reviewed_by": None})

    def test_accepts_reviewed_with_iso_date_and_teacher_name(self):
        assert_draft_or_teacher_reviewed(self, {"id": "q", "status": "reviewed", "reviewed_at": "2026-11-01",
                                                "reviewed_by": "О. К."})

    def test_rejects_reviewed_without_teacher_name(self):
        self.assert_rejected({"id": "q", "status": "reviewed", "reviewed_at": "2026-11-01"})
        self.assert_rejected({"id": "q", "status": "reviewed", "reviewed_at": "2026-11-01", "reviewed_by": None})
        self.assert_rejected({"id": "q", "status": "reviewed", "reviewed_at": "2026-11-01", "reviewed_by": "   "})

    def test_rejects_reviewed_without_valid_iso_date(self):
        for reviewed_at in (None, "", "01.11.2026", "2026-02-30", "2026-1-01", 20261101):
            with self.subTest(reviewed_at=reviewed_at):
                self.assert_rejected({"id": "q", "status": "reviewed", "reviewed_at": reviewed_at, "reviewed_by": "О. К."})

    def test_rejects_inconsistent_draft_and_unknown_status(self):
        self.assert_rejected({"id": "q", "status": "draft", "reviewed_at": "2026-11-01"})
        self.assert_rejected({"id": "q", "status": "draft", "reviewed_at": None, "reviewed_by": "О. К."})
        self.assert_rejected({"id": "q", "status": "approved", "reviewed_at": "2026-11-01", "reviewed_by": "О. К."})
        self.assert_rejected({"id": "q", "reviewed_at": None})

    def test_pilot_ids_mirror_import_pilot_review_scope(self):
        content = {"subjects": [{"id": "math", "topics": [
            {"id": "t.pilot", "lesson": {"check_question": "m1"}},
            {"id": "t.out", "pilot_scope": False, "lesson": {"check_question": "m2"}},
            {"id": "t.nolesson"},
        ]}]}
        self.assertEqual(pilot_lesson_check_ids(content), {"m1"})
        self.assertEqual(pilot_lesson_topic_ids(content), {"t.pilot"})


if __name__ == "__main__":
    unittest.main()
