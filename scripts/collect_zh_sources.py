"""Merge dated headlines and publisher links into the generated Chinese edition."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlsplit
from urllib.request import Request, urlopen
import json, re, subprocess, tempfile

SOURCES = {
    '中国驻津巴布韦大使馆': ['https://zw.china-embassy.gov.cn/xwdt/'],
    '驻津巴布韦使馆经商处': ['https://zimbabwe.mofcom.gov.cn/jmdt/', 'https://zimbabwe.mofcom.gov.cn/'],
    '外交部': ['https://www.mfa.gov.cn/gjhdq_676201/gj_676203/fz_677316/1206_677824/', 'https://www.mfa.gov.cn/'],
    '商务部': ['https://www.mofcom.gov.cn/syxwfb/', 'https://www.mofcom.gov.cn/'],
    '新华社': ['https://www.news.cn/world/', 'https://www.xinhuanet.com/'],
}
LOCAL = list(SOURCES)[:2]
NOW = datetime.now(timezone.utc).timestamp()
DATE = re.compile(r'(?<!\d)(20\d\d)[年./-]?(\d\d)[月./-]?(\d\d)(?!\d)')
COUNTRY = re.compile('津巴布韦|中津|津方|驻津|津总统|津政府|津中|哈拉雷')
CHINA = re.compile('中国|中方|中津|津中|驻津|中企|中资|援津|习近平|王毅|一带一路|中非')

class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []
        self.active = None
    def handle_starttag(self, tag, attrs):
        if tag == 'a':
            a = dict(attrs)
            self.active = [a.get('href') or '', a.get('title') or '', '']
    def handle_data(self, data):
        if self.active:
            self.active[2] += data
    def handle_endtag(self, tag):
        if tag == 'a' and self.active:
            self.links.append(self.active)
            self.active = None

def read(url):
    with urlopen(Request(url, headers={'User-Agent':'MutapaTimes/1.0 (+https://mutapatimes.com/)'}), timeout=12) as response:
        return response.read(6000000).decode('utf-8','replace')

def render(url):
    with tempfile.TemporaryDirectory() as profile:
        return subprocess.check_output(['google-chrome','--headless','--disable-gpu',
            '--user-data-dir='+profile,'--virtual-time-budget=8000','--dump-dom',url],
            stderr=subprocess.DEVNULL, timeout=28, text=True)

def valid(url, name):
    host = urlsplit(url).hostname or ''
    domains = [urlsplit(u).hostname.removeprefix('www.') for u in SOURCES[name]]
    return url.startswith(('https://','http://')) and any(host==d or host.endswith('.'+d) for d in domains)

def relevant(name,title):
    if name == LOCAL[0]:
        return bool(COUNTRY.search(title) or '周鼎大使' in title)
    return bool(COUNTRY.search(title) and CHINA.search(title))

def extract(name, base, page, fetch=read):
    links = Links()
    links.feed(page)
    remaining = 6
    for href, label, visible in links.links:
        url = urljoin(base, href).split('#')[0]
        title = ' '.join((label or visible).split())
        title = re.sub(r'[（(]?20\d\d[-./年]\d{1,2}[-./月]\d{1,2}日?[）)]?', '', title).strip()
        if len(title)<8 or not valid(url,name) or not re.search(r'\.s?html?(?:\?|$)',url):
            continue
        if not relevant(name,title): continue
        if name==LOCAL[1] and '/jmdt/' not in url: continue
        date = DATE.search(url) or DATE.search(visible)
        if not date and remaining:
            remaining -= 1
            try:
                article = fetch(url)
                date = DATE.search(re.sub('<[^>]*>', ' ', article))
            except Exception:
                continue
        if not date: continue
        try:
            ts = int(datetime(*map(int,date.groups()),tzinfo=timezone(timedelta(hours=8))).timestamp())
        except ValueError:
            continue
        if NOW-180*86400 <= ts <= NOW:
            yield dict(t=title,zh=title,u=url,s=name,d=ts,c='新闻',region='ZW',tags=['中国'],officialSource=True)

def collect(name):
    items = []
    for url in SOURCES[name]:
        try:
            page = render(url) if '/jmdt/' in url else read(url)
            items.extend(extract(name,url,page))
        except Exception as exc:
            print('::warning::',url,str(exc)[:140])
    print(name, len(items), 'matches before deduplication')
    return items

def main():
    path = Path('zh/news.json')
    data = json.loads(path.read_text())
    rows = data['items']
    with ThreadPoolExecutor(max_workers=5) as pool:
        fresh = [r for group in pool.map(collect,SOURCES) for r in group]
    try:
        previous = json.loads(read('https://mutapatimes.com/zh/news.json'))['items']
        fresh.extend(r for r in previous if r.get('officialSource') and r['s'] in SOURCES
                     and relevant(r['s'],r['t']) and valid(r['u'],r['s']) and NOW-180*86400<=r['d']<=NOW)
    except Exception as exc:
        print('Previous feed unavailable',exc)
    seen = set()
    merged = []
    for row in rows + fresh:
        keys = {row['u'], re.sub(r'\W','',row['t'].casefold())}
        if keys & seen: continue
        seen.update(keys)
        merged.append(row)
    merged.sort(key=lambda r:r['d'],reverse=True)
    data.update(items=merged,updated=merged[0]['d'])
    print('Chinese source headlines:',sum(bool(r.get('officialSource')) for r in merged))
    path.with_suffix('.tmp').write_text(json.dumps(data,ensure_ascii=False,separators=(',',':')))
    path.with_suffix('.tmp').replace(path)

if __name__ == '__main__':
    main()
