"""Independent re-check of generated math mock items (scripts/build_math_mock_figures.py).

Each key is recomputed from the numbers in the prompt / figure description by a
different method (brute force where possible), so a bug in the generator cannot
confirm itself. Added by Claude 2026-11-16 (CODEX_TASK_61 A).
"""
import json, math, re, subprocess, sys, unittest
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = json.loads((ROOT / 'data/generated/gemini/mock/math.json').read_text(encoding='utf-8'))
NUM = r'(−?\d+)'


def ints(s):
    return [int(x.replace('−', '-')) for x in re.findall(r'−?\d+', s)]


def gen_items():
    for v in DATA['variants']:
        for q in v['items']:
            if q.get('generator'):
                yield v['variant'], q


class MathMockFigures(unittest.TestCase):
    def test_file_is_current(self):
        r = subprocess.run([sys.executable, 'scripts/build_math_mock_figures.py', '--check'], cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_visible_caption_does_not_leak_key(self):
        for var, q in gen_items():
            if q['n'] in (10, 15):
                self.assertIsNone(re.search(r'\d', q['illustration_alt'].replace('1 клітинка', '')), q['illustration_alt'])

    def test_each_variant_has_figures_and_multistep(self):
        for v in DATA['variants']:
            figs = [q for q in v['items'] if q.get('illustration_svg')]
            self.assertGreaterEqual(len(figs), 5, f'варіант {v["variant"]}: мало рисунків')
            self.assertEqual(len(v['items']), 22)

    def test_keys_recomputed(self):
        for var, q in gen_items():
            n, p = q['n'], q['prompt']
            m_alt = re.search(r'aria-label="([^"]*)"', q.get('illustration_svg', ''))
            alt = m_alt.group(1) if m_alt else ''
            with self.subTest(variant=var, n=n):
                if q['type'] == 'single_choice':
                    self.assertEqual(len(set(q['choices'])), len(q['choices']))
                    self.assertEqual(len(q['explanation']['wrong_options']), len(q['choices']) - 1)
                    for note, c in zip(q['explanation']['wrong_options'], [c for i, c in enumerate(q['choices']) if i != q['answer']]):
                        self.assertTrue(note.startswith(f'«{c}»'), note)
                    key = q['choices'][q['answer']]
                if n == 10:
                    x0, y0 = ints(alt)[:2]
                    up = 'вгору' in alt
                    # brute force: sample the chosen formula and check vertex & direction
                    m = re.match(r'\$y = (-?)\(x ([+−]) (\d+)\)\^2 ([+−]) (\d+)\$', key)
                    a = -1 if m.group(1) else 1
                    p0 = (int(m.group(3)) if m.group(2) == '−' else -int(m.group(3)))
                    q0 = (int(m.group(5)) if m.group(4) == '+' else -int(m.group(5)))
                    self.assertEqual((p0, q0, a > 0), (x0, y0, up))
                elif n == 13:
                    ac, ab = ints(p)[1], ints(p)[2]
                    bc = next(b for b in range(1, ab) if b * b + ac * ac == ab * ab)
                    self.assertEqual(key, str(Fraction(ac * bc, 2)))
                elif n == 14:
                    a, b, c = ints(p)[:3]
                    self.assertEqual(int(key) ** 2, a * a + b * b + c * c)
                elif n == 15:
                    x1, y1, x2, y2 = ints(alt)[:4]
                    self.assertAlmostEqual(math.dist((x1, y1), (x2, y2)), float(key))
                elif n == 19:
                    b2 = ints(p)[1]  # coefficient 2b in front of x (after the 2 of x^2)
                    neg = 'від\'ємні' in p
                    good = []
                    for a in range(-50, 200):
                        D = b2 * b2 - 4 * a
                        if D <= 0:
                            continue
                        s = -b2 if neg else b2
                        r1 = (s + math.sqrt(D)) / 2; r2 = (s - math.sqrt(D)) / 2
                        if (r1 < 0 and r2 < 0) if neg else (r1 > 0 and r2 > 0):
                            good.append(a)
                    want = sum(good) if 'суму' in p else len(good)
                    self.assertEqual(q['answer_value'], str(want))
                elif n == 20:
                    L = ints(p)[0]
                    best = max(x / 100 * (L - 2 * x / 100) for x in range(1, L * 50))
                    self.assertAlmostEqual(best, float(q['answer_value'].replace(',', '.')), places=3)
                elif n == 22:
                    a, b = ints(p)[:2]
                    self.assertEqual(Fraction(q['answer_value'].replace(',', '.')), Fraction(a * a * b, 3))


if __name__ == '__main__':
    unittest.main()
