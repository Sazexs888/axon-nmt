import unittest
import re
from scripts.qa_browser import expected_service_worker_cache_name

class BrowserQaTests(unittest.TestCase):
    def test_offline_scenario_uses_current_service_worker_version(self):
        self.assertRegex(expected_service_worker_cache_name(), r'^vektor-app-h[a-f0-9]{12}$')

if __name__ == '__main__':
    unittest.main()
