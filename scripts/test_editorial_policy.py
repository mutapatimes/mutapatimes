"""Offline tests for the wire index and final reading recommendations."""
import json
import os
import sys
import tempfile
import unittest
from datetime import datetime, timezone, timedelta
from pathlib import Path
from unittest.mock import patch

import build_navigation as nav
import build_news_pages
import complete_originals
import fetch_news


class Publishing(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.addCleanup(os.chdir, os.getcwd())
        os.chdir(directory.name)
        Path('data').mkdir()
        self.now = datetime.now(timezone.utc) - timedelta(minutes=5)

    def test_new_wires_have_one_source_link_and_no_article(self):
        story = dict(title='Zimbabwe banking profits rise in June', source='Example',
                     url='https://example.org/business?x=1&y=2', publishedAt=self.now.isoformat())
        fetch_news.write_articles_to_cms([
            story, story, dict(story, title='A different headline on the same story'),
            dict(story, url='javascript:void(0)', title='Other news')])
        rows = json.loads(Path(fetch_news.INDEX_PATH).read_text())
        self.assertEqual(len(rows), 1)
        self.assertFalse(list(Path('.').rglob('*.md')))
        published = complete_originals.normalize('', rows, {})
        self.assertEqual(published[0]['url'], story['url'])
        self.assertIn('href="https://example.org/business?x=1&amp;y=2"', nav.story_list(published))

    def test_archive_survives_and_no_new_page(self):
        Path('news').mkdir()
        old = Path('news', self.now.date().isoformat()+'-archive-abcdef.html')
        old.write_text('historical copy')
        with patch.object(sys, 'argv', ['build_news_pages.py']), patch.object(
                build_news_pages, 'load_articles', side_effect=AssertionError('Unexpected page generation')):
            build_news_pages.main()
        self.assertEqual(list(Path('news').iterdir()), [old])
        self.assertEqual(old.read_text(), 'historical copy')

    def test_final_recommendations(self):
        Path('content/articles').mkdir(parents=True)
        Path('articles').mkdir()
        Path('data/feature-story.json').write_text('{}')
        rows = []
        for age, slug in enumerate(['vfex-report', 'unrelated', 'pension-shares', 'vfex-data', 'same-series']):
            Path('articles',slug+'.html').touch()
            rows.append(dict(slug=slug, title=slug, date=(self.now-timedelta(days=age)).isoformat(),
                             source_type='original', series='markets' if age in (0,4) else ''))
        Path('content/articles/index.json').write_text(json.dumps(rows))
        for fn in [nav.reading_pool,nav.editorial_context]:
            fn.cache_clear()
            self.addCleanup(fn.cache_clear)
        html = nav.story_ending('/articles/vfex-report.html')
        self.assertLess(html.index('same-series'),html.index('vfex-data'))
        self.assertLess(html.index('vfex-data'),html.index('pension-shares'))
        self.assertNotIn('unrelated',html)


if __name__ == '__main__':
    unittest.main()
