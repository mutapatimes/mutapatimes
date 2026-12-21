"""Apply section design after all generated HTML has been assembled."""
from pathlib import Path
import re
from html import escape

HEADINGS = {
    'jobs': ('Jobs', 'Vacancies across Zimbabwe and internships at The Mutapa Times.'),
    'property': ('Property', 'Homes above US$300,000 and monthly rentals in Zimbabwe. Regional price data covers 2015–2025.'),
    'originals': ('Originals', 'Reporting, investigations and opinion by The Mutapa Times.'),
    'articles': ('News archive', 'Reporting, analysis and dispatches from our news partners.'),
    'economy': ('Zimbabwe’s economy', 'Trade, remittances, production and financial markets.'),
    'markets': ('African markets', 'Closing prices and daily changes across African exchanges.'),
    'fx': ('Money transfers', 'Compare fees, exchange rates and the amount your recipient gets.'),
    'mining': ('Mining', 'Zimbabwe’s mines by commodity, operator and location.'),
    'schools': ('Schools', 'Independent schools in Zimbabwe’s Association of Trust Schools.'),
}


def stamp(page):
    page = re.sub(r'(css/front\.css)(?:\?v=[\w-]+)?"',r'\1?v=rail4"',page)
    page = re.sub(r'(js/config\.js)(?:\?v=[\w-]+)?"',r'\1?v=weather5"',page)
    return re.sub(r'((?:css/main\.css|js/(?:nav|sponsors|shopify-ads)\.js))(?:\?v=[\w-]+)?"',r'\1?v=sections3"',page)


def section(path):
    page = path.read_text()
    if '/css/sections.css' in page:
        return
    za = path.parts[0]=='za'
    region = 'South Africa' if za else 'Zimbabwe'
    key = path.stem
    directory = path.parent.name in ('schools','mining')
    if directory:
        key = path.parent.name
        page = page.replace('<main>', f'<main><a href="/" class="section-brand">The Mutapa Times</a>', 1)
    city = re.search(r'data-city-name="([^"]+)"',page)
    if city:
        key = 'city'
        name = city[1]
        page = re.sub(r'(<div class="city-weather-label">).*?(</div>)',rf'\g<1>{name} weather\2',page)
        info = re.search(r'<section class="city-context">.*?</section>',page,re.S)
        if info and '<aside class="city-related"' in page:
            page = page.replace(info[0],'').replace('<aside class="city-related"', info[0]+'\n<aside class="city-related"',1)
        page = page.replace(f'Latest {name} headlines','Latest news')
        page = page.replace('Other South Africa cities','Other South African cities')
    heading = re.search(r'<header class="(page-hero|markets-hero|mn-section-header|sd-section-header)">(.*?)</header>', page,re.S)
    if heading:
        title,deck = (name,'') if city else HEADINGS[key]
        if key=='fx':
            title = 'Money transfers to '+region
        if key=='articles' and za:
            deck = 'South African reporting and analysis from our news partners.'
        actions = re.search(r'<div class="page-hero-(actions|stats)".*',heading[2],re.S)
        extra = actions[0] if actions else ''
        intro = f'<p>{escape(deck)}</p>' if deck else ''
        head = f'<header class="section-heading"><div><h1>{escape(title)}</h1>{intro}</div>{extra}</header>'
        if key=='mining':
            page = re.sub(r'<figure class="mn-hub-img">.*?</figure>','',page,flags=re.S)
            head = head.replace('</header>','<img src="/img/mining/_hero.jpg" alt=""></header>')
        page = page.replace(heading[0],head,1)
    if key=='mining':
        page = page.replace("co.indexOf(q) !== -1;", "co.indexOf(q) !== -1 || c.textContent.toLowerCase().includes(q);")
    if key=='economy':
        for old, new in [
            ('Where the money lives','GDP by industry'), ('The diaspora dividend','Remittances'),
            ('Mining vs Agriculture','Mining and agriculture'), ('Services rising','The share of services in GDP'),
            ('The missing money','External balance')]:
            page = page.replace('>'+old+'</h2>', '>'+new+'</h2>')
        page = re.sub(r'<p class="econ-chapter-no">.*?</p>', '', page)
    if '<div id="stories-rail"' in page and '</main>' in page:
        page = re.sub(r'<div id="stories-rail"[^>]*></div>', '', page)
        page = page.replace('</main>', '<details class="section-stories"><summary>Browse visual stories</summary><div id="stories-rail"></div></details></main>',1)
    if key=='property':
        page = page.replace('Latest Houses for Sale','Property listings').replace('<div class="prop-listings-grid"', '''<div class="listing-tabs" role="group" aria-label="Listing type">
        <button type="button" data-list="listings" aria-pressed="true">For sale</button>
        <button type="button" data-list="rentals" aria-pressed="false">To rent</button>
      </div>
      <div class="prop-listings-grid"''')
    if key=='originals':
        page = page.replace('Search articles...', 'Search Originals')
    page = stamp(page)
    page = re.sub(r'(js/(?:articles|property-listings|jobs|city)\.js)(?:\?v=[\w-]+)?"',r'\1?v=sections3"',page)
    page = page.replace('</head>','<link rel="stylesheet" href="/css/sections.css?v=2">\n</head>',1)
    page = re.sub(r'<body\b',f'<body data-section="{key}"',page,count=1)
    path.write_text(page)


if __name__ == '__main__':
    for homepage in (Path('index.html'), Path('za/index.html')):
        if homepage.is_file():
            homepage.write_text(stamp(homepage.read_text()))
    paths = [Path(k+'.html') for k in (*HEADINGS,'sport','za/articles','za/fx')]
    for root in (Path('.'),Path('za')):
        paths.extend(root.glob('*-news.html'))
    for folder in ('schools','mining'):
        paths.extend(Path(folder).glob('*.html'))
    for path in paths:
        if path.is_file():
            section(path)
