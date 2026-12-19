import unittest
from fetch_news import is_zw_relevant, is_spotlight_relevant, _is_banned_topic

class WirePolicy(unittest.TestCase):
    def test_crime(self):
        for title in ['Bulawayo man acquitted of raping 14-year-old niece',
                      'Zimbabwe man detained for sexual assault','Harare murder investigation']:
            self.assertFalse(is_zw_relevant({'title': title}))
            self.assertFalse(is_spotlight_relevant({'title': title}))
            self.assertTrue(_is_banned_topic(title))

    def test_business(self):
        for title in ['Zimbabwe grape exports rise','Zimbabwe bank reports fraud losses',
                      'Zimbabwe mining company reports new earnings']:
            self.assertTrue(is_zw_relevant({'title': title}))

if __name__ == '__main__':
    unittest.main()
