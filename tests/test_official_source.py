import unittest

from scripts.import_official import is_official_source


class OfficialSourceTests(unittest.TestCase):
    def test_accepts_ucocyao_and_its_regional_center(self):
        national = {"org": "Український центр оцінювання якості освіти",
                    "url": "https://testportal.gov.ua/wp-content/example.pdf"}
        regional = {"org": "Львівський регіональний центр оцінювання якості освіти (ЛРЦОЯО), УЦОЯО",
                    "url": "https://lv.testportal.gov.ua/wp-content/arhiv/example.pdf"}
        self.assertTrue(is_official_source(national))
        self.assertTrue(is_official_source(regional))

    def test_rejects_other_hosts_and_unrecognized_publishers(self):
        self.assertFalse(is_official_source({"org": "ЗНО хаб", "url": "https://testportal.gov.ua/x.pdf"}))
        self.assertFalse(is_official_source({"org": "Український центр оцінювання якості освіти",
                                             "url": "https://example.org/testportal.gov.ua/x.pdf"}))


if __name__ == "__main__":
    unittest.main()
