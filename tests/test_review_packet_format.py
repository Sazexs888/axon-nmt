import unittest
from scripts.build_review_packet import build_template_review_packet, markdown_to_print_html

class MathTemplateReviewPacketTests(unittest.TestCase):
    def test_markdown_packet_has_two_examples_and_compact_review_table_per_template(self):
        markdown, csv_text = build_template_review_packet()
        self.assertEqual(markdown.count('**Два приклади (ключ позначено):**'), 26)
        self.assertEqual(markdown.count('| Дистрактор (приклад 1) | Типове хибне уявлення | Приклад помилки |'), 26)
        self.assertIn('Навичка | Передумови | Чому потрібні', markdown)
        self.assertIn('docs/pilot/math_templates_review.csv', markdown)
        self.assertEqual(len(csv_text.strip().splitlines()), 27)
        self.assertNotIn('Три згенеровані приклади', markdown)

    def test_html_output_is_standalone_and_prints_a4(self):
        markdown, _ = build_template_review_packet()
        page = markdown_to_print_html(markdown)
        self.assertIn('<html lang="uk">', page)
        self.assertIn('@page{size:A4', page)
        self.assertEqual(page.count('class="template-card"'), 26)
        self.assertNotIn('fonts.googleapis.com', page)
        self.assertNotIn('<script', page)
        self.assertGreater(page.count('class="katex"'), 0)
        self.assertIn('data:font/woff2;base64,', page)
        self.assertNotIn('https://', page)

if __name__ == '__main__':
    unittest.main()
