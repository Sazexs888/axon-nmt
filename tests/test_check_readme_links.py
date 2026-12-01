import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.check_readme_links import check_file  # noqa: E402


class ReadmeLinksTest(unittest.TestCase):
    def _project(self, readme: str) -> tuple[Path, Path]:
        root = Path(tempfile.mkdtemp())
        (root / "docs").mkdir()
        (root / "docs" / "A.md").write_text("x", encoding="utf-8")
        (root / "scripts").mkdir()
        md = root / "README.md"
        md.write_text(readme, encoding="utf-8")
        return root, md

    def test_existing_links_and_external_urls_pass(self):
        root, md = self._project("[a](docs/A.md) [b](docs/A.md#top) [w](https://example.org) [h](#x) `scripts/`\n")
        self.assertEqual(check_file(md, root), [])

    def test_missing_file_is_reported_with_line(self):
        root, md = self._project("ok\n[gone](docs/B.md)\n`docs/missing/`\n")
        problems = check_file(md, root)
        self.assertEqual(len(problems), 2)
        self.assertIn(":2:", problems[0])
        self.assertIn(":3:", problems[1])

    def test_private_man_drafts_are_forbidden_even_if_present(self):
        root, md = self._project("[draft](docs/man/text.md)\n")
        (root / "docs" / "man").mkdir()
        (root / "docs" / "man" / "text.md").write_text("x", encoding="utf-8")
        self.assertTrue(any("docs/man" in p for p in check_file(md, root)))

    def test_real_readme_has_no_broken_links(self):
        root = Path(__file__).resolve().parents[1]
        self.assertEqual(check_file(root / "README.md", root), [])


if __name__ == "__main__":
    unittest.main()
