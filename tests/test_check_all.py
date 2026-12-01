import tempfile
import unittest
from pathlib import Path

from scripts.check_all import ROOT, app_javascript_files, default_hmt_root, hmt_baseline_command


class HmtBaselineTests(unittest.TestCase):
    def test_javascript_syntax_gate_includes_nested_view_modules(self):
        paths = app_javascript_files()
        self.assertIn(ROOT / 'app' / 'views' / 'diagnostics.js', paths)
        self.assertIn(ROOT / 'app' / 'views' / 'error_log.js', paths)

    def test_default_hmt_path_is_the_sibling_project_folder(self):
        self.assertEqual(default_hmt_root(), ROOT.parent / 'HMT')

    def test_missing_hmt_folder_is_skipped(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            command, _ = hmt_baseline_command(root / 'Desktop' / 'HMT', root / '.qa' / 'hashes')
            self.assertIn('SKIP:', __import__('subprocess').check_output(command, text=True, encoding="utf-8"))

    def test_available_hmt_folder_requires_hash_baseline(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            hmt = root / 'Desktop' / 'HMT'
            hmt.mkdir(parents=True)
            command, _ = hmt_baseline_command(hmt, root / '.qa' / 'missing.sha256')
            result = __import__('subprocess').run(command, text=True, encoding="utf-8", capture_output=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('missing .qa/hmt_baseline.sha256', result.stderr)


if __name__ == '__main__':
    unittest.main()
