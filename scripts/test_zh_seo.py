"""Check rendered Chinese pages after build_zh_pages.py."""
import json
from pathlib import Path
import re
import unittest
import xml.etree.ElementTree as ET

class ChineseSearch(unittest.TestCase):
    def test_pages(self):
        titles = set()
        for key in ('','business','china','fx','property','schools','mining','admissions','settle','renting','rentals','lithium'):
            page = Path('zh',key,'index.html')
            html = page.read_text()
            url = 'https://mutapatimes.com/'+str(page.parent)+'/'
            self.assertEqual(re.findall(r'rel="canonical" href="([^"]+)"',html),[url])
            self.assertEqual(html.count('src="/zh/analytics.js"'),1)
            self.assertEqual(html.count('id="zh-schema"'),1)
            data = json.loads(re.search(r'id="zh-schema"[^>]*>(.*?)</script>',html)[1])
            self.assertEqual(data['url'],url)
            self.assertEqual(data['inLanguage'],'zh-Hans')
            self.assertTrue(data['description'])
            titles.add(data['name'])
            self.assertNotIn('noindex',html.lower())
        self.assertEqual(len(titles),12)

    def test_alternates(self):
        for key,peer in [('', 'index.html'),('property','property.html'),('fx','fx.html'),
                         ('mining','mining/index.html'),('schools','schools/index.html')]:
            def links(file):
                return re.findall(r'<link rel="alternate" hreflang="([^"]+)" href="([^"]+)"',file.read_text())
            self.assertNotRegex(Path(peer).read_text(), r"""(?i)<a\b[^>]*href=["'](?:https://mutapatimes\.com)?/zh/""")
            pair = links(Path('zh',key,'index.html'))
            self.assertEqual(len(pair),3)
            self.assertEqual(pair,links(Path(peer)))
            self.assertIn('href="'+dict(pair)['en']+'"',Path(peer).read_text())

    def test_discovery(self):
        def locations(path):
            return [node.text for node in ET.parse(path).iterfind('.//{*}loc')]
        urls = locations('zh/sitemap.xml')
        self.assertEqual(len(set(urls)),12)
        self.assertTrue(set(urls).issubset(locations('sitemap.xml')))
        self.assertIn('Sitemap: https://mutapatimes.com/zh/sitemap.xml',Path('robots.txt').read_text())
        for key in ('rentals','lithium'):
            self.assertIn(f'href="/zh/{key}/"',Path('zh/index.html').read_text())
            self.assertIn(f'https://mutapatimes.com/zh/{key}/',urls)

    def test_content(self):
        for key,text in [('property','月租'),('property','售价'),('schools','/schools/'),
                         ('mining','/mining/'),('fx','人民币 CNY')]:
            html = Path('zh',key,'index.html').read_text()
            self.assertIn(text,html.split('id="table"' if key=='fx' else 'id="results"')[1].split('</div>')[0])

if __name__=='__main__':
    unittest.main()
