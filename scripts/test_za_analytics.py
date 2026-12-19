import unittest
from standardise_za_analytics import normalize, LOADER, CS


class SouthAfricaAnalytics(unittest.TestCase):
    def test_all_templates(self):
        for old in ['', '<script async src="https://www.googletagmanager.com/gtag/js?id=G-XQPRFK7JTB"></script>',
                    '<script>load("https://tracker.metricool.com/resources/be.js")</script>' * 2,
                    f'<script>load("{CS}");load("https://tracker.metricool.com/resources/be.js")</script>']:
            page = normalize(f'<head></head><body><script>keep()</script>{old}</body>')
            self.assertEqual(page.count(LOADER),1)
            self.assertEqual(page,normalize(page))
            self.assertIn('<script>keep()</script>',page)
            self.assertEqual(CS in old,'data-contentsquare="yes"' in page)
            self.assertNotIn('tracker.metricool.com',page)

if __name__ == '__main__':
    unittest.main()
