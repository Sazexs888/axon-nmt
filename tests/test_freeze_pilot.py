import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

class FreezePreviewTests(unittest.TestCase):
    def test_dry_run_reports_unreviewed_content_without_freezing(self):
        command = [sys.executable, 'scripts/freeze_pilot.py', '--dry-run']
        result = subprocess.run(command, cwd=ROOT, text=True, encoding="utf-8", capture_output=True, check=True)
        self.assertIn('DRY RUN', result.stdout)
        self.assertIn('неперевірених блокерів: 38', result.stdout)
        self.assertIn('БЛОКЕР:', result.stdout)
        self.assertNotIn('-pilot1"', (ROOT / 'data/seed_content.json').read_text(encoding='utf-8'))
        self.assertFalse((ROOT / 'data/pilot/freeze_manifest.json').exists())

    def test_real_freeze_is_blocked_until_everything_is_reviewed(self):
        result = subprocess.run([sys.executable, 'scripts/freeze_pilot.py'], cwd=ROOT, text=True, encoding="utf-8", capture_output=True)
        self.assertEqual(result.returncode, 2)
        self.assertIn('без статусу reviewed', result.stdout)
        self.assertIn('Замороження не створено', result.stderr)
        self.assertFalse((ROOT / 'data/pilot/freeze_manifest.json').exists())

if __name__ == '__main__':
    unittest.main()
