"""Render the Zimbabwe homepage from the same listings as the directories."""
from datetime import datetime, timedelta, timezone
from html import escape
from pathlib import Path
import json
import re
from build_property_landing_pages import site_listing_links

ROOT = Path('index.html')
NOW = datetime.now(timezone(timedelta(hours=2)))
SLOT = int(NOW.timestamp() // (6 * 3600))


def pick(rows, prefix, offset=0):
    unique = {}
    for r in rows:
        url = r.get('url', '')
        if url.startswith(prefix) and r.get('title'):
            unique.setdefault(url, r)
    items = list(unique.values())
    start = offset % max(1, len(items))
    return (items[start:] + items[:start])[:4]


def house(r, rental):
    image = r.get('image', '')
    photo = '<span class="rail-placeholder">Property</span>'
    if image.startswith('https://'):
        photo = f'<img src="{escape(image)}" alt="" loading="lazy" referrerpolicy="no-referrer">'
    price = escape(r.get('price') or 'On request')
    if rental and r.get('price'):
        price += ' / month'
    beds = escape(str(r.get('beds') or ''))
    return (f'<a class="rail-house" href="{escape(r["detail_url"])}">'
            f'{photo}<strong>{price}</strong><span>{escape(r.get("location") or r["title"])}</span>'
            + (f'<small>{beds} bed</small>' if beds else '') + '</a>')


def open_jobs(rows):
    for job in rows:
        expiry = job.get('expires')
        if expiry:
            try:
                if datetime.strptime(expiry, '%d %b %Y').date() < NOW.date():
                    continue
            except ValueError:
                continue
        yield job


def build():
    listings = json.loads(Path('data/property-listings.json').read_text())
    links = site_listing_links()
    for field in ('listings', 'rentals'):
        for row in listings.get(field, []):
            row['detail_url'] = links.get(row['url'], '/property')
    Path('data/home-properties.json').write_text(json.dumps(listings, ensure_ascii=False))
    jobs = json.loads(Path('data/jobs.json').read_text())['jobs']
    rail = ['<section class="market-rail" aria-label="Property and jobs">',
            '<h3>Property <a href="/property">All properties →</a></h3>']
    for key, kind, label in [('listings','sale','For sale'),('rentals','rent','To rent')]:
        homes = pick(listings.get(key, []), 'https://www.property.co.zw/for-'+kind+'/', SLOT*4)
        if homes:
            rail.append(f'<h4>{label}</h4><div class="rail-homes" data-kind="{kind}">')
            rail.extend(house(r,kind=='rent') for r in homes)
            rail.append('</div>')
    rail.append('<h3>Jobs <a href="/jobs">All jobs →</a></h3>')
    for job in pick(open_jobs(jobs), 'https://'):
        detail = ' · '.join(filter(None,[job.get('company'),job.get('location')]))
        rail.append(f'<a class="rail-job" href="{escape(job["url"])}" target="_blank" rel="noopener noreferrer">'
                    f'<strong>{escape(job["title"])}</strong><small>{escape(detail)}</small></a>')
    rail.append('</section>')

    # Use published pages only. The repository API may truncate large directories.
    articles = []
    for row in json.loads(Path('content/articles/index.json').read_text()):
        slug = row.get('slug','')
        if row.get('draft') or not row.get('title') or not re.fullmatch(r'[\w.-]+',slug):
            continue
        if not Path('articles',slug+'.html').is_file():
            continue
        original = row.get('source_type') == 'original'
        try:
            published = datetime.fromisoformat((row.get('date') or '').replace('Z', '+00:00'))
        except ValueError:
            continue
        if published.tzinfo is None:
            published = published.replace(tzinfo=timezone.utc)
        if not NOW - timedelta(days=7) < published <= NOW:
            continue
        articles.append(dict(title=row['title'], url='/articles/'+slug+'.html',
            description=row.get('summary') or '', publishedAt=published.isoformat(),
            source='The Mutapa Times' if original else row.get('author') or 'Wire',
            isCmsArticle=original, hasCmsPage=True, isLocal=False,
            featured=False))
    Path('data/home-articles.json').write_text(json.dumps(articles,ensure_ascii=False,separators=(',',':')))
    start, end = '<!-- home-rail -->', '<!-- /home-rail -->'
    page = ROOT.read_text()
    before, remainder = page.split(start,1)
    after = remainder.split(end,1)[1]
    ROOT.write_text(before+start+'\n'+'\n'.join(rail)+'\n'+end+after)


if __name__ == '__main__':
    build()
