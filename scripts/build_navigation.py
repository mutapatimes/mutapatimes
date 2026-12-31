"""Assemble public section pages and shared English navigation after archive trimming."""
from collections import defaultdict
from datetime import date
from functools import lru_cache
from html import escape as h, unescape
import json
import math
import os
from pathlib import Path
import re
import urllib.request
import services
import market_views

ROOT = 'https://mutapatimes.com'
MOSI = 'https://mosimarket.com'
# Every section in this bar opens on news that changes daily. Directories live in the drawer.
PRIMARY = [('Originals','/originals'),('News','/news/'),('Business','/business/'),('Markets','/markets'),('Sport','/sport'),
           ('Embassy news','/topics/embassies/'),('Economy','/economy'),('Mining','/mining/'),('Property','/property')]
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
ARTICLE_TITLES = {}
LINK_COMPANIES = None


def breadcrumb_schema(entries):
    listing = [{'@type':'ListItem','position':i,'name':unescape(label),'item':ROOT+url}
               for i,(label,url) in enumerate(entries,1)]
    data = {'@context':'https://schema.org','@type':'BreadcrumbList','itemListElement':listing}
    return '<script type="application/ld+json">'+json.dumps(data).replace('<',r'\u003c')+'</script>'


def replace_trail(doc,entries):
    schema = breadcrumb_schema(entries)
    def keep_other(match):
        try:
            data = json.loads(match[1])
        except ValueError:
            return match[0]
        if isinstance(data,dict) and data.get('@type')=='BreadcrumbList':
            return ''
        return match[0]
    doc = re.sub(r'<script type="application/ld\+json">(.*?)</script>',keep_other,doc,flags=re.S)
    return doc.replace('</head>',schema+'\n</head>',1)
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
            if isinstance(data,dict) or (path.startswith("corporate-actions?") and isinstance(data,list)):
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


def story_list(rows, photos=False, desk=None):
    """Section lists in the Originals layout: label, headline, summary, credit and date, photo on the right."""
    result = []
    for row in rows[:30]:
        title = unescape(row['title']).strip()
        credit = row.get('author') or ('The Mutapa Times' if row.get('source_type')=='original' else 'News desk')
        image = row.get('image') or ''
        picture = (f'<img class="archive-photo" loading="lazy" referrerpolicy="no-referrer" src="{h(image)}" alt="" onerror="this.remove()">'
                   if re.match(r'(https://|/img/)', image) else '')
        label = ' · '.join(x for x in (row.get('format'), {'Tech':'Technology'}.get(row.get('category'),row.get('category'))) if x and x!=desk)
        summary = re.sub(r'\s+',' ',unescape(row.get('summary') or '')).strip()
        if summary.lower().startswith(title.lower()[:40]) or summary==row.get('author'):
            summary = ''
        if len(summary)>190:
            summary = summary[:190].rsplit(' ',1)[0].rstrip(',;:')+'…'
        try:
            when = date.fromisoformat(row['date'][:10]).strftime('%B %-d, %Y')
        except ValueError:
            when = row['date'][:10]
        contact = f'<a class="mission-link" href="{h(row["mission"])}">Mission contacts</a>' if row.get('mission') else ''
        result.append(
            f'<article class="article-card article-card--text">{picture}<div class="article-card-body">'
            + (f'<span class="article-card-category">{h(label)}</span>' if label else '')
            + f'<h3 class="article-card-title"><a href="{h(row["url"])}">{h(title)}</a></h3>'
            + (f'<p class="article-card-summary">{h(summary)}</p>' if summary else '')
            + f'<div class="article-card-meta"><span>{h(credit)}</span><span>{when}</span>{contact}</div></div></article>')
    return '<div class="desk-index">'+''.join(result)+'</div>'


def page(url,title,description,body,parents=(),index=True):
    assert url not in PAGES and re.fullmatch(r'/[a-z0-9/-]+/',url)
    prefix = '/za' if url.startswith('/za/') else ''
    trail = [('South Africa' if prefix else 'Zimbabwe',prefix+'/'),*parents]
    content = f'<main class="desk">{crumbs(trail)}<h1>{h(title)}</h1>{body}</main>'
    content += breadcrumb_schema(trail+[(title,url)])
    PAGES[url] = (title,description,content,index)


def mission_directory(stories):
    """Connect publisher collections to stable directory anchors."""
    from urllib.parse import quote_plus

    missions = json.loads(Path('data/missions.json').read_text())
    grouped = defaultdict(list)
    keys = {m['id'] for m in missions}
    assert len(keys) == len(missions)
    for story in stories:
        key = story['collection'].removesuffix('-zimbabwe')
        if key not in keys:
            continue
        grouped[key].append(story)
        story['mission'] = '/embassies/#'+key
        if story['url'].startswith('/articles/'):
            ARTICLE_LINKS[story['url']].append(('Mission contacts', story['mission']))

    cards = []
    aliases = {'uk':'Britain British UK London', 'us':'America USA US American',
               'eu':'EU delegation Brussels', 'uae':'UAE Emirates', 'drc':'DR Congo Kinshasa',
               'turkey':'Turkey', 'south-korea':'Republic of Korea', 'netherlands':'Dutch'}
    for m in missions:
        key = m['id']
        name = h(m['name'])
        address = m['address']
        contacts = []
        if m.get('website'):
            contacts.append(f'<a href="{h(m["website"])}">Official website</a>')
        if address:
            query = quote_plus(address+', Harare, Zimbabwe')
            contacts.append(f'<a href="https://www.google.com/maps/search/?api=1&amp;query={query}">Map</a>')
        if m.get('phone'):
            contacts.append(f'<a href="tel:{m["phone"].replace(" ","")}">{h(m["phone"])}</a>')
        if m.get('email'):
            contacts.append(f'<a href="mailto:{h(m["email"])}">{h(m["email"])}</a>')
        items = grouped[key]
        coverage = ''
        if items:
            headlines = ''.join(f'<li><a href="{h(r["url"])}">{h(r["title"])}</a> <time>{h(r["date"][:10])}</time></li>'
                                for r in items[:2])
            coverage = (f'<div class="mission-reports"><h3>Latest coverage</h3><ul>{headlines}</ul>'
                        f'<a href="/topics/embassies/?mission={key}">All coverage ({len(items)})</a></div>')
        kind = 'Delegation' if key == 'eu' else 'Embassy'
        place = h(address)+', Harare' if address else 'Harare'
        note = f'<small>{h(m["note"])}</small>' if m.get('note') else ''
        cards.append(f'<article id="{key}" data-alias="{aliases.get(key,"")}" data-news="{len(items)}">'
                     f'<h2><a href="#{key}">{name}</a></h2><p>{kind} · {place}</p>'
                     f'<div class="mission-contact">{"".join(contacts)}</div>{note}{coverage}</article>')
    body = f"""<p>Embassies and delegations in Harare. Confirm the address and appointment requirements with the mission before you travel.</p>
    <div class="mission-tools" hidden>
      <label>Find a mission <input id="mission-query" type="search" placeholder="Country, abbreviation or suburb"></label>
      <label><input type="checkbox" id="mission-news"> With coverage</label>
      <button type="button" id="mission-reset">Clear filters</button>
      <span id="mission-count" role="status"></span>
    </div>
    <p><a href="/topics/embassies/">Read embassy news</a></p>
    <div class="mission-list">{''.join(cards)}</div>
    <p class="desk-credit">Sources include individual missions and the <a href="https://www.zimfa.gov.zw/index.php/contact/foreign-embassies-in-zimbabwe">Ministry of Foreign Affairs and International Trade</a>. Compiled in December 2026.</p>
    <script defer src="/js/missions.js?v=index1"></script>"""
    page('/embassies/', 'Embassies in Zimbabwe', 'Find Harare embassy addresses, contact details and diplomatic coverage.',
         body, [('Directories','/directories/')])
    choices = ''.join(f'<option value="{m["id"]}">{h(m["name"])}</option>' for m in missions if grouped[m['id']])
    return f"""<div class="mission-news-tools"><a href="/embassies/">Embassy directory</a>
        <label hidden>Coverage by mission <select id="mission-filter"><option value="">All missions</option>{choices}</select></label>
        </div><script defer src="/js/missions.js?v=index1"></script>"""


def build_desks(prefix):
    rows = []
    index_path = Path('content'+prefix+'/articles/index.json')
    published = []
    for a in json.loads(index_path.read_text()):
        slug = a.get('slug','')
        if a.get('draft') or not a.get('title') or not re.fullmatch(r'[\w.-]+',slug):
            continue
        path = Path(prefix.lstrip('/'),'articles',slug+'.html')
        external = a.get('outbound') and a.get('source_type') == 'wire'
        if (not external and not path.is_file()) or not a.get('date') or a['date'][:10]>date.today().isoformat():
            continue
        if external:
            if not re.fullmatch(r'https?://[^\s<>"]+', a['url']) or a['url'] != a['source_url']:
                continue
        elif a['url']!='/'+str(path):
            raise ValueError('Unexpected article destination '+slug)
        for k in ('card_image','image'):
            v = a.get(k) or ''
            if v.startswith('/') and not v.startswith('//') and not Path(v.split('?')[0].lstrip('/')).is_file():
                a[k] = ''
        published.append(a)
        ARTICLE_TITLES[a['url']] = a['title']
        if a.get('source_type')!='original' and EXCLUDE.search(a['title']):
            continue
        rows.append(a)
    index_path.write_text(json.dumps(published,ensure_ascii=False,separators=(',',':')))
    if not prefix:
        reviewed = {a.get('source_url') for a in rows}
        rows.extend(a for a in json.loads(Path('data/embassies.json').read_text())
                    if a['url'] not in reviewed and not EXCLUDE.search(a['title']))
        rows.sort(key=lambda a:a['date'], reverse=True)
    for a in rows:
        ARTICLE_PARENTS[a['url']] = ('News',prefix+'/news/')
    page(prefix+'/news/','Latest news','Latest headlines and analysis from The Mutapa Times.',
         story_list(rows)+link('Search the archive',prefix+'/articles'))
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
        section = story_list(picks,desk=title)+link('Search the full archive',prefix+'/articles')
        page(url,title,title+' news and analysis from The Mutapa Times',section)
    if not prefix:
        topics = [('People','/people/'),('Series','/series/'),('Embassy news','/topics/embassies/')]
        diplomatic = [a for a in rows if a.get('embassy') or a.get('collection') in
                      ('france-zimbabwe','switzerland-zimbabwe')]
        photos = json.loads(Path('data/embassy-images.json').read_text())
        for r in diplomatic:
            r['image'] = r.get('image') or photos.get(r.get('source_url') or r['url'], '')
        tools = mission_directory(diplomatic)
        page('/topics/embassies/', 'Embassy news',
             'Zimbabwe news from France, Switzerland, China, the EU, the UK and the US.',
             tools+''.join(story_list(diplomatic[i:i+30], photos=True) for i in range(0,len(diplomatic),30)),
             [('Topics','/topics/')])
        for collection, country, source, credit, subjects in [
            ('france-zimbabwe', 'France', 'https://zw.diplomatie.gouv.fr/en/actualites',
             'Photographs on local briefs courtesy of the embassy.', 'trade, investment, agriculture, education and cooperation'),
            ('switzerland-zimbabwe', 'Switzerland', 'https://www.schweiz-simbabwe.eda.admin.ch/en/overview/news',
             'Follow the links for the original reports and photographs.',
             'trade, agriculture, health, education and culture'),
        ]:
            embassy = [r for r in rows if r.get('collection') == collection]
            if not embassy:
                continue
            url = f'/topics/{collection}/'
            title = country+' and Zimbabwe'
            topics.append((title,url))
            GROUPS['/business/'].append((title,url))
            cards = []
            for row in embassy:
                ARTICLE_PARENTS[row['url']] = (title,url)
                picture = f'<img loading="lazy" referrerpolicy="no-referrer" onerror="this.remove()" width="1200" height="675" src="{h(row["image"])}" alt="">' if row.get('image') else ''
                cards.append(f'<article><a href="{h(row["url"])}">'
                             f'{picture}'
                             f'<h2>{h(row["title"])}</h2></a>'
                             f'<p>{h(row.get("summary", ""))}</p>'
                             f'<small>{h(row["category"])} · {row["date"][:10]}</small></article>')
            note = (f'<p>Briefs on Zimbabwe from the <a href="{source}">Embassy of {country} in Harare</a>. '
                    f'Dates refer to the original reports. {credit}</p>')
            page(url,title,f'{country}–Zimbabwe {subjects}.',
                 note+link('Mission contacts',embassy[0]['mission'])+'<div class="embassy-briefs">'+''.join(cards)+'</div>',[('Topics','/topics/')])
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
            GROUPS['/economy'] = [t for t in topics if not t[1].startswith(('/topics/embassies/','/topics/france','/topics/switzerland'))] or topics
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
    return [r for r in rows if not r.get('embassy')]


def safe_external(value):
    return bool(value and re.fullmatch(r'https?://[^\s"<>]+',value))


def number(value):
    return isinstance(value,(float,int)) and math.isfinite(value)


def quotes(history):
    results = {}
    for ex,unit in [('ZSE','ZWG c'),('VFEX','US$')]:
        snap = api('market/snapshot?exchange='+ex)
        services.update_closes(history,ex,snap)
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
    global LINK_COMPANIES
    LINK_COMPANIES = services.article_linker(registry)
    extra = services.Services(registry,rows,api,page)
    data = quotes(extra.history)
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
        body += '<p class="desk-credit">Company information'+(' and closing prices for '+h(day) if day else '')+' from '+link('Mosi Market',detail)+'</p>'
        facts = [(label,h(info[field])) for label,field in [('Industry','wp_industry'),('Founded','wp_founded'),('Products','wp_products')] if info.get(field)]
        if safe_external(info['website']):
            facts.append(('Website',link('Company website',info['website'])))
        if safe_external(info['wp_wikipedia_url']):
            facts.append(('Background',link('Wikipedia',info['wp_wikipedia_url'])))
        if facts:
            body += '<dl class="desk-facts">'+''.join(f'<div><dt>{k}</dt><dd>{v}</dd></div>' for k,v in facts)+'</dl>'
        body += extra.profile(ticker,info,price,change,day,volume)
        if related:
            body += '<h2>In the news</h2>'+story_list(related[:10])
        body += (f'<a href="{h(detail)}">Research {h(ticker)} on Mosi Market'
                 '<svg aria-hidden="true" width=".75em" height=".75em" viewBox="0 0 12 12" fill="none" '
                 'stroke="currentColor" stroke-width="1.25" style="margin-left:.25em">'
                 '<path d="M2 10 10 2M2 2h8v8"/></svg></a>')
        page(url,name,f'{name} ({ticker}) on the {ex}. Company information and coverage.',body,
             [('Markets','/markets'),('Companies','/companies/')],bool(related or len(facts)>=2))
        table.append(f'<tr data-market="{ex}"><td>{link(short,url)}<small>{ticker} · {ex}</small></td><td>{price}<small>{h(day)}</small></td><td>{change}</td></tr>')
    directory = f"""<p class="desk-credit">ZSE and VFEX company profiles and closing prices from {source}</p>
    {extra.comparison()}
    <form class="desk-filter" role="search"><input type="search" aria-label="Company or ticker" placeholder="Search companies or tickers">
    <select aria-label="Exchange"><option value="">Both exchanges</option><option>ZSE</option><option>VFEX</option></select></form>
    <p id="desk-count" aria-live="polite">{len(table)} companies</p>
    <table class="desk-table"><thead><tr><th>Company</th><th>Close</th><th>Change</th></tr></thead><tbody>{''.join(table)}</tbody></table>
    <script defer src="/js/company-search.js"></script>"""
    page('/companies/','Companies','Search ZSE and VFEX companies by name or ticker.',directory,[('Markets','/markets')])
    print('Mosi Market:',len(table),'profiles,',len(registry.keys() & data.keys()),'matched quotes')


def render(template,url,title,description,body,index):
    label = h(title)+' | The Mutapa Times'
    doc = template
    doc = re.sub(r'<title>.*?</title>',lambda _:'<title>'+label+'</title>',doc,count=1)
    doc = re.sub(r'<script type="application/ld\+json">.*?</script>|<link rel="alternate" hreflang=[^>]+>','',doc,flags=re.S)
    doc = re.sub(r'<main>.*?</main>',lambda _:body,doc,count=1,flags=re.S)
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


FINANCE = [('Markets','/markets'),('Companies','/companies/'),('ZSE','/zse/'),('VFEX','/vfex/'),
           ('Currencies','/fx'),('Commodities','/markets#commodities'),('Dividends','/dividends/'),('Indicators','/indicators/'),('Economy','/economy')]
DIRECTORIES = [('Property','/property','Homes for sale and rent, with regional price trends.'),
               ('Jobs','/jobs','Search vacancies by role, location and contract type.'),
               ('Schools','/schools/','Find independent schools by town, age group and boarding options.'),
               ('Embassies','/embassies/','Diplomatic missions in Harare, contact details and embassy news.'),
               ('Mines','/mining/','Find mines by operator, location or commodity.'),
               ('Cities','/cities/','Local headlines, weather and city guides.'),
               ('Flights','/flights/','Flight routes and airport information.')]
DIRECTORY_LINKS = [(name,url) for name,url,_ in DIRECTORIES]
GROUPS['/markets'] = FINANCE[1:]
GROUPS['/directories/'] = DIRECTORY_LINKS


def editorial_indexes(by_slug):
    # Use credited reporting and the same ordered manifest as the article rail.
    crosslinks = '<div class="desk-cities">'+links([
        ('Topics','/topics/'), ('Originals','/originals'), ('Authors','/authors/')])+'</div>'
    series = []
    people = []
    for path in sorted(Path('data').glob('series-*.json')):
        manifest = json.loads(path.read_text())
        items = sorted(manifest.get('articles', []), key=lambda item:item.get('order',0))
        stories = [by_slug[i['slug']] for i in items if i.get('slug') in by_slug]
        if not stories:
            continue
        series.append('<h2>'+h(manifest['name'])+'</h2><p>'+h(manifest['tagline'])+'</p>'+story_list(stories))
        for row in stories:
            ARTICLE_LINKS[row['url']].append(('Series','/series/'))
    subjects_by_name = {
        'Eva Raath':'eva-raath', 'Felix Shumba':'felix-shumba',
        'Franklyn Dzingai':'franklyn-dzingai', 'Gideon Gomo':'gideon-gomo',
        'Pardon Mapondera':'pardon-mapondera', 'Shumba Maasai':'shumba-maasai',
        'Grace Wales Bonner':'wales-bonner', 'Dr Rumbi':'meet-dr-rumbi',
    }
    for name, stem in sorted(subjects_by_name.items()):
        matches = [r for slug,r in by_slug.items() if stem in slug]
        if matches:
            people.append('<h2>'+h(name)+'</h2>'+story_list(matches))
            for row in matches:
                ARTICLE_LINKS[row['url']].append(('People','/people/'))
    page('/people/','People','Profiles and interviews from The Mutapa Times.',
         crosslinks+link('Browse series','/series/')+''.join(people))
    page('/series/','Series','Reporting from The Mutapa Times in reading order.',
         crosslinks+link('Browse people','/people/')+''.join(series))


def publish_products(rows):
    body = '<div class="directory-index">'+''.join(
        f'<a href="{url}"><h2>{name}</h2><p>{description}</p></a>'
        for name,url,description in DIRECTORIES)+'</div>'
    page('/directories/','Directories','Zimbabwe property, jobs, schools, mines and local information.',body)
    originals = [row for row in rows if row.get('source_type')=='original']
    Path('content/articles/originals.json').write_text(json.dumps(originals,ensure_ascii=False,separators=(',',':')))
    # Featured placement is independent of chronological archive order.
    by_slug = {a['slug']:a for a in originals}
    editorial_indexes(by_slug)
    featured = json.loads(Path('data/feature-story.json').read_text())
    picks = ['2026-12-24-mwana-group-withdraws-zeex-listing',featured['slug']]
    features = []
    for slug in dict.fromkeys(picks):
        if slug not in by_slug:
            continue
        row = by_slug[slug]
        image = row.get('image') or ''
        photo = f'<img src="{h(image)}" alt="">' if image.startswith('/img/') else ''
        credit = 'Advertisement' if row.get('format')=='Advertisement' else ('In partnership with '+row['partner'] if row.get('partner') else row['format'])
        features.append(f'<a href="{h(row["url"])}">{photo}<h2>{h(row["title"])}</h2><small>{h(credit)}</small></a>')
    path = Path('originals.html')
    doc = path.read_text()
    cats = sorted({a['category'] for a in originals if a.get('category')})
    chips = '<button class="articles-chip active" data-cat="all">All</button>'+''.join(
        f'<button class="articles-chip" data-cat="{h(k)}">{h(k)}</button>' for k in cats)
    doc = re.sub(r'(<div class="articles-category-chips"[^>]*>).*?</div>',lambda m:m[1]+chips+'</div>',doc,flags=re.S)
    formats = sorted({a['format'] for a in originals})
    options = ''.join(f'<option>{h(k)}</option>' for k in formats)
    doc = doc.replace('<select id="articles-sort"',f'<select id="original-format" class="articles-sort" aria-label="Reporting format"><option value="">All formats</option>{options}</select><select id="articles-sort"')
    doc = doc.replace('<div class="articles-toolbar">','<section class="original-picks" aria-label="Featured Originals">'+''.join(features)+'</section><div class="articles-toolbar">')
    # Plain links remain usable by readers without JS and by crawlers.
    doc = re.sub(r'(<div id="articles-list" data-source="original">).*?</div>',
                 lambda m:m[1]+'<ul class="original-index">'+''.join('<li>'+link(a['title'],a['url'])+'</li>' for a in originals)+'</ul></div>',doc,flags=re.S)
    path.write_text(doc)


# Section fronts lead with their own reporting; data and directories follow.
DESK_LEADS = [
    ('economy.html','Latest news','<!-- Economy news -->',
     r'econom\w*|inflation|gdp|budget|treasury|ministry of finance|rbz|reserve bank|zig|zwg|currency|exchange rates?|imf|world bank|debt|monetary|fiscal|remittances?|exports?|imports?|trade (?:deficit|balance|surplus)|interest rates?|mthuli|foreign direct investment|fdi'),
    ('mining/index.html','Mining news','<div class="mn-stats" role="list">',
     r'mining|mines?|miners?|gold (?:mines?|mining|miners?|output|production|deliveries|prices?|sales)|fidelity gold|lithium|platinum (?:mines?|mining|miners?|output|production|group metals|prices?)|pgms?|diamonds?|chrome|coal|nickel|zimplats|mimosa|caledonia|bikita|arcadia|unki|minerals?|smelt\w*|bindura|hwange colliery|sabi star'),
    ('property.html','Property news','<div class="prop-highlights" id="highlightCards"></div>',
     r'real estate|housing|mortgages?|landlords?|tenants?|rentals?|rents|property|properties|reits?|residential stands|land (?:use|tenure|titles?|developers?)|property developers?|shelter afrique|malls?|office space'),
    ('fx.html','Currency news','<div class="fx-send-section">',
     r'zig|zwg|zimbabwe gold|exchange rates?|currency|currencies|forex|rbz|reserve bank|remittances?|de-?dollari\w*|us dollar|interbank|parallel market|monetary policy'),
    ('schools/index.html','Education news','<div class="sd-quickfacts" role="list">',
     r'schools?|universit\w*|students?|exams?|zimsec|teachers?|learners?|education|colleges?|graduat\w*|scholarships?|tuition|pupils?|lecturers?|curriculum'),
]
DESK_OFF = re.compile(r'\b(?:killed|kills?|murder\w*|beaten|death|dead|dies|stabb\w*|arrest\w*|assault\w*|rape\w*|accident|crash|court|jailed|sentenced|fc|stars|striker|midfielder|left-back|psl|coach|guide|tips|contractors?|scam\w*|fraud\w*|fires?|floods?)\b',re.I)
LOW_SOURCES = {'My Zimbabwe News'}
HYPE = re.compile(r'\b(?:SHOCKING|BREAKING|WATCH|UPDATE|JUST IN|VIDEO|PICS|LOOK)\b')


def desk_lead(label,rows):
    def when(row):
        day = date.fromisoformat(row['date'][:10])
        return f'{day.day} {day:%b %Y}'
    def credit(row):
        return 'The Mutapa Times' if row.get('source_type')=='original' else row.get('author') or 'News desk'
    top, rest = rows[0], rows[1:]
    image = top.get('image') or ''
    picture = (f'<a href="{h(top["url"])}" class="desk-lead-photo" tabindex="-1" aria-hidden="true"><img src="{h(image)}" alt="" '
               f'loading="eager" referrerpolicy="no-referrer" onerror="this.parentNode.remove()"></a>') if image else ''
    lead = (f'<article class="desk-lead-top">{picture}<div><h3><a href="{h(top["url"])}">{h(unescape(top["title"]))}</a></h3>'
            f'<p>{h(credit(top))} · {when(top)}</p></div></article>')
    items = ''.join(f'<li><a href="{h(r["url"])}">{h(unescape(r["title"]))}</a><p>{h(credit(r))} · {when(r)}</p></li>' for r in rest)
    return (f'<section class="desk-lead" aria-label="{h(label)}"><h2>{h(label)}</h2>'
            f'<div class="desk-lead-grid">{lead}<ol>{items}</ol></div></section>')


def desk_leads(rows):
    recent = date.today().toordinal()-120
    for name,label,marker,pattern in DESK_LEADS:
        path = Path(name)
        if not path.is_file():
            continue
        beat = re.compile(r'\b(?:'+pattern+r')\b',re.I)
        found = [r for r in rows if not r.get('embassy') and not DESK_OFF.search(r['title']) and not HYPE.search(r['title'])
                 and r.get('author') not in LOW_SOURCES
                 and not OFF_BEAT.search(r['title'])
                 and (beat.search(r['title']) or (label=='Education news' and r.get('category')=='Education'))]
        fresh = [r for r in found if date.fromisoformat(r['date'][:10]).toordinal()>=recent]
        picks, seen = [], []
        for r in (fresh if len(fresh)>=4 else found):
            # One story per event, however many outlets reported it.
            words = set(re.findall('[a-z]{4,}',unescape(r['title']).lower()))-STOP_WORDS
            if any(len(words&w)>=2 for w in seen):
                continue
            seen.append(words)
            picks.append(r)
            if len(picks)==(30 if name=='economy.html' else 7):
                break
        if len(picks)<3:
            print('Too few stories for',label)
            continue
        pictured = next((i for i,r in enumerate(picks[:3]) if (r.get('image') or '').startswith(('http','/img/'))), None)
        if pictured:
            picks.insert(0,picks.pop(pictured))
        doc = path.read_text()
        doc = re.sub(r'\s*<section class="(?:mn|sd)-news"[^>]*>.*?</section>','',doc,count=1,flags=re.S)
        if marker not in doc:
            print('No place for',label,'on',name)
            continue
        lead = desk_lead(label,picks)
        # Headline figures follow the news rather than sit above it.
        stats = '<div class="page-hero-stats" id="econHeroStats"></div>'
        if name=='economy.html' and stats in doc:
            doc = doc.replace(stats,'',1)
            lead += stats
        path.write_text(doc.replace(marker,lead+marker,1))


def group_menu(label,entries):
    return f'<span class="nav-drawer-section">{label}</span><nav class="nav-drawer-main" aria-label="{label}">'+links(entries)+'</nav>'


def menus(prefix):
    def available(items):
        return [(k,v) for k,v in items if not v.endswith('/') or v in PAGES or Path(v.strip('/'),'index.html').exists()]
    topics = available([('Technology' if k=='Tech' else 'Sport news' if k=='Sport' else k,prefix+'/'+v+'/') for k,v in CATEGORIES.items()])
    if prefix:
        primary = available([('News','/za/news/'),('Business','/za/business/'),('Policy','/za/policy/'),
              ('Technology','/za/technology/'),('Cities','/za/cities/'),('FX','/za/fx')])
        drawer = group_menu('South Africa',[('Home','/za/')]+primary+[p for p in topics if p not in primary]+[('Archive','/za/articles'),('Zimbabwe','/')])
    else:
        primary = available(PRIMARY)
        newsroom = [('Home','/'),('Latest news','/news/'),('Embassy news','/topics/embassies/'),('Originals','/originals')]+topics
        newsroom += available([('Topics','/topics/'),('People','/people/'),('Series','/series/'),('Authors','/authors/'),('Archive','/articles'),('Sport','/sport'),('Diaspora','/diaspora/')])
        newsroom.append(('Travel','/travel/'))
        drawer = group_menu('The newspaper',newsroom)+group_menu('Markets and data',FINANCE)
        drawer += group_menu('Directories',[('All directories','/directories/')]+DIRECTORY_LINKS)
        drawer += group_menu('More',available([('Academy','/academy/'),('South Africa','/za/')]))
    GROUPS[prefix+'/news/'] = topics
    return primary,drawer


FRONT_PHOTOS = {}

COVER_ICONS = {
    'Embassy news': 'M5 27V3m0 2c7-6 13 6 21 0v13c-8 6-14-6-21 0M2 27h7',
    'News': 'M4 7h23v18H5q-3 0-3-4V10h2m1 0v12M8 11h16M9 14h6v7H9zM18 14h6m-6 3h6m-6 3h6',
    'Business': 'M3 26h25M6 25V10l11-6v21M9 12v2m4-4v2m-4 5v2m4-4v2m-4 5v2m4-4v2m4-11h8v14m-5-11h2m-2 4h2m-2 4h2',
    'Markets': 'M4 4v22h24M7 16l6-8 5 4 9-8M8 21v2m5-9v9m5-6v6m5-12v12m3-14v14',
    'Economy': 'M2 11L15 4l13 7H2zm3 3h20M6 15v8m3-8v8m5-8v8m3-8v8m5-8v8m3-8v8M4 24h23M2 27h27',
    'Mining': 'M6 5Q18 5 27 19L17 13 6 27l-3-2 11-14zM9 22l-3 4m13-4 5-2 4 6H17z',
    'Property': 'M3 14L15 4l13 10M6 13v13h18V13M12 26V16h6v10M8 17v3m14-3v3M20 8V5h3v6',
    'Originals': 'M4 27L22 5q9-5 5 4L14 22l-7 2 1-6 12-14M12 16l6-3m-3-1 2-4M9 27h17',
    'Directories': 'M6 6h20v20H6zM3 9v15m6-21h14M10 10h12m-12 5h12m-12 5h12M6 6v20',
}


COVER_ICONS.update({
    'Policy': COVER_ICONS['Economy'],
    'Technology': 'M3 5h24v16H3zM10 26h10m-5-5v5M12 9l-4 4 4 4m6-8 4 4-4 4',
    'Cities': 'M2 26h26M4 26V12h7v14m0-15V4h9v22m0-11h6v11M14 8h3m-3 4h3m-3 4h3m-3 4h3',
    'FX': 'M3 10h23l-6-6m7 16H4l6 6M8 14v2m7-2v2m7-2v2',
    'Weather': 'M7 24a5 5 0 0 1 0-10 7 7 0 0 1 14 1 5 5 0 1 1 1 9zM20 10a4 4 0 1 1 5 4M23 2v2m5 1-1 1',
})


NAV_ART = {'Originals': 'originals', 'News': 'news', 'Business': 'business', 'Markets': 'markets',
           'Sport': 'sport', 'Embassy news': 'embassy-news', 'Economy': 'economy', 'Mining': 'mining', 'Property': 'property'}


def cover_icon(label):
    if label in NAV_ART:
        return f'<img class="nav-art" src="/img/nav/{NAV_ART[label]}.png" width="36" height="36" alt="" aria-hidden="true">'
    path = COVER_ICONS.get(label)
    if not path:
        return ''
    return (f'<svg aria-hidden="true" width="30" height="30" viewBox="0 0 30 30" fill="none" stroke="currentColor" '
            f'stroke-width="1.5" stroke-linejoin="round" stroke-linecap="round"><path d="{path}"/></svg>')



def house_style(doc, raw):
    """Use one masthead across both newspaper templates and the directories."""
    doc = doc.replace('</head>', '<link rel="stylesheet" href="/css/house.css?v=6">\n</head>', 1)
    if 'class="folio"' in doc or '<article class="article-full' in doc:
        return doc
    brand = re.search(r'<a [^>]*class="(?:title-link|section-brand)"[^>]*>.*?</a>\s*(?=<nav class="mt-primary")', doc, re.S)
    if not brand:
        return doc
    end = doc.index('</nav>',brand.end()) + len('</nav>')
    country = '<span class="edition-name">South Africa</span>' if raw.startswith('/za/') else ''
    logo = brand[0].replace('THE MUTAPA TIMES','The Mutapa Times')
    logo = logo.replace('</a>',country+'</a>',1)
    return doc[:brand.start()]+'<div class="folio">'+logo+doc[brand.end():end]+'</div>'+doc[end:]


# Topic overlap is calculated once per headline. Never use wire categories as
# evidence of relevance, since the default category for many feeds is Business.

TOPICS = (
    r'financ\w*|invest\w*|pension\w*|money|shares?|zse|vfex|stocks?|securities|zeex|bank\w*|crypto\w*',
    r'flights?|aviation|airlines?|airports?|air-zimbabwe|air-zim',
    r'hotels?|travel|tourism|where-to-stay|best-places|hyatt|resorts?',
    r'sports?|soccer|football|warriors|cricket|rugby|zimfootball',
    r'health\w*|medic\w*|hospitals?|doctors?|clinics?',
    r'culture|artists?|arts|biennale|venice|exhibition\w*',
    r'mining|minerals?|platinum|zimplats|lithium',
    r'exports?|imports?|trade|tariffs?|customs',
)
STOP_WORDS = set('from with into after about that zimbabwe zimbabwean zimbabwes harare says first more news year this what will have over where'.split())


def subjects(text):
    words = re.findall('[a-z]{4,}', text.lower())
    return set(words) - STOP_WORDS, {i for i, pattern in enumerate(TOPICS)
        if re.search(r'\b(?:' + pattern + r')\b', text, re.I)}


@lru_cache(maxsize=1)
def editorial_context():
    contexts = {}
    for r in json.loads(Path('content/articles/index.json').read_text()):
        if r.get('source_type') != 'original':
            continue
        text = r['slug']+' '+r['title']
        entities = {name for name in ('air zimbabwe','zeex','zse','vfex','zimplats','cbz',
                    'rbz','byd','tsapo','hyatt','nordvpn','uk','britain','red sphere')
                    if re.search(r'\b'+name+r'\b',text.lower().replace('-', ' '))}
        entities.update(x.strip().lower() for x in (r.get('entities') or '').split(',') if x.strip())
        contexts[r['slug']] = (r.get('series'),entities,subjects(text)[1])
    return contexts


@lru_cache(maxsize=1)
def reading_pool():
    feature = json.loads(Path('data/feature-story.json').read_text())
    rows = []
    for r in json.loads(Path('content/articles/index.json').read_text()):
        if r.get('source_type') != 'original' or r.get('draft') or r.get('sponsored'):
            continue
        slug = r['slug']
        if re.search(r'\b(webinars?|advertorial|sponsored|promotion|giveaway)\b', slug, re.I):
            continue
        if slug == feature.get('slug') or not Path('articles',slug+'.html').is_file():
            continue
        try:
            published = date.fromisoformat(r['date'][:10])
        except (KeyError, ValueError, TypeError):
            continue
        if published <= date.today():
            rows.append((published,slug,unescape(r['title'])))
    return feature, sorted(rows, reverse=True)


_PAID = None


def paid_originals():
    """Partner and advertisement pieces, labelled wherever they are listed."""
    global _PAID
    if _PAID is None:
        _PAID = {f.stem for f in Path('content/articles').glob('*.md')
                 if re.search(r'^partner: *\S|^format: *"?Advertisement', f.read_text(encoding='utf-8'), re.M)}
        saved = Path(os.environ.get('RUNNER_TEMP', '.'), 'paid-originals.json')
        if not _PAID and saved.exists():
            _PAID = set(json.loads(saved.read_text()))
    return _PAID


def story_ending(raw):
    slug = Path(raw).stem
    feature, rows = reading_pool()
    contexts = editorial_context()
    series, entities, topics = contexts.get(slug, (None,set(),subjects(slug)[1]))
    def score(item):
        other_series, other_entities, other_topics = contexts[item[1]]
        return (bool(series and series == other_series), len(entities & other_entities),
                len(topics & other_topics), item[0])
    paid = paid_originals()
    picks = []
    for published, other, title in sorted(rows,key=score,reverse=True):
        if other == slug:
            continue
        ad = '<small class="end-ad">Advertisement</small>' if other in paid else ''
        picks.append(f'<a href="/articles/{h(other)}.html">{ad}<h3>{h(title)}</h3>'
                     f'<time datetime="{published}">{published.day} {published:%b %Y}</time></a>')
        if len(picks)==3:
            break
    block = ''
    if picks:
        block = f'''<section class="end-originals">
          <header><h2>More Originals</h2><a href="/originals">All Originals</a></header>
          <div>{''.join(picks)}</div></section>'''
    spotlight = ''
    partner = feature.get('partner')
    current = feature.get('slug')
    if current and slug != current and Path('articles',current+'.html').is_file():
        label = 'In partnership with '+partner if partner else 'Featured reporting'
        visit = ''
        if partner and (feature.get('partner_url') or '').startswith('https://'):
            visit = f'<a class="end-partner" rel="sponsored noopener" href="{h(feature["partner_url"])}">Visit {h(partner)}</a>'
        image = feature.get('image') or ''
        photo = f'<img src="{h(image)}" alt="" loading="lazy">' if image else ''
        spotlight = f'''<section class="end-feature">
          <a href="/articles/{h(current)}.html">{photo}<div>
            <small>{h(label)}</small><h2>{h(unescape(feature['title']))}</h2>
            <p>{h(unescape(feature.get('summary') or ''))}</p>
            <em>{h(feature.get('author') or 'The Mutapa Times')}</em>
          </div></a>{visit}</section>'''
    return f'''<div class="story-ending">{block}
        <div id="end-ad"></div>{spotlight}
        <div class="end-links"><a href="/articles">All articles</a>
          <a href="/subscribe">Subscribe to The Mutapa Times</a></div></div>'''


def replace_ending(doc, raw):
    marker = '<div id="feature-story-slot-rail"'
    preview = raw.startswith('/preview/') and 'name="mt-preview" content="article"' in doc
    if not (raw.startswith('/articles/') or preview) or marker not in doc:
        return doc
    before, tail = doc.split(marker,1)
    tail = re.sub(r'^[^>]*></div>', '', tail)
    tail = re.sub(r'<aside class="more-to-read".*?</aside>', '', tail, flags=re.S)
    tail = re.sub(r'<div class="article-back">.*?</div>', '', tail, flags=re.S)
    tail = re.sub(r'<style>\s*\.rr-rail\s*\{[^<]*</style>', '', tail)
    tail = re.sub(r'<section class="rr-rail".*?</section>', '', tail, flags=re.S)
    tail = tail.replace('</article>', '</article>'+story_ending(raw),1)
    doc = before + tail
    return doc.replace('</head>','<link rel="stylesheet" href="/css/story-ending.css"></head>',1).replace(
        '/js/shopify-ads.js"', '/js/shopify-ads.js?v=ending1"')


def reading_edition(doc, raw):
    home = raw in ('/index.html','/za/index.html')
    doc = house_style(doc, raw)
    if not home and '<article class="article-full' not in doc:
        return doc
    css = '<link rel="stylesheet" href="/css/edition.css?v=3">'
    if raw=='/index.html':
        css += '<link rel="stylesheet" href="/css/cover.css?v=4">'
    doc = doc.replace('</head>',css+'\n</head>',1)
    if home:
        return doc
    if raw.startswith('/articles/') and '/js/engaged-read.js' not in doc:
        doc = doc.replace('</body>', '<script defer src="/js/engaged-read.js"></script></body>', 1)
    if raw in FRONT_PHOTOS and 'class="article-hero-img"' not in doc and 'article-longform' not in doc:
        photo = FRONT_PHOTOS[raw]
        figure = f'<figure class="edition-file"><img class="article-hero-img" src="{photo}" alt="" fetchpriority="high"><figcaption>File photo</figcaption></figure>'
        doc = doc.replace('<div class="article-body">',figure+'<div class="article-body">',1)
    if 'id="sponsorSlot"' not in doc:
        doc = doc.replace('</article>','</article><div id="sponsorSlot"></div>',1)
    doc = replace_ending(doc, raw)
    if 'class="article-longform-hero"' in doc:
        doc = doc.replace('<source media="(max-width: 640px)" srcset="/img/uploads/new-generation/three-educators-mobile.jpg">','')
        credit = re.search(r'<p class="article-longform-credit">.*?</p>',doc,re.S)
        if credit:
            doc = doc.replace(credit[0],'',1).replace('</header>',credit[0]+'</header>',1)
        doc = doc.replace('</body>','<script defer src="/js/edition.js?v=5"></script></body>',1)
        doc = re.sub(r'<script defer src="/js/article-parallax.js[^"]*"></script>','',doc)
    return doc


def finance_page(doc, raw):
    if raw not in ('/economy.html','/fx.html') and not raw.startswith(('/vfex/','/fx/')):
        return doc
    doc = doc.replace('</head>', '<link rel="stylesheet" href="/css/finance.css?v=plain1"></head>',1)
    if raw.startswith('/fx/'):
        doc = doc.replace('<body>', '<body data-section="fx-guide">',1)
        doc = doc.replace('<main>', '<main><a href="/" class="section-brand">The Mutapa Times</a>',1)
        doc = re.sub(r'<p class="fxc-eyebrow">.*?</p>', '<a class="finance-parent" href="/fx">Foreign exchange</a>', doc)
        doc = doc.replace('</header>', '</header><nav class="finance-index" aria-label="Currency tools"><a href="/fx#converter">Currency converter</a><a href="/fx#transfers">Transfer calculator</a></nav>',1)
    elif raw.startswith('/vfex/'):
        doc = re.sub(r'Live prices shown here .*?Last reviewed', 'Quotes are snapshots from the exchange. Last reviewed', doc, flags=re.S)
        doc = doc.replace("today&#x27;s live price", "last recorded price").replace("today's live price", "last recorded price")
        doc = doc.replace('<body>', '<body data-section="vfex">',1)
        doc = doc.replace('<main>', '<main><a href="/" class="section-brand">The Mutapa Times</a>',1)
        doc = doc.replace('Change today','Daily change').replace('No live price today','Unavailable')
        doc = doc.replace('VFEX has not published a live price for this counter today.', 'No price is available in this snapshot.')
        if raw == '/vfex/index.html':
            dates = set()
            for file in Path('vfex').glob('*.html'):
                stamp = re.search(r'Last price US\$[^<]*? as of (\d{4}-\d{2}-\d{2})',file.read_text())
                if stamp:
                    dates.add(stamp[1])
            note = 'Prices are historical. Check each company profile for the quote date.'
            if len(dates)==1:
                d = date.fromisoformat(dates.pop())
                note = f'Prices as of {d.day} {d:%B %Y}. A dash indicates an unavailable quote.'
            doc = re.sub(r'<header class="vfex-section-header">.*?</header>',f'''<header class="section-heading">
              <div><a class="finance-parent" href="/markets">Markets</a>
              <h1>Victoria Falls Stock Exchange</h1>
              <p>VFEX listed companies and share prices in US dollars.</p></div></header>''',doc,flags=re.S)
            doc = doc.replace('With a live price today','Quoted companies')
            doc = doc.replace('<div class="vfex-tablewrap">',f'''<div class="quote-tools"><div><h2>Company directory</h2><p>{note}</p></div>
              <input type="search" id="quote-search" aria-label="Search companies or symbols" placeholder="Company or symbol"></div>
              <p id="quote-status" role="status" hidden></p>
              <script defer src="/js/quotes.js"></script><div class="vfex-tablewrap">''',1)
    elif raw=='/economy.html':
        market = '<div id="zse-eod"></div>\n    <div id="zse-chart"></div>'
        if market in doc and '<footer class="econ-closing">' in doc:
            doc = doc.replace(market, '').replace('<footer class="econ-closing">', market+'<footer class="econ-closing">',1)
        chapters = re.findall(r'<section class="econ-chapter" id="(ch\d+)">\s*<h2 class="econ-chapter-title">([^<]+)',doc)
        jumps = ''.join(f'<a href="#{anchor}">{title}</a>' for anchor,title in chapters)
        doc = doc.replace('<section class="econ-chapter"',f'<nav class="finance-index" aria-label="Economic indicators">{jumps}</nav><section class="econ-chapter"',1)
        doc = doc.replace('Trade, remittances, production and financial markets.', 'Explore Zimbabwe’s output, trade and remittances in six charts.')
        doc = doc.replace('js/economy.js?v=2','js/economy.js?v=finance1')
    else:
        doc = re.sub(r'<p class="fx-attribution">.*?</p>', '<p class="fx-attribution">Indicative interbank rates.</p>', doc, flags=re.S)
        doc = doc.replace('Money transfers to Zimbabwe</h1>', 'Foreign exchange</h1>')
        doc = doc.replace('Compare fees, exchange rates and the amount your recipient gets.', 'Convert currencies and compare estimated dollar payouts for transfers to Zimbabwe.')
        doc = re.sub(r'<p class="page-meta-footnote">[^<]*<span id="fxMeta">.*?</p>', '', doc)
        start = doc.index('<div class="fx-send-section">')
        divider = doc.index('<div class="fx-rates-divider">',start)
        hero = doc.index('<div class="fx-hero"',divider)
        table = doc.index('<div class="fx-table-section">',hero)
        pairs = doc[divider:hero].split('</div>',1)[1]
        send = doc[start:divider].replace('<div class="fx-send-section">','''<section class="fx-send-section" id="transfers">
          <h2>Send money to Zimbabwe</h2>''',1)
        send = send[:send.rindex('</div>')]+'</section>'
        converter = doc[hero:table].replace('<h5 class="fx-section-title">Currency Converter</h5>',
          '<h2>Currency converter</h2>')
        converter = re.sub(r'\s*<p class="fx-converter-help">.*?</p>','',converter,flags=re.S)
        converter = converter.replace('Loading today&rsquo;s rate','Loading exchange rate')
        head = doc[:start]
        news = re.search(r'<section class="desk-lead".*?</section>',head,flags=re.S)
        if news:
            head = head.replace(news[0],'')
        doc = head+'''<section class="fx-board" id="converter">'''+converter+'''<p id="fxMeta"></p></section>'''+(news[0] if news else '')+send+doc[table:].replace('<h5 class="fx-section-title">USD Cross-Rates</h5>','<h2 id="cross-rates">US dollar exchange rates</h2>'+pairs,1)
        doc = doc.replace('js/fx.js?v=4','js/fx.js?v=finance2')
    return doc


def decorate(path,menu):
    doc = path.read_text()
    if 'mt-primary' in doc:
        return
    if 'id="navDrawer"' not in doc:
        if 'class="titleDiv"' in doc or str(path) in ('404.html','offline.html','pitch.html'):
            doc = doc.replace('<h1 class="title">THE MUTAPA TIMES</h1>', '<h1 class="title">The Mutapa Times</h1>')
            path.write_text(house_style(doc, '/'+str(path)))
        return
    raw = '/'+str(path)
    url = raw.removesuffix('index.html') if path.name=='index.html' else raw.removesuffix('.html')
    prefix = '/za' if raw.startswith('/za/') else ''
    primary,drawer = menu[prefix]
    parent = ARTICLE_PARENTS.get(raw)
    active = parent[1] if parent else url
    if url=='/markets':
        doc = doc.replace('class="markets-band markets-commodities"', 'id="commodities" class="markets-band markets-commodities"')
    if url in ('/','/za/'):
        active = prefix+'/news/'
    if not prefix and (url in ('/jobs','/cities/','/embassies/') or url.startswith('/schools/')):
        active = '/directories/'
    if url in ('/dividends/','/indicators/') or '/companies/' in url or url.startswith(('/zse/','/vfex/')):
        active = '/markets'
    elif '/business/' in url:
        active = prefix+'/business/'
    elif url.startswith('/mining/'):
        active = '/mining/'
    if not any(v==active for _,v in primary):
        active = ''
    doc = market_views.render(finance_page(doc,raw), raw)
    illustrated = '<article class="article-full' not in doc and ('class="title-link"' in doc or 'class="section-brand"' in doc)
    items = ''.join(f'<a href="{v}"'+(' aria-current="page"' if active==v else '')+'>'+(cover_icon(k) if illustrated else '')+k+'</a>' for k,v in primary)
    nav = f'''<nav class="mt-primary" id="mainNav" aria-label="Main sections">{items}
      <button type="button" data-open-drawer aria-controls="navDrawer" aria-expanded="false">More ▾</button>
      <a href="{prefix}/articles#articles-search">Search</a></nav>'''
    group = GROUPS.get(url) or (GROUPS.get(active) if not parent else None)
    if group and (url in ('/','/za/') or (url != active and '/companies/' in url)):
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
    # No weather page; Moving to Zimbabwe stays out of the menus.
    doc = re.sub(r'\s*<(li|p)>\s*<a[^>]*href="(?:/za)?/weather"[^>]*>Weather</a>\s*</\1>|\s*<a[^>]*href="(?:/za)?/weather"[^>]*>Weather</a>|\s*<a href="/moving-to-zimbabwe/">Moving to Zimbabwe</a>','',doc)

    doc = re.sub(r'<span class="nav-drawer-section">Directories</span>\s*<nav class="nav-drawer-info" aria-label="Directories">.*?</nav>','',doc,flags=re.S)
    if prefix:
        doc = doc.replace('href="/" class="title-link"','href="/za/" class="title-link"')
        doc = doc.replace('action="/articles"','action="/za/articles"')
    if not prefix and url in ('/jobs','/schools/','/originals','/articles','/markets','/economy','/fx'):
        start = '<header class="section-heading">'
        parent_link = ('The newspaper','/news/') if url in ('/originals','/articles') else ('Markets','/markets') if url in ('/economy','/fx') else ('Zimbabwe','/') if url=='/markets' else ('Directories','/directories/')
        doc = doc.replace(start,start+'<div class="section-title-group">'+crumbs([parent_link]),1)
        if 'section-title-group' in doc:
            doc = re.sub(r'(<div class="section-title-group">.*?</nav><div>.*?</div>)',r'\1</div>',doc,count=1,flags=re.S)
    if parent:
        if not prefix and LINK_COMPANIES:
            doc = LINK_COMPANIES(doc)
        trail = [('South Africa' if prefix else 'Zimbabwe',prefix+'/'),parent]
        doc = replace_trail(doc,trail+[(ARTICLE_TITLES[raw],raw)])
        trail += ARTICLE_LINKS[raw]
        if 'class="article-body article-body-longform"' in doc:
            doc = doc.replace('<div class="article-body article-body-longform">','<div class="article-body article-body-longform">'+crumbs(trail),1)
            trail = []
        doc = re.sub(r'<nav class="article-breadcrumb"[^>]*>.*?</nav>',lambda _:crumbs(trail) if trail else "",doc,count=1,flags=re.S)
    if path.stem.endswith('-news') and 'class="city-page"' in doc:
        doc = doc.replace('<header class="section-heading">',crumbs([('Cities',prefix+'/cities/')])+'<header class="section-heading">',1)
    doc = re.sub(r'((?:src|href)="[^"]*?/js/(?:nav|jobs|property-listings|articles)\.js|src="js/(?:nav|jobs|property-listings|articles)\.js)(?:\?v=[\w-]+)?"',r'\1?v=services1"',doc)
    doc = doc.replace('js/property-listings.js?v=services1', 'js/property-listings.js?v=prices3')
    if path.name=='index.html' and url in ('/','/za/'):
        doc = doc.replace('<h2 class="feed-label">','<h2 class="feed-label" id="latest">',1)
    doc = doc.replace('>THE MUTAPA TIMES</h1>','>The Mutapa Times</h1>')
    doc = doc.replace('</head>', '<link rel="stylesheet" href="/css/navigation.css?v=layout6">\n</head>',1)
    doc = doc.replace('js/nav.js?v=services1', 'js/nav.js?v=tabpaper2')
    doc = doc.replace('ticker-tape.js?v=2"', 'ticker-tape.js?v=3"')
    doc = doc.replace('js/articles.js?v=services1', 'js/articles.js?v=wirelinks3')
    path.write_text(reading_edition(doc, raw))


def publish():
    archive = {p:Path(p.strip('/'),'articles.html').read_text() for p in ('','/za')}
    rows = build_desks('')
    publish_products(rows)
    companies(rows)
    desk_leads(rows)
    services.south_africa(build_desks('/za'))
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
    for front in (Path('index.html'),Path('za/index.html')):
        if front.is_file():
            lead = re.search(r'<article class="front-lead">(?:<h2 class="deskname">Business</h2>)?<a href="([^"]+)"><img src="(/img/[^"]+)"',front.read_text())
            if lead:
                FRONT_PHOTOS[lead[1]] = lead[2]
    folders = ['', 'za','articles','za/articles','authors','mining','schools','zse','vfex','diaspora',
               'fx','flights','airports','sport','moving-to-zimbabwe','cooking','news','za/news','x']
    for guide in [*Path('fx').glob('*/index.html'),*Path('flights').glob('*/index.html'),*Path('airports').glob('*/index.html')]:
        decorate(guide, menu)
    for folder in folders:
        # Sport pages sit in nested folders (club, cricket, weekend, abroad).
        for path in (Path(folder).rglob('*.html') if folder=='sport' else Path(folder).glob('*.html')):
            decorate(path,menu)
    # Article previews opt in to the full site header; other previews stay bare.
    for path in Path('preview').glob('*.html'):
        if 'name="mt-preview" content="article"' in path.read_text():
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
    archive_rows = json.loads(Path('content/articles/originals.json').read_text())
    original_html = Path('originals.html').read_text()
    assert len({r['id'] for r in archive_rows}) == len(archive_rows) > 0
    for row in archive_rows:
        if row['url']!='/articles/'+row['slug']+'.html' or row['url'] not in original_html:
            raise ValueError('Missing Original or changed permalink: '+row['slug'])
    print('Verified',len(archive_rows),'Originals')
    print('Built',len(PAGES),'section and company pages')


if __name__=='__main__':
    publish()
