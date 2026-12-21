"""Small English-edition snapshot. No article rendering or outbound posting."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from pathlib import Path
from urllib.parse import urlsplit
import json
import re

from property_selection import selection
from fetch_news import (CATEGORIES, diplomat_articles, fetch_url, is_zw_relevant,
                        parse_rss_feed, _parse_date, _is_banned_topic)

FILE = Path('data/newsroom.json')
NOW = datetime.now(timezone.utc)
WEEK = NOW - timedelta(days=7)
STOP = set('a an and as at after before by for from how in into is it its of on or out over says the to up with why new news more zimbabwe zimbabwean zimbabweans zim africa african south harare bulawayo today government business latest first video watch report year 2026 2027'.split())


def read(name):
    return json.loads(Path('data',name+'.json').read_text())


def publisher(name):
    return re.sub(r'[^a-z0-9]', '', re.sub(r'\.(co\.zw|com|org|net)$', '', name.lower()))


def clusters(rows):
    """Prefer recent clusters with at least three shared non-generic words."""
    groups = []
    for row in rows:
        if row['publishedAt'] < (NOW-timedelta(hours=72)).isoformat():
            continue
        words = set(re.findall(r"[a-z0-9]{3,}", row['title'].lower())) - STOP
        if len(words) < 3:
            continue
        for anchor, members in groups:
            match = len(anchor & words)
            if match >= 3 and match >= .55 * min(len(words), len(anchor)):
                members.setdefault(publisher(row['source']), row)
                break
        else:
            groups.append((words, {publisher(row['source']):row}))
    ranked = sorted((list(g.values()) for _,g in groups if len(g)>1),
                    key=lambda items:(len(items),items[0]['publishedAt']), reverse=True)
    return [items[:8] for items in ranked[:4]]


def collect():
    urls = [url for feeds in CATEGORIES.values() for url in feeds]
    urls.append('https://thediplomat.co.zw/feed/')
    result = []
    with ThreadPoolExecutor(max_workers=4) as pool:
        for url, raw in zip(urls, pool.map(fetch_url, urls)):
            if not raw:
                continue
            batch = diplomat_articles(raw) if 'thediplomat.co.zw' in url else parse_rss_feed(raw)
            for r in batch:
                stamp = _parse_date(r['publishedAt'])
                if not stamp or not stamp.tzinfo or not WEEK <= stamp <= NOW:
                    continue
                if not is_zw_relevant(r) or _is_banned_topic(r['title']):
                    continue
                if urlsplit(r['url']).hostname not in ('news.google.com','thediplomat.co.zw'):
                    continue
                name = r['source']['name']
                if not publisher(name):
                    continue
                result.append(dict(title=r['title'], url=r['url'], source=name,
                                   publishedAt=stamp.astimezone(timezone.utc).isoformat()))
    return result


def snapshot(incoming, previous):
    # Preserve still-current stories if a publisher is temporarily unavailable.
    seen = set()
    rows = []
    for r in incoming + previous:
        key = (publisher(r['source']), re.sub(r'\W+', '', r['title'].lower()))
        if r['publishedAt'] >= WEEK.isoformat() and key not in seen:
            seen.add(key)
            rows.append(r)
    rows.sort(key=lambda r:r['publishedAt'], reverse=True)
    trends = clusters(rows)
    jobs = read('jobs')
    homes = selection(read('property-listings'))
    fx = read('fx-rates')
    events = []
    def event(stamp, label, url):
        dt = _parse_date(stamp)
        if dt and dt.tzinfo and WEEK <= dt <= NOW:
            events.append(dict(at=dt.astimezone(timezone.utc).isoformat(),label=label,url=url))
    event(jobs.get('fetched_at'), 'Job listings checked', '/jobs')
    event(homes.get('fetched_at'), 'Properties for sale checked', '/property')
    event(homes.get('rentals_fetched_at'), 'Rentals checked', '/property')
    event(fx.get('fetched_at'), 'Exchange rates checked', '/fx')
    for item in read('embassies')[:1]:
        event(item['date'],item['title'],'/topics/embassies/')
    def ids(items):
        return sorted({sha256(r['url'].encode()).hexdigest()[:16] for r in items if r.get('url')})
    return dict(stories=rows[:100], trends=trends, events=events,
                jobs=ids(jobs['jobs']), homes=ids(homes['listings']+homes['rentals']))


if __name__ == '__main__':
    fresh = collect()
    if not fresh:
        raise SystemExit('No recent stories returned. Keeping the last snapshot.')
    data = snapshot(fresh, read('newsroom')['stories'] if FILE.exists() else [])
    print(len(data['stories']), 'stories,',len(data['trends']), 'multi-publisher clusters')
    FILE.write_text(json.dumps(data, ensure_ascii=False, separators=(',',':'))+'\n')
