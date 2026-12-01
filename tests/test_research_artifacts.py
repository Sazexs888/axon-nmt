import json
import struct
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIG = ROOT / 'docs/research/figures'


class ResearchArtifactTests(unittest.TestCase):
    def test_all_ten_pngs_match_svg_canvas_height_and_have_print_resolution(self):
        svgs = sorted(FIG.glob('*.svg'))
        pngs = sorted(FIG.glob('*.png'))
        self.assertEqual(len(svgs), 10)
        self.assertEqual({p.stem for p in svgs}, {p.stem for p in pngs})
        self.assertFalse((FIG / 'official_pvalue_vs_draft_difficulty.png').exists())
        for svg_path in svgs:
            svg = svg_path.read_text(encoding='utf-8')
            import re
            match = re.search(r'<svg[^>]*width="(\d+)"[^>]*height="(\d+)"', svg)
            self.assertIsNotNone(match, svg_path.name)
            expected_height = int(match.group(2))
            png = (FIG / f'{svg_path.stem}.png').read_bytes()
            width, height = struct.unpack('>II', png[16:24])
            self.assertLessEqual(abs(height - expected_height), 10, f'{svg_path.name} has blank/cropped vertical space')
            self.assertLessEqual(abs(width - int(match.group(1))), 32, f'{svg_path.name} width differs from canvas')
            self.assertIn(b'pHYs', png)

    def test_official_pvalue_model_registry_is_complete_and_descriptive(self):
        numbers = json.loads((ROOT / 'docs/research/numbers.json').read_text(encoding='utf-8'))
        result = numbers['nmt2025_pvalue_vs_model']
        self.assertEqual(result['n'], 22)
        self.assertEqual(len(result['items']), 22)
        self.assertIn('not IRT calibration', result['interpretation'])
        self.assertIsInstance(result['spearman_rho'], float)
        self.assertLessEqual(result['bootstrap_ci95']['low'], result['bootstrap_ci95']['high'])
        tables = (ROOT / 'docs/research/tables.md').read_text(encoding='utf-8')
        self.assertIn('Зміна метрик і чому', tables)
        self.assertIn('допоміжне', tables)


if __name__ == '__main__':
    unittest.main()
