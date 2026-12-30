"""Zimbabwe sport. Render from verified schedules and our existing news index."""
import json
import re
from datetime import datetime, timedelta, timezone
from html import escape as e
from pathlib import Path
from urllib.parse import urlparse, urlencode, quote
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
SQUAD_INDIA = ['Sikandar Raza','Brian Bennett','Ryan Burl','Ben Curran','Brad Evans','Innocent Kaia','Wessly Madhevere','Tadiwanashe Marumani','Wellington Masakadza','Ernest Masuku','Blessing Muzarabani','Antum Naqvi','Newman Nyamhuri','Brendan Taylor','Tafadzwa Tsiga']
CRIC_ALIAS = {'Wessly Madhevere':'Wesley Madhevere'}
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
REGISTER = json.loads((DATA/'players.json').read_text())['players']
PLAYERS = {}
for _p in REGISTER:
    PLAYERS.setdefault(_p['sport'], []).append(_p['name'])
SPELL = sorted([(n, p['name'], p['sport']) for p in REGISTER for n in [p['name'], *p.get('aliases', [])]], key=lambda x: -len(x[0]))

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

def span(g):
    if g['timed']:
        f=lambda d: d.astimezone(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
        return f(g['start']), f(g['start']+timedelta(hours=HOURS[g['tour']]))
    d=g['start'].date()
    return d.strftime('%Y%m%d'), (d+timedelta(days=1)).strftime('%Y%m%d')

def vevent(g):
    a,b=span(g)
    kind='' if g['timed'] else ';VALUE=DATE'
    return ['BEGIN:VEVENT','UID:'+g['key']+'@mutapatimes.com','DTSTAMP:20261230T000000Z','DTSTART'+kind+':'+a,'DTEND'+kind+':'+b,
            'SUMMARY:Zimbabwe v '+g['opp']+' - '+g['kind'],'LOCATION:'+g['venue'].replace(',',r'\,'),
            'URL:'+BASE_URL+'/sport/'+g['key'],'END:VEVENT']

def calendar(games):
    head=['BEGIN:VCALENDAR','VERSION:2.0','PRODID:-//Mutapa Times//Zimbabwe sport//EN']
    write=lambda path,lines: path.write_bytes(('\r\n'.join(lines)+'\r\n').encode())
    write(OUT/'zimbabwe.ics', head+['X-WR-CALNAME:Zimbabwe sport']+[l for g in games for l in vevent(g)]+['END:VCALENDAR'])
    for g in games:
        write(OUT/(g['key']+'.ics'), head+vevent(g)+['END:VCALENDAR'])

def when(g):
    d=g['start'].astimezone(CAT)
    return d.strftime('%a ')+str(d.day)+d.strftime(' %b')+(d.strftime(' · %H:%M CAT') if g['timed'] else '')

def gcal(g):
    a,b=span(g)
    return 'https://calendar.google.com/calendar/render?'+urlencode({'action':'TEMPLATE','text':f"Zimbabwe v {g['opp']} · {g['kind']}",
        'dates':a+'/'+b,'location':g['venue'],'details':BASE_URL+'/sport/'+g['key']})

def whatsapp(g):
    line=g['result'] or when(g)+' · '+g['venue']
    return 'https://wa.me/?text='+quote(f"Zimbabwe v {g['opp']} · {g['kind']}\n{line}\n{BASE_URL}/sport/{g['key']}")

def match_actions(g):
    return (f'<div class="mtactions"><a href="/sport/{g["key"]}.ics" download>Add to calendar</a>'
            f'<a href="{e(gcal(g))}" target="_blank" rel="noopener">Google Calendar</a>'
            f'<a href="{e(whatsapp(g))}" target="_blank" rel="noopener">Share on WhatsApp</a>'
            '<button type="button" id="mtzone" aria-pressed="false">Local time</button></div>')

FORM = json.loads((DATA/'form.json').read_text()) if (DATA/'form.json').exists() else {}
WATCH = json.loads((DATA/'broadcast.json').read_text()) if (DATA/'broadcast.json').exists() else {}
WORD = {'W':'Won','L':'Lost','D':'Drew'}

def dots(code):
    f=FORM.get(code)
    if not f:
        return ''
    items=''.join(f'<li class="mtf-{r["r"].lower()}" title="{e(r["text"])} v {e(r["opp"])}, {day(r["date"])}">'
                  f'<span aria-hidden="true">{r["r"]}</span><span class="vh">{WORD[r["r"]]} v {e(r["opp"])}</span></li>' for r in f['results'])
    return f'<div class="mtform"><small>{e(f["label"])}</small><ol>{items}</ol></div>'

def form_list(code):
    f=FORM.get(code)
    if not f:
        return ''
    rows=''.join(f'<li><b class="mtf-{r["r"].lower()}">{r["r"]}</b><span>v {e(r["opp"])} · {e(r["venue"])}</span><span>{e(r["text"])}</span><small>{day(r["date"])}</small></li>'
                 for r in reversed(f['results']))
    return f'<h2>Form</h2><p class="mtsub">{e(f["label"])}</p><ol class="mtformlist">{rows}</ol>'

def h2h(opp):
    d=FORM.get('h2h',{}).get(opp)
    if not d:
        return ''
    pct=lambda n: f'{n/d["played"]*100:.1f}%'
    nums=[(d['played'],'Played'),(d['zimbabwe'],'Zimbabwe'),(d['opponent'],e(opp)),(d['tied'],'Tied')]
    since=f' since {d["since"]}' if d.get('since') else ''
    return (f'<h2>Head to head</h2><p class="mtsub">Zimbabwe v {e(opp)} in {d["format"]}{since}</p><div class="mth2h">'
            +''.join(f'<div><b>{n}</b><small>{t}</small></div>' for n,t in nums)+'</div>'
            f'<div class="mth2h-bar" aria-hidden="true"><i style="width:{pct(d["zimbabwe"])}"></i><i style="width:{pct(d["tied"])}"></i><i></i></div>'
            +(f'<p class="mtnote">{e(d["last"])}.</p>' if d.get('last') else ''))

def watch(tour):
    rows=WATCH.get(tour)
    if not rows:
        return ''
    return '<h2>Where to watch</h2><dl class="mtwatch">'+''.join(f'<div><dt>{e(c)}</dt><dd>{e(w)}</dd></div>' for c,w in rows)+'</dl>'

def form_code(g):
    return CODE[g['tour']].lower()

def countdowns(gs, now):
    out=''
    for tour in (RWC, CWC):
        g=next((x for x in gs if x['tour']==tour and x['start']>now), None)
        if not g:
            continue
        days=(g['start'].astimezone(CAT).date()-now.date()).days
        out+=(f'<a href="/sport/{tour}" data-until="{g["start"].astimezone(CAT).date().isoformat()}"><b>{days}</b><small>days</small>'
              f'<strong>{TOURS[tour][1].replace(" 2027","")}</strong><span>Zimbabwe v {e(g["opp"])} · {when(g).split(" · ")[0]}</span></a>')
    return '<h2>Countdown</h2><div class="mtcountdown">'+out+'</div>' if out else ''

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
        if not re.search(r'Zimbabwe|Zim\b|Harare|Bulawayo|Sables|Warriors|Chevrons|ZIFA|Highlanders|Dynamos|Scottland|Caps United|ZimCric|PSL|Mighty Warriors',title,re.I) and not any(n.lower() in title.lower() for n,_,_ in SPELL):
            continue
        if re.search(r'cricket|\bODIs?\b|Chevrons|T20|wickets|batsman|batter|\bICC\b',title,re.I): code='Cricket'
        elif re.search('rugby|Sables|sevens|Cheetahs',title,re.I): code='Rugby'
        elif re.search('soccer|football|Warriors|ZIFA|goalkeeper|Highlanders|Dynamos|Scottland|PSL|AFCON|CAPS United',title,re.I): code='Football'
        elif any(n.lower() in title.lower() for n,_,_ in SPELL):
            code=next(sp for n,_,sp in SPELL if n.lower() in title.lower())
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
    return '<nav class="mt-secondary mtlinks" aria-label="In this section">'+''.join(link(k,v[1].replace(' 2027','').replace(' qualifying','')) for k,v in TOURS.items())+link('football','League tables')+link('caf','CAF releases')+link('zimbabweans-abroad','Players abroad')+link('castle-lager-psl','PSL')+link('cricket','Cricket records')+'</nav>'

TICKER=[]

def ticker_items(gs, now, arts):
    out=[]
    for g in [g for g in gs if g['start']>now-timedelta(hours=HOURS[g['tour']])][:3]:
        out.append({'n':f"Zimbabwe v {g['opp']}",'v':g['result'] or f"{g['kind']} · {when(g)}",'h':'/sport/'+g['key']})
    for g in [g for g in reversed(gs) if g['result']][:2]:
        out.append({'n':f"Zimbabwe v {g['opp']}",'v':g['result'],'h':'/sport/'+g['key']})
    for code,name,dest in (('cricket','Chevrons',INDIA),('football','Warriors',CAF),('rugby','Sables',RWC)):
        if FORM.get(code):
            out.append({'n':name+' form','v':' '.join(r['r'] for r in FORM[code]['results']),'h':'/sport/'+dest})
    for tour in (RWC, CWC):
        g=next((x for x in gs if x['tour']==tour and x['start']>now), None)
        if g:
            out.append({'n':TOURS[tour][1],'v':f"{(g['start'].astimezone(CAT).date()-now.date()).days} days",'h':'/sport/'+tour})
    psl=DATA/'psl-final-2026.json'
    if psl.exists():
        out.append({'n':'Castle Lager PSL 2026','v':read(psl)['rows'][0][0]+' champions','h':'/sport/football'})
    for date,code,title,url,host in arts[:3]:
        out.append({'n':code,'v':title,'h':url})
    return out

def crumbs(body, title, url):
    nav=re.search(r'<nav class="mt-path"[^>]*>(.*?)</nav>',body,re.S)
    if not nav:
        return ''
    items=[(re.sub(r'<[^>]+>','',t).strip(),BASE_URL+h if h.startswith('/') else h) for h,t in re.findall(r'<a href="([^"]+)">(.*?)</a>',nav.group(1))]
    items.append((title,url))
    return '<script type="application/ld+json">'+json.dumps({'@context':'https://schema.org','@type':'BreadcrumbList','itemListElement':[
        {'@type':'ListItem','position':i+1,'name':n,'item':u} for i,(n,u) in enumerate(items)]},ensure_ascii=False)+'</script>'

def page(key,title,desc,body,og=None,robots=None,crumb=None):
    slug='/sport'+('/'+key if key else '')
    depth=key.count('/')+1 if key else 0
    body=crumbs(body,crumb or title.split(':')[0].split(' · ')[0],BASE_URL+slug)+body
    h=page_head(title+' | The Mutapa Times',desc,BASE_URL+slug,'website',BASE_URL+(f'/img/sport/{og}-1800.jpg' if og else '/img/sport-desk.png'),depth=depth,robots=robots or ('noindex, follow' if key=="caf" else 'index, follow'),pfx='')
    h+=page_nav(active='sport',depth=depth,pfx='',region='zw')
    h=h.replace('</head>','<link rel="stylesheet" href="/css/sport-desk.css?v=9"></head>')
    h+=hubnav()+'<main class="desk mtdesk">'+body+'</main>'
    if TICKER:
        h+='<script>window.MT_SPORT_TICKER='+json.dumps(TICKER,ensure_ascii=False).replace('</','<\\/')+'</script>'
    h+=page_footer(depth=depth,extra_scripts='<script defer src="/js/sport-clock.js?v=3"></script><script defer src="/js/sport-desk.js?v=6"></script>',pfx='',region='zw')
    path=ROOT/(slug[1:]+'.html')
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(h)

# Weekly editions. The store is kept by the news workflow so past weeks stay as published.
EDITIONS=DATA/'editions.json'
START=datetime(2027,1,1).date()

def tracked_names(title):
    out=[]
    for n,name,sport in SPELL:
        if n.lower() in title.lower() and (name,sport) not in out:
            out.append((name,sport))
    return out

def player_news():
    """Last week's Google News headlines for each tracked player."""
    import urllib.request
    import xml.etree.ElementTree as ET
    from email.utils import parsedate_to_datetime
    out=[]
    for code,names in PLAYERS.items():
        for name in names:
            url='https://news.google.com/rss/search?'+urlencode({'q':f'"{name}" when:7d','hl':'en-GB','gl':'GB','ceid':'GB:en'})
            try:
                with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0'}),timeout=20) as r:
                    root=ET.fromstring(r.read())
            except Exception:
                continue
            for item in root.iter('item'):
                title=(item.findtext('title') or '').strip()
                source=(item.findtext('source') or 'Source').strip()
                title=title.removesuffix(' - '+source).strip()
                if name.lower() not in title.lower() or re.search(r'casino|betting|odds|prediction|free stream|promo code|fantasy|auction price|stats:|net worth|biography|wife|year ender',title,re.I):
                    continue
                try:
                    date=parsedate_to_datetime(item.findtext('pubDate')).astimezone(CAT).date().isoformat()
                except Exception:
                    continue
                out.append((date,code,title,item.findtext('link') or '',source))
    return out

def update_editions(now=None):
    now=now or datetime.now(CAT)
    store=read(EDITIONS) if EDITIONS.exists() else {'abroad':{},'weekend':{}}
    today=now.date()
    ready=lambda d: today>d or now.hour>=6
    gs=matches()
    monday=today-timedelta(days=today.weekday())
    if monday>=START and ready(monday) and monday.isoformat() not in store['abroad']:
        lo=(monday-timedelta(days=7)).isoformat()
        players={}
        for date,code,title,url,host in news()+player_news():
            if lo<=date<monday.isoformat():
                for n,c in tracked_names(title):
                    p=players.setdefault(n,{'code':c,'stories':[]})
                    if url not in {s[2] for s in p['stories']} and title.lower() not in {s[1].lower() for s in p['stories']}:
                        p['stories'].append([date,title,url,host])
        mon=datetime.combine(monday,datetime.min.time(),CAT)
        clubs=club_fixtures(mon-timedelta(days=7),mon,past=True)
        if sum(len(p['stories']) for p in players.values())>=3 or clubs:
            store['abroad'][monday.isoformat()]={'players':players,'clubs':clubs}
    friday=today-timedelta(days=(today.weekday()-4)%7)
    if friday>=START and ready(friday) and friday.isoformat() not in store['weekend']:
        end=friday+timedelta(days=3)
        keys=[g['key'] for g in gs if friday<=g['start'].astimezone(CAT).date()<=end]
        fri=datetime.combine(friday,datetime.min.time(),CAT)
        clubs=club_fixtures(fri,fri+timedelta(days=4))
        if keys or clubs:
            store['weekend'][friday.isoformat()]={'fixtures':keys,'clubs':clubs}
    EDITIONS.write_text(json.dumps(store,indent=1,ensure_ascii=False))
    return store

def long_day(iso):
    d=datetime.fromisoformat(iso)
    return d.strftime('%A ')+str(d.day)+d.strftime(' %B %Y')

def fixture_block(g):
    code=form_code(g)
    return (f'<section class="mtfixture"{clock_attrs(g)}><small>{e(TOURS[g["tour"]][1])} · {e(g["kind"])} <em class="mtstate"></em></small>'
            f'<h2><a href="/sport/{g["key"]}">Zimbabwe <i>v</i> {e(g["opp"])}</a></h2>'
            f'<p>{g["result"] and "<b>"+e(g["result"])+"</b><br>" or ""}{stamp(g)}<br>{e(g["venue"])}</p>'
            +(dots(code) if code else '')+match_actions(g).replace('<button type="button" id="mtzone" aria-pressed="false">Local time</button>','')+watch(g['tour'])+'</section>')

def render_editions(store, gs, arts, now):
    bykey={g['key']:g for g in gs}
    path='<nav class="mt-path" aria-label="Breadcrumb"><a href="/sport">Sport</a></nav>'
    for d,ed in store.get('weekend',{}).items():
        fx=[bykey[k] for k in ed['fixtures'] if k in bykey]
        week=[a for a in arts if d>=a[0]>=(datetime.fromisoformat(d)-timedelta(days=7)).date().isoformat()][:6]
        body=(path+f'<h1>Weekend guide</h1><p class="mtintro">{long_day(d)}</p>'+''.join(fixture_block(g) for g in fx)
              +(('<h2>Zimbabweans in action</h2>'+club_list(ed['clubs'])) if ed.get('clubs') else '')
              +(h2h(fx[0]['opp']) if fx else '')+countdowns(gs, datetime.fromisoformat(d).replace(tzinfo=CAT))
              +('<h2>From the sports pages</h2>'+stories(week) if week else ''))
        page('weekend/'+d,'Weekend guide · '+day(d),'Zimbabwe fixtures, kick-off times and where to watch for the weekend of '+day(d)+'.',body,og=ART[fx[0]['tour']] if fx else None)
    for d,ed in store.get('abroad',{}).items():
        body=path+f'<h1>Zimbabweans abroad</h1><p class="mtintro">Week to {long_day(d)}</p>'+pic('stadium','mtpic mtlead')
        if ed.get('clubs'):
            body+='<h2>Club results</h2>'+club_list(ed['clubs'],past=True)
        for name,p in sorted(ed['players'].items(),key=lambda x:(-len(x[1]['stories']),x[0])):
            body+=f'<h2>{e(name)}</h2><p class="mtsub">{p["code"]}</p>'+stories([(s[0],p['code'],s[1],s[2],s[3]) for s in p['stories'][:4]])
        nxt=[g for g in gs if datetime.fromisoformat(d).date()<=g['start'].astimezone(CAT).date()<datetime.fromisoformat(d).date()+timedelta(days=7)]
        if nxt:
            body+='<h2>Zimbabwe this week</h2>'+panel(nxt)
        page('abroad/'+d,'Zimbabweans abroad · '+day(d),'Zimbabwean footballers, cricketers and rugby players in the news in the week to '+day(d)+'.',body,og='stadium')
    w=sorted(store.get('weekend',{}),reverse=True)
    if w:
        page('weekend','Weekend guide','Zimbabwe fixtures, kick-off times and where to watch each weekend.',
             path+'<h1>Weekend guide</h1><div class="mtreads">'+''.join(f'<a href="/sport/weekend/{d}"><small>Weekend guide</small>{long_day(d)}</a>' for d in w)+'</div>')
    return w, sorted(store.get('abroad',{}),reverse=True)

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
    d=psl_data()
    if not d:
        return ''
    champ=next((t['team'] for t in d['table'] if t.get('champions')),'')
    html='<h2>Castle Lager PSL · '+e(d['season'])+'</h2>'+(f'<p class="mtsub">{e(champ)} champions</p>' if champ else '')+psl_table(d,full)
    html+='<p class="mtmore">'+link('castle-lager-psl','Table, results and form →')+'</p>'
    if full:
        for k,name in [('dstv-premiership','South African Premiership'),('premier-league','Premier League')]:
            html+='<p class="mtmore">'+link(k,name+' →')+'</p>'
    return html

# Clubs abroad
CLUBS = json.loads((DATA/'clubs.json').read_text()) if (DATA/'clubs.json').exists() else {}

def slug(s):
    return re.sub(r'[^a-z0-9]+','-',s.lower()).strip('-')

def utc(s):
    return datetime.fromisoformat(s[:19]).replace(tzinfo=timezone.utc)

def club_events(team):
    c=CLUBS.get(team or '')
    if not c:
        return None,[],[]
    evs=c['next']+c['last']
    names={}
    for ev in evs:
        for n in (ev['home'],ev['away']):
            names[n]=names.get(n,0)+1
    me=max(names,key=names.get) if names else None
    return me,c['next'],c['last']

def club_line(ev, me, past=False):
    home=ev['home']==me
    opp=ev['away'] if home else ev['home']
    d=utc(ev['utc']).astimezone(CAT)
    when=f'<time datetime="{utc(ev["utc"]).isoformat()}">{d.strftime("%a ")}{d.day}{d.strftime(" %b · %H:%M CAT")}</time>'
    if past and ev.get('hs') not in (None,'') and ev.get('as') not in (None,''):
        mine,theirs=(int(ev['hs']),int(ev['as'])) if home else (int(ev['as']),int(ev['hs']))
        r='W' if mine>theirs else 'L' if mine<theirs else 'D'
        return r,f'<b class="mtf-{r.lower()}">{r}</b> {mine}–{theirs} v {e(opp)}'
    return None,f'{when} · v {e(opp)}{"" if home else " (away)"}'

def player_rows(players, arts, gs, now):
    nxt_zim={sp:next((g for g in gs if CODE[g['tour']]==sp and g['start']>now),None) for sp in ('Cricket','Rugby','Football')}
    rows=''
    for p in players:
        me,nxt,last=club_events(p.get('team'))
        upcoming=[ev for ev in nxt if utc(ev['utc'])>now]
        cells=[f'<span class="mtpl-name">{e(p["name"])}</span>{"<small>"+e(p["role"])+"</small>" if p.get("role") else ""}',
               (f'<span>{e(p["club"])}</span><small>{e(p.get("league",""))}</small>' if p.get('club') else '<span></span>')]
        if upcoming:
            cells.append('<small>Next</small><span>'+club_line(upcoming[0],me)[1]+'</span>')
        elif p['sport']!='Football' and nxt_zim.get(p['sport']) and p.get('league') in ('International','Zimbabwe'):
            g=nxt_zim[p['sport']]
            cells.append(f'<small>Next</small><span>{when(g)} · Zimbabwe v {e(g["opp"])}</span>')
        else:
            cells.append('<span></span>')
        cells.append('<small>Last</small><span>'+club_line(last[0],me,True)[1]+'</span>' if last else '<span></span>')
        items=[a for a in arts if p['name'] in [n for n,_ in tracked_names(a[2])]][:5]
        count=f'<small class="mtpl-count">{len(items)} {"story" if len(items)==1 else "stories"}</small>' if items else ''
        body=stories(items) if items else ''
        rows+=(f'<details class="mtplayer mtpl" data-sport="{p["sport"]}"><summary>'+''.join(f'<div>{c}</div>' for c in cells)+count+'</summary>'+body+'</details>')
    return rows

def roster_page(arts, gs, now, abroads):
    order=['Football','Rugby','Cricket']
    filters='<div class="mtfilters" role="group" aria-label="Sport">'+''.join(f'<button type="button" data-filter="{k}" aria-pressed="{str(not k).lower()}">{n}</button>' for k,n in [('','All')]+[(s,s) for s in order])+'</div>'
    body=('<nav class="mt-path" aria-label="Breadcrumb"><a href="/sport">Sport</a></nav><h1>Zimbabweans abroad</h1>'+pic('stadium','mtpic mtlead')
          +(('<h2>Weekly editions</h2><div class="mtreads mtweek">'+''.join(link('abroad/'+d,'<small>Zimbabweans abroad</small>Week to '+long_day(d)) for d in abroads[:4])+'</div>') if abroads else '')
          +'<input id="mtsearch" type="search" placeholder="Player or club" aria-label="Player or club"><p id="mtcount" aria-live="polite"></p>'+filters+'<div id="mtplayers">')
    for sp in order:
        ps=[p for p in REGISTER if p['sport']==sp]
        ps.sort(key=lambda p:(not p.get('team'),not p.get('club'),p['name']))
        body+=f'<section data-sport="{sp}"><h2>{sp}</h2><div class="mtroster">'+player_rows(ps,arts,gs,now)+'</div></section>'
    body+='</div>'
    page('zimbabweans-abroad','Zimbabweans abroad: players, clubs and fixtures','Zimbabwean footballers, rugby players and cricketers with their clubs, next fixtures, results and news.',body,og='stadium')

def club_fixtures(lo, hi, past=False):
    """Club games for registered players between two UTC datetimes."""
    seen={}
    for p in REGISTER:
        me,nxt,last=club_events(p.get('team'))
        for ev in (last if past else nxt):
            t=utc(ev['utc'])
            if lo<=t<=hi:
                k=(ev['utc'],ev['home'],ev['away'])
                seen.setdefault(k,{**ev,'club':me,'players':[]})['players'].append(p['name'])
    return [seen[k] for k in sorted(seen)]

def club_list(items, past=False):
    out=''
    for ev in items:
        r,txt=club_line(ev,ev['club'],past)
        out+=f'<li><span>{txt}</span><strong>{e(ev["club"])}</strong><small>{e(", ".join(ev["players"]))} · {e(ev.get("league") or "")}</small></li>'
    return '<ol class="mtclubfx">'+out+'</ol>' if out else ''

# ---- Castle Lager PSL ---------------------------------------------------
def psl_data():
    files=sorted(DATA.glob('psl-20[0-9][0-9].json'))
    return read(files[-1]) if files else None

def club_results(d, team):
    out=[]
    for m in d['results']:
        if team in (m['home'],m['away']):
            home=m['home']==team
            f,a=(m['hs'],m['as']) if home else (m['as'],m['hs'])
            out.append({**m,'opp':m['away'] if home else m['home'],'home_side':home,'f':f,'a':a,'r':'W' if f>a else 'L' if f<a else 'D'})
    return sorted(out,key=lambda x:(x['date'],x['round']))

def mini_dots(rs):
    return '<ol class="mtminiform">'+''.join(f'<li class="mtf-{r["r"].lower()}" title="{WORD[r["r"]]} {r["f"]}–{r["a"]} v {e(r["opp"])}">{r["r"]}</li>' for r in rs)+'</ol>'

def psl_table(d, full=True):
    head='<th>Club</th><th>P</th><th>W</th><th>D</th><th>L</th>'+('<th>GF</th><th>GA</th>' if full else '')+'<th>GD</th><th>Pts</th>'+('<th class="mtformcol">Form</th>' if full else '')
    rows=''
    for t in (d['table'] if full else d['table'][:5]):
        cls=' class="mtchamp"' if t.get('champions') else ' class="mtdrop"' if t.get('relegated') else ''
        gd=t['gf']-t['ga']
        gds=f'{gd:+d}' if gd else '0'
        rows+=(f'<tr{cls}><td><span class="mtpos">{t["pos"]}</span><a href="/sport/club/{slug(t["team"])}">{e(t["team"])}</a></td><td>{t["p"]}</td><td>{t["w"]}</td><td>{t["d"]}</td><td>{t["l"]}</td>'
               +(f'<td>{t["gf"]}</td><td>{t["ga"]}</td>' if full else '')+f'<td>{gds}</td><td>{t["pts"]}</td>'
               +(f'<td class="mtformcol">{mini_dots(club_results(d,t["team"])[-5:])}</td>' if full else '')+'</tr>')
    return f'<div class="mttable mtstand mtpsl"><table><thead><tr>{head}</tr></thead><tbody>{rows}</tbody></table></div>'

def result_rows(ms):
    return '<div class="mtfixtures">'+''.join(f'<p><span>{e(m["home"])}</span><b>{m["hs"]}–{m["as"]}</b><span>{e(m["away"])}</span></p>' for m in ms)+'</div>'

def psl_numbers(d):
    rs=d['results']; n=len(rs)
    goals=sum(m['hs']+m['as'] for m in rs)
    home=sum(m['hs']>m['as'] for m in rs); draw=sum(m['hs']==m['as'] for m in rs)
    big=max(rs,key=lambda m:(abs(m['hs']-m['as']),m['hs']+m['as']))
    t=d['table']
    attack=max(t,key=lambda x:x['gf']); defence=min(t,key=lambda x:x['ga']); draws=max(t,key=lambda x:x['d'])
    facts=[(f'{goals/n:.2f}','Goals a game'),(f'{draw/n*100:.0f}%','Draws'),(f'{home/n*100:.0f}%','Home wins'),(str(attack['gf']),'Most goals · '+attack['team']),
           (str(defence['ga']),'Fewest conceded · '+defence['team']),(str(draws['d']),'Most draws · '+draws['team'])]
    return ('<div class="mtnumbers">'+''.join(f'<div><b>{a}</b><small>{e(b)}</small></div>' for a,b in facts)+'</div>'
            f'<p class="mtnote">Biggest win: {e(big["home"])} {big["hs"]}–{big["as"]} {e(big["away"])}, round {big["round"]}.</p>')

def and_list(xs):
    xs=list(xs)
    return xs[0] if len(xs)==1 else ', '.join(xs[:-1])+' and '+xs[-1]

def headlines(records):
    return '<ol class="mtheadlines">'+''.join(f'<li><a href="{e(url)}"><small>{e(host.removeprefix("www."))} · {short_day(date)}</small>{e(title)}</a></li>' for date,code,title,url,host in records)+'</ol>'

def facts(rows):
    return '<dl class="mtfacts">'+''.join(f'<div><dt>{a}</dt><dd>{b}</dd></div>' for a,b in rows)+'</dl>'

def fixture_lines(ms, me=None):
    out=''
    for m in ms:
        cls=lambda t:' class="mtme"' if me and t==me else ''
        out+=(f'<li><a{cls(m["home"])} href="/sport/club/{slug(m["home"])}">{e(m["home"])}</a>'
              f'<b>{m["hs"]}–{m["as"]}</b><a{cls(m["away"])} href="/sport/club/{slug(m["away"])}">{e(m["away"])}</a></li>')
    return '<ol class="mtfx">'+out+'</ol>'

def round_picker(d):
    rounds=sorted({m['round'] for m in d['results']},reverse=True)
    by=lambda r:[m for m in d['results'] if m['round']==r]
    opts=''.join(f'<option value="{r}">Round {r} · {short_day(by(r)[0]["date"])}</option>' for r in rounds)
    lists=''.join(f'<div data-round="{r}"{"" if i==0 else " hidden"}>{fixture_lines(by(r))}</div>' for i,r in enumerate(rounds))
    return f'<div class="mtroundpick"><label class="vh" for="mtround">Round</label><select id="mtround">{opts}</select></div>{lists}'

def psl_pages(arts):
    d=psl_data()
    if not d:
        return
    T=d['table']
    champ=next((t for t in T if t.get('champions')),T[0]); second=T[1] if T[0] is champ else T[0]
    gap=champ['pts']-second['pts']
    down=[t['team'] for t in T if t.get('relegated')]
    margin=f'by {gap} point{"s" if gap!=1 else ""}' if gap else 'on goal difference'
    stand=(f'{e(champ["team"])} won the {d["season"]} title {margin} from {e(second["team"])}, with {e(T[2]["team"])} third. '
           +(f'{e(and_list(down))} were relegated.' if down else ''))
    rs=d['results']; n=len(rs)
    goals=sum(m['hs']+m['as'] for m in rs)
    big=max(rs,key=lambda m:(abs(m['hs']-m['as']),m['hs']+m['as']))
    attack=max(T,key=lambda x:x['gf']); defence=min(T,key=lambda x:x['ga']); draws=max(T,key=lambda x:x['d'])
    season=facts([('Matches',n),('Goals',f'{goals} · {goals/n:.2f} a game'),('Home wins',f'{sum(m["hs"]>m["as"] for m in rs)/n*100:.0f}%'),
                  ('Draws',f'{sum(m["hs"]==m["as"] for m in rs)/n*100:.0f}%'),('Most goals',f'{e(attack["team"])} · {attack["gf"]}'),
                  ('Fewest conceded',f'{e(defence["team"])} · {defence["ga"]}'),('Most draws',f'{e(draws["team"])} · {draws["d"]}'),
                  ('Biggest win',f'{e(big["home"])} {big["hs"]}–{big["as"]} {e(big["away"])}')])
    path='<nav class="mt-path" aria-label="Breadcrumb"><a href="/sport">Sport</a><a href="/sport/football">Football</a></nav>'
    clubs={t['team'] for t in T}
    news_=[a for a in arts if any(c.lower() in a[2].lower() for c in clubs)]
    body=(path+f'<div class="mtdata"><header class="mthead"><h1>Castle Lager PSL</h1><p class="mtstand">{stand}</p></header>'
          f'<div class="mtcols"><div class="mtmain"><h2>Final table {d["season"]}</h2>'+psl_table(d)
          +'<h2>Results</h2>'+round_picker(d)+'</div>'
          +'<aside class="mtside">'+pic('psl','mtpic mtsidepic')+f'<h2>Season {d["season"]}</h2>'+season
          +(('<h2>In the news</h2>'+headlines(news_[:6])) if news_ else '')+'</aside></div></div>')
    page('castle-lager-psl',f'Castle Lager PSL log {d["season"]}: final table, results and form',f'Castle Lager PSL {d["season"]} final log, form, results for every round and club records. {champ["team"]} are champions.',body,og='psl',crumb='Castle Lager PSL')
    for t in T:
        crs=club_results(d,t['team'])
        h=[r for r in crs if r['home_side']]; a_=[r for r in crs if not r['home_side']]
        rec=lambda xs:f'{sum(r["r"]=="W" for r in xs)}–{sum(r["r"]=="D" for r in xs)}–{sum(r["r"]=="L" for r in xs)}'
        status=' Champions.' if t.get('champions') else ' Relegated.' if t.get('relegated') else ''
        ordinal=lambda n:str(n)+('th' if 10<=n%100<=20 else {1:'st',2:'nd',3:'rd'}.get(n%10,'th'))
        stand=(f'{e(t["team"])} finished {ordinal(t["pos"])} in the {d["season"]} Castle Lager PSL with {t["pts"]} points from '
               f'{t["w"]} wins, {t["d"]} draws and {t["l"]} defeats.{status}')
        side=facts([('Position',ordinal(t['pos'])),('Points',t['pts']),('Won–drawn–lost',f'{t["w"]}–{t["d"]}–{t["l"]}'),('Goals',f'{t["gf"]} for · {t["ga"]} against'),
                    ('At home',rec(h)),('Away',rec(a_))])
        res='<div class="mttable mtclubres"><table><thead><tr><th>Round</th><th>Date</th><th>Opponent</th><th></th><th>Score</th><th></th></tr></thead><tbody>'+''.join(
            f'<tr><td>{r.get("round","")}</td><td>{short_day(r["date"])}</td><td><a href="/sport/club/{slug(r["opp"])}">{e(r["opp"])}</a></td><td>{"H" if r["home_side"] else "A"}</td><td>{r["f"]}–{r["a"]}</td><td><b class="mtf-{r["r"].lower()}">{r["r"]}</b></td></tr>' for r in reversed(crs))+'</tbody></table></div>'
        cn=[x for x in arts if t['team'].lower() in x[2].lower()]
        body=(path.replace('</nav>','<a href="/sport/castle-lager-psl">Castle Lager PSL</a></nav>')
              +f'<div class="mtdata"><header class="mthead"><h1>{e(t["team"])}</h1><p class="mtstand">{stand}</p></header>'
              +'<div class="mtcols"><div class="mtmain"><h2>Results</h2>'+res+'</div>'
              +f'<aside class="mtside"><h2>Season {d["season"]}</h2>'+side+'<h2>Last five</h2>'+mini_dots(crs[-5:])
              +'<h2>Table</h2>'+mini_table(d,t['team'])
              +(('<h2>In the news</h2>'+headlines(cn[:5])) if cn else '')+'</aside></div></div>')
        team_ld='<script type="application/ld+json">'+json.dumps({'@context':'https://schema.org','@type':'SportsTeam','name':t['team'],'sport':'Football','url':BASE_URL+'/sport/club/'+slug(t['team']),
            'memberOf':{'@type':'SportsOrganization','name':'Castle Lager Premier Soccer League'},'location':{'@type':'Country','name':'Zimbabwe'}},ensure_ascii=False)+'</script>'
        page('club/'+slug(t['team']),f'{t["team"]} results and PSL log position {d["season"]}',f'{t["team"]} finished {ordinal(t["pos"])} in the Castle Lager PSL {d["season"]} with {t["pts"]} points: every result, form, home and away record.',team_ld+body,og='psl',crumb=t['team'])
    return [slug(t['team']) for t in T]

def mini_table(d, me):
    T=d['table']; i=next(k for k,t in enumerate(T) if t['team']==me)
    lo=max(0,min(i-2,len(T)-5))
    me_cls=' class="mtme"'
    rows=''.join(f'<tr{me_cls if t["team"]==me else ""}><td>{t["pos"]}</td><td><a href="/sport/club/{slug(t["team"])}">{e(t["team"])}</a></td><td>{t["p"]}</td><td>{t["pts"]}</td></tr>' for t in T[lo:lo+5])
    return f'<div class="mttable mtmini"><table><thead><tr><th></th><th>Club</th><th>P</th><th>Pts</th></tr></thead><tbody>{rows}</tbody></table></div><p class="mtmore"><a href="/sport/castle-lager-psl">Full table →</a></p>'

def league_page(key, league_name):
    f=DATA/(key+'.json')
    d=read(f) if f.exists() else {}
    ps=[p for p in REGISTER if p.get('league')==league_name]
    path='<nav class="mt-path" aria-label="Breadcrumb"><a href="/sport">Sport</a><a href="/sport/football">Football</a></nav>'
    body=path+f'<h1>{e(d.get("name") or league_name)}</h1>'+(f'<p class="mtintro">{e(d["season"])} season</p>' if d.get('season') else '')
    if d.get('table'):
        body+='<h2>Top of the table</h2>'+table('Club P W D L GD Pts',[[r[k] for k in ('team','played','win','draw','loss','gd','points')] for r in d['table']])
    if ps:
        body+=f'<h2>Zimbabweans in the {e(league_name)}</h2><div class="mtroster">'+player_rows(ps,[],[],datetime.now(timezone.utc))+'</div>'
    done=[r for r in d.get('results',[]) if r.get('hs') is not None and r.get('as') is not None]
    if done:
        body+='<h2>Latest results</h2>'+result_rows([{'home':r['home'],'away':r['away'],'hs':r['hs'],'as':r['as']} for r in done])
    page(key,(d.get('name') or league_name)+': table and Zimbabwean players',f'{d.get("name") or league_name} table, results and the Zimbabwean players in the league.',body,og='psl')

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


# Cricket records from Cricsheet ball-by-ball data (scripts/sport_cricket.py).
CRIC=read(DATA/'cricket-stats.json') if (DATA/'cricket-stats.json').exists() else {}
MIN_INDEX=20
FMT={'odi':"Men’s ODIs",'t20i':"Men’s T20 internationals",'test':'Men’s Tests','women-odi':"Women’s ODIs",'women-t20i':"Women’s T20 internationals"}
FMT_SHORT={'odi':'ODI','t20i':'T20I','test':'Test','women-odi':'Women’s ODI','women-t20i':'Women’s T20I'}
RES={'W':'Won','L':'Lost','T':'Tied','NR':'No result','D':'Drawn'}

def month(iso):
    return datetime.strptime(iso,'%Y-%m-%d').strftime('%B %Y')

def short_day(iso):
    d=datetime.strptime(iso,'%Y-%m-%d')
    return f'{d.day} {d:%b %Y}'

def cric_players():
    """Display name -> {format: career line} for players with five or more internationals."""
    out={}
    for f,d in CRIC.get('formats',{}).items():
        for p in d['players']:
            out.setdefault(p['p'],{})[f]=p
    return {n:v for n,v in out.items() if sum(x['m'] for x in v.values())>=5}

def cname(n, known):
    return f'<a href="/sport/cricket/player/{slug(n)}">{e(n)}</a>' if n in known else e(n)

def cric_result(m):
    word=RES[m['res']]
    tail=f' by {m["by"]}' if m['by'] and m['res'] in 'WL' else (f' · {m["by"]}' if m['by'] else '')
    return word+tail

def ovs(b):
    return f'{b//6}.{b%6}' if b%6 else str(b//6)

def avg(a,b):
    return f'{a/b:.2f}' if b else '–'

def cric_table(head, rows, cls=''):
    return ('<div class="mttable mtcric'+(' '+cls if cls else '')+'"><table><thead><tr>'+''.join(f'<th>{h}</th>' for h in head)+'</tr></thead><tbody>'
            +''.join('<tr>'+''.join(f'<td>{c}</td>' for c in r)+'</tr>' for r in rows)+'</tbody></table></div>')

def cric_matches(ms, known):
    rows=[]
    for m in ms:
        score=' & '.join(m['zw'])+' · '+' & '.join(m['op'])
        rows.append([short_day(m['d']),'v '+e(m['opp']),f'<b class="mtf-{m["res"].lower() if m["res"] in "WL" else "d"}">{m["res"] if m["res"] in "WLD" else "–"}</b> '+e(cric_result(m)),
                     e(score),e(m['venue']+(', '+m['city'] if m['city'] and m['city'] not in m['venue'] else ''))])
    return cric_table(['Date','Opponent','Result','Scores','Venue'],rows,'mtcricres')

def cric_record(ms):
    c={k:sum(m['res']==k for m in ms) for k in RES}
    decided=c['W']+c['L']
    nums=[(len(ms),'Played'),(c['W'],'Won'),(c['L'],'Lost'),(f'{c["W"]/decided*100:.0f}%' if decided else '–','Won of decided')]
    return '<div class="mtnumbers mtnumbers--4">'+''.join(f'<div><b>{a}</b><small>{b}</small></div>' for a,b in nums)+'</div>'

def opponents(ms):
    by={}
    for m in ms:
        by.setdefault(m['opp'],[]).append(m)
    rows=[]
    for o,xs in sorted(by.items(),key=lambda kv:(-len(kv[1]),kv[0])):
        w=sum(m['res']=='W' for m in xs); l=sum(m['res']=='L' for m in xs)
        last=xs[-1]
        rows.append([e(o),len(xs),w,l,len(xs)-w-l,f'{short_day(last["d"])} · {RES[last["res"]].lower()}'])
    return cric_table(['Opponent','P','W','L','Other','Last meeting'],rows)

def venues(ms):
    by={}
    for m in ms:
        if m['home']:
            by.setdefault(m['venue'],[]).append(m)
    rows=[[e(v),len(xs),sum(m['res']=='W' for m in xs),sum(m['res']=='L' for m in xs),xs[0]['d'][:4]+'–'+xs[-1]['d'][2:4]] for v,xs in sorted(by.items(),key=lambda kv:-len(kv[1]))]
    return cric_table(['Ground','P','W','L','Years'],rows) if rows else ''

def on_this_day(now, known):
    md=now.strftime('-%m-%d')
    hits=sorted([m for d in CRIC.get('formats',{}).values() for m in d['matches'] if m['d'].endswith(md) and m['d'][:4]<str(now.year)],key=lambda m:m['d'],reverse=True)
    out=[]
    for m in hits[:6]:
        star=''
        if m.get('bat') and m['bat'][1]>=50:
            star=f' · {cname(m["bat"][0],known)} {m["bat"][1]}{"*" if m["bat"][3] else ""}'
        elif m.get('bowl') and m['bowl'][1]>=3:
            star=f' · {cname(m["bowl"][0],known)} {m["bowl"][1]}/{m["bowl"][2]}'
        out.append(f'<li><small>{m["d"][:4]} · {FMT_SHORT[m["f"]]}</small><span>Zimbabwe v {e(m["opp"])}</span><span>{e(cric_result(m))}{star}</span></li>')
    return ('<ol class="mtcricday">'+''.join(out)+'</ol>') if out else ''

def format_page(f, d, known):
    ms=d['matches']; P=d['players']
    bats=sorted(P,key=lambda x:-x['runs'])[:12]
    bowls=sorted([x for x in P if x['wk']],key=lambda x:(-x['wk'],x['rc']))[:12]
    path='<nav class="mt-path" aria-label="Breadcrumb"><a href="/sport">Sport</a><a href="/sport/cricket">Cricket records</a></nav>'
    body=(path+f'<h1>{FMT[f]}</h1><p class="mtintro">{len(ms)} matches on record · {month(ms[0]["d"])} to {month(ms[-1]["d"])}</p>'+cric_record(ms)
          +'<h2>Latest results</h2>'+cric_matches(list(reversed(ms[-8:])),known)
          +'<h2>Most runs</h2>'+cric_table(['Player','M','Runs','HS','Avg','SR','100','50'],
              [[cname(x['p'],known),x['m'],f'{x["runs"]:,}',x['hs'],avg(x['runs'],x['inn']-x['no']),avg(x['runs']*100,x['bf']).replace('.00','') if x['bf'] else '–',x['100'],x['50']] for x in bats])
          +'<h2>Most wickets</h2>'+cric_table(['Player','M','Wkts','Best','Avg','Econ'],
              [[cname(x['p'],known),x['m'],x['wk'],x['best'],avg(x['rc'],x['wk']),avg(x['rc']*6,x['bb'])] for x in bowls])
          +'<h2>Highest innings</h2>'+cric_table(['Player','Score','Balls','Opponent','Date'],
              [[cname(r[0],known),f'{r[1]}{"*" if r[3] else ""}',r[2],e(r[4]),short_day(r[6])] for r in d['top_innings'][:10]])
          +'<h2>Best bowling</h2>'+cric_table(['Player','Figures','Overs','Opponent','Date'],
              [[cname(r[0],known),f'{r[1]}/{r[2]}',ovs(r[3]),e(r[4]),short_day(r[6])] for r in d['top_bowling'][:10]]))
    tot=lambda rs:[[f'{r[0]}{"" if r[1]==10 else "/"+str(r[1])}{"d" if r[3] else ""}',e(r[4]),e(r[5]),short_day(r[6])] for r in rs]
    body+='<div class="mtsplit"><div><h2>Highest totals</h2>'+cric_table(['Total','Opponent','Ground','Date'],tot(d['high_totals'][:6]))+'</div>'
    body+='<div><h2>Lowest totals</h2>'+cric_table(['Total','Opponent','Ground','Date'],tot(d['low_totals'][:6]))+'</div></div>'
    body+='<h2>Record by opponent</h2>'+opponents(ms)
    v=venues(ms)
    if v: body+='<h2>Home grounds</h2>'+v
    years=sorted({m['d'][:4] for m in ms},reverse=True)
    body+='<h2>All results</h2>'+''.join(f'<details class="mtround"><summary>{y}<small>{sum(m["d"][:4]==y for m in ms)} matches</small></summary>{cric_matches([m for m in reversed(ms) if m["d"][:4]==y],known)}</details>' for y in years)
    page('cricket/'+f,f'Zimbabwe {FMT[f]} records and stats: most runs, wickets and results',f'Zimbabwe in {len(ms)} {FMT[f].lower()} since {month(ms[0]["d"])}: most runs, most wickets, best figures, team totals and every result.',body,og='cricket')

def player_page(n, lines, known):
    order=[f for f in FMT if f in lines]
    first=min(lines[f]['first'] for f in order); last=max(lines[f]['last'] for f in order)
    total=sum(lines[f]['m'] for f in order)
    reg=next((p for p in REGISTER if p['sport']=='Cricket' and p['name']==n),None)
    path='<nav class="mt-path" aria-label="Breadcrumb"><a href="/sport">Sport</a><a href="/sport/cricket">Cricket records</a></nav>'
    body=path+f'<h1>{e(n)}</h1><p class="mtintro">{total} Zimbabwe internationals on record · {month(first)} to {month(last)}</p>'
    if reg and reg.get('role'):
        body=body.replace('</p>',f' · {e(reg["role"])}</p>',1)
    body+='<h2>Batting</h2>'+cric_table(['Format','M','Inns','Runs','HS','Avg','SR','100','50'],
        [[FMT_SHORT[f],x['m'],x['inn'],f'{x["runs"]:,}',x['hs'] or '–',avg(x['runs'],x['inn']-x['no']),avg(x['runs']*100,x['bf']) if x['bf'] else '–',x['100'],x['50']] for f in order for x in [lines[f]]])
    bowled=[f for f in order if lines[f]['bb']]
    if bowled:
        body+='<h2>Bowling</h2>'+cric_table(['Format','M','Overs','Wkts','Best','Avg','Econ'],
            [[FMT_SHORT[f],x['m'],ovs(x['bb']),x['wk'],x['best'] or '–',avg(x['rc'],x['wk']),avg(x['rc']*6,x['bb'])] for f in bowled for x in [lines[f]]])
    big=[(f,r) for f in order for r in CRIC['formats'][f]['top_innings'] if r[0]==n]
    hauls=[(f,r) for f in order for r in CRIC['formats'][f]['top_bowling'] if r[0]==n]
    if big or hauls:
        rows=[[FMT_SHORT[f],f'{r[1]}{"*" if r[3] else ""} ({r[2]} balls)',e(r[4]),short_day(r[6])] for f,r in big]+[[FMT_SHORT[f],f'{r[1]}/{r[2]}',e(r[4]),short_day(r[6])] for f,r in hauls]
        body+='<h2>Among Zimbabwe’s best</h2>'+cric_table(['Format','Performance','Opponent','Date'],rows)
    runs=sum(lines[f]['runs'] for f in order); wk=sum(lines[f]['wk'] for f in order)
    ids=CRIC.get('ids',{}).get(n,{})
    same=[f'https://www.espncricinfo.com/cricketers/player-{ids["cricinfo"]}'] if ids.get('cricinfo') else []
    if ids.get('wikidata'): same.append('https://www.wikidata.org/wiki/'+ids['wikidata'])
    person='<script type="application/ld+json">'+json.dumps({'@context':'https://schema.org','@type':'Person','name':n,'nationality':{'@type':'Country','name':'Zimbabwe'},
        'memberOf':{'@type':'SportsTeam','name':'Zimbabwe national cricket team'},'url':BASE_URL+'/sport/cricket/player/'+slug(n),**({'sameAs':same} if same else {})},ensure_ascii=False)+'</script>'
    page('cricket/player/'+slug(n),f'{n} stats: runs, wickets and records for Zimbabwe',f'{n} for Zimbabwe: {total} internationals on record, {runs:,} runs and {wk} wickets, with batting and bowling by format.',person+body,og='cricket',
         robots='index, follow' if total>=MIN_INDEX else 'noindex, follow',crumb=n)

def cricket_pages(now):
    if not CRIC.get('formats'):
        return []
    known=cric_players()
    F=CRIC['formats']
    allm=[m for d in F.values() for m in d['matches']]
    first=min(m['d'] for m in allm); last=max(m['d'] for m in allm)
    rows=[]
    for f in FMT:
        if f not in F: continue
        ms=F[f]['matches']; w=sum(m['res']=='W' for m in ms); l=sum(m['res']=='L' for m in ms)
        top=max(F[f]['players'],key=lambda x:x['runs']); wk=max(F[f]['players'],key=lambda x:x['wk'])
        rows.append([link('cricket/'+f,FMT[f]),len(ms),w,l,len(ms)-w-l,cname(top['p'],known)+f' {top["runs"]:,}',cname(wk['p'],known)+f' {wk["wk"]}'])
    latest=sorted(allm,key=lambda m:m['d'])[-6:]
    path='<nav class="mt-path" aria-label="Breadcrumb"><a href="/sport">Sport</a></nav>'
    day_=on_this_day(now, known)
    O=F.get('odi',{})
    tiles=[]
    if O:
        tb=max(O['players'],key=lambda x:x['runs']); tw=max(O['players'],key=lambda x:x['wk'])
        hi=O['top_innings'][0]; bb=O['top_bowling'][0]; tt=O['high_totals'][0]
        tiles=[(f'{tb["runs"]:,}',cname(tb['p'],known),'Most ODI runs'),(str(tw['wk']),cname(tw['p'],known),'Most ODI wickets'),
               (f'{hi[1]}{"*" if hi[3] else ""}',cname(hi[0],known),f'Highest ODI score · v {e(hi[4])}, {hi[6][:4]}'),
               (f'{bb[1]}/{bb[2]}',cname(bb[0],known),f'Best ODI bowling · v {e(bb[4])}, {bb[6][:4]}'),
               (f'{tt[0]}/{tt[1]}',f'v {e(tt[4])}',f'Highest ODI total · {tt[6][:4]}')]
    tests=F.get('test',{})
    if tests:
        tb=max(tests['players'],key=lambda x:x['runs'])
        tiles.append((f'{tb["runs"]:,}',cname(tb['p'],known),'Most Test runs'))
    body=(path+f'<section class="mthero mthero--photo mtmatchhero">{pic("cricket","mthero-pic",True)}<div><small>{month(first)} to {month(last)}</small><h1>Cricket records</h1><p>{len(allm)} Zimbabwe internationals with ball-by-ball records</p></div></section>'
          +('<div class="mtnumbers mtbest">'+''.join(f'<div><b>{a}</b><strong>{b}</strong><small>{c}</small></div>' for a,b,c in tiles)+'</div>' if tiles else '')
          +('<h2>On this day</h2>'+day_ if day_ else '')
          +'<h2>By format</h2>'+cric_table(['Format','P','W','L','Other','Most runs','Most wickets'],rows,'mtcricfmt')
          +'<h2>Latest results</h2>'+cric_matches([dict(m,opp=m['opp']+' · '+FMT_SHORT[m['f']]) for m in reversed(latest)],known)
          +'<h2>Players</h2><input id="mtsearch" type="search" placeholder="Player" aria-label="Player"><p id="mtcount" aria-live="polite"></p><div class="mtcricplayers" id="mtplayers">'
          +''.join(f'<a class="mtplayer" href="/sport/cricket/player/{slug(n)}"><span>{e(n)}</span><small>{sum(x["m"] for x in v.values())} matches</small></a>'
                   for n,v in sorted(known.items(),key=lambda kv:(-int(max(x['last'] for x in kv[1].values())[:4]),-sum(x['m'] for x in kv[1].values()))))+'</div>')
    page('cricket','Zimbabwe cricket records and statistics',f'Records from {len(allm)} Zimbabwe internationals since {month(first)}: leading run scorers and wicket takers, results by opponent, on this day.',body,og='cricket')
    for f in FMT:
        if f in F: format_page(f,F[f],known)
    for n,v in known.items():
        player_page(n,v,known)
    return ['cricket',*('cricket/'+f for f in FMT if f in F),*('cricket/player/'+slug(n) for n,v in known.items() if sum(x['m'] for x in v.values())>=MIN_INDEX)]


def squad_block(names, f='odi'):
    if not CRIC.get('formats',{}).get(f):
        return '<h2>Squad</h2><p>'+', '.join(e(n) for n in names)+'</p>'
    P={x['p']:x for x in CRIC['formats'][f]['players']}
    known=cric_players()
    rows=[]
    for n in names:
        x=P.get(CRIC_ALIAS.get(n,n))
        nm=cname(CRIC_ALIAS.get(n,n),known)+(' <small>Captain</small>' if n=='Sikandar Raza' else '')
        rows.append((-(x['m'] if x else 0),[nm,x['m'] if x else '–',f'{x["runs"]:,}' if x else '–',(x['hs'] or '–') if x else '–',x['wk'] if x else '–',(x['best'] or '–') if x else '–']))
    rows.sort(key=lambda r:r[0])
    return '<h2>Zimbabwe squad</h2><p class="mtsub">ODIs on record since 2003</p>'+cric_table(['Player','ODIs','Runs','HS','Wkts','Best'],[r for _,r in rows],'mtsquad')

def meetings(opp, f='odi'):
    ms=[m for m in CRIC.get('formats',{}).get(f,{}).get('matches',[]) if m['opp']==opp]
    if not ms:
        return ''
    known=cric_players()
    out='<h2>Recent meetings</h2><ol class="mtformlist mtmeet">'
    for m in reversed(ms[-5:]):
        star=''
        if m.get('bat'):
            star=f'{cname(m["bat"][0],known)} {m["bat"][1]}{"*" if m["bat"][3] else ""}'
        if m.get('bowl'):
            star+=(' · ' if star else '')+f'{cname(m["bowl"][0],known)} {m["bowl"][1]}/{m["bowl"][2]}'
        r=m['res'] if m['res'] in 'WLD' else 'D'
        out+=(f'<li><b class="mtf-{r.lower()}">{m["res"] if m["res"] in "WL" else "–"}</b><span><strong>{" & ".join(m["zw"])} <i>v</i> {" & ".join(m["op"])}</strong><em>{e(m["venue"])}</em></span>'
              f'<span><strong>{e(cric_result(m))}</strong><em>{star}</em></span><small>{short_day(m["d"])}</small></li>')
    out+='</ol>'
    bats=sorted([m for m in ms if m.get('bat')],key=lambda m:-m['bat'][1])[:3]
    bowls=sorted([m for m in ms if m.get('bowl')],key=lambda m:(-m['bowl'][1],m['bowl'][2]))[:3]
    tiles=[(f'{m["bat"][1]}{"*" if m["bat"][3] else ""}',cname(m['bat'][0],known),f'{m["bat"][2]} balls · {m["d"][:4]}') for m in bats]
    tiles+=[(f'{m["bowl"][1]}/{m["bowl"][2]}',cname(m['bowl'][0],known),f'{e(m["venue"])} · {m["d"][:4]}') for m in bowls]
    if tiles:
        out+=f'<h2>Best against {e(opp)}</h2><p class="mtsub">Since {month(ms[0]["d"])}</p><div class="mtnumbers mtbest">'+''.join(f'<div><b>{a}</b><strong>{b}</strong><small>{c}</small></div>' for a,b,c in tiles)+'</div>'
    return out

def match_hero(g, name):
    when_=g['start'].astimezone(CAT)
    count=''
    if g['timed'] and not g['result']:
        count=(f'<p class="mtcount" data-count="{g["start"].astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}">'
               '<span><b>–</b><small>days</small></span><span><b>–</b><small>hours</small></span><span><b>–</b><small>minutes</small></span></p>')
    code=form_code(g)
    return (f'<section class="mthero mthero--photo mtmatchhero {g["tour"]}"{clock_attrs(g)}>{pic(ART[g["tour"]],"mthero-pic",True)}<div>'
            f'<small>{e(name)} · {g["kind"]} <em class="mtstate"></em></small>'
            f'<h1>Zimbabwe <i>v</i> {e(g["opp"])}</h1>'
            +(f'<p class="mtscore">{e(g["result"])}</p>' if g['result'] else '')
            +f'<p>{stamp(g)}<br>{e(g["venue"])}</p>'+count
            +(f'<div class="mtheroform"><small>Zimbabwe form</small>{dots(code)}</div>' if code and FORM.get(code) else '')
            +'</div></section>')

def series_strip(g, gs):
    batch=[x for x in gs if x['tour']==g['tour']]
    if len(batch)<2:
        return ''
    items=''
    for x in batch:
        cur=' aria-current="page"' if x is g else ''
        d=x['start'].astimezone(CAT)
        items+=(f'<a href="/sport/{x["key"]}"{cur}{clock_attrs(x)}><small>{x["kind"]} <em class="mtstate"></em></small>'
                f'<strong>{d:%a} {d.day} {d:%b}</strong><span>{e(x["result"] or x["venue"])}</span></a>')
    return '<nav class="mtseries" aria-label="Series">'+items+'</nav>'


def h2h_fact(opp):
    d=FORM.get('h2h',{}).get(opp)
    if not d:
        return None
    return (f'v {e(opp)}',f'{d["played"]} {d["format"]} · won {d["zimbabwe"]}, lost {d["opponent"]}'+(f', tied {d["tied"]}' if d['tied'] else ''))

def tie_rows(batch):
    out=''
    for g in batch:
        d=g['start'].astimezone(CAT)
        t=d.strftime('%H:%M CAT') if g['timed'] else 'Time TBC'
        out+=(f'<a class="mttie" href="/sport/{g["key"]}"{clock_attrs(g)}><span class="mttie-when"><b>{d:%a} {d.day} {d:%b}</b><small>{t}</small></span>'
              f'<span class="mttie-what"><strong>Zimbabwe <i>v</i> {e(g["opp"])}</strong><small>{e(g["result"] or g["venue"])} · {e(g["kind"])} <em class="mtstate"></em></small></span>'
              f'<span class="mttie-go">Match centre</span></a>')
    return '<div class="mtties">'+out+'</div>'

def tour_page(k, gs, arts, releases):
    sport,name,desc,url=TOURS[k]
    batch=[g for g in gs if g['tour']==k]
    now=datetime.now(CAT)
    nxt=next((g for g in batch if g['start']>now),None)
    fl=[]
    if batch:
        fl.append(('Matches',len(batch)))
        fl.append(('First match',f'{batch[0]["start"].astimezone(CAT):%a} {batch[0]["start"].astimezone(CAT).day} {batch[0]["start"].astimezone(CAT):%b %Y}'))
    if nxt:
        days=(nxt['start'].astimezone(CAT).date()-now.date()).days
        fl.append(('Next match',f'<span data-until="{nxt["start"].astimezone(CAT).date().isoformat()}"><b>{days}</b> <small>days</small></span>'))
    code=CODE[k].lower()
    if FORM.get(code):
        fl.append(('Form','<span class="mtformtxt">'+' '.join(r['r'] for r in FORM[code]['results'])+'</span>'))
    opps=list(dict.fromkeys(g['opp'] for g in batch))
    h=[x for x in (h2h_fact(o) for o in opps) if x]
    watch_rows=WATCH.get(k) or []
    main='<h2>Fixtures</h2>'+tie_rows(batch) if batch else ''
    main+='<div class="mtactions">'+'<a href="/sport/zimbabwe.ics" download>Add to calendar</a><button type="button" id="mtzone" aria-pressed="false">Local time</button></div>' if batch else ''
    if k==INDIA:
        main+=squad_block(SQUAD_INDIA)+f'<p class="mtmore"><a href="{SQUAD}">ICC squad announcement ↗</a></p>'
    if k==CAF:
        relevant=[r for r in releases if re.search(r'AFCON|Africa Cup of Nations',r['title'],re.I) and '2027' in r['title']]
        main+=group()+'<h2>CAF announcements</h2>'+caf_links(relevant[:3])+'<p class="mtmore">'+link('caf','All CAF releases →')+'</p>'
    if k==RWC:
        main+='<h2>Watching from Zimbabwe</h2><p class="mtbody">Adelaide changes its clocks between the Wales and England games. The opening match starts at 04:45 in Harare. England kick off against the Sables at 11:45. Townsville stays on Queensland time, putting the Tonga match at 12:15 in Zimbabwe.</p>'
    if k==CWC:
        main+='<h2>Following Zimbabwe across three cities</h2><p class="mtbody">Bulawayo hosts the first two games only two days apart. The team moves to Harare for Australia and Pakistan before the group finale in Victoria Falls.</p><ul class="mtlinkslist">'+''.join(f'<li><a href="/articles/2026-06-02-where-to-stay-in-{city.lower().replace(" ","-")}.html">Where to stay in {city}</a></li>' for city in ['Bulawayo','Harare','Victoria Falls'])+'<li><a href="/flights/">Flights to Zimbabwe</a></li></ul>'
    if FORM.get(code) and k!=CAF:
        main+=form_list(code)
    main+=f'<p class="mtmore"><a href="{url}">Official schedule ↗</a></p>'
    side=pic(ART[k],'mtpic mtsidepic')+f'<h2>{e(name)}</h2>'+facts(fl)
    if watch_rows:
        side+='<h2>Where to watch</h2>'+facts([(e(c),e(w)) for c,w in watch_rows])
    if h:
        side+='<h2>Head to head</h2>'+facts(h)
    news_=[r for r in arts if r[1]==sport][:6]
    if news_:
        side+='<h2>In the news</h2>'+headlines(news_)
    body=(f'<nav class="mt-path" aria-label="Breadcrumb"><a href="/sport">Sport</a></nav><div class="mtdata"><header class="mthead"><h1>{e(name)}</h1><p class="mtstand">{desc}</p></header>'
          f'<div class="mtcols"><div class="mtmain">{main}</div><aside class="mtside">{side}</aside></div></div>')
    if batch:
        body=ld([event_ld(g,desc) for g in batch])+body
    page(k,f'{name}: Zimbabwe fixtures, times and results',desc,body,og=ART[k],crumb=name)

def build():
    sitemap=ROOT/'sitemap.xml'
    xml=sitemap.read_text()
    for slug in [*TOURS,'football','zimbabweans-abroad',*(g['key'] for g in matches())]:
        loc=BASE_URL+'/sport/'+slug
        if '<loc>'+loc+'</loc>' not in xml:
            xml=xml.replace('</urlset>',f'  <url><loc>{loc}</loc></url>\n</urlset>')
    sitemap.write_text(xml)
    OUT.mkdir(exist_ok=True)
    now=datetime.now(CAT)
    gs=matches()
    calendar(gs)
    arts=news()
    TICKER[:]=ticker_items(gs, now, arts)
    store=read(EDITIONS) if EDITIONS.exists() else {}
    weekends,abroads=render_editions(store, gs, arts, now)
    xml=sitemap.read_text()
    for slug in [*(('weekend/'+d) for d in weekends),*(('abroad/'+d) for d in abroads),*(['weekend'] if weekends else [])]:
        loc=BASE_URL+'/sport/'+slug
        if '<loc>'+loc+'</loc>' not in xml:
            xml=xml.replace('</urlset>',f'  <url><loc>{loc}</loc></url>\n</urlset>')
    sitemap.write_text(xml)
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
        {dots(form_code(g)) if form_code(g) else ''}{link(g['key'],'Match centre →')}</div></section>'''
    lead='<nav class="mt-path" aria-label="Breadcrumb"><a href="/">Zimbabwe</a></nav><h1>Sport</h1>'+actions+hero
    march = link(CAF,'March · Warriors qualifying scenarios →') if now.date().isoformat()<'2027-03-23' else link(CAF,'Warriors qualifying archive →')
    week=[]
    if weekends: week.append(link('weekend/'+weekends[0],'<small>Weekend guide</small>'+long_day(weekends[0])))
    if abroads: week.append(link('abroad/'+abroads[0],'<small>Zimbabweans abroad</small>Week to '+long_day(abroads[0])))
    if week: lead+='<h2>This week</h2><div class="mtreads mtweek">'+''.join(week)+'</div>'
    used={r[3] for r in arts[:3]}
    lead+='<div class="mtsplit"><div>'+countdowns(gs, now)+'<p class="mtmore">'+march+'</p></div>'
    lead+='<div><h2>Latest coverage</h2>'+stories(arts[:3])+'</div></div>'
    if any(g['result'] for g in gs):
        lead+='<h2>Latest results</h2>'+panel([g for g in reversed(gs) if g['result']][:3])
    lead+='<h2>Zimbabwe in 2027</h2>'+tours()
    lead+='<h2>Fixtures &amp; results</h2><div class="mtfilters">'+''.join(f'<button data-filter="{k}" aria-pressed="{str(not k).lower()}">{n}</button>' for k,n in [('', 'All dates'),(INDIA,'India series'),(RWC,'Rugby World Cup'),(CWC,'Cricket World Cup')])+'</div>'
    lead+='<div id="mtschedule">'+''.join(f'<div data-tour="{g["tour"]}">{panel([g])}</div>' for g in gs)+'</div>'
    abroad_picks=[r for r in arts if r[3] not in used and tracked_names(r[2])][:3]
    used|={r[3] for r in abroad_picks}
    lead+='<div class="mtsplit"><div>'+league()+'</div><div><h2>Zimbabweans abroad</h2>'+stories(abroad_picks)+'<p class="mtmore">'+link('zimbabweans-abroad','Players, clubs and fixtures →')+'</p></div></div>'
    lead+=latest
    lead+='<h2>From our archive</h2><a class="mtarchive" href="/articles/2026-08-20-spaniard-catala-warriors-ten-year-promise.html"><img loading="lazy" src="/img/uploads/catala-warriors-jersey.jpg" alt="Catalá with the Warriors jersey">Spaniard Catalá handed the Warriors, and a ten-year promise</a>'
    lead+='<h2>More from the sports pages</h2>'+stories([r for r in arts if r[3] not in used][:9])
    home_strip(gs, now)
    page('', 'Zimbabwe sport, fixtures and results','Follow Zimbabwe cricket, rugby and football with World Cup calendars, Warriors qualifying results, league tables and player news.',lead,og=ART[future[0]['tour']] if future else None)
    page('football','Football in Zimbabwe','Castle Lager PSL table and football coverage from Zimbabwe.',og='psl',body='<nav class="mt-path" aria-label="Breadcrumb"><a href="/sport">Sport</a></nav><h1>Football</h1>'+pic('psl','mtpic mtlead')+'<p class="mtmore">'+link(CAF,'Warriors · AFCON group table →')+'</p>'+league(full=True)+latest+recent('Football'))
    roster_page(arts, gs, now, abroads)
    clubs=psl_pages(arts) or []
    league_page('dstv-premiership','South African Premiership')
    league_page('premier-league','Premier League')
    cric=cricket_pages(now)
    xml=sitemap.read_text()
    for sl in ['castle-lager-psl','dstv-premiership','premier-league',*('club/'+c for c in clubs),*cric]:
        loc=BASE_URL+'/sport/'+sl
        if '<loc>'+loc+'</loc>' not in xml:
            xml=xml.replace('</urlset>',f'  <url><loc>{loc}</loc></url>\n</urlset>')
    sitemap.write_text(xml)
    for k in TOURS:
        tour_page(k, gs, arts, releases)
    for g in gs:
        sport,name,desc,url=TOURS[g['tour']]
        title='Zimbabwe v '+g['opp']
        code=form_code(g)
        text=ld([event_ld(g,desc)])+f'<nav class="mt-path" aria-label="Breadcrumb"><a href="/sport">Sport</a>{link(g["tour"],name)}</nav>'+match_hero(g,name)
        text+=match_actions(g)+series_strip(g,gs)
        cricket=CODE[g['tour']]=='Cricket'
        side=watch(g['tour'])
        text+=(f'<div class="mtsplit"><div>{side}</div><div>{h2h(g["opp"])}</div></div>' if side and h2h(g['opp']) else side+h2h(g['opp']))
        if cricket:
            text+=meetings(g['opp'])
            if g['tour']==INDIA:
                text+=squad_block(SQUAD_INDIA)
        text+=(form_list(code) if code else '')
        if g['timed']:
            text+='<p class="mtnote">Local time '+g['start'].strftime('%H:%M %Z')+f' · <a href="{e(g["url"])}">Match details ↗</a></p>'
        else:
            text+=f'<p class="mtmore"><a href="{e(g["url"])}">Match details ↗</a></p>'
        text+=recent(sport)
        if cricket and CRIC.get('formats'):
            text+='<p class="mtmore">'+link('cricket','Zimbabwe cricket records →')+'</p>'
        vs='Zimbabwe vs '+g['opp']
        d_=g['start'].astimezone(CAT)
        page(g['key'],f'{vs}: {g["kind"]}, {d_:%a} {d_.day} {d_:%b %Y} · {name}',f'{vs}, {g["kind"]} at {g["venue"]} on {d_:%A} {d_.day} {d_:%B %Y}'+(f', {d_:%H:%M} CAT' if g['timed'] else '')+(f'. {g["result"]}.' if g['result'] else ': kick-off time, where to watch, form and head to head.'),text,og=ART[g['tour']],crumb=title)

def masthead():
    """Apply the house masthead now, so built pages match the live site."""
    try:
        import os, build_navigation as nav
        here=os.getcwd(); os.chdir(ROOT)
        try:
            menu={p:nav.menus(p) for p in ('','/za')}
            for f in [Path('sport.html'),*Path('sport').rglob('*.html')]:
                nav.decorate(f,menu)
        finally:
            os.chdir(here)
    except Exception as err:
        print('Masthead left to the deploy step:',err)

if __name__=='__main__':
    import sys
    if '--editions' in sys.argv:
        update_editions()
    else:
        build()
        masthead()
