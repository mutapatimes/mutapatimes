#!/usr/bin/env python3
"""Regression tests for build_news_pages.make_slug's re-dated story reuse.

Run: python3 scripts/test_news_slugs.py
"""
import hashlib
import os
import sys
import tempfile
import unittest
from datetime import date, timedelta
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_news_pages as b  # noqa: E402

TODAY = date(2026, 12, 22)
ART = {"title": "Government scrambles to avert medicine crisis", "url": "https://example.com/a"}
TAIL = "government-scrambles-to-avert-medicine-crisis-" + hashlib.md5(ART["url"].encode()).hexdigest()[:6]


def d(days_ago):
    return (TODAY - timedelta(days=days_ago)).isoformat()


class FixedDate(b.datetime):
    @classmethod
    def now(cls, tz=None):
        return cls(TODAY.year, TODAY.month, TODAY.day, 12, tzinfo=tz)


class MakeSlug(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.cwd = os.getcwd()
        os.chdir(self.tmp.name)
        os.makedirs("news")
        os.makedirs("za/news")
        b._FIRST_DATES.clear()
        self.patch = mock.patch.object(b, "datetime", FixedDate)
        self.patch.start()

    def tearDown(self):
        self.patch.stop()
        os.chdir(self.cwd)
        self.tmp.cleanup()
        b._FIRST_DATES.clear()

    def page(self, folder, day):
        open(os.path.join(folder, f"{day}-{TAIL}.html"), "w").close()

    def slug(self, region="zw", published=None):
        return b.make_slug(dict(ART, publishedAt=published or TODAY.isoformat()), region)

    def test_new_story_uses_its_date(self):
        self.assertEqual(self.slug(), f"{TODAY.isoformat()}-{TAIL}")

    def test_redated_story_reuses_live_page(self):
        self.page("news", d(5))
        self.assertEqual(self.slug(), f"{d(5)}-{TAIL}")

    def test_expired_copy_does_not_hide_live_copy(self):
        # 1 July copy expired, 20 December copy live, re-dated 22 December.
        self.page("news", "2026-07-01")
        self.page("news", d(2))
        self.assertEqual(self.slug(), f"{d(2)}-{TAIL}")

    def test_only_expired_copies_gets_new_page(self):
        self.page("news", d(60))
        self.assertEqual(self.slug(), f"{TODAY.isoformat()}-{TAIL}")

    def test_editions_are_separate(self):
        self.page("news", d(5))
        self.assertEqual(self.slug("za"), f"{TODAY.isoformat()}-{TAIL}")
        self.page("za/news", d(3))
        b._FIRST_DATES.clear()
        self.assertEqual(self.slug("za"), f"{d(3)}-{TAIL}")
        self.assertEqual(self.slug("zw"), f"{d(5)}-{TAIL}")

    def test_landing_url_matches_edition(self):
        self.page("za/news", d(3))
        self.assertTrue(b.landing_url(dict(ART, publishedAt=TODAY.isoformat()), "/za")
                        .endswith(f"/za/news/{d(3)}-{TAIL}"))

    def test_earlier_feed_date_kept(self):
        self.page("news", d(5))
        self.assertEqual(self.slug(published=d(8)), f"{d(8)}-{TAIL}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
