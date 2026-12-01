import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from audit_course import has_numbered_template, key_position_errors

class CourseAuditRegressionTests(unittest.TestCase):
    def test_numbered_prompt_template_is_rejected(self):
        self.assertTrue(has_numbered_template('|−3| дорівнює (перевірка 1)?'))
        self.assertFalse(has_numbered_template('Обчисли модуль числа −3.'))

    def test_single_answer_position_is_rejected_per_lesson(self):
        self.assertTrue(key_position_errors('math.example', [0, 0, 0, 0, 0]))

    def test_only_two_positions_are_rejected(self):
        self.assertTrue(key_position_errors('history.example', [0, 1, 0, 1, 0, 1]))

    def test_balanced_three_positions_pass(self):
        self.assertEqual(key_position_errors('ukrainian.example', [0, 1, 2, 0, 1, 2]), [])

if __name__ == '__main__':
    unittest.main()

class CourseAuditContentGuards(unittest.TestCase):
    def test_russian_trap_word_is_detected(self):
        from audit_course import RUSSIAN_TRAP_RE
        self.assertRegex('У слові нос помилка.', RUSSIAN_TRAP_RE)
        self.assertNotRegex('У слові сіль м’який звук.', RUSSIAN_TRAP_RE)

    def test_formula_control_and_doubled_slash_are_detected(self):
        from audit_course import FORMULA_RE
        bad = '$x\n e$ і $\\\\sqrt{x}$'
        formulas = FORMULA_RE.findall(bad)
        self.assertTrue(any(any(ord(c) < 32 and c != '\t' for c in f) for f in formulas))
        self.assertTrue(any('\\\\' in f for f in formulas))
