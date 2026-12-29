"""X (Twitter) news feed with the new cards.

Reads the fresh news in data/spotlight.json and the section feeds, renders one
4:5 card per item in the house look, and writes x-feed.xml for a Metricool RSS
autolist that posts to X as items arrive.

Card per item:
- an original with its own photo, or a wire story with a rights-safe photo
  from lib_story_image.pick_image (Commons, Wikipedia, reviewed library):
  the photo in the red hairline frame with the headline over it;
- anything else, sensitive stories included: the red text card.

Cards are cached by link in img/social/x/, so each run renders only new items.

    python3 scripts/social/x_feed.py
"""
import hashlib, io, json, os, re, sys, urllib.request
from datetime import datetime, timezone, timedelta
from email.utils import format_datetime, parsedate_to_datetime
from xml.sax.saxutils import escape

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, '..'))
from ink import Image
from formats import MT, clean
from overlay import photo_overlay
import frame as _frame
from frame import red_text, paper_text
_frame.URL = 'mutapatimes.com'
from build_news_pages import make_slug
from lib_story_image import pick_image

BASE = 'https://mutapatimes.com'
OUT = os.path.join(MT, 'img/social/x')
FEED = os.path.join(MT, 'x-feed.xml')
STATE = os.path.join(MT, 'data/social/x-feed-state.json')
MAX_AGE = timedelta(days=2)
MAX_ITEMS = 30
SECTIONS = ['business', 'technology', 'entertainment', 'sports', 'science', 'health']
LABEL = {'business': 'Business', 'technology': 'Technology', 'entertainment': 'Culture', 'sports': 'Sport',
         'science': 'Science', 'health': 'Health', 'spotlight': 'News'}
TAGS = {'business': '#Zimbabwe #Business', 'technology': '#Zimbabwe #Tech', 'sports': '#Zimbabwe #Sport'}


def parse_date(s):
    if not s:
        return None
    try:
        dt = datetime.fromisoformat(s.strip().replace('Z', '+00:00'))
        return (dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)).astimezone(timezone.utc)
    except ValueError:
        pass
    try:
        return parsedate_to_datetime(s).astimezone(timezone.utc)
    except (TypeError, ValueError):
        return None


def source_name(a):
    s = a.get('source')
    return ((s.get('name') if isinstance(s, dict) else s) or '').strip()


ZW = re.compile(r"zimbabwe|\bzim\b|harare|bulawayo|mutare|gweru|masvingo|victoria falls|kariba|hwange|\bzse\b|vfex|zanu|mnangagwa|chamisa|"
                r"\bwarriors\b|chevrons|zimra|\brbz\b|\bzig\b|\bzwg\b|chitungwiza|beitbridge|musina|econet|delta corporation|zimplats", re.I)
STOP = set('the a an and or of in on for to with at by from as is are was were its it this that after over into new says said'.split())


def headline(t):
    t = clean(t)
    if ' - ' in t:
        left, right = t.split(' - ', 1)
        if left.lower() in right.lower() or len(right) <= 45:
            t = left
    return re.sub(r'\s+', ' ', t).strip()


def stem(w):
    for suf in ('ing', 'ed', 'es', 's'):
        if len(w) > len(suf) + 3 and w.endswith(suf):
            return w[:-len(suf)]
    return w


def words(t):
    return {stem(w) for w in re.findall(r"[a-z0-9$]+", t.lower()) if w not in STOP and (len(w) > 2 or w.isdigit())}


def same_story(a, b):
    wa, wb = words(a), words(b)
    return bool(wa and wb) and len(wa & wb) / min(len(wa), len(wb)) >= 0.5


def collect():
    now = datetime.now(timezone.utc)
    items, seen = [], set()
    for sec in ['spotlight'] + SECTIONS:
        p = os.path.join(MT, 'data', sec + '.json')
        if not os.path.exists(p):
            continue
        data = json.load(open(p, encoding='utf-8'))
        for a in (data.get('articles') or []) + (data.get('more') or []):
            url, title = (a.get('url') or '').strip(), (a.get('title') or '').strip()
            dt = parse_date(a.get('publishedAt') or '')
            if not url or not title or url in seen or not dt or now - dt > MAX_AGE:
                continue
            seen.add(url)
            original = a.get('cms') or url.startswith('article.html')
            if original:
                slug = url.split('slug=', 1)[-1]
                link, src, label = f'{BASE}/articles/{slug}.html', 'The Mutapa Times', 'Original'
            else:
                link = f"{BASE}/news/{make_slug({'title': title, 'url': url, 'publishedAt': a.get('publishedAt') or ''})}"
                src, label = source_name(a), LABEL[sec]
            title = headline(title)
            desc = (a.get('description') or '').strip()
            if not original and not (ZW.search(title) or (ZW.search(first_sentence(desc)) and on_topic(first_sentence(desc), title))):
                continue
            if any(same_story(title, x['title']) for x in items):
                continue
            items.append({'title': title, 'link': link, 'source': src, 'label': label, 'section': sec,
                          'desc': desc, 'date': dt, 'original': bool(original),
                          'image': a.get('image') if original else None})
    items.sort(key=lambda x: x['date'], reverse=True)
    return items[:MAX_ITEMS]


def on_topic(desc, title):
    """A dek only when it is about the story, not the outlet's own tagline."""
    return len(words(desc) & words(title)) >= 1 and not re.match(r'(?i)(latest|breaking|read more|click)', desc)


def fetch(url):
    if url.startswith('/'):
        return Image.open(MT + url.lstrip('/')).convert('RGB')
    req = urllib.request.Request(url, headers={'User-Agent': 'MutapaTimesCards/1.0 (+https://mutapatimes.com)'})
    return Image.open(io.BytesIO(urllib.request.urlopen(req, timeout=20).read())).convert('RGB')


def first_sentence(t, n=150):
    t = re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', '', t)).strip()
    m = re.match(r'(.{40,%d}?[.!?])\s' % n, t + ' ')
    return m.group(1) if m else ''


def card(it):
    date = it['date'].astimezone(timezone(timedelta(hours=2))).strftime('%A %-d %B %Y')
    photo, credit = None, None
    try:
        if it['original'] and it['image']:
            photo = fetch(it['image'])
            credit = 'The Mutapa Times'
        elif not it['original']:
            pick = pick_image(it['title'], it['desc'], slug=it['link'])
            if pick['kind'] in ('photo', 'library') and pick['url']:
                photo = fetch(pick['url'])
                credit = pick['credit'] or None
    except Exception as e:
        print('  photo skipped:', it['title'][:60], '-', e)
        photo = None
    if photo is not None and min(photo.size) >= 600:
        it['style'] = 'photo'
        sub = None if it['original'] else (f"Reported by {re.sub(r'^www[.]', '', it['source'])}" if it['source'] else None)
        return photo_overlay(photo, it['title'], label=it['label'], credit=credit, sub=sub)
    dek = first_sentence(it['desc'])
    if not on_topic(dek, it['title']):
        dek = f"Reported by {re.sub(r'^www[.]', '', it['source'])}." if it['source'] and not it['original'] else ''
    it['dek'] = dek
    # Text cards take turns, red then paper, so two red cards never run together, even with a photo between them.
    it['style'] = 'paper' if it['prev'] == 'red' else 'red'
    return (paper_text if it['style'] == 'paper' else red_text)(it['title'], dek, label=it['label'], date=date)


def write_feed(items):
    now = format_datetime(datetime.now(timezone.utc))
    out = ['<?xml version="1.0" encoding="UTF-8"?>',
           '<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom" xmlns:media="http://search.yahoo.com/mrss/">',
           '  <channel>', '    <title>The Mutapa Times</title>', f'    <link>{BASE}</link>',
           '    <description>News from and about Zimbabwe.</description>', '    <language>en</language>',
           f'    <lastBuildDate>{now}</lastBuildDate>',
           f'    <atom:link href="{BASE}/x-feed.xml" rel="self" type="application/rss+xml"/>']
    for it in items:
        via = '' if it['original'] else (f" (via {it['source']})" if it['source'] else '')
        tag = TAGS.get(it['section'], '#Zimbabwe')
        img = f"{BASE}/img/social/x/{it['key']}.jpg"
        out += ['    <item>',
                f"      <title>{escape(it['title'])}</title>",
                f"      <link>{escape(it['link'])}</link>",
                f"      <description>{escape(it['title'] + via + ' ' + tag)}</description>",
                f"      <pubDate>{format_datetime(it['date'])}</pubDate>",
                f"      <guid isPermaLink=\"true\">{escape(it['link'])}</guid>",
                f"      <category>{escape(it['label'])}</category>",
                f'      <media:content url="{img}" medium="image" type="image/jpeg"/>',
                f'      <enclosure url="{img}" type="image/jpeg" length="{it["size"]}"/>',
                '    </item>']
    out += ['  </channel>', '</rss>', '']
    open(FEED, 'w', encoding='utf-8').write('\n'.join(out))


def main():
    os.makedirs(OUT, exist_ok=True)
    items = collect()
    state = json.load(open(STATE)) if os.path.exists(STATE) else {}
    keep, made = set(), 0
    for it in items:
        it['key'] = hashlib.md5(it['link'].encode()).hexdigest()[:12]
    # Oldest first, as they will appear on X, so each new card follows the one before it.
    ordered = sorted(items, key=lambda x: (x['date'], x['key']))
    first = ordered[0]['date'].isoformat() if ordered else ''
    feed_keys = {it['key'] for it in items}
    older = sorted((v['date'], v['style']) for k, v in state.items() if k not in feed_keys and v['date'] <= first and v['style'] != 'photo')
    last_text = older[-1][1] if older else None
    for it in ordered:
        path = os.path.join(OUT, it['key'] + '.jpg')
        if not os.path.exists(path) or it['key'] not in state:
            it['prev'] = last_text
            card(it).convert('RGB').save(path, 'JPEG', quality=86, optimize=True, progressive=True)
            state[it['key']] = {'style': it['style'], 'date': it['date'].isoformat()}
            made += 1
        if state[it['key']]['style'] != 'photo':
            last_text = state[it['key']]['style']
        it['size'] = os.path.getsize(path)
        keep.add(it['key'] + '.jpg')
    cutoff = datetime.now().timestamp() - 14 * 86400
    for f in os.listdir(OUT):
        if f not in keep and os.path.getmtime(os.path.join(OUT, f)) < cutoff:
            os.remove(os.path.join(OUT, f))
    old = (datetime.now(timezone.utc) - timedelta(days=14)).isoformat()
    state = {k: v for k, v in state.items() if v['date'] >= old}
    json.dump(state, open(STATE, 'w'), indent=1, sort_keys=True)
    write_feed(items)
    print(f'x-feed.xml: {len(items)} items, {made} new cards')


if __name__ == '__main__':
    main()
