import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MATH_BANKS = [
    ROOT / 'data' / 'seed_content.json',
    ROOT / 'data' / 'generated' / 'math_items.json',
    *sorted((ROOT / 'data' / 'official' / 'math').glob('*.json')),
]


def strings(value, path='$'):
    if isinstance(value, str):
        yield path, value
    elif isinstance(value, list):
        for index, child in enumerate(value):
            yield from strings(child, f'{path}[{index}]')
    elif isinstance(value, dict):
        for key, child in value.items():
            yield from strings(child, f'{path}.{key}')


class MathFractionMarkupTests(unittest.TestCase):
    def test_inline_math_uses_fraction_markup(self):
        remaining = []
        for bank in MATH_BANKS:
            data = json.loads(bank.read_text(encoding='utf-8'))
            for path, text in strings(data):
                # Pair delimiters from left to right; don't treat a closing `$`
                # followed by prose and another `$` as a new math expression.
                for match in re.finditer(r'\$([^$]*)\$', text):
                    if '/' in match.group(1):
                        remaining.append(f'{bank.relative_to(ROOT)}:{path}: {match.group(1)}')
        self.assertEqual([], remaining, '\n'.join(remaining[:30]))

    def test_known_example_and_floor_markup_are_well_formed(self):
        seed = json.loads((ROOT / 'data' / 'seed_content.json').read_text(encoding='utf-8'))
        math_subject = next(subject for subject in seed['subjects'] if subject['id'] == 'math')
        mean = next(question for question in math_subject['questions'] if question['id'] == 'm16')
        self.assertIn(r'\dfrac{4+8+12}{3}', mean['explanation'])
        archive = json.loads((ROOT / 'data' / 'official' / 'math' / 'nmt-2023-demo.json').read_text(encoding='utf-8'))
        texts = [text for _, text in strings(archive)]
        self.assertTrue(any(r'\left\lfloor\dfrac{220}{35}\right\rfloor' in text for text in texts))
        self.assertTrue(any(r'\dfrac{π}{3},\dfrac{2π}{3},\dfrac{7π}{3},\dfrac{8π}{3}' in text for text in texts))


if __name__ == '__main__':
    unittest.main()
