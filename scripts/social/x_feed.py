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

Each item links to mutapatimes.com/x/<key>.html, a page on our site with the
story, a link out to the publisher, more business news, our own reporting, the
partner ad and the newsletter. Its preview is the card. Cards are cached in
img/social/x/.

    python3 scripts/social/x_feed.py
"""
import glob, hashlib, io, json, os, re, sys, urllib.request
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
from frame import red_text, paper_text, link_text, LW, LH
_frame.URL = 'mutapatimes.com'
from build_briefing import share_url as briefing_url, story_id
from build_static_pages import page_head, page_nav, page_footer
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
            items.append({'title': title, 'link': link, 'url': url, 'source': src, 'label': label, 'desc': desc, 'date': dt,
                          'original': original, 'image': a.get('image') if original else None})
    items.sort(key=lambda x: x['date'], reverse=True)
    return items[:MAX_ITEMS]


def fetch(url):
    if url.startswith('/'):
        return Image.open(MT + url.lstrip('/')).convert('RGB')
    req = urllib.request.Request(url, headers={'User-Agent': 'MutapaTimesCards/1.0 (+https://mutapatimes.com)'})
    return Image.open(io.BytesIO(urllib.request.urlopen(req, timeout=20).read())).convert('RGB')


DOMAIN = re.compile(r"\s*\(?(?:via\s+)?(?:www\.)?[\w-]+(?:\.[\w-]+)*\.(?:com|net|org|info|news|africa|co\.zw|co\.uk|co\.za|org\.zw|gov\.zw|ac\.zw)\b\)?", re.I)


def no_domains(t):
    """X turns domain-like text into links and cards the first one; keep tweets to our link only."""
    return re.sub(r"\s+[-|]\s*$", "", DOMAIN.sub("", t)).strip()


def outlet(it):
    return re.sub(r'^www[.]', '', it['source'])


def fact_line(it):
    """One sentence from the story for the post text, so the post, card and preview differ."""
    line = no_domains(first_sentence(it['desc'], 220))
    if re.search(r'(\.\.\.|…)$', line):  # cut off by the outlet
        return ''
    line = re.sub(r'^([A-Z]{2,})\b', lambda m: m.group(1).capitalize() if len(m.group(1)) > 3 or m.group(1) == 'THE' else m.group(1), line)
    if line and on_topic(line, it['title']) and words(line) != words(it['title']):
        return line
    return ''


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
        it['photo'] = (photo, credit, sub)
        return photo_overlay(photo, it['title'], label=it['label'], credit=credit, sub=sub)
    dek = first_sentence(it['desc'])
    if not on_topic(dek, it['title']):
        dek = f"Reported by {outlet(it)}." if it['source'] and not it['original'] else ''
    # Text cards take turns, red then paper, so two red cards never run together, even with a photo between them.
    it['style'] = 'paper' if it['prev'] == 'red' else 'red'
    it['dek'] = dek
    return (paper_text if it['style'] == 'paper' else red_text)(it['title'], dek, label=it['label'], date=date)


def link_card(it):
    """1200x630 twin of the card for link previews."""
    if it.get('photo'):
        photo, credit, sub = it['photo']
        return photo_overlay(photo, it['title'], label=it['label'], credit=None, sub=sub, w=LW, h=LH, inset=36)
    date = it['date'].astimezone(timezone(timedelta(hours=2))).strftime('%A %-d %B %Y')
    # Headline only: the post has the fact line, and X lays its caption over the lower edge.
    dek = it.get('dek', '')
    if dek.startswith('Reported by'):
        date += '  ·  ' + dek.rstrip('.')
    return link_text(it['title'], '', label=it['label'], date=date, style=it['style'])


def attr(v):
    return escape(v, {'"': '&quot;'})


def briefing_index():
    idx = {}
    for path in sorted(glob.glob(os.path.join(MT, 'data/briefing/*.json'))):
        try:
            for i in json.load(open(path, encoding='utf-8')).get('items', []):
                idx.setdefault(i['id'], i)
        except (OSError, ValueError, KeyError):
            continue
    return idx


def originals(n=4):
    rows = json.load(open(os.path.join(MT, 'content/articles/index.json'), encoding='utf-8'))
    rows = [r for r in rows if not r.get('outbound') and r.get('source_type') != 'wire' and r.get('slug')]
    rows.sort(key=lambda r: r.get('date') or '', reverse=True)
    biz = [r for r in rows if (r.get('category') or '').lower() in ('business', 'economy', 'markets', 'policy')]
    return (biz + [r for r in rows if r not in biz])[:n]


BRANDS = ('nordvpn', 'nordpass', 'sucuri')


def partner_unit(key):
    """One business-context partner creative (CJ units from data/ads.json), chosen per page."""
    try:
        data = json.load(open(os.path.join(MT, 'data/ads.json'), encoding='utf-8'))
    except (OSError, ValueError):
        return ''
    today = datetime.now(timezone.utc).date().isoformat()
    units = [u for u in data.get('units', []) if u.get('p') in BRANDS and u.get('slot') in ('card', 'mrec')
             and (not u.get('until') or u['until'] >= today) and u.get('img') and u.get('href')]
    if not units:
        return ''
    u = units[int(key[:6], 16) % len(units)]
    name = data['partners'][u['p']]['name']
    sep = '&' if '?' in u['href'] else '?'
    return (f'<aside class="xs-partner" aria-label="Partner: {attr(name)}"><p class="xs-partner-label">Partner</p>'
            f'<a href="{attr(u["href"])}{sep}sid=x-{key}" target="_blank" rel="sponsored noopener">'
            f'<img src="{attr(u["img"])}" width="{u["w"]}" height="{u["h"]}" alt="{attr(name)}" loading="lazy"></a>'
            f'<p class="xs-partner-by">Presented by {escape(name)}</p></aside>')


def human(dt):
    d = dt.astimezone(timezone(timedelta(hours=2)))
    return f"{d.day} {d.strftime('%B %Y')}"


STYLE = """<style>
.xs{max-width:760px;margin:0 auto;padding:28px 20px 8px;color:#201c1c}
.xs-kicker{font:500 14px/1.4 Inter,system-ui,sans-serif;color:#ae101d;margin:0 0 12px}
.xs h1{font:400 clamp(30px,5vw,44px)/1.12 var(--roman,Georgia,serif);margin:0 0 14px}
.xs-meta{font:15px/1.4 Inter,system-ui,sans-serif;color:#6b6462;margin:0 0 22px}
.xs-card{display:block;width:100%;max-width:440px;height:auto;margin:0 0 26px;border:1px solid #e4dfdc}
.xs .article-body p{font:400 20px/1.55 var(--roman,Georgia,serif);margin:0 0 18px}
.xs-out a{font:600 16px/1.4 Inter,system-ui,sans-serif;color:#201c1c;text-decoration:underline;text-underline-offset:4px}
.xs-brief{font:15px/1.4 Inter,system-ui,sans-serif;margin:26px 0 0;padding-top:14px;border-top:1px solid #e4dfdc}
.xs-brief a{color:#201c1c}
.xs-more{max-width:1100px;margin:0 auto;padding:8px 20px 24px}
.xs h1,.xs-out a{overflow-wrap:anywhere}
.xs-card{max-width:min(440px,100%)}
.xs-partner{margin:30px 0 6px;padding:14px 0;border-top:1px solid #e4dfdc;border-bottom:1px solid #e4dfdc}
.xs-partner img{display:block;max-width:100%;height:auto}
.xs-partner-label,.xs-partner-by{font:13px/1.4 Inter,system-ui,sans-serif;color:#6b6462;margin:0 0 8px}
.xs-partner-by{margin:8px 0 0}
</style>"""


def grid(heading, cards):
    if not cards:
        return ''
    rows = ''.join(f'<a class="more-card" href="{attr(h)}"><span class="more-card-cat">{escape(c)}</span>'
                   f'<h3 class="more-card-title">{escape(t)}</h3><span class="more-card-date">{escape(d)}</span></a>'
                   for h, c, t, d in cards)
    return (f'<aside class="more-to-read" aria-label="{attr(heading)}"><h2 class="more-to-read-heading">{escape(heading)}</h2>'
            f'<div class="more-to-read-grid">{rows}</div></aside>')


def story_page(it, items, idx, origs):
    """mutapatimes.com/x/<key>.html: the story on our site, the card as its preview."""
    img = f"{BASE}/img/social/x/{it['key']}-link2.jpg"
    page = f"{BASE}/x/{it['key']}.html"
    b = idx.get(story_id(it['url'])) if not it['original'] else None
    summary = (b or {}).get('summary') or first_sentence(it['desc']) or ''
    if summary and not on_topic(summary, it['title']):
        summary = ''
    out_url = (b or {}).get('url') or it['url']
    head = page_head(f"{it['title']} | The Mutapa Times", summary[:200] or it['title'], page, 'article', img,
                     depth=1, robots='noindex, follow', og_w=LW, og_h=LH)
    # X prints twitter:title over the card; the card already shows the headline.
    head = re.sub(r'(<meta name="twitter:title" content=")[^"]*', r'\1The Mutapa Times', head, count=1)
    body =[f'<p>{escape(summary)}</p>'] if summary else []
    if it['original']:
        body.append(f'<p class="xs-out"><a href="{attr(it["link"])}">Full article</a></p>')
    else:
        body.append(f'<p class="xs-out"><a href="{attr(out_url)}" target="_blank" rel="noopener">Full report at {escape(outlet(it))}</a></p>')
    meta = 'The Mutapa Times' if it['original'] else f"Reported by {escape(outlet(it))}"
    brief = ''
    if not it['original'] and it['link'].startswith(f'{BASE}/briefing/'):
        brief = f'<p class="xs-brief"><a href="{attr(it["link"])}">Zimbabwe news, {escape(human(it["date"]))}</a></p>'
    more = [(f"/x/{o['key']}.html", o['label'], o['title'], human(o['date'])) for o in items if o is not it][:6]
    ours = [(f"/articles/{r['slug']}.html", r.get('category') or 'News', r.get('title', ''), human(parse_date(r.get('date')) or it['date']))
            for r in origs]
    html = '\n'.join([
        head, STYLE, page_nav(active='articles', depth=1),
        '<main>',
        '<div class="xs"><article class="xs-story">',
        f'<p class="xs-kicker">{escape(it["label"])} · {escape(human(it["date"]))}</p>',
        f'<h1>{escape(it["title"])}</h1>',
        f'<p class="xs-meta">{meta}</p>',
        f'<img class="xs-card" src="/img/social/x/{it["key"]}.jpg" width="1080" height="1350" alt="{attr(it["title"])}">',
        '<div class="article-body">', *body, '</div>', partner_unit(it['key']), brief,
        '</article></div>',
        '<div class="xs-more">', grid('Business news', more), grid('Our reporting', ours), '</div>',
        '</main>', page_footer(depth=1)])
    open(os.path.join(PAGES, it['key'] + '.html'), 'w', encoding='utf-8').write(html)


def write_feed(items, sport=()):
    now = format_datetime(datetime.now(timezone.utc))
    out = ['<?xml version="1.0" encoding="UTF-8"?>',
           '<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom" xmlns:media="http://search.yahoo.com/mrss/">',
           '  <channel>', '    <title>The Mutapa Times</title>', f'    <link>{BASE}</link>',
           '    <description>Zimbabwe business, economy and policy news.</description>', '    <language>en</language>',
           f'    <lastBuildDate>{now}</lastBuildDate>',
           f'    <atom:link href="{BASE}/x-feed.xml" rel="self" type="application/rss+xml"/>']
    for it in items:
        # No outlet name in the text: X links anything that looks like a domain and
        # builds the card from the first link, which sent readers to the publisher.
        via = ''
        page = f"{BASE}/x/{it['key']}.html"
        img = f"{BASE}/img/social/x/{it['key']}.jpg"
        out += ['    <item>',
                f"      <title>{escape(it['title'])}</title>",
                f"      <link>{page}</link>",
                f"      <description>{escape((fact_line(it) or no_domains(it['title'])) + via + ' ' + TAGS[it['label']])}</description>",
                f"      <pubDate>{format_datetime(it['date'])}</pubDate>",
                f'      <guid isPermaLink="true">{page}</guid>',
                f"      <category>{escape(it['label'])}</category>",
                f'      <media:content url="{img}" medium="image" type="image/jpeg" width="1080" height="1350"/>',
                f'      <media:thumbnail url="{img}"/>',
                f'      <enclosure url="{img}" type="image/jpeg" length="{it["size"]}"/>',
                '    </item>']
    for it in sport:
        img = f"{BASE}/img/social/x/{it['key']}.jpg"
        out += ['    <item>',
                f"      <title>{escape(it['title'])}</title>",
                f"      <link>{it['link']}</link>",
                f"      <description>{escape(it['text'])}</description>",
                f"      <pubDate>{format_datetime(it['date'])}</pubDate>",
                f'      <guid isPermaLink="false">{it["key"]}</guid>',
                f"      <category>Sport</category>",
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
    # Headline-only wire posts go when a day already has four posts that add a fact.
    full = {}
    for it in items:
        if it['original'] or fact_line(it):
            d = it['date'].date(); full[d] = full.get(d, 0) + 1
    items = [it for it in items if it['original'] or fact_line(it) or full.get(it['date'].date(), 0) < 4]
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
            link_card(it).convert('RGB').save(path[:-4] + '-link2.jpg', 'JPEG', quality=86, optimize=True, progressive=True)
            state[it['key']] = {'style': it['style'], 'date': it['date'].isoformat()}
            made += 1
        elif not os.path.exists(path[:-4] + '-link2.jpg'):
            it['prev'] = 'red' if state[it['key']]['style'] == 'paper' else None
            card(it)
            link_card(it).convert('RGB').save(path[:-4] + '-link2.jpg', 'JPEG', quality=86, optimize=True, progressive=True)
        if state[it['key']]['style'] != 'photo':
            last_text = state[it['key']]['style']
        it['size'] = os.path.getsize(path)
        keep.add(it['key'])
    try:
        from sport_social import items as sport_items
        sport = sport_items()
    except Exception as e:
        print('sport posts skipped:', e)
        sport = []
    keep.update(it['key'] for it in sport)
    idx, origs = briefing_index(), originals()
    for it in items:
        story_page(it, items, idx, origs)
    cutoff = datetime.now().timestamp() - 14 * 86400
    for folder in (OUT, PAGES):
        for f in os.listdir(folder):
            if f.rsplit('.', 1)[0].replace('-link2', '').replace('-link', '') not in keep and os.path.getmtime(os.path.join(folder, f)) < cutoff:
                os.remove(os.path.join(folder, f))
    old = (datetime.now(timezone.utc) - timedelta(days=14)).isoformat()
    state = {k: v for k, v in state.items() if v['date'] >= old}
    json.dump(state, open(STATE, 'w'), indent=1, sort_keys=True)
    write_feed(items, sport)
    print(f'x-feed.xml: {len(items)} items, {len(sport)} sport, {made} new cards')


if __name__ == '__main__':
    main()
