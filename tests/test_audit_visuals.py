import unittest

from scripts.audit_visuals import NEEDS_FIGURE, validate_svg


class VisualAuditTests(unittest.TestCase):
    def test_conceptual_graph_reference_is_not_image_requirement(self):
        self.assertFalse(NEEDS_FIGURE.search("Точка лежить на графіку функції"))
        self.assertTrue(NEEDS_FIGURE.search("На рисунку зображено графік функції"))
        self.assertTrue(NEEDS_FIGURE.search("На карті північ угорі"))

    def test_svg_requires_viewbox_and_accessible_name(self):
        self.assertEqual(validate_svg('<svg viewBox="0 0 10 10" aria-label="Схема"/>', 'ok'), [])
        self.assertTrue(validate_svg('<svg><path/></svg>', 'bad'))


if __name__ == "__main__":
    unittest.main()
