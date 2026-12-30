"""Zimbabwe sport. Render from verified schedules and our existing news index."""
import json
import re
from datetime import datetime, timedelta, timezone
from html import escape as e
from pathlib import Path
from urllib.parse import urlparse
from zoneinfo import ZoneInfo

from build_static_pages import BASE_URL, page_head, page_nav, page_footer

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'sport'
DATA = ROOT / 'data/sport'
CAT = ZoneInfo('Africa/Harare')
INDIA = 'india-odis'
CWC = 'cricket-world-cup-2027'
RWC = 'rugby-world-cup-2027'
CAF = 'afcon-2027'
BCCI = 'https://www.bcci.tv/series/international/c348c2a2-885d-4261-ba60-0af0c6ebf4ec/zimbabwe-in-india-9062'
ICC = 'https://www.icc-cricket.com/media-releases/fixture-schedule-announced-for-icc-men-s-cricket-world-cup-2027'
SQUAD = 'https://www.icc-cricket.com/tournaments/icc-cricket-world-cup-2027/news/zimbabwe-name-squad-for-odi-series-in-india'
RUGBY = 'https://experiences.rugbyworldcup.com/rwc2027/hospitality-packages/browse-by-team/zimbabwe'
AFRICA = 'https://www.afrofootball.com/stage/africa-cup-2027-qualifiers-group-e.html'
TOURS = {
    INDIA: ('Cricket', 'Zimbabwe in India', 'Raza’s men play three one-day internationals in seven days. Eden Gardens opens the series before the teams travel to Hyderabad and Mumbai.', BCCI),
    CWC: ('Cricket', 'Cricket World Cup 2027', 'Zimbabwe’s five group matches take the Chevrons from Bulawayo to Harare and on to Victoria Falls, where they meet India on 24 October.', ICC),
    RWC: ('Rugby', 'Rugby World Cup 2027', 'The Sables return to the men’s World Cup after 36 years. Two matches in Adelaide precede a trip to Townsville to face Tonga.', RUGBY),
    CAF: ('Football', 'AFCON 2027 qualifying', 'The Warriors face Sierra Leone at home and DR Congo away in the March qualifying window. The top two in Group E advance to the finals in East Africa.', AFRICA)
}
# Local stadium times. A date without a time stays an all-day calendar event.
GAMES = [
    (INDIA,'01-03 14:00','India','Eden Gardens, Kolkata','Asia/Kolkata','1st ODI'),
    (INDIA,'01-06 14:00','India','Rajiv Gandhi International Stadium, Hyderabad','Asia/Kolkata','2nd ODI'),
    (INDIA,'01-09 14:00','India','Wankhede Stadium, Mumbai','Asia/Kolkata','3rd ODI'),
    (RWC,'10-02 12:15','Wales','Adelaide Oval, Adelaide','Australia/Adelaide','Pool stage'),
    (RWC,'10-08 20:15','England','Adelaide Oval, Adelaide','Australia/Adelaide','Pool stage'),
    (RWC,'10-15 20:15','Tonga','North Queensland Stadium, Townsville','Australia/Brisbane','Pool stage'),
    (CWC,'10-09','Qualifier','Bulawayo','Africa/Harare','Group stage'),
    (CWC,'10-11','Afghanistan','Bulawayo','Africa/Harare','Group stage'),
    (CWC,'10-15','Australia','Harare','Africa/Harare','Group stage'),
    (CWC,'10-19','Pakistan','Harare','Africa/Harare','Group stage'),
    (CWC,'10-24','India','Mosi-oa-Tunya Stadium, Victoria Falls','Africa/Harare','Group stage')
]
PLAYERS = {
    'Football': ['Marshall Munetsi','Jordan Zemura','Tawanda Chirewa','Munashe Garananga','Tawanda Maswanhise','Andy Rinomhota','Bill Antonio','Marvelous Nakamba','Daniel Msendami','Admiral Muskwe','Tivonge Rushesha','Tawanda Chavunduka','Sean Fusire'],
    'Rugby': ['Hilton Mudariki','Tinotenda Mavesere','Tapiwa Mafura','Eddie Sigauke','Kudakwashe Nyakuhwa','Ian Prior'],
    'Cricket': ['Sikandar Raza','Blessing Muzarabani','Richard Ngarava','Brian Bennett','Ryan Burl','Ben Curran','Brendan Taylor','Tadiwanashe Marumani']
}

ART = {INDIA:'cricket', CWC:'cricket', RWC:'rugby', CAF:'afcon', 'football':'psl', 'zimbabweans-abroad':'stadium'}
ALT = {'cricket':'Floodlit cricket ground at dusk','rugby':'Rugby posts in a floodlit stadium','afcon':'Africa Cup of Nations 2027 artwork',
       'psl':'Premier Soccer League match in Zimbabwe','stadium':'Football crowd in a full stadium'}
TALL = {'cricket','rugby','afcon'}

def pic(art, cls='mtpic', eager=False):
    tall = f'<source media="(max-width:740px)" srcset="/img/sport/{art}-tall-780.jpg">' if art in TALL and cls=='mthero-pic' else ''
    load = 'fetchpriority="high"' if eager else 'loading="lazy"'
    return (f'<picture class="{cls}">{tall}<img src="/img/sport/{art}-900.jpg" srcset="/img/sport/{art}-900.jpg 900w, /img/sport/{art}-1800.jpg 1800w" '
            f'sizes="(max-width:740px) 100vw, 1240px" alt="{ALT[art]}" {load} decoding="async"></picture>')

HOURS = {INDIA:9, CWC:9, RWC:2, CAF:2}
CODE = {INDIA:'Cricket', CWC:'Cricket', RWC:'Rugby', CAF:'Football'}
COUNTRY = {INDIA:'IN', CWC:'ZW', RWC:'AU', CAF:'ZW'}
HOST = {INDIA:'India', CWC:'Zimbabwe'}
ORGANISER = {INDIA:'Board of Control for Cricket in India', CWC:'International Cricket Council', RWC:'World Rugby', CAF:'Confederation of African Football'}

def clock_attrs(g):
    if not g['timed']:
        return ''
    end = g['start'] + timedelta(hours=HOURS[g['tour']])
    utc = lambda d: d.astimezone(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    return f' data-start="{utc(g["start"])}" data-end="{utc(end)}"' + (' data-done' if g['result'] else '')

def event_ld(g, desc):
    team = lambda n: {'@type':'SportsTeam','name':n}
    venue, _, city = g['venue'].partition(', ')
    ev = {'@type':'SportsEvent','name':f"Zimbabwe v {g['opp']} · {g['kind']}",'description':desc,
          'startDate': g['start'].isoformat() if g['timed'] else g['start'].date().isoformat(),
          'eventStatus':'https://schema.org/EventScheduled','eventAttendanceMode':'https://schema.org/OfflineEventAttendanceMode',
          'sport':CODE[g['tour']],'url':BASE_URL+'/sport/'+g['key'],
          'image':[BASE_URL+'/img/sport/'+ART[g['tour']]+'-1800.jpg'],
          'location':{'@type':'Place','name':venue if city else g['venue'],'address':{'@type':'PostalAddress','addressLocality':city or g['venue'],'addressCountry':COUNTRY[g['tour']]}},
          'organizer':{'@type':'Organization','name':ORGANISER[g['tour']]},
          'superEvent':{'@type':'SportsEvent','name':TOURS[g['tour']][1]}}
    if g['timed']:
        ev['endDate'] = (g['start'] + timedelta(hours=HOURS[g['tour']])).isoformat()
    host = HOST.get(g['tour'])
    if host == 'Zimbabwe' or g['opp'] == host:
        ev['homeTeam'], ev['awayTeam'] = (team('Zimbabwe'), team(g['opp'])) if host == 'Zimbabwe' else (team(g['opp']), team('Zimbabwe'))
    else:
        ev['competitor'] = [team('Zimbabwe'), team(g['opp'])]
    return ev

def ld(events):
    data = events[0] if len(events) == 1 else {'@graph': events}
    data = {'@context':'https://schema.org', **data}
    return '<script type="application/ld+json">' + json.dumps(data, ensure_ascii=False).replace('</', '<\\/') + '</script>'

STRIP_CSS = ('<style>.mtsport-strip{display:flex;gap:10px;align-items:baseline;flex-wrap:wrap;width:min(1240px,94%);margin:10px auto 0;padding:10px 0;'
             'border-bottom:1px solid #ae101d;font:14px/1.35 Arial,sans-serif;color:#201c1c;text-decoration:none}'
             '.mtsport-strip b{font:400 19px/1.2 Georgia,serif;letter-spacing:-.02em}.mtsport-strip span{color:#575750}'
             '.mtsport-strip .mtstate{color:#ae101d;font-weight:600}.mtsport-strip .mtstate.live:before{content:"";display:inline-block;width:7px;height:7px;'
             'border-radius:50%;background:#ae101d;margin-right:6px;vertical-align:1px}.mtsport-strip:hover b{color:#ae101d}</style>')

def home_strip(gs, now):
    path = ROOT/'index.html'
    if not path.exists():
        return
    html = re.sub(r'<!--mtsport-->.*?<!--/mtsport-->', '', path.read_text(), flags=re.S)
    near = [g for g in gs if g['timed'] and g['start'] - timedelta(hours=36) <= now <= g['start'] + timedelta(hours=HOURS[g['tour']] + 18)]
    if near and '<main>' in html:
        g = near[0]
        state = e(g['result']) if g['result'] else ''
        snippet = (f'<!--mtsport-->{STRIP_CSS}<a class="mtsport-strip" href="/sport/{g["key"]}"{clock_attrs(g)} data-window="36">'
                   f'<span>{CODE[g["tour"]]} · {e(g["kind"])}</span><b>Zimbabwe v {e(g["opp"])}</b>'
                   f'<span class="mtstate">{state}</span></a><script defer src="/js/sport-clock.js?v=1"></script><!--/mtsport-->')
        html = html.replace('<main>', '<main>' + snippet, 1)
    path.write_text(html)

def read(path):
    return json.loads(path.read_text())

def matches():
    updates = read(DATA/'india.json') if (DATA/'india.json').exists() else {}
    games=[]
    for tour,day,opp,venue,zone,kind in GAMES:
        key = tour+'-'+day[:5]
        stamp = datetime.fromisoformat('2027-'+day).replace(tzinfo=ZoneInfo(zone))
        update = updates.get(kind,{}) if tour==INDIA else {}
        if update:
            stamp = datetime.fromisoformat(update['utc'].replace('Z','+00:00')).astimezone(ZoneInfo(zone))
            venue = update['venue']
        games.append(dict(key=key,tour=tour,opp=opp,venue=venue,kind=kind,start=stamp,
                          timed=' ' in day,result=update.get('result',''),url=update.get('url',TOURS[tour][3])))
    return sorted(games,key=lambda g:g['start'])

def calendar(games):
    lines=['BEGIN:VCALENDAR','VERSION:2.0','PRODID:-//Mutapa Times//Zimbabwe sport//EN','X-WR-CALNAME:Zimbabwe sport']
    for g in games:
        d=g['start']
        date = d.astimezone(timezone.utc).strftime(':%Y%m%dT%H%M%SZ') if g['timed'] else d.strftime(';VALUE=DATE:%Y%m%d')
        lines+=['BEGIN:VEVENT','UID:'+g['key']+'@mutapatimes.com','DTSTAMP:20261230T000000Z','DTSTART'+date,
                'SUMMARY:Zimbabwe v '+g['opp']+' - '+g['kind'],'LOCATION:'+g['venue'].replace(',',r'\,'),
                'URL:'+BASE_URL+'/sport/'+g['key'],'END:VEVENT']
    lines+=['END:VCALENDAR']
    (OUT/'zimbabwe.ics').write_bytes(('\r\n'.join(lines)+'\r\n').encode())

def day(iso):
    d=datetime.fromisoformat(iso[:10])
    return d.strftime('%B ')+str(d.day)+d.strftime(', %Y')

def stamp(g):
    d=g['start'].astimezone(CAT)
    if not g['timed']:
        return d.strftime('%a %d %b %Y')+' · Time TBC'
    return '<time datetime="'+d.isoformat()+'">'+d.strftime('%a %d %b %Y · %H:%M CAT')+'</time>'

def link(key,txt):
    return f'<a href="/sport/{key}">{txt}</a>'

def row(g):
    title='Zimbabwe v '+e(g['opp'])
    return f'<a href="/sport/{g["key"]}"{clock_attrs(g)}><span>{stamp(g)} <em class="mtstate"></em></span><strong>{title}</strong><span>{e(g["result"] or g["venue"])}</span></a>'

def panel(gs):
    return '<div class="mtgames">'+''.join(row(g) for g in gs)+'</div>'

def table(head,rows,cls='mtstand'):
    return '<div class="mttable '+cls+'"><table><thead><tr>'+''.join('<th>'+k+'</th>' for k in head.split())+'</tr></thead><tbody>'+''.join('<tr>'+''.join('<td>'+e(str(x))+'</td>' for x in r)+'</tr>' for r in rows)+'</tbody></table></div>'

def news():
    records=[]
    seen=set()
    for a in read(ROOT/'content/articles/index.json'):
        title=a.get('title','')
        url=a.get('source_url','') or ''
        if a.get('source_type')!='wire':
            continue
        if not re.search(r'Zimbabwe|Zim\b|Harare|Bulawayo|Sables|Warriors|Chevrons|ZIFA|Highlanders|Dynamos|Scottland|Caps United|ZimCric|PSL|Mighty Warriors',title,re.I) and not any(n.lower() in title.lower() for names in PLAYERS.values() for n in names):
            continue
        if re.search(r'cricket|\bODIs?\b|Chevrons|T20|wickets|batsman|batter|\bICC\b',title,re.I): code='Cricket'
        elif re.search('rugby|Sables|sevens|Cheetahs',title,re.I): code='Rugby'
        elif re.search('soccer|football|Warriors|ZIFA|goalkeeper|Highlanders|Dynamos|Scottland|PSL|AFCON|CAPS United',title,re.I): code='Football'
        elif any(n.lower() in title.lower() for group in PLAYERS.values() for n in group):
            code=next(k for k,v in PLAYERS.items() if any(n.lower() in title.lower() for n in v))
        elif a.get('category')=='Sport': code='Sport'
        else: continue
        if re.search('match squads|related videos|table & standings|casino|betting|odds|prediction|free stream|promo code',title,re.I):continue
        if not url and re.fullmatch('[a-z0-9-]+',a.get('slug','')):
            article=ROOT/'articles'/(a['slug']+'.html')
            if article.exists():
                match=re.search(r'<a href="(https?://[^"]+)"[^>]*>Read original',article.read_text())
                if match:
                    from html import unescape
                    url=unescape(match[1])
        if urlparse(url).scheme not in ('https','http') or url in seen:continue
        seen.add(url)
        records.append((a['date'][:10],code,title,url,(a.get('author') or 'Source') if urlparse(url).hostname=='news.google.com' else urlparse(url).hostname or 'Source'))
    return sorted(records,reverse=True)

def stories(records):
    return '<div class="mtreads">'+''.join(f'<a href="{e(url)}"><small>{code} · {e(host.removeprefix("www."))} · {day(date)}</small>{e(title)}</a>' for date,code,title,url,host in records)+'</div>'

def tracked(records):
    out='<input id="mtsearch" type="search" placeholder="Player" aria-label="Player"><p id="mtcount" aria-live="polite"></p>'
    for code,names in PLAYERS.items():
        for name in names:
            items=[a for a in records if name.lower() in a[2].lower()][:5]
            if items:
                out+=f'<details class="mtplayer"><summary>{name} <small>{code} · {len(items)}</small></summary>{stories(items)}</details>'
    return out

def hubnav():
    return '<nav class="mt-secondary mtlinks" aria-label="In this section">'+''.join(link(k,v[1].replace(' 2027','').replace(' qualifying','')) for k,v in TOURS.items())+link('football','League tables')+link('caf','CAF releases')+link('zimbabweans-abroad','Player watch')+'</nav>'

def page(key,title,desc,body,og=None):
    slug='/sport'+('/'+key if key else '')
    depth=int(bool(key))
    h=page_head(title+' | The Mutapa Times',desc,BASE_URL+slug,'website',BASE_URL+(f'/img/sport/{og}-1800.jpg' if og else '/img/sport-desk.png'),depth=depth,robots='noindex, follow' if key=="caf" or key.endswith(tuple(g[1][:5] for g in GAMES)) else 'index, follow',pfx='')
    h+=page_nav(active='sport',depth=depth,pfx='',region='zw')
    h=h.replace('</head>','<link rel="stylesheet" href="/css/sport-desk.css?v=5"></head>')
    h+=hubnav()+'<main class="desk mtdesk">'+body+'</main>'
    h+=page_footer(depth=depth,extra_scripts='<script defer src="/js/sport-clock.js?v=1"></script><script defer src="/js/sport-desk.js?v=3"></script>',pfx='',region='zw')
    (ROOT/(slug[1:]+'.html')).write_text(h)

def group():
    return '<h2>Group E after four matches</h2>'+table('Team P W D L GD Pts',[['DR Congo',4,3,1,0,'+5',10],['Zimbabwe',4,2,1,1,'+3',7],['Equatorial Guinea',4,1,1,2,'−4',4],['Sierra Leone',4,0,1,3,'−4',1]])+'''
    <p>Zimbabwe can reach ten points by beating Sierra Leone. Equatorial Guinea can finish on ten at most. The Warriors took four points from the two matches between them.</p>
    <h2>Try the final two matches</h2>
    <div class="mtsim"><label>Home to Sierra Leone <select><option value="3">Win</option><option value="1">Draw</option><option value="0">Loss</option></select></label>
    <label>Away to DR Congo <select><option value="1">Draw</option><option value="3">Win</option><option value="0">Loss</option></select></label>
    <output aria-live="polite"></output></div>
    <h2>Warriors results</h2>'''+table('Date Home Score Away',cls='mtresults',rows=[['24 Sep','Sierra Leone','2–3','Zimbabwe'],['28 Sep','Zimbabwe','1–2','DR Congo'],['12 Nov','Equatorial Guinea','0–0','Zimbabwe'],['16 Nov','Zimbabwe','3–0','Equatorial Guinea']])+'''<p class="mtmore"><a href="/articles/2026-08-20-spaniard-catala-warriors-ten-year-promise.html">Catalá, the Warriors and a ten-year promise →</a></p>'''

def tours():
    return '<div class="mttours">'+''.join(link(k,f'{pic(ART[k])}<small>{label}</small><strong>{TOURS[k][1]}</strong><span>{txt} →</span>') for k,label,txt in [
        (CAF,'Football · Group E','Warriors points calculator'),(RWC,'Rugby · Australia','Sables kick-off times'),(CWC,'Cricket · Zimbabwe','Venues and travel guides')])+'</div>'

def league(full=False):
    d=read(DATA/'castle-lager-psl.json')
    html='<h2>Castle Lager PSL · '+e(d['season'])+'</h2>'
    if d['season']=='2026':
        archive=read(DATA/'psl-final-2026.json')
        results=[[name,w+t+l,w,t,l,gf-ga,w*3+t] for name,w,t,l,gf,ga in archive['rows']]
        html+=table('Club P W D L GD Pts',results if full else results[:5])
        html+=('<p>Final standings, including the MWOS win awarded against Manica Diamonds.</p>' if full else '<p class="mtmore">'+link('football','All 18 clubs →')+'</p>')
    else:
        if d['table']:
            html+=table('Club P W D L GD Pts',[[r[k] for k in ('team','played','win','draw','loss','gd','points')] for r in d['table']])
        html+='<p><small>Updated '+day(d['updated'])+'</small></p>'
    for k in ['castle-lager-psl','dstv-premiership','premier-league']:
        f=DATA/(k+'.json')
        if f.exists():
            club=read(f)
            html+='<p class="mtmore">'+link(k,e(club['name'])+' fixtures →')+'</p>'
    return html

def caf_links(rows):
    return '<div class="mtreads">'+''.join(
        f'<a href="{e(r["url"])}" data-year="{e(r["date"][:4])}"><small>CAF · {day(r["date"])}</small>{e(r["title"])}</a>'
        for r in rows)+'</div>'

def caf_archive(rows):
    years=sorted({r['date'][:4] for r in rows},reverse=True)
    choices=''.join(f'<option>{year}</option>' for year in years)
    page('caf','CAF press releases','Search official Confederation of African Football announcements by headline and year.',f"""
    <nav class="mt-path" aria-label="Breadcrumb"><a href="/sport">Sport</a></nav><h1>CAF press releases</h1>
    <div id="cafcontrols" hidden>
      <input id="cafterm" aria-label="Search CAF headlines" type="search" placeholder="Search headlines">
      <select id="cafyear" aria-label="Publication year"><option value="">All years</option>{choices}</select>
      <button type="button" id="cafreset">Clear</button>
      <p id="cafcount" role="status"></p>
    </div>
    <div id="cafitems">{caf_links(rows)}</div>
    <button id="cafmore" type="button" hidden>Show more</button>""")

def build():
    sitemap=ROOT/'sitemap.xml'
    xml=sitemap.read_text()
    for slug in [*TOURS,'football','zimbabweans-abroad']:
        loc=BASE_URL+'/sport/'+slug
        if '<loc>'+loc+'</loc>' not in xml:
            xml=xml.replace('</urlset>',f'  <url><loc>{loc}</loc></url>\n</urlset>')
    sitemap.write_text(xml)
    OUT.mkdir(exist_ok=True)
    now=datetime.now(CAT)
    gs=matches()
    calendar(gs)
    arts=news()
    releases=read(DATA/'caf-press.json')
    caf_archive(releases)
    latest='<h2>CAF press releases</h2>'+caf_links(releases[:3])+'<p class="mtmore">'+link('caf','All CAF releases →')+'</p>'

    actions='<div class="mtactions"><a href="/sport/zimbabwe.ics" download>Add to calendar</a><button type="button" id="mtzone" aria-pressed="false">Local time</button></div>'
    recent=lambda sport: '<h2>From the sports pages</h2>'+stories([r for r in arts if r[1]==sport][:6]) if any(r[1]==sport for r in arts) else ''
    future=[g for g in gs if g['start'].astimezone(CAT).date()>=now.date() and not g['result']]
    hero=''
    if future:
        g=future[0]
        art=ART[g['tour']]
        hero=f'''<section class="mthero mthero--photo {g['tour']}"{clock_attrs(g)}>{pic(art,'mthero-pic',True)}<div><small>{TOURS[g['tour']][1]} · {g['kind']} <em class="mtstate"></em></small>
        <h2>Zimbabwe <i>v</i> {g['opp']}</h2><p>{stamp(g)}<br>{e(g['venue'])}</p>
        {link(g['key'],'Match centre →')}</div></section>'''
    lead='<nav class="mt-path" aria-label="Breadcrumb"><a href="/">Zimbabwe</a></nav><h1>Sport</h1>'+actions+hero
    march = link(CAF,'March · Warriors qualifying scenarios →') if now.date().isoformat()<'2027-03-23' else link(CAF,'Warriors qualifying archive →')
    lead+='<div class="mtsplit"><div><h2>On the calendar</h2>'+panel(future[:3])+'<p class="mtmore">'+march+'</p></div>'
    lead+='<div><h2>Latest coverage</h2>'+stories(arts[:3])+'</div></div>'
    if any(g['result'] for g in gs):
        lead+='<h2>Latest results</h2>'+panel([g for g in reversed(gs) if g['result']][:3])
    lead+='<h2>Zimbabwe in 2027</h2>'+tours()
    lead+='<h2>Fixtures &amp; results</h2><div class="mtfilters">'+''.join(f'<button data-filter="{k}" aria-pressed="{str(not k).lower()}">{n}</button>' for k,n in [('', 'All dates'),(INDIA,'India series'),(RWC,'Rugby World Cup'),(CWC,'Cricket World Cup')])+'</div>'
    lead+='<div id="mtschedule">'+''.join(f'<div data-tour="{g["tour"]}">{panel([g])}</div>' for g in gs)+'</div>'
    lead+='<div class="mtsplit"><div>'+league()+'</div><div><h2>Zimbabweans abroad</h2>'+stories([r for r in arts if any(n.lower() in r[2].lower() for group in PLAYERS.values() for n in group)][:3])+'<p class="mtmore">'+link('zimbabweans-abroad','Player watch →')+'</p></div></div>'
    lead+=latest
    lead+='<h2>From our archive</h2><a class="mtarchive" href="/articles/2026-08-20-spaniard-catala-warriors-ten-year-promise.html"><img loading="lazy" src="/img/uploads/catala-warriors-jersey.jpg" alt="Catalá with the Warriors jersey">Spaniard Catalá handed the Warriors, and a ten-year promise</a>'
    lead+='<h2>More from the sports pages</h2>'+stories(arts[3:12])
    home_strip(gs, now)
    page('', 'Zimbabwe sport, fixtures and results','Follow Zimbabwe cricket, rugby and football with World Cup calendars, Warriors qualifying results, league tables and player news.',lead,og=ART[future[0]['tour']] if future else None)
    page('football','Football in Zimbabwe','Castle Lager PSL table and football coverage from Zimbabwe.',og='psl',body='<nav class="mt-path" aria-label="Breadcrumb"><a href="/sport">Sport</a></nav><h1>Football</h1>'+pic('psl','mtpic mtlead')+'<p class="mtmore">'+link(CAF,'Warriors · AFCON group table →')+'</p>'+league(full=True)+latest+recent('Football'))
    page('zimbabweans-abroad','Zimbabweans abroad and player news','Track coverage of Zimbabwean cricketers, footballers and rugby players.','<nav class="mt-path" aria-label="Breadcrumb"><a href="/sport">Sport</a></nav><h1>Player watch</h1>'+pic('stadium','mtpic mtlead')+tracked(arts),og='stadium')
    for k,(sport,name,desc,url) in TOURS.items():
        batch=[g for g in gs if g['tour']==k]
        html=f'<nav class="mt-path" aria-label="Breadcrumb"><a href="/sport">Sport</a></nav><h1>{name}</h1><p class="mtintro">{desc}</p>'+pic(ART[k],'mtpic mtlead')
        if batch:html=ld([event_ld(g,desc) for g in batch])+html+actions+panel(batch)
        if k==CAF:
            relevant=[r for r in releases if re.search(r'AFCON|Africa Cup of Nations',r['title'],re.I) and '2027' in r['title']]
            html+=group()+'<h2>CAF announcements</h2>'+caf_links(relevant[:3])+'<p class="mtmore">'+link('caf','All CAF releases →')+'</p>'
        if k==RWC:html+='<h2>Watching from Zimbabwe</h2><p>Adelaide changes its clocks between the Wales and England games. The opening match starts at 04:45 in Harare. England kick off against the Sables at 11:45. Townsville stays on Queensland time, putting the Tonga match at 12:15 in Zimbabwe.</p>'
        if k==INDIA:html+=f'<h2>Zimbabwe’s ODI squad</h2><p>Sikandar Raza (captain), Brian Bennett, Ryan Burl, Ben Curran, Brad Evans, Innocent Kaia, Wessly Madhevere, Tadiwanashe Marumani, Wellington Masakadza, Ernest Masuku, Blessing Muzarabani, Antum Naqvi, Newman Nyamhuri, Brendan Taylor and Tafadzwa Tsiga.</p><p class="mtmore"><a href="{SQUAD}">ICC squad announcement ↗</a></p>'
        if k==CWC:html+='<h2>Following Zimbabwe across three cities</h2><p>Bulawayo hosts the first two games only two days apart. The team moves to Harare for Australia and Pakistan before the group finale in Victoria Falls.</p>'+''.join(f'<p><a href="/articles/2026-06-02-where-to-stay-in-{city.lower().replace(" ","-")}.html">Where to stay in {city} →</a></p>' for city in ['Bulawayo','Harare','Victoria Falls'])+'<p><a href="/flights/">Flights to Zimbabwe →</a></p>'
        html+=f'<p class="mtmore"><a href="{url}">Official schedule ↗</a></p>'+recent(sport)
        page(k,name+' · Zimbabwe',desc,html,og=ART[k])
    for g in gs:
        sport,name,desc,url=TOURS[g['tour']]
        title='Zimbabwe v '+g['opp']
        text=ld([event_ld(g,desc)])+f'<nav class="mt-path" aria-label="Breadcrumb">{link(g["tour"],name)}</nav><h1>{title}</h1><p class="mtclock"{clock_attrs(g)}><small>{g["kind"]} <em class="mtstate"></em></small></p><p class="mtintro">{stamp(g)}<br>{e(g["venue"])}</p>'+pic(ART[g['tour']],'mtpic mtlead')
        if g['result']:text+=f'<h2>{e(g["result"])}</h2>'
        if g['timed']:text+='<p><small>Local time '+g['start'].strftime('%H:%M %Z')+'</small></p>'
        text+=actions+f'<p class="mtmore"><a href="{e(g["url"])}">Match details ↗</a></p>'
        text+='<h2>Also in this competition</h2>'+panel([a for a in gs if a!=g and a['tour']==g['tour']])+recent(sport)
        page(g['key'],title+' · '+name,desc,text,og=ART[g['tour']])

if __name__=='__main__':
    build()
