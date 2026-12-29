"""Render a dated business front page, independently of client-side feed filters."""
from datetime import date, datetime, timezone, timedelta
from html import escape as h, unescape
from pathlib import Path
from itertools import islice
import re
import json
from generate_sitemap import region_static_pages
from regions import get_region

NOW = datetime.now(timezone.utc)
BUSINESS = re.compile(r'\b(bank\w*|cbz|commodities|investment|investors|financ\w*|funds?|markets?|inflation|econom\w*|exports?|trade|revenue|profit\w*|power grid|tariffs?|mining|lithium|rand|currency|zse|vfex|jse|eskom|transnet|oil|interest rates?|shares|electricity|tax\w*|wages|manufactur\w*)\b',re.I)
EXCLUDE = re.compile(r'\b(rape|raping|raped|murder\w*|sexual assault|kidnap\w*|killed|sports?|cricket|cup|trophy|betting|casino|football|lotto|soccer|sponsored|advertorial)\b',re.I)


def read(name):
    return json.loads(Path(name).read_text())


def stories(za):
    prefix = 'za/' if za else ''
    rows = read(f'content/{prefix}articles/index.json')
    seen = set()
    companies = set()
    for r in sorted(rows,key=lambda x:x.get('date') or '',reverse=True):
        title = unescape(r.get('title') or '').strip()
        if r.get('draft') or EXCLUDE.search(title) or not BUSINESS.search(title):
            continue
        try:
            dt = datetime.fromisoformat(r['date'].replace('Z','+00:00'))
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
        except (ValueError,TypeError,AttributeError):
            continue
        if not NOW-timedelta(days=7) <= dt <= NOW:
            continue
        path = Path(prefix,'articles',r['slug']+'.html')
        if not r.get("outbound") and not path.is_file():
            continue
        words = set(re.findall(r'[a-z0-9]{3,}',title.lower())) - {'south','africa','zimbabwe','african','the','and','for','new','with','from','its'}
        symbols = set(re.findall(r'\b[A-Z]{3,6}\b', title)) - {'USD','ZWG','ZAR','ZSE','VFEX','JSE','GDP','CEO','VAT'}
        if symbols & companies:
            continue
        if not words or any(len(words & prev) >= .5*min(len(words),len(prev)) for prev in seen):
            continue
        companies.update(symbols)
        seen.add(frozenset(words))
        stamp = dt.astimezone(timezone(timedelta(hours=2))).strftime('%d %b · %H:%M')
        yield (h(title), h(r['url']) if r.get('outbound') else '/'+h(str(path)), h(r.get('author') or 'The Mutapa Times'), stamp)


def chart(label, values, link, digits):
    points = [(k,v) for k,v in sorted(values.items()) if v and v>0][-20:]
    if len(points)<2:
        return ''
    day,value = points[-1]
    delta = (value/points[-2][1]-1)*100
    low,high = min(v for _,v in points),max(v for _,v in points)
    line = ' '.join(f'{i*112/(len(points)-1):.2f},{(30-27*(v-low)/(high-low) if high>low else 16):.2f}' for i,(_,v) in enumerate(points))
    trend = 'up' if delta>0 else 'down' if delta<0 else 'flat'
    desc = f'{label}, {points[0][0]} to {day}, low {low:.{digits}f}, high {high:.{digits}f}'
    return f'''<a class="market-row {trend}" href="{link}">
      <span>{label}</span><time datetime="{day}">{date.fromisoformat(day):%d %b}</time>
      <strong>{value:,.{digits}f}</strong><svg viewBox="-2 0 116 34" role="img" aria-label="{desc}"><title>{desc}</title>
      <polyline points="{line}" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round"/></svg>
      <b>{delta:+.2f}%</b></a>'''


def markets(za):
    rates = read('data/fx-chart.json')
    rows = []
    if za:
        for currency in ('USD','EUR','GBP'):
            series = {d:r['ZAR']/(1 if currency=='USD' else r[currency]) for d,r in rates.items()}
            rows.append(chart(currency+' / ZAR',series,'/za/fx',4))
    else:
        for key,label,name,link in [('zse','ZSE All Share','ALL SHARE','/zse/'),('vfex','VFEX All Share','VFEX ALLSHARE','/vfex/')]:
            series = {r['d']:r['idx'].get(name) for r in read(f'data/{key}-history.json')['series']}
            rows.append(chart(label,series,link,2))
        rows.append(chart('USD / ZWG',{d:r['ZWG'] for d,r in rates.items()},'/fx',4))
    return f"""<section class="front-markets"><h2>{'Rand watch' if za else 'Market watch'}</h2>
    {''.join(rows)}<p>Change since previous reading · 20 observations</p>
    <small>{'' if za else 'ZSE · VFEX · '}FX data from open.er-api.com</small></section>"""


def front(za,items):
    if not items:
        return markets(za)
    title,url,source,stamp = items[0]
    desk = '' if za else '<h2 class="deskname">Business</h2>'
    label = '<span>South Africa · Business</span>' if za else ''
    photo = '/img/za/break-1.jpg' if za else '/img/break-1.jpg'
    side = ''.join(f'<a href="{u}"><h3>{t}</h3><small>{s} · {d}</small></a>' for t,u,s,d in items[1:4])
    return f'''<section class="front" aria-label="Business briefing">
      <article class="front-lead">{desk}<a href="{url}"><img src="{photo}" alt="" fetchpriority="high">
      {label}<h2>{title}</h2></a>
      <small>{source} · {stamp} {'SAST' if za else 'CAT'} · File photo</small></article>
      <section class="front-side"><h2>{'More headlines' if za else 'Latest news'}</h2>{side}</section>{markets(za)}</section>'''


EDUCATORS = '2026-12-17-zimbabwes-new-generation-of-financial-educators'


LEAD = '2026-12-24-mwana-group-withdraws-zeex-listing'


def cover():
    return f"""<section class="cover" aria-label="Featured reporting">
      <a href="/articles/{LEAD}.html">
        <div>
          <h2>Exclusive: Mwana founder says ‘all our plans and targets are still in play’</h2>
          <strong>By Tendai Kuwanda</strong>
          <p>Kudakwashe Mutenda says Mwana Group's plans are unchanged after its US$1 million ZEEX offer fell short. New filter equipment arrives in January and the first tractors are due early in 2027.</p>
        </div>
        <img src="/img/uploads/mwana-zeex-withdrawal/building.jpg" alt="Mwana Group's building in Msasa, Harare" fetchpriority="high">
      </a>
    </section>"""


def archive_selection(doc):
    """Give three older originals a turn each Harare day."""
    today = (NOW + timedelta(hours=2)).date()
    cutoff = today - timedelta(days=30)
    pool = []
    seen = set()
    for row in read('content/articles/index.json'):
        if row.get('source_type') != 'original' or row.get('draft') or row.get('sponsored'):
            continue
        slug = row['slug']
        image = row.get('image') or ''
        url = f'/articles/{slug}.html'
        if url in doc or 'where-to-stay-' in slug or image in seen:
            continue
        if not image.startswith('/img/') or image.startswith('/img/articles/auto/'):
            continue
        if not Path(image[1:]).is_file() or not Path(url[1:]).is_file():
            continue
        try:
            published = date.fromisoformat((row.get('date') or '')[:10])
        except ValueError:
            continue
        if published > cutoff:
            continue
        seen.add(image)
        pool.append((published, url, image, row))
    if not pool:
        return ''
    pool.sort(key=lambda item: item[1])
    start = today.toordinal() % len(pool)
    cards = []
    for published, url, image, row in (pool[start:] + pool[:start])[:3]:
        author = h(unescape(row.get('author') or 'The Mutapa Times'))
        cards.append(f'''<a href="{h(url)}">
          <img src="{h(image)}" alt="" loading="lazy" decoding="async">
          <time datetime="{published}">{published.day} {published:%B %Y}</time>
          <h3>{h(unescape(row['title']))}</h3>
          <span>{author}</span>
        </a>''')
    return f'''<section class="archive-edition" aria-labelledby="archive-title">
      <header><h2 id="archive-title">From the archive</h2><a href="/originals">All Originals</a></header>
      <div>{''.join(cards)}</div>
    </section>'''


PAID = {f.stem for f in Path('content/articles').glob('*.md')
        if re.search(r'^partner: *\S|^format: *"?Advertisement', f.read_text(encoding='utf-8'), re.M)}


def originals():
    feature = read('data/feature-story.json')
    pinned = {LEAD, feature['slug']}
    links = []
    for row in sorted(read('content/articles/index.json'), key=lambda r:r.get('date') or '', reverse=True):
        if row.get('source_type') != 'original' or row.get('draft') or row['slug'] in pinned:
            continue
        path = Path('articles',row['slug']+'.html')
        if not path.is_file() or (row.get('date') or '')[:10] > NOW.date().isoformat():
            continue
        label = '<small>Advertisement</small>' if row.get('format')=='Advertisement' or row['slug'] in PAID else ''
        links.append(f'<a href="/{h(str(path))}">{label}{h(unescape(row["title"]))}</a>')
        if len(links)==3:
            break
    credit = 'In partnership with '+feature['partner'] if feature.get('partner') else 'Featured reporting'
    partner = ''
    if feature.get('partner_url'):
        partner = f'<a class="partner-link" href="{h(feature["partner_url"])}" rel="sponsored noopener">Visit the hotel</a>'
    return f"""
    <section class="newsroom" aria-label="Mutapa Times Originals">
      <header><h2>More Originals</h2><a href="/originals">All Originals</a></header>
      <div class="newsroom-grid">
        <div><a class="newsroom-pick" href="{h(feature['url'])}">
          <img src="{h(feature['image'])}" alt="">
          <small>{h(credit)}</small>{h(feature['title'])}</a>{partner}</div>
        <div class="newsroom-list">{''.join(links)}</div>
      </div>
    </section>"""


def embassy_feed():
    # Pages build only. The scheduled news importer owns the committed archive.
    local = [r for r in read('content/articles/index.json') if r.get('collection') in
             ('france-zimbabwe', 'switzerland-zimbabwe')]
    reviewed = {r['source_url'] for r in local}
    rows = local + [r for r in read('data/embassies.json') if r['url'] not in reviewed]
    photos = read('data/embassy-images.json')
    for row in rows:
        row['image'] = row.get('image') or photos.get(row.get('source_url') or row['url'], '')
    archive = read('data/archive.json')
    fresh = []
    for r in rows:
        dt = datetime.fromisoformat(r['date'].replace('Z','+00:00'))
        if NOW-timedelta(days=7) <= dt <= NOW:
            fresh.append(dict(title=r['title'], publishedAt=r['date'], source=r['author'],
                              description=r.get('summary', ''), url=r['url'], image=r['image'], embassy=True))
    urls = reviewed | {r['url'] for r in fresh}
    archive['articles'] = fresh + [r for r in archive['articles']
                                    if not r.get('embassy') and r.get('url') not in urls]
    Path('data/archive.json').write_text(json.dumps(archive, ensure_ascii=False))


    return sorted(rows, key=lambda r:r['date'], reverse=True)


def embassy_section(rows):
    if not rows:
        return ''
    cards = []
    for r in rows[:3]:
        photo = (f'<img loading="lazy" referrerpolicy="no-referrer" src="{h(r["image"])}" alt="" onerror="this.remove()">'
                 if r.get('image') else '')
        cards.append(f'<article><a href="{h(r["url"])}">{photo}<h3>{h(r["title"])}</h3></a>'
                     f'<small>{h(r["author"])} · {date.fromisoformat(r["date"][:10]):%d %b %Y}</small></article>')
    return ('<section class="embassy-home"><header><h2>Embassy news</h2>'
            '<a href="/topics/embassies/">All embassy news</a></header>'
            '<div>'+''.join(cards)+'</div></section>')


def publish():
    diplomatic = embassy_section(embassy_feed())
    for za in (False,True):
        path = Path('za/index.html' if za else 'index.html')
        items = list(islice(stories(za),12))
        doc = path.read_text()
        start,end = '<!-- editorial-start -->','<!-- editorial-end -->'
        doc = doc.split(start)[0]+start+("" if za else cover()+originals())+front(za,items)+("" if za else diplomatic)+end+doc.split(end)[1]
        if not za:
            doc = doc.replace('<!-- archive-selection -->', archive_selection(doc))
        path.write_text(doc)
    if not get_region('za').get('public_hubs'):
        return
    for slug,_,_ in region_static_pages('za'):
        path = Path('za',(slug or 'index')+'.html')
        doc = path.read_text().replace('name="robots" content="noindex, follow','name="robots" content="index, follow')
        if slug == 'articles':
            links = ''.join(f'<p><a href="{url}">{title}</a> · {source}</p>' for title,url,source,_ in items)
            doc = re.sub(r'(<div id="articles-list">).*?</div>',lambda m:m[1]+links+'</div>',doc, count=1,flags=re.S)
        if 'name="robots" content="index, follow' not in doc:
            raise ValueError(f'Check robots directive on {path}')
        path.write_text(doc)


if __name__=='__main__':
    publish()
