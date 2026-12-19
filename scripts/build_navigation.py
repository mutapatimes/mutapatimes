"""Assemble public section pages and shared English navigation after archive trimming."""
from collections import defaultdict
from datetime import date
from html import escape as h, unescape
import json
import math
from pathlib import Path
import re
import urllib.request

ROOT = 'https://mutapatimes.com'
MOSI = 'https://mosimarket.com'
PRIMARY = [('News','/'),('Business','/business/'),('Markets','/markets'),('Economy','/economy'),
           ('Mining','/mining/'),('Property','/property'),('Originals','/originals')]
TOOLS = [('Companies','/companies/'),('Jobs','/jobs'),('Schools','/schools/'),('Cities','/cities/'),
         ('ZSE','/zse/'),('VFEX','/vfex/'),('Exchange rates','/fx'),('Authors','/authors/'),
         ('Diaspora','/diaspora/'),('Archive','/articles'),('Weather','/weather'),('Flights','/flights/'),
         ('Academy','/academy/'),('Moving to Zimbabwe','/moving-to-zimbabwe/'),('Sport','/sport')]
CATEGORIES = {'Business':'business','Tech':'technology','Policy':'policy','Sport':'sport-news',
              'Health':'health','Education':'education','Environment':'environment','Culture':'culture'}
BEATS = {'banking':('Banking',r'bank(s|ing)?|lenders?|cbz|rbz'),
         'agriculture':('Agriculture',r'agriculture|agricultural|farmers?|farming|tobacco|maize|wheat|cotton'),
         'energy':('Energy',r'energy|power supply|electricity|zesa|solar|eskom'),
         'tourism':('Tourism',r'tourism|tourists?|hotels?|hospitality|safari')}
GROUPS = {'/markets':[('ZSE','/zse/'),('VFEX','/vfex/'),('Companies','/companies/'),('Exchange rates','/fx')],
          '/property':[('For sale','/property?listing=sale'),('To rent','/property?listing=rent'),('Price trends','/property#propertyChart')],
          '/originals':[('Authors','/authors/'),('News archive','/articles')]}
PAGES = {}
ARTICLE_LINKS = defaultdict(list)
ARTICLE_PARENTS = {}
# The upstream Business bucket doubles as a catch-all. Require positive
# evidence before promoting a wire headline on the dedicated business desk.
BUSINESS = re.compile(r'\b(?:banks?|banking|lenders?|cbz|rbz|commodities|companies|company|corporate|invest\w*|financ\w*|funds?|markets?|inflation|econom\w*|trade|exports?|imports?|revenue|profit\w*|retail\w*|agriculture|farmers?|tariffs?|mining|mines?|lithium|currency|zse|vfex|jse|eskom|transnet|oil|interest rates?|shares|electricity|tax\w*|wages|manufactur\w*|tourism|insurance|dividend\w*|earnings|bonds?|business\w*|entrepreneurs?|stock\w*|merger|acquisition|ceo|ipo|rand|remittances)\b', re.I)
OFF_BEAT = re.compile(r'\b(?:cricket|football|soccer|trophy|tournament|hostages?|killed|murder|dies|funeral|trade tons|v England|match report|betting|lottery)\b',re.I)
EXCLUDE = re.compile(r'\b(?:rape|raping|raped|murder\w*|sexual assault|kidnap\w*|lotto|betting|advertorial)\b',re.I)


def api(path):
    try:
        req = urllib.request.Request(MOSI+'/api/v1/'+path, headers={'User-Agent':'MutapaTimes/1.0'})
        with urllib.request.urlopen(req,timeout=12) as res:
            data = json.load(res)
            if isinstance(data,dict):
                return data
    except (OSError,ValueError) as exc:
        print('Mosi Market unavailable:',path,exc)
    return {}


def link(label,url):
    return f'<a href="{h(url)}">{h(label)}</a>'


def links(entries):
    return ''.join(link(*item) for item in entries)


def crumbs(entries):
    return '<nav class="mt-path" aria-label="Breadcrumb">'+links(entries)+'</nav>'


def story_list(rows):
    result = []
    for row in rows[:30]:
        title = h(unescape(row['title']))
        credit = 'The Mutapa Times' if row.get('source_type')=='original' else row.get('author') or 'News desk'
        result.append(f'<article><a href="{row["url"]}"><h2>{title}</h2></a><p>{h(credit)} · {h(row["date"][:10])}</p></article>')
    return '<div class="desk-stories">'+''.join(result)+'</div>'


def page(url,title,description,body,parents=(),index=True):
    assert url not in PAGES and re.fullmatch(r'/[a-z0-9/-]+/',url)
    prefix = '/za' if url.startswith('/za/') else ''
    trail = [('South Africa' if prefix else 'Zimbabwe',prefix+'/'),*parents]
    content = f'<main class="desk">{crumbs(trail)}<h1>{h(title)}</h1>{body}</main>'
    PAGES[url] = (title,description,content,index)


def build_desks(prefix):
    rows = []
    for a in json.loads(Path('content'+prefix+'/articles/index.json').read_text()):
        slug = a.get('slug','')
        if a.get('draft') or not a.get('title') or not re.fullmatch(r'[\w.-]+',slug):
            continue
        path = Path(prefix.lstrip('/'),'articles',slug+'.html')
        if not path.is_file() or not a.get('date') or a['date'][:10]>date.today().isoformat():
            continue
        if EXCLUDE.search(a['title']):
            continue
        rows.append(dict(a,url='/'+str(path)))
    rows.sort(key=lambda a:a['date'],reverse=True)
    sub = []
    for key,(label,pattern) in BEATS.items():
        picks = [r for r in rows if not OFF_BEAT.search(r['title']) and re.search(r'\b(?:'+pattern+r')\b',r['title'],re.I)]
        if len(picks)<4:
            continue
        url = prefix+'/business/'+key+'/'
        sub.append((label,url))
        page(url,label,label+' coverage from The Mutapa Times',story_list(picks),[('Business',prefix+'/business/')])
    if not prefix:
        sub.insert(0,('Companies','/companies/'))
    sub.append(('Technology',prefix+'/technology/'))
    GROUPS[prefix+'/business/'] = sub
    for key,slug in CATEGORIES.items():
        title = 'Technology' if key=='Tech' else key
        url = prefix+'/'+slug+'/'
        picks = [r for r in rows if r.get('category')==key]
        if key=='Business':
            picks = [a for a in picks if a.get('source_type')=='original' or (BUSINESS.search(a['title']) and not OFF_BEAT.search(a['title']))]
        if not picks:
            continue
        for row in picks:
            ARTICLE_PARENTS[row['url']] = (title,url)
        if key=='Business':
            for row in rows:
                if row.get('category')=='Business':
                    ARTICLE_PARENTS.setdefault(row['url'],('Archive', prefix+'/articles'))
        section = story_list(picks)+link('Search the full archive →',prefix+'/articles')
        page(url,title,title+' news and analysis from The Mutapa Times',section)
    if not prefix:
        topics = []
        for key,label,pattern in [
            ('reserve-bank-of-zimbabwe','Reserve Bank of Zimbabwe',r'\b(?:RBZ|Reserve Bank of Zimbabwe)\b'),
            ('zig','Zimbabwe Gold (ZiG)',r'\b(?:ZiG|ZWG)\b'),
            ('lithium','Lithium',r'\blithium\b'),
            ('remittances','Remittances',r'\bremittances?\b')]:
            stories = [r for r in rows if re.search(pattern,r['title'],re.I)]
            if len(stories)>=4:
                url = '/topics/'+key+'/'
                topics.append((label,url))
                page(url,label,label+' reporting and analysis.',story_list(stories),[('Topics','/topics/')])
        if topics:
            page('/topics/','Topics','Follow reporting by subject.','<div class="desk-cities">'+links(topics)+'</div>')
            TOOLS.append(('Topics','/topics/'))
            GROUPS['/economy'] = topics
    city_links = []
    for p in sorted(Path(prefix.lstrip('/')).glob('*-news.html')):
        name = re.search('data-city-name="([^"]+)"',p.read_text())
        if name:
            city_links.append((name[1],prefix+'/'+p.stem))
    if city_links:
        page(prefix+'/cities/','Cities','Local news and weather by city','<div class="desk-cities">'+links(city_links)+'</div>')
    if not prefix:
        for row in rows:
            if row.get('source_type')=='original':
                ARTICLE_PARENTS[row['url']] = ('Originals','/originals')
    return rows


def safe_external(value):
    return bool(value and re.fullmatch(r'https?://[^\s"<>]+',value))


def number(value):
    return isinstance(value,(float,int)) and math.isfinite(value)


def quotes():
    results = {}
    for ex,unit in [('ZSE','ZWG c'),('VFEX','US$')]:
        snap = api('market/snapshot?exchange='+ex)
        if snap.get('price_unit')!=unit or snap.get('exchange')!=ex or not snap.get('as_of'):
            continue
        for row in snap.get('stocks') or []:
            if not isinstance(row,dict) or not row.get('ticker') or row.get('exchange')!=ex or not number(row.get('close')):
                continue
            price = row['close'] / (100 if ex=='ZSE' else 1)
            currency = 'ZWG' if ex=='ZSE' else 'USD'
            price = f'{currency} {price:,.4f}'
            change = row.get('change_pct')
            change = f'{change:+.2f}%' if number(change) else '—'
            results[row['ticker']] = (price,change,snap['as_of'],row.get('volume'))
    return results


def companies(rows):
    registry = json.loads(Path('data/mosi-directory.json').read_text())
    for record in api('company').get('companies') or []:
        if not isinstance(record,dict):
            continue
        profile = registry.get(record.get('ticker'))
        if profile and profile['exchange']==record.get('exchange'):
            for key in ('name','website','wp_industry','wp_founded','wp_products','wp_wikipedia_url'):
                if isinstance(record.get(key),str) and record[key]:
                    profile[key]=record[key]
    data = quotes()
    table = []
    source = link('Mosi Market',MOSI+'/markets/companies')
    for ticker,info in sorted(registry.items(),key=lambda item:item[1]['name']):
        name,ex = info['name'],info['exchange']
        url = '/companies/'+info['slug']+'/'
        short = re.sub(r' (Limited|PLC)$','',name)
        aliases = [short,*info['aliases']]
        matcher = re.compile(r'\b(?:'+'|'.join(map(re.escape,aliases))+r')\b',re.I)
        related = [a for a in rows if matcher.search(a['title'])]
        for a in related:
            ARTICLE_LINKS[a['url']].append((short,url))
        price,change,day,volume = data.get(ticker,('—','—','',None))
        detail = MOSI+'/markets/companies/'+ticker
        body = f'<p class="desk-symbol">{ex} · {h(ticker)}</p>'
        if day:
            terms = [('Close',price),('Daily change',change)]
            if number(volume):
                terms.append(('Shares traded',f'{volume:,.0f}'))
            body += '<dl class="desk-quote">'+''.join(f'<div><dt>{k}</dt><dd>{v}</dd></div>' for k,v in terms)+'</dl>'
        body += '<p class="desk-credit">Company information'+(' and closing prices for '+h(day) if day else '')+' from '+link('Mosi Market ↗',detail)+'</p>'
        facts = [(label,h(info[field])) for label,field in [('Industry','wp_industry'),('Founded','wp_founded'),('Products','wp_products')] if info.get(field)]
        if safe_external(info['website']):
            facts.append(('Website',link('Company website ↗',info['website'])))
        if safe_external(info['wp_wikipedia_url']):
            facts.append(('Background',link('Wikipedia ↗',info['wp_wikipedia_url'])))
        if facts:
            body += '<dl class="desk-facts">'+''.join(f'<div><dt>{k}</dt><dd>{v}</dd></div>' for k,v in facts)+'</dl>'
        if related:
            body += '<h2>In the news</h2>'+story_list(related[:10])
        body += link('Research '+ticker+' on Mosi Market ↗',detail)
        page(url,name,f'{name} ({ticker}) on the {ex}. Company information and coverage.',body,
             [('Markets','/markets'),('Companies','/companies/')],bool(related or len(facts)>=2))
        table.append(f'<tr data-market="{ex}"><td>{link(short,url)}<small>{ticker} · {ex}</small></td><td>{price}<small>{h(day)}</small></td><td>{change}</td></tr>')
    directory = f"""<p class="desk-credit">ZSE and VFEX company profiles and closing prices from {source} ↗</p>
    <form class="desk-filter" role="search"><input type="search" aria-label="Company or ticker" placeholder="Search companies or tickers">
    <select aria-label="Exchange"><option value="">Both exchanges</option><option>ZSE</option><option>VFEX</option></select></form>
    <p id="desk-count" aria-live="polite">{len(table)} companies</p>
    <table class="desk-table"><thead><tr><th>Company</th><th>Close</th><th>Change</th></tr></thead><tbody>{''.join(table)}</tbody></table>
    <script defer src="/js/company-search.js"></script>"""
    page('/companies/','Companies','Search ZSE and VFEX companies by name or ticker.',directory,[('Markets','/markets')])
    print('Mosi Market:',len(table),'profiles,',len(registry.keys() & data.keys()),'matched quotes')


def render(template,url,title,description,body,index):
    label = h(title)+' | The Mutapa Times'
    doc = re.sub(r'<main>.*?</main>',lambda _:body,template,count=1,flags=re.S)
    doc = re.sub(r'<title>.*?</title>',lambda _:'<title>'+label+'</title>',doc,count=1)
    doc = re.sub(r'<script type="application/ld\+json">.*?</script>|<link rel="alternate" hreflang=[^>]+>','',doc,flags=re.S)
    doc = re.sub(r'<script[^>]+src="[^"]*js/(articles|feature-story|series|stories|harare-hotels)\.js[^"]*"></script>','',doc)
    doc = re.sub(r'((?:src|href)=")(?=(?:js/|css/|img/|icon\.png|site\.webmanifest))',r'\1/',doc)
    doc = re.sub(r'<link rel="canonical"[^>]+>',f'<link rel="canonical" href="{ROOT+url}">',doc)
    values = {'description':h(description),'url':ROOT+url,'title':label,'robots':('index' if index else 'noindex')+', follow'}
    doc = re.sub(r'(<meta (?:name|property)="(?:og:|twitter:)?(title|url|description|robots)" content=")[^"]*',
                 lambda m:m[1]+values[m[2]],doc)
    assert body in doc and ROOT+url in doc
    dest = Path(url.strip('/'),'index.html')
    dest.parent.mkdir(parents=True,exist_ok=True)
    dest.write_text(doc)


def menus(prefix):
    primary = PRIMARY if not prefix else [('News','/za/'),('Business','/za/business/'),('Policy','/za/policy/'),
              ('Technology','/za/technology/'),('Cities','/za/cities/'),('FX','/za/fx'),('Weather','/za/weather')]
    more = [('Archive','/za/articles')] if prefix else TOOLS
    topics = [('Technology' if k=='Tech' else 'Sport news' if k=='Sport' else k,prefix+'/'+v+'/') for k,v in CATEGORIES.items()]
    available = lambda items: [(k,v) for k,v in items if not v.endswith('/') or v in PAGES or Path(v.strip('/'),'index.html').exists()]
    primary = available(primary)
    more = available(more)+[pair for pair in available(topics) if pair not in primary]
    extra = ('Zimbabwe','/') if prefix else ('South Africa','/za/')
    drawer = '<nav class="nav-drawer-main" aria-label="Sections">'+links(primary+more+[extra])+'</nav>'
    return primary,drawer


def decorate(path,menu):
    doc = path.read_text()
    if 'id="navDrawer"' not in doc or 'mt-primary' in doc:
        return
    raw = '/'+str(path)
    url = raw.removesuffix('index.html') if path.name=='index.html' else raw.removesuffix('.html')
    prefix = '/za' if raw.startswith('/za/') else ''
    primary,drawer = menu[prefix]
    parent = ARTICLE_PARENTS.get(raw)
    active = parent[1] if parent else url
    if '/companies/' in url or url.startswith(('/zse/','/vfex/')):
        active = '/markets'
    elif '/business/' in url:
        active = prefix+'/business/'
    elif url.startswith('/mining/'):
        active = '/mining/'
    if not any(v==active for _,v in primary):
        active = ''
    items = ''.join(f'<a href="{v}"'+(' aria-current="page"' if active==v else '')+'>'+k+'</a>' for k,v in primary)
    nav = f'''<nav class="mt-primary" id="mainNav" aria-label="Main sections">{items}
      <button type="button" data-open-drawer aria-controls="navDrawer" aria-expanded="false">More ▾</button>
      <a href="{prefix}/articles#articles-search">Search</a></nav>'''
    group = GROUPS.get(url) or (GROUPS.get(active) if not parent else None)
    if group and url != active and '/companies/' in url:
        group = None
    if group:
        nav += '<nav class="mt-secondary" aria-label="In this section">'+links(group)+'</nav>'
    if 'id="mainNav"' in doc:
        doc = re.sub(r'<nav\b[^>]*id="mainNav"[^>]*>.*?</nav>',lambda _:nav,doc,count=1,flags=re.S)
    elif 'class="section-brand"' in doc:
        doc = re.sub(r'<a [^>]+class="section-brand".*?</a>',lambda m:m[0]+nav,doc,count=1)
    elif '<main>' in doc:
        doc = doc.replace('<main>', '<main>'+nav,1)
    doc = re.sub(r'<nav class="nav-drawer-main"[^>]*>.*?</nav>',lambda _:drawer,doc,count=1,flags=re.S)

    doc = re.sub(r'<span class="nav-drawer-section">Directories</span>\s*<nav class="nav-drawer-info" aria-label="Directories">.*?</nav>','',doc,flags=re.S)
    if prefix:
        doc = doc.replace('href="/" class="title-link"','href="/za/" class="title-link"')
        doc = doc.replace('action="/articles"','action="/za/articles"')
    if parent:
        trail = [('South Africa' if prefix else 'Zimbabwe',prefix+'/'),parent]+ARTICLE_LINKS[raw]
        if 'class="article-body article-body-longform"' in doc:
            doc = doc.replace('<div class="article-body article-body-longform">','<div class="article-body article-body-longform">'+crumbs(trail),1)
            trail = []
        doc = re.sub(r'<nav class="article-breadcrumb"[^>]*>.*?</nav>',lambda _:crumbs(trail) if trail else "",doc,count=1,flags=re.S)
    if path.stem.endswith('-news') and 'class="city-page"' in doc:
        doc = doc.replace('<header class="section-heading">',crumbs([('Cities',prefix+'/cities/')])+'<header class="section-heading">',1)
    doc = re.sub(r'((?:src|href)="[^"]*?/js/(?:nav|property-listings|articles)\.js|src="js/(?:nav|property-listings|articles)\.js)(?:\?v=[\w-]+)?"',r'\1?v=desk1"',doc)
    if path.name=='index.html' and url in ('/','/za/'):
        doc = doc.replace('<h2 class="feed-label">','<h2 class="feed-label" id="latest">',1)
    doc = doc.replace('</head>', '<link rel="stylesheet" href="/css/navigation.css?v=1">\n</head>',1)
    path.write_text(doc)


def publish():
    archive = {p:Path(p.strip('/'),'articles.html').read_text() for p in ('','/za')}
    companies(build_desks(''))
    build_desks('/za')
    for url,parts in PAGES.items():
        render(archive['/za' if url.startswith('/za/') else ''],url,*parts)
    for prefix in ('','/za'):
        sitemap = Path(prefix.strip('/'),'sitemap.xml')
        xml = sitemap.read_text()
        additions = [f'  <url><loc>{ROOT+url}</loc></url>\n' for url,parts in PAGES.items()
                     if parts[-1] and url.startswith('/za/')==bool(prefix) and ROOT+url+'<' not in xml]
        assert '</urlset>' in xml
        sitemap.write_text(xml.replace('</urlset>',''.join(additions)+'</urlset>'))
    menu = {p:menus(p) for p in ('','/za')}
    folders = ['','za','articles','za/articles','authors','mining','schools','zse','vfex','diaspora',
               'fx','flights','airports','sport','moving-to-zimbabwe','cooking','news','za/news']
    for folder in folders:
        for path in Path(folder).glob('*.html'):
            decorate(path,menu)
    for url in PAGES:
        path = Path(url.strip('/'),'index.html')
        decorate(path,menu)
        output = path.read_text()
        if 'mt-primary' not in output or f'rel="canonical" href="{ROOT+url}"' not in output:
            raise ValueError('Invalid section: '+url)
        for href in re.findall(r'href="(/[^"#?]*)',PAGES[url][2]):
            target = Path(href.strip('/'))
            if href.endswith('/'):
                target = target/'index.html'
            elif not target.suffix:
                target = target.with_suffix('.html')
            if not target.is_file():
                raise ValueError(f'Missing destination {href} on {url}')
    print('Built',len(PAGES),'section and company pages')


if __name__=='__main__':
    publish()
