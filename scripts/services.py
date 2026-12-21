"""Connect the static commercial directories, city editions and market desks."""
from collections import defaultdict
from datetime import datetime, timezone, timedelta
from html import escape as esc, unescape
from pathlib import Path
from urllib.parse import quote
import json
import math
import re

NOW = datetime.now(timezone(timedelta(hours=2)))
MOSI = 'https://mosimarket.com'
CREDIT = '<a href="https://mosimarket.com/markets/companies">Mosi Market</a>'
SECTORS = {
    'Mining':r'min(e|ing|er|eral)s?|metallurg\w*|colliery|geolog\w*|quarry',
    'Health':r'nurs\w+|health|medical|hospital|pharmac\w+|clinic\w*|hiv|doctor|cheshar|ceshhar',
    'Education':r'teach\w*|lectur\w*|college|school|university|education',
    'Agriculture':r'farm\w*|agri\w*|tobacco|livestock|sugar|seed|agronom\w*',
    'Financial services':r'bank\w*|asset management|insurance|microfinance|financial services',
    'Technology':r'software|developer|data science|ict|cybersecurity|computer|telecom\w*',
    'Hospitality':r'hotel\w*|chef|lodge|restaurant|tourism|hospitality',
    'Construction':r'construction|builder|surveyor|civil engineer\w*|cement',
    'Transport':r'logistics|transport\w*|shipping|freight|aviation|airline\w*',
    'Energy':r'energy|oil|solar|fuel|petroleum',
    'Retail':r'supermarket|retail|merchandis\w*',
}


def read(name):
    return json.loads(Path('data',name+'.json').read_text())


def add(path,marker,fragment,after=False):
    path = Path(path)
    if not path.exists():
        return
    doc = path.read_text()
    if marker in doc:
        path.write_text(doc.replace(marker,marker+fragment if after else fragment+marker,1))


def a(name,url):
    return f'<a href="{esc(url)}">{esc(name)}</a>'


def text(s):
    return unescape(re.sub('<[^>]+>','',s)).strip()


def industry(s):
    return next((name for name,pattern in SECTORS.items() if re.search(r'\b(?:'+pattern+r')\b',s,re.I)),'')


def property_news(rows):
    items = []
    for x in rows:
        source = 'The Mutapa Times' if x.get('source_type')=='original' else x.get('author') or ''
        day = datetime.fromisoformat(x['date'][:10])
        meta = ' · '.join(filter(None,[source,f'{day.day} {day:%b %Y}']))
        picture = (f'<img loading="lazy" referrerpolicy="no-referrer" src="{esc(x["image"])}" alt="" onerror="this.parentNode.classList.add(\'is-bare\');this.remove()">'
                   if x.get('image') else '')
        items.append(f'<article class="prop-news-item{"" if picture else " is-bare"}"><a href="{esc(x["url"])}"><div class="prop-news-img">{picture}</div>'
                     f'<h3>{esc(text(x["title"]))}</h3></a><p>{esc(meta)}</p></article>')
    return '<section class="prop-news"><h2>Property news</h2><div class="prop-news-grid">'+''.join(items)+'</div></section>'


def listblock(heading,links):
    return (f'<section><h3>{heading}</h3>'+''.join(f'<p>{item}</p>' for item in links)+'</section>') if links else ''


def company_match(registry,s):
    for stock in registry.values():
        names = [re.sub(r' (PLC|Limited)$','',stock['name']),*stock['aliases']]
        if any(re.search(r'\b'+re.escape(name)+r'\b',s,re.I) for name in names if name):
            return stock['slug']
    return ''


def jobs(registry,page):
    data = read('jobs')
    opened = []
    by_company = defaultdict(list)
    for job in data['jobs']:
        if job.get('expires'):
            try:
                end = datetime.strptime(job['expires'],'%d %b %Y').date()
            except ValueError:
                continue
            if end < NOW.date():
                continue
            job['deadline'] = end.isoformat()
        company = job.get('company') or ''
        job['industry'] = industry(company) or industry(job['title']) or industry(job.get('summary') or '')
        opened.append(job)
        if company:
            by_company[company].append(job)
    data.update(jobs=opened,count=len(opened))
    Path('data/jobs.json').write_text(json.dumps(data,ensure_ascii=False))
    cards = []
    for name,roles in sorted(by_company.items(),key=lambda pair:pair[0].lower()):
        locations = sorted({j['location'] for j in roles if j.get('location')})
        slug = company_match(registry,name)
        profile = a('Company profile','/companies/'+slug+'/') if slug else ''
        label = f'{len(roles)} open ' + ('roles' if len(roles)>1 else 'role')
        cards.append('<section><h2>'+a(name,'/jobs?employer='+quote(name,safe=''))+'</h2><p>'+label+' · '+esc(', '.join(locations))+'</p>'+profile+'</section>')
    page('/employers/','Hiring employers','Vacancies by employer and location in Zimbabwe.',
         '<p>Choose an employer to see its current vacancies.</p><div class="service-grid employers">'+''.join(cards)+'</div>',
         [('Jobs','/jobs')],index=False)
    return opened


def schools():
    profiles = []
    for s in read('ats-schools')['schools']:
        path = Path('schools',s['slug']+'.html')
        if not path.is_file():
            continue
        doc = path.read_text()
        facts = {k:text(v) for k,v in re.findall('<dt>(.*?)</dt><dd>(.*?)</dd>',doc)}
        profiles.append(dict(name=s['name'],url='/'+str(path),city=s['city'],section=s['section'],
                             boarding=s['boarding'],intake=s['gender'] or facts.get('Intake',''),
                             grades=facts.get('Grades',''),curriculum=facts.get('Curriculum','')))
        add(path,'<aside class="sd-cta"', '<div class="service-panel"><p>'+a('Compare with another school','/schools/?compare='+s['slug'])+' · '+a('School contacts and admissions enquiries','https://atszim.org/school-directory/')+'</p></div>')
    Path('data/school-comparison.json').write_text(json.dumps(profiles,ensure_ascii=False))
    add('schools/index.html','<div class="sd-filterbar">','''<details class="service-panel" id="school-compare">
      <summary>Compare schools</summary><div class="service-controls"></div><div class="service-comparison"></div>
      <p>Confirm current fees, levies, curriculum and availability with the school.
      <a href="https://atszim.org/school-directory/">Find school contacts</a></p></details>''')
    return profiles


def city_pages(jobs,schools,stories):
    housing = read('property-listings')
    for path in Path('.').glob('*-news.html'):
        match = re.search(r'data-city-name="([^"]+)"',path.read_text())
        if not match:
            continue
        city = match[1]
        slug = path.stem[:-5]
        def local(value):
            return re.search(r'\b'+re.escape(city)+r'\b',value or '',re.I)
        place = quote(city)
        blocks = []
        for k,title,tab in [('listings','For sale','sale'),('rentals','To rent','rent')]:
            homes = [x for x in housing.get(k,[]) if local(x.get('location'))]
            dest = '/property?listing='+tab+'&area='+place
            if homes:
                blocks.append(listblock(title,[a((x.get('price') or 'Enquire')+' · '+x['location'],dest) for x in homes[:3]]+[a('All '+str(len(homes))+' listings',dest)]))
        roles = [j for j in jobs if (j.get('location') or '').lower()==city.lower()]
        if roles:
            dest = '/jobs?city='+place
            blocks.append(listblock('Jobs',[a(x['title'],dest) for x in roles[:3]]+[a('All '+str(len(roles))+' vacancies',dest)]))
        nearby = [s for s in schools if s['city']==city]
        if nearby:
            blocks.append(listblock('Schools',[a(s['name'],s['url']) for s in nearby[:3]]+[a('Compare schools','/schools/?city='+place)]))
        guides = [a(x['title'],x['url']) for x in stories if x.get('source_type')=='original' and local(x['title']) and x.get('category')=='Travel']
        if Path('flights',slug+'-airport','index.html').is_file():
            guides.append(a('Airport and flights','/flights/'+slug+'-airport/'))
        blocks.append(listblock('Travel and hotels',guides[:5]))
        local_reports = [a(x['title'],x['url']) for x in stories if x.get('category')!='Travel' and local(x['title']) and (x.get('source_type')=='original' or re.search(r'bank|business|investment|markets?|trade|econom|industr|manufactur',x['title'],re.I))]
        blocks.append(listblock('Business and reporting',local_reports[:4]))
        if any(blocks):
            add(path,'<section class="city-context">',f'<section class="service-panel" id="local-guide"><h2>In {esc(city)}</h2><div class="service-grid">{"".join(blocks)}</div></section>')
            add(path,'<h2 class="city-section-heading">Latest news',a('Explore '+city+' listings and guides ↓','#local-guide').replace('<a ','<a class="guide-jump" '))


def mining(registry,stories):
    commodities = read('commodities')
    published = commodities['fetched_at'][:10]
    prices = {x['label']:x for x in commodities['commodities']}
    crosslinks = defaultdict(list)
    for mine in read('mines')['mines']:
        path = Path('mining',mine['slug']+'.html')
        if not path.exists():
            continue
        commodity = mine['commodity']
        operator = mine['wp'].get('operator_label') or ''
        company = company_match(registry,operator)
        links = []
        if company:
            links.append(a('Operator profile and market data','/companies/'+company+'/'))
            crosslinks[company].append(a(mine['name'],'/'+str(path)))
        if commodity in prices:
            price = prices[commodity]
            links.append(a('Historical '+commodity.lower()+' quote · '+published+' · '+price['value']+' '+price['unit'],'/markets#commodities'))
        links.append(a('Mining vacancies','/jobs?industry=Mining'))
        keywords = [mine['name'],commodity]
        if company:
            keywords.append(operator.split(' (')[0])
        related = [a(x['title'],x['url']) for x in stories if any(re.search(r'\b'+re.escape(k)+r'\b',x['title'],re.I) for k in keywords if k and k!='General')]
        block = listblock('Mine and market information',links)+listblock('Related coverage',related[:3])
        add(path,'<section class="mn-sources"','<div class="service-panel service-grid">'+block+'</div>')
    return crosslinks


def chart(points, label, decimals=2):
    pts = [(str(d),float(v)) for d,v in points if isinstance(v,(int,float)) and math.isfinite(v)]
    if len(pts)<2:
        return ''
    values = [p[1] for p in pts]
    base = min(values)
    span = max(values)-base
    line = ' '.join(f'{8+584*i/(len(pts)-1):.2f},{(108-96*(v-base)/span if span else 60):.2f}' for i,v in enumerate(values))
    first,last = pts[0],pts[-1]
    desc = f'{label}, {first[0]} to {last[0]}, low {base:,.{decimals}f}, high {max(values):,.{decimals}f}'
    return f'''<figure class="service-chart"><figcaption>{esc(label)}</figcaption>
    <svg role="img" aria-label="{esc(desc)}" viewBox="0 0 600 120"><path stroke="#d3d1c8" d="M8 12H592M8 60H592M8 108H592"/>
    <polyline points="{line}" fill="none" stroke="#1d5b53" stroke-width="2.5" stroke-linejoin="round"/></svg>
    <div><span>{first[0]} · {first[1]:,.{decimals}f}</span><span>{last[0]} · {last[1]:,.{decimals}f}</span></div></figure>'''


def indicators(page):
    bop = read('zimstat-bop-quarterly')
    gdp = read('gdp-zimbabwe-quarterly')
    start = gdp['break_index']
    charts = [chart([(q,v/1e9) for q,v in zip(gdp['quarters'][start:],gdp['aggregates']['GDP at Market Prices'][start:]) if v is not None],'GDP at market prices · USD billions')]
    for key,label in [('current_account','Current account'),('balance_goods','Goods trade balance'),('exports_total','Exports'),('personal_transfers','Personal transfers')]:
        charts.append(chart(list(zip(bop['quarters'],bop['series'][key]))[-12:],label+' · USD millions'))
    fx = read('fx-chart')
    charts.append(chart([(d,r.get('ZWG')) for d,r in sorted(fx.items())],'ZWG per US dollar',4))
    charts.append(chart([(d,r.get('ZAR')) for d,r in sorted(fx.items())],'Rand per US dollar',4))
    desc = 'Quarterly GDP since the 2024 rebasing, balance of payments and daily exchange rates.'
    page('/indicators/','Economic indicators',desc,'<p>'+desc+'</p><div class="service-grid">'+''.join(charts)+'</div><p class="desk-credit">Sources: ZimStat and open.er-api.com. Dates reflect the latest available observations in the archive.</p>',[('Economy','/economy')])


def documents(api, page):
    docs = defaultdict(list)
    reports = defaultdict(list)
    months = defaultdict(list)
    for exchange in ('ZSE','VFEX'):
        result = api('filings?exchange='+exchange+'&limit=500')
        filings = result.get('filings',[]) if isinstance(result,dict) else []
        actions = api('corporate-actions?type=dividend&exchange='+exchange)
        seen = set()
        for item in (actions if isinstance(actions,list) else [])+(filings if isinstance(filings,list) else []):
            if not isinstance(item,dict) or item.get('exchange')!=exchange:
                continue
            url = item.get('url') or ''
            stamp = item.get('date') or ''
            if not re.fullmatch(r'\d{4}-\d{2}-\d{2}',stamp) or not url.startswith(MOSI+'/documents/') or url in seen:
                continue
            seen.add(url)
            ticker = item.get('ticker') or ''
            title = item.get('title') or 'Exchange filing'
            if item.get('withdrawal'):
                title = 'Withdrawal · '+title
            entry = f'<time>{stamp}</time> '+a(title,url)
            if item.get('kind')=='annual_report' or re.search(r'financial (statements|results)|interim results|abridged results|audited results',title,re.I):
                reports[ticker].append((stamp,entry))
            else:
                docs[ticker].append((stamp,entry))
            if item.get('type')=='dividend' or item.get('kind')=='dividend':
                months[stamp[:7]].append((stamp,f'<strong>{esc(ticker)}</strong> '+entry))
    body = '<p>Dividend notices by publication date. Check the issuer’s document for payment and record dates.</p>'
    body += '<p class="desk-credit">Exchange documents via '+CREDIT+'</p>'
    if not months:
        body += '<p>Exchange notices are temporarily unavailable.</p>'
    for month in sorted(months,reverse=True)[:12]:
        body += '<details class="market-notices"'+(' open' if month==max(months) else '')+'><summary>'+month+' · '+str(len(months[month]))+' notices</summary>'
        body += ''.join('<p>'+x[1]+'</p>' for x in sorted(months[month],reverse=True))+'</details>'
    page('/dividends/','Dividend calendar','Dividend notices from ZSE and VFEX issuers.',body,[('Markets','/markets')],index=bool(months))
    return docs,reports


def update_closes(history,exchange,snap):
    if snap.get('exchange')!=exchange or snap.get('price_unit')!=('ZWG c' if exchange=='ZSE' else 'US$'):
        return
    stamp = snap.get('as_of') or ''
    if not re.fullmatch(r'\d{4}-\d{2}-\d{2}',stamp):
        return
    directory = read('mosi-directory')
    for row in snap.get('stocks') or []:
        if not isinstance(row,dict):
            continue
        ticker = row.get('ticker')
        close = row.get('close')
        if directory.get(ticker,{}).get('exchange')==exchange and isinstance(close,(int,float)) and close>0 and math.isfinite(close):
            bars = history.setdefault(ticker,{})
            bars[stamp] = close
            history[ticker] = dict(sorted(bars.items())[-90:])


class Services:
    def __init__(self,registry,rows,api,page):
        self.history = read('mosi-closes')
        self.profiles = {}
        self.docs,self.reports = documents(api,page)
        indicators(page)
        self.sectors = {x['slug']:x['sector'] for x in read('zse-companies')['companies'] if x.get('sector')}
        self.mines = mining(registry,rows)
        coverage = [x for x in rows if re.search(r'\b(real estate|housing|mortgages?|landlords?|rental market|property prices|property market|reit)\b',x['title'],re.I)
                    and not re.search(r'\b(killed|kill|murder\w*|beaten|death|dead|stabb\w*|arrest\w*|assault\w*|court)\b',x['title'],re.I)]
        if coverage:
            pictured = [x for x in coverage if x.get('image')]
            add('property.html','<div class="prop-movers">',property_news((pictured if len(pictured)>=4 else coverage)[:4]))
        self.jobs = jobs(registry,page)
        city_pages(self.jobs,schools(),rows)
        commodities = read('commodities')
        stamp = commodities['fetched_at'][:10]
        add('markets.html','<div class="markets-grid markets-grid--commodities" id="marketsCommodities">','<p class="service-result">Historical quotes · '+stamp+'</p>')
        add('mining/index.html','<div class="mn-filterbar">','<div class="service-panel"><p>'+a('Historical commodity prices · '+stamp,'/markets#commodities')+' · '+a('Mining vacancies','/jobs?industry=Mining')+'</p></div>')
        add('jobs.html','<div class="jobs-filter-bar">','<p class="service-result">Browse '+a('hiring employers','/employers/')+'. Industry filters use keywords in the vacancy. Pay and deadlines appear as supplied by employers.</p>')
        add('schools/index.html','</body>','<script defer src="/js/compare.js"></script>')

    def profile(self,ticker,info,price,change,day,volume):
        slug = info['slug']
        ex = info['exchange']
        values = [(d,v/(100 if ex=='ZSE' else 1)) for d,v in sorted(self.history.get(ticker,{}).items())]
        sector = self.sectors.get(slug) if ex=='ZSE' else None
        self.profiles[ticker] = dict(name=info['name'],market=ex,price=price,change=change,date=day or '—',
                                     volume=volume,sector=sector or info.get('wp_industry') or '—',url='/companies/'+slug+'/')
        body = chart(values,'Closing price · '+('ZWG' if ex=='ZSE' else 'USD'),4)
        body += '<p>'+a('Compare with another company','/companies/?compare='+ticker)+'</p>'
        if self.mines[slug]:
            body += listblock('Mines in the directory',self.mines[slug])
        reports = sorted(self.reports[ticker],reverse=True)
        if reports:
            body += '<div class="market-notices">'+listblock('Financial reports via Mosi Market',[x[1] for x in reports[:4]])+'</div>'
        docs = sorted(self.docs[ticker],reverse=True)
        if docs:
            body += '<div class="market-notices">'+listblock('Results and announcements via Mosi Market',[x[1] for x in docs[:8]])+'</div>'
        return body

    def comparison(self):
        Path('data/company-comparison.json').write_text(json.dumps(self.profiles,ensure_ascii=False))
        groups = defaultdict(list)
        for ticker,p in self.profiles.items():
            if p['market']=='ZSE' and p['date']!='—' and p['change']!='—':
                if sector:=self.sectors.get(p['url'].split('/')[-2]):
                    groups[sector,p['date']].append(float(p['change'][:-1]))
        sector_rows = [f'<tr><td>{esc(sector)}<small>{day}</small></td><td>{len(changes)}</td><td>{sum(changes)/len(changes):+.2f}%</td></tr>'
                       for (sector,day),changes in sorted(groups.items()) if len(changes)>=2]
        body = '<details id="company-compare" class="service-panel"><summary>Compare companies</summary><div class="service-controls"></div><div class="service-comparison"></div></details><script defer src="/js/compare.js"></script>'
        if sector_rows:
            body += '<details class="service-panel"><summary>ZSE sector performance</summary><p class="desk-credit">Simple average daily change for matched companies with quotes on the same date. Only groups of two or more are shown. Sector classifications from African Markets.</p><table class="desk-table"><thead><tr><th>Sector</th><th>Companies</th><th>Mean</th></tr></thead><tbody>'+''.join(sector_rows)+'</tbody></table></details>'
        return body


def south_africa(rows):
    # Use only coverage from this edition; the directories are Zimbabwe-specific.
    cities = {'johannesburg':'Johannesburg|Joburg|Soweto|Sandton','cape-town':'Cape Town|Western Cape',
              'durban':'Durban|eThekwini|KwaZulu-Natal','pretoria':'Pretoria|Tshwane','gqeberha':'Gqeberha|Port Elizabeth|Nelson Mandela Bay'}
    for slug,pattern in cities.items():
        path = Path('za',slug+'-news.html')
        local = [r for r in rows if re.search(r'\b('+pattern+r')\b',r['title']+' '+(r.get('summary') or ''),re.I)]
        blocks = []
        for label,keywords in [('Business and jobs','bank|employer|jobs|employment|investment|company|industrial|manufacturing|retail'),
                               ('Housing and development','property|homes|residential|housing|construction|mortgage'),
                               ('Schools and universities','education|school|university|students'),
                               ('Travel and transport','flights?|rail|airport|port|transport|traffic|tourism|hotels?')]:
            matches = [a(r['title'],r['url']) for r in local if re.search(r'\b('+keywords+r')\b',r['title'],re.I)]
            blocks.append(listblock(label,matches[:3]))
        if any(blocks):
            add(path,'<section class="city-context">','<section class="service-panel" id="local-guide"><h2>Local coverage</h2><div class="service-grid">'+''.join(blocks)+'</div></section>')
            add(path,'<h2 class="city-section-heading">Latest news','<a class="guide-jump" href="#local-guide">Browse local coverage by subject ↓</a>')


def article_linker(registry):
    # Match company names in plain paragraphs only. Never edit other links,
    # attributes, structured data or scripts. Cap links per article.
    names = {}
    for info in registry.values():
        short = re.sub(r' (PLC|Limited)$','',info['name'])
        for name in [info['name'],short,*info['aliases']]:
            if len(name)>=3:
                names[name.lower()] = '/companies/'+info['slug']+'/'
    tokens = re.compile(r'\b(?:'+'|'.join(map(re.escape,sorted(names,key=len,reverse=True)))+r')\b',re.I)
    def apply(doc):
        seen = set()
        start = doc.find('<div class="article-body')
        if start<0:
            return doc
        end = doc.find('</article>',start)
        if end<0:
            return doc
        def replace(match):
            url = names[match[0].lower()]
            if url in seen or len(seen)>=3:
                return match[0]
            seen.add(url)
            return a(match[0],url)
        def paragraph(match):
            return '<p>'+tokens.sub(replace,match[1])+'</p>'
        body = re.sub(r'<p>([^<>]+)</p>',paragraph,doc[start:end])
        return doc[:start]+body+doc[end:]
    return apply


if __name__=='__main__':
    # Scheduled snapshots append one close per ticker and trading date.
    from build_navigation import api
    data = read('mosi-closes')
    for exchange in ('ZSE','VFEX'):
        update_closes(data,exchange,api('market/snapshot?exchange='+exchange))
    Path('data/mosi-closes.json').write_text(json.dumps(data,indent=2)+'\n')
