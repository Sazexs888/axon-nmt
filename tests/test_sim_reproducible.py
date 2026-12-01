"""Protocol v3.1 is frozen: a small run must reproduce byte-for-byte.

If this fails after an intentional change to the simulator or to
data/seed_content.json / data/generated/math_items.json, rerun the full
protocol (docs/research/REPRODUCE.md), regenerate RESULTS_PACK and only then
update EXPECTED_SHA256 with a note in docs/DECISIONS.md.
"""
import hashlib
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "tests/fixtures/sim_small_config.json"
EXPECTED_SHA256 = "50c03ac434b10f73c5805a2e911ff3c6b1bbc331ec1c6ab0cb1de308f5c62817"


class SimulationReproducibility(unittest.TestCase):
    def test_small_protocol_run_is_byte_identical(self):
        with tempfile.TemporaryDirectory() as out:
            subprocess.run([sys.executable, str(ROOT / "scripts/simulate.py"), "--config", str(CONFIG), "--out", out],
                           check=True, capture_output=True, cwd=ROOT)
            digest = hashlib.sha256((Path(out) / "results.json").read_bytes()).hexdigest()
        self.assertEqual(digest, EXPECTED_SHA256, "simulate.py або дані змінили результат протоколу v3.1")


if __name__ == "__main__":
    unittest.main()
