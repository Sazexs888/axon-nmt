"""Teacher packet (15 lessons) and the lesson import that is the only way to `reviewed` (task 65, stage 5)."""
import csv
import io
import json
import shutil
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.build_teacher_packet import LESSONS, build_blocks, load_lesson, outputs, render_md, tex_to_text  # noqa: E402
from scripts.import_review import apply_lesson_review  # noqa: E402
from tests.review_status import review_status_problem  # noqa: E402


class TexToTextTests(unittest.TestCase):
    def test_lesson_formulas_become_unambiguous_plain_text(self):
        cases = {
            r"x_{1,2}=\frac{-b\pm\sqrt D}{2a}": "x₁,₂=(−b±√D)/(2a)",
            r"\sqrt{x^2}=|x|": "√(x²)=|x|",
            r"\frac{\sqrt a}{\sqrt b}": "√a/√b",
            r"\frac{2^7\cdot2^{-3}}{2^2}": "(2⁷·2⁻³)/2²",
            r"\sin^2\alpha+\cos^2\alpha=1": "sin²α+cos²α=1",
            r"30^\circ": "30°",
            r"b_n=b_1q^{n-1}": "bₙ=b₁qⁿ⁻¹",
            r"\operatorname{tg}x": "tg x",
            r"\frac{x+1}{3}": "(x+1)/3",
        }
        for tex, expected in cases.items():
            with self.subTest(tex=tex):
                self.assertEqual(tex_to_text(tex), expected)

    def test_unknown_command_is_kept_not_dropped(self):
        self.assertIn(r"\mystery", tex_to_text(r"a\mystery b"))


class PacketTests(unittest.TestCase):
    def test_selection_is_6_math_and_3_per_other_subject(self):
        prefixes = [lesson_id.split(".")[0] for lesson_id, _ in LESSONS]
        self.assertEqual({p: prefixes.count(p) for p in set(prefixes)}, {"math": 6, "ukrainian": 3, "history": 3, "eng": 3})
        self.assertEqual(len(set(lesson_id for lesson_id, _ in LESSONS)), 15)

    def test_packet_has_every_lesson_every_key_and_no_raw_latex(self):
        blocks, rows = build_blocks()
        md = render_md(blocks)
        self.assertNotIn("$", md)
        self.assertNotRegex(md, r"\\[A-Za-z]{2,}")
        for lesson_id, _ in LESSONS:
            lesson = load_lesson(lesson_id)
            self.assertIn(lesson["title"], md)
            for q in lesson["mini_test"]:
                self.assertIn(q["id"], md)
        self.assertEqual(md.count("← КЛЮЧ"), sum(len(load_lesson(i)["mini_test"]) for i, _ in LESSONS))
        self.assertEqual(len(rows), sum(1 + len(load_lesson(i)["mini_test"]) for i, _ in LESSONS))

    def test_docx_is_a_valid_word_package_with_the_same_text(self):
        data = next(v for k, v in outputs().items() if k.suffix == ".docx")
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            names = set(archive.namelist())
            self.assertTrue({"[Content_Types].xml", "word/document.xml", "word/styles.xml"} <= names)
            document = archive.read("word/document.xml").decode("utf-8")
        self.assertIn("math.equations.03.check.01", document)
        self.assertIn("Вірно ☐", document)

    def test_generated_files_are_up_to_date(self):
        for path, data in outputs().items():
            with self.subTest(path=path.name):
                self.assertTrue(path.exists(), "run py scripts/build_teacher_packet.py")
                self.assertEqual(path.read_bytes(), data, "run py scripts/build_teacher_packet.py")


class LessonImportTests(unittest.TestCase):
    LESSON = "math.equations.03"

    def setUp(self):
        self.temp = Path(tempfile.mkdtemp())
        (self.temp / "course" / "math").mkdir(parents=True)
        shutil.copy2(ROOT / "data/course/math" / f"{self.LESSON}.json", self.temp / "course/math")
        self.lesson = load_lesson(self.LESSON)
        self.fixes = self.temp / "REVIEW_FIXES.md"

    def tearDown(self):
        shutil.rmtree(self.temp, ignore_errors=True)

    def _csv(self, verdicts: dict[str, tuple[str, str]]) -> Path:
        path = self.temp / "answers.csv"
        with path.open("w", encoding="utf-8", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(["lesson_id", "item_id", "verdict", "comment"])
            for item, (verdict, comment) in verdicts.items():
                writer.writerow([self.LESSON, item, verdict, comment])
        return path

    def _items(self):
        return ["lesson", *(q["id"] for q in self.lesson["mini_test"])]

    def _read(self):
        return json.loads((self.temp / "course/math" / f"{self.LESSON}.json").read_text(encoding="utf-8"))

    def test_all_ok_marks_lesson_reviewed_with_teacher_signature(self):
        path = self._csv({item: ("ok", "") for item in self._items()})
        self.assertEqual(apply_lesson_review(path, "О. К.", "2026-11-20", course_dir=self.temp / "course", fixes_path=self.fixes), (1, 0))
        after = self._read()
        self.assertEqual((after["status"], after["reviewed_at"], after["reviewed_by"]), ("reviewed", "2026-11-20", "О. К."))
        self.assertIsNone(review_status_problem(after))

    def test_one_fix_keeps_draft_and_records_the_comment(self):
        items = self._items()
        verdicts = {item: ("ok", "") for item in items}
        verdicts[items[2]] = ("fix", "Дистрактор Б теж правильний")
        self.assertEqual(apply_lesson_review(self._csv(verdicts), "О. К.", "2026-11-20", course_dir=self.temp / "course", fixes_path=self.fixes), (0, 1))
        after = self._read()
        self.assertEqual(after["status"], "draft")
        self.assertIsNone(after["reviewed_at"])
        self.assertIsNone(review_status_problem(after))
        self.assertIn("Дистрактор Б теж правильний", self.fixes.read_text(encoding="utf-8"))

    def test_incomplete_unsigned_or_empty_answers_change_nothing(self):
        before = self._read()
        items = self._items()
        partial = self._csv({item: ("ok", "") for item in items[:-1]})
        with self.assertRaisesRegex(ValueError, "немає"):
            apply_lesson_review(partial, "О. К.", "2026-11-20", course_dir=self.temp / "course", fixes_path=self.fixes)
        full = self._csv({item: ("ok", "") for item in items})
        with self.assertRaisesRegex(ValueError, "рецензента"):
            apply_lesson_review(full, "  ", "2026-11-20", course_dir=self.temp / "course", fixes_path=self.fixes)
        with self.assertRaisesRegex(ValueError, "майбутньому"):
            apply_lesson_review(full, "О. К.", "2099-01-01", course_dir=self.temp / "course", fixes_path=self.fixes)
        blank = self._csv({item: ("", "") for item in items})
        with self.assertRaisesRegex(ValueError, "verdict"):
            apply_lesson_review(blank, "О. К.", "2026-11-20", course_dir=self.temp / "course", fixes_path=self.fixes)
        no_comment = self._csv({**{item: ("ok", "") for item in items}, "lesson": ("fix", "")})
        with self.assertRaisesRegex(ValueError, "коментар"):
            apply_lesson_review(no_comment, "О. К.", "2026-11-20", course_dir=self.temp / "course", fixes_path=self.fixes)
        self.assertEqual(self._read(), before)
        self.assertFalse(self.fixes.exists())

    def test_blank_answer_sheet_cannot_be_imported_as_is(self):
        sheet = next(p for p in outputs() if p.suffix == ".csv")
        with self.assertRaisesRegex(ValueError, "verdict"):
            apply_lesson_review(sheet, "О. К.", "2026-11-20", course_dir=self.temp / "course", fixes_path=self.fixes)


if __name__ == "__main__":
    unittest.main()
