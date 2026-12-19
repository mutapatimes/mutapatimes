import unittest
from datetime import datetime,timezone,timedelta
from collect_zh_sources import extract,SOURCES

class Sources(unittest.TestCase):
    def test_sources(self):
        day=datetime.now(timezone.utc)-timedelta(days=1)
        for name,urls in SOURCES.items():
            page=f'<a href="/jmdt/{day:%Y%m%d}/c.html">中国与津巴布韦加强经贸合作</a>'
            self.assertEqual(len(list(extract(name,urls[0],page))),1)
            self.assertFalse(list(extract(name,urls[0],page.replace('/jmdt/', 'https://example.org/jmdt/'))))
            self.assertFalse(list(extract(name,urls[0],page.replace('津巴布韦','其他国家'))))
if __name__=='__main__':unittest.main()
