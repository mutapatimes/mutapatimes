"""X (Twitter) feed: business, policy and economics news with the new cards.

Reads fresh news from data/business.json, data/policy.json and the business and
economy stories in data/spotlight.json, renders one 4:5 card per item in the
house look, and writes x-feed.xml for a Metricool RSS autolist that posts to X
as items arrive.

Card per item:
- an original with its own photo, or a wire story with a rights-safe photo
  from lib_story_image.pick_image (Commons, Wikipedia, reviewed library):
  the photo in the red hairline frame with the headline over it;
- anything else, sensitive stories included: a text card. Red and paper take
  turns so two red cards never run together.

Each item links to mutapatimes.com/x/<key>.html, a share page whose preview is
the card and which forwards to the story (originals) or to its entry in the
daily briefing (wire stories). Cards are cached in img/social/x/.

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
from build_briefing import share_url as briefing_url
from lib_story_image import pick_image

BASE = 'https://mutapatimes.com'
OUT = os.path.join(MT, 'img/social/x')
PAGES = os.path.join(MT, 'x')
FEED = os.path.join(MT, 'x-feed.xml')
STATE = os.path.join(MT, 'data/social/x-feed-state.json')
MAX_AGE = timedelta(days=2)
MAX_ITEMS = 30
SECTIONS = ['spotlight', 'business', 'policy']
TAGS = {'Business': '#Zimbabwe #Business', 'Economy': '#Zimbabwe #Economy', 'Policy': '#Zimbabwe #Policy',
        'Markets': '#Zimbabwe #ZSE', 'Original': '#Zimbabwe'}

ZW = re.compile(r"zimbabwe|\bzim\b|harare|bulawayo|mutare|gweru|masvingo|victoria falls|kariba|hwange|\bzse\b|vfex|zeex|zanu|"
                r"mnangagwa|chamisa|zimra|\brbz\b|\bzig\b|\bzwg\b|chitungwiza|beitbridge|econet|ecocash|delta corporation|zimplats|"
                r"innscor|zimstat|zesa|zinara|tobacco", re.I)
MARKETS = re.compile(r"\b(?:\bzse\b|vfex|zeex|shares?\b|stock|listing|\bipo\b|dividend|investor|bond|fund\b|index)", re.I)
ECONOMY = re.compile(r"\b(?:econom|inflation|\bgdp\b|currency|\bzig\b|\bzwg\b|exchange rate|\brbz\b|reserve bank|interest rate|"
                     r"budget|treasury|debt|\bimf\b|world bank|remittance|price|fuel|wage|salar|jobs|unemploy)", re.I)
BUSINESS = re.compile(r"\b(?:business|compan|firm\b|corporat|profit|revenue|earnings|invest|mining|mine\b|lithium|gold|platinum|"
                      r"export|import|trade|tariff|tax|zimra|bank|fintech|telecom|econet|energy|power|zesa|solar|agricultur|"
                      r"tobacco|farm|tourism|property|real estate|construction|manufactur|startup|deal|merger|acqui|"
                      r"contract|tender|billion|million|us\$)", re.I)
POLICY = re.compile(r"\b(?:\bpolicy|minister|ministry|government|cabinet|parliament|\bbill\b|\blaw\b|regulat|licen[cs]e|ban\b|"
                    r"court|reform|statutory|gazette|sanction|\bsadc\b|council)", re.I)
STOP = set('the a an and or of in on for to with at by from as is are was were its it this that after over into new says said'.split())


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


def first_sentence(t, n=150):
    t = re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', '', t)).strip()
    m = re.match(r'(.{40,%d}?[.!?])\s' % n, t + ' ')
    return m.group(1) if m else ''


def on_topic(desc, title):
    """A dek only when it is about the story, not the outlet's own tagline."""
    return len(words(desc) & words(title)) >= 1 and not re.match(r'(?i)(latest|breaking|read more|click)', desc)


def beat(title, desc, section):
    """Markets, Economy, Business or Policy; None for anything else."""
    text = f'{title} {first_sentence(desc)}'
    if MARKETS.search(title):
        return 'Markets'
    if ECONOMY.search(text):
        return 'Economy'
    if section == 'policy' or POLICY.search(title):
        return 'Policy' if (section == 'policy' or POLICY.search(title)) and not BUSINESS.search(title) else 'Business'
    if section == 'business' or BUSINESS.search(text):
        return 'Business'
    return None


def collect():
    now = datetime.now(timezone.utc)
    items, seen = [], set()
    for sec in SECTIONS:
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
            desc = (a.get('description') or '').strip()
            title = headline(title)
            label = beat(title, desc, sec)
            if not label:
                continue
            original = bool(a.get('cms') or url.startswith('article.html'))
            if original:
                link, src = f"{BASE}/articles/{url.split('slug=', 1)[-1]}.html", 'The Mutapa Times'
            else:
                fs = first_sentence(desc)
                # The business and policy feeds are already Zimbabwe news; spotlight is checked.
                if sec == 'spotlight' and not (ZW.search(title) or (ZW.search(fs) and on_topic(fs, title))):
                    continue
                link, src = briefing_url(a), source_name(a)
                if not link:
                    continue
            if any(same_story(title, x['title']) for x in items):
                continue
            items.append({'title': title, 'link': link, 'source': src, 'label': label, 'desc': desc, 'date': dt,
                          'original': original, 'image': a.get('image') if original else None})
    items.sort(key=lambda x: x['date'], reverse=True)
    return items[:MAX_ITEMS]


def fetch(url):
    if url.startswith('/'):
        return Image.open(MT + url.lstrip('/')).convert('RGB')
    req = urllib.request.Request(url, headers={'User-Agent': 'MutapaTimesCards/1.0 (+https://mutapatimes.com)'})
    return Image.open(io.BytesIO(urllib.request.urlopen(req, timeout=20).read())).convert('RGB')


def outlet(it):
    return re.sub(r'^www[.]', '', it['source'])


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
        sub = None if it['original'] or not it['source'] else f"Reported by {outlet(it)}"
        return photo_overlay(photo, it['title'], label=it['label'], credit=credit, sub=sub)
    dek = first_sentence(it['desc'])
    if not on_topic(dek, it['title']):
        dek = f"Reported by {outlet(it)}." if it['source'] and not it['original'] else ''
    # Text cards take turns, red then paper, so two red cards never run together, even with a photo between them.
    it['style'] = 'paper' if it['prev'] == 'red' else 'red'
    return (paper_text if it['style'] == 'paper' else red_text)(it['title'], dek, label=it['label'], date=date)


def attr(v):
    return escape(v, {'"': '&quot;'})


def share_page(it):
    """mutapatimes.com/x/<key>.html: the card as the link preview, then on to the story."""
    img = f"{BASE}/img/social/x/{it['key']}.jpg"
    t, l = attr(it['title']), attr(it['link'])
    html = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<title>{t} | The Mutapa Times</title>
<meta name="robots" content="noindex">
<link rel="canonical" href="{l}">
<meta property="og:type" content="article"><meta property="og:site_name" content="The Mutapa Times">
<meta property="og:title" content="{t}"><meta property="og:url" content="{BASE}/x/{it['key']}.html">
<meta property="og:image" content="{img}"><meta property="og:image:width" content="1080"><meta property="og:image:height" content="1350">
<meta name="twitter:card" content="summary_large_image"><meta name="twitter:site" content="@mutapatimes">
<meta name="twitter:title" content="{t}"><meta name="twitter:image" content="{img}">
<meta http-equiv="refresh" content="0; url={l}">
</head><body><p><a href="{l}">{t}</a></p><script>location.replace({json.dumps(it['link'])})</script></body></html>
"""
    open(os.path.join(PAGES, it['key'] + '.html'), 'w', encoding='utf-8').write(html)


def write_feed(items):
    now = format_datetime(datetime.now(timezone.utc))
    out = ['<?xml version="1.0" encoding="UTF-8"?>',
           '<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom" xmlns:media="http://search.yahoo.com/mrss/">',
           '  <channel>', '    <title>The Mutapa Times</title>', f'    <link>{BASE}</link>',
           '    <description>Zimbabwe business, economy and policy news.</description>', '    <language>en</language>',
           f'    <lastBuildDate>{now}</lastBuildDate>',
           f'    <atom:link href="{BASE}/x-feed.xml" rel="self" type="application/rss+xml"/>']
    for it in items:
        via = '' if it['original'] else (f" (via {outlet(it)})" if it['source'] else '')
        page = f"{BASE}/x/{it['key']}.html"
        img = f"{BASE}/img/social/x/{it['key']}.jpg"
        out += ['    <item>',
                f"      <title>{escape(it['title'])}</title>",
                f"      <link>{page}</link>",
                f"      <description>{escape(it['title'] + via + ' ' + TAGS[it['label']])}</description>",
                f"      <pubDate>{format_datetime(it['date'])}</pubDate>",
                f'      <guid isPermaLink="true">{page}</guid>',
                f"      <category>{escape(it['label'])}</category>",
                f'      <media:content url="{img}" medium="image" type="image/jpeg" width="1080" height="1350"/>',
                f'      <media:thumbnail url="{img}"/>',
                f'      <enclosure url="{img}" type="image/jpeg" length="{it["size"]}"/>',
                '    </item>']
    out += ['  </channel>', '</rss>', '']
    open(FEED, 'w', encoding='utf-8').write('\n'.join(out))


def main():
    os.makedirs(OUT, exist_ok=True)
    os.makedirs(PAGES, exist_ok=True)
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
        share_page(it)
        keep.add(it['key'])
    cutoff = datetime.now().timestamp() - 14 * 86400
    for folder in (OUT, PAGES):
        for f in os.listdir(folder):
            if f.rsplit('.', 1)[0] not in keep and os.path.getmtime(os.path.join(folder, f)) < cutoff:
                os.remove(os.path.join(folder, f))
    old = (datetime.now(timezone.utc) - timedelta(days=14)).isoformat()
    state = {k: v for k, v in state.items() if v['date'] >= old}
    json.dump(state, open(STATE, 'w'), indent=1, sort_keys=True)
    write_feed(items)
    print(f'x-feed.xml: {len(items)} items, {made} new cards')


if __name__ == '__main__':
    main()
