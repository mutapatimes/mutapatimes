"""Collect attributed headline links only. No AI, image processing or article downloads."""
from datetime import datetime, timezone, timedelta
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import urljoin, urlsplit
from urllib.request import Request, urlopen
import json
import re
import xml.etree.ElementTree as ET

from bs4 import BeautifulSoup

OUTPUT = Path('data/embassies.json')
SOURCES = {
    'france': ('Embassy of France', 'https://zw.diplomatie.gouv.fr/en/actualites'),
    'switzerland': ('Embassy of Switzerland', 'https://www.schweiz-simbabwe.eda.admin.ch/ne/sd-web-search?lang=en&contentType=news-page'),
    'uk': ('UK Government', 'https://www.gov.uk/search/news-and-communications.atom?world_locations%5B%5D=zimbabwe'),
    'china': ('Embassy of China', 'zw.china-embassy.gov.cn/eng/xwdt'),
    'eu': ('EU Delegation to Zimbabwe', 'www.eeas.europa.eu/delegations/zimbabwe'),
    'us': ('US Embassy in Zimbabwe', 'zw.usembassy.gov'),
    'japan': ('Embassy of Japan', 'www.zw.emb-japan.go.jp'),
}
LOCAL = re.compile(r'\b(Zimbabwe\w*|Harare|Bulawayo|Matabeleland|Mashonaland|Manicaland|Mutare|Victoria Falls|Masvingo|Zambezi|Mnangagwa|ZANU-PF|Chitungwiza|Gweru)\b', re.I)
SKIP = re.compile(r'\b(holiday hours|embassy closed|embassy closure|closure notice|security alert|demonstration alert|travel advisory|contact us|visa services|office hours|passport services|ambassador biography|death of|condolences|about us|bilateral relations|embassy holidays|useful links)\b', re.I)
CATEGORIES = {
    'Education': 'education|universit|student|scholarship|school|training|erasmus|fellowship',
    'Health': 'health|hospital|vaccine|malaria|hiv|cholera',
    'Environment': 'climate|environment|conservation|wildlife',
    'Tech': 'digital|technology|innovation',
    'Business': 'trade|business|invest|econom|market|agricult|mining|energy|horticultur|entrepreneur|financ|export|funding|infrastructure',
    'Culture': 'culture|cultural|festival|exhibition|opera',
}


def parse(key, raw):
    base = SOURCES[key][1]
    if key == 'france':
        for card in BeautifulSoup(raw, 'html.parser').select('.fr-card'):
            a, day = card.select_one('a.fr-card__link'), card.select_one('.fr-card__detail')
            if a and day:
                desc = card.select_one('.fr-card__desc')
                yield (a.get_text(' ', strip=True), urljoin(base, a['href']),
                       day.get_text(strip=True), desc.get_text(' ', strip=True) if desc else '')
    elif key == 'switzerland':
        for item in json.loads(raw):
            yield item['title'], urljoin(base, '/en/'+item['slug']), item['publishDate'], item.get('description')
    elif key == 'uk':
        for entry in ET.fromstring(raw).findall('{*}entry'):
            yield (entry.findtext('{*}title'), entry.find('{*}link').get('href'),
                   entry.findtext('{*}published') or entry.findtext('{*}updated'), entry.findtext('{*}summary'))
    else:
        for item in ET.fromstring(raw).iter('item'):
            source = item.find('source')
            if source is None or urlsplit(source.get('url', '')).hostname != base.split('/')[0]:
                continue
            title = item.findtext('title', '')
            suffix = ' - ' + (source.text or '')
            yield title.removesuffix(suffix), item.findtext('link'), item.findtext('pubDate'), ''


def candidate(key, entry, now):
    title, url, stamp, context = entry
    title = ' '.join(title.split())
    title = re.sub(r'\s*[|\u2013-]\s*(Embassy of Japan in Zimbabwe|Embassy of [A-Z][\w ]+ in Zimbabwe)\s*$', '', title)
    if len(title.split()) < 4:  # site sections such as "Links" or "About Us", not news
        return
    host = urlsplit(SOURCES[key][1]).hostname or 'news.google.com'
    if not url.startswith('https://'+host+'/') or re.search(r'[\s<>"\\]', url):
        return
    if SKIP.search(title) or not LOCAL.search(title+' '+(context or '')):
        return
    if key == 'france':
        dt = datetime.strptime(stamp, '%d %B %Y').replace(tzinfo=timezone.utc)
    elif host == 'news.google.com':
        dt = parsedate_to_datetime(stamp)
    else:
        dt = datetime.fromisoformat(stamp.replace('Z','+00:00'))
    if not now-timedelta(days=90) <= dt <= now:
        return
    category = next((cat for cat, words in CATEGORIES.items() if re.search(r'\b(?:'+words+')', title, re.I)), 'Policy')
    return dict(title=title, url=url, date=dt.astimezone(timezone.utc).isoformat(),
                author=SOURCES[key][0], category=category, collection=key+'-zimbabwe',
                source_type='wire', embassy=True)


def source_photos(key, raw):
    """Keep publisher-supplied thumbnail URLs only, never generic site artwork."""
    if key == 'switzerland':
        for item in json.loads(raw):
            photo = item.get('image') or ''
            if photo.startswith('https://prod-chzweeda-hcms-sdweb.imgix.net/'):
                yield urljoin(SOURCES[key][1], '/en/'+item['slug']), photo
    elif key == 'france':
        base = SOURCES[key][1]
        for card in BeautifulSoup(raw, 'html.parser').select('.fr-card'):
            link = card.select_one('a.fr-card__link[href]')
            img = card.select_one('img[src^="/files/zw/"]')
            if link and img:
                yield urljoin(base, link['href']), urljoin(base, img['src'])


def collect():
    now = datetime.now(timezone.utc)
    rows = json.loads(OUTPUT.read_text()) if OUTPUT.exists() else []
    urls = {r['url'] for r in rows}
    for folder in ['content/wires','content/embassy']:
        for path in Path(folder).glob('*-zw-*.md'):
            urls.update(re.findall(r'^source_url: "?([^"\s]+)', path.read_text(), re.M))
    titles = {' '.join(r['title'].casefold().split()) for r in rows}
    photo_file = OUTPUT.with_name('embassy-images.json')
    photos = json.loads(photo_file.read_text()) if photo_file.exists() else {}
    healthy = 0
    for key, (_, url) in SOURCES.items():
        if not url.startswith('https:'):
            url = 'https://news.google.com/rss/search?q=site:'+url+'+Zimbabwe&hl=en&gl=US&ceid=US:en'
        try:
            with urlopen(Request(url, headers={'User-Agent':'MutapaTimes/1.0 (+https://mutapatimes.com)'}), timeout=20) as response:
                raw = response.read(4000000)
                entries = list(parse(key, raw))
            if not entries:
                raise ValueError('no source entries')
            healthy += 1
            count = 0
            for entry in entries:
                try:
                    row = candidate(key, entry, now)
                except (AttributeError, ValueError, TypeError, OverflowError):
                    continue
                if not row or row['url'] in urls or row['title'].casefold() in titles:
                    continue
                urls.add(row['url'])
                titles.add(row['title'].casefold())
                rows.append(row)
                count += 1
            photos.update((url, img) for url, img in source_photos(key, raw) if url in urls)
            print(key, len(entries), 'checked,', count, 'new')
        except Exception as exc:
            print(f'::warning::{key} collection failed: {exc}')
    if not healthy:
        raise SystemExit('All sources failed')
    photo_file.write_text(json.dumps(photos, sort_keys=True, indent=2)+'\n')
    rows.sort(key=lambda r:r['date'], reverse=True)
    OUTPUT.write_text(json.dumps(rows, ensure_ascii=False, indent=2)+'\n')


if __name__ == '__main__':
    collect()
