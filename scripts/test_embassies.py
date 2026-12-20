import unittest
from datetime import datetime, timezone

from collect_embassies import parse, candidate


class EmbassyTests(unittest.TestCase):
    now = datetime(2026, 12, 20, tzinfo=timezone.utc)

    def test_publisher_and_destination(self):
        rss = '<rss><item><source url="https://zw.usembassy.gov">US</source><title>Harare trade fair - US</title><link>https://news.google.com/rss/articles/test</link><pubDate>Fri, 18 Dec 2026 09:00:00 GMT</pubDate></item></rss>'
        self.assertFalse(list(parse('china', rss)))
        row = candidate('us', next(parse('us', rss)), self.now)
        self.assertEqual(row['title'], 'Harare trade fair')
        self.assertEqual(row['category'], 'Business')
        self.assertIsNone(candidate('us', next(parse('us', rss.replace('google.com','google.com.invalid'))), self.now))

    def test_relevance_and_dates(self):
        for title, date in [('Global summit','10 December 2026'), ('Harare trade','21 December 2026'),
                            ('Zimbabwe investment','1 January 2025'), ('Embassy closed in Harare','12 December 2026')]:
            self.assertIsNone(candidate('france', (title,'https://zw.diplomatie.gouv.fr/en/example',date,''), self.now))
