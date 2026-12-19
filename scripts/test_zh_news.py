"""Run with python3 scripts/test_zh_news.py."""
import json,tempfile,unittest
from pathlib import Path
from build_zh_news import regional_tags,classify,parse,finish

class TestNews(unittest.TestCase):
    def test_matching(self):
        for term in ['ChINESE','China','Taiwanese','Taipei','中津','Hong Kong','澳门','Huayou','Sino-Zimbabwean']:
            self.assertTrue(classify(term),term)
        self.assertFalse(classify('machination and platinum'))
    def test_body_and_navigation(self):
        page='<article class="article-full"><div class="article-body"><p>{}</p></div><div class="article-share">Taiwan</div></article>'
        meta={'title':'Investment update','date':'2026-12-15T09:11:00Z'}
        story=lambda value:parse('articles/test.html',page.format(value),meta,0)
        self.assertEqual(story('China')['tags'],[])
        meta['title']='Chinese miners seek more time in Zimbabwe'
        self.assertEqual(story('local business')['tags'],['中国'])

    def test_regional_focus(self):
        for title in ['Dune screenings in China cancelled','Chery Q charges into Mzansi','Zimbabwe launches Gold Exchange','HeliDrive saves lives']:
            self.assertFalse(regional_tags(title))
        self.assertTrue(regional_tags('South African farm exports to China'))

    def test_trim(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            (root/'titles.json').write_text('{}')
            (root/'local.html').write_text('test')
            item=dict(t='China',d=100,tags=['中国'],external='https://example.org/story')
            rows=[dict(item,u='/gone.html'),dict(item,u='/local.html',d=90),
                  dict(item,t='Taiwan',u='/other.html'),dict(item,t='Removed',u='/removed',external='')]
            finish(rows,root,root,False)
            found=json.loads((root/'news.json').read_text())['items']
            self.assertEqual({r['u'] for r in found},{'/local.html','https://example.org/story'})
if __name__=='__main__':unittest.main()
