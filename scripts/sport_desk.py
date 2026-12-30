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
    return '<nav class="mt-secondary mtlinks" aria-label="In this section">'+''.join(link(k,v[1].replace(' 2027','').replace(' qualifying','')) for k,v in TOURS.items())+link('football','League tables')+link('caf','CAF releases')+link('zimbabweans-abroad','Players abroad')+link('castle-lager-psl','PSL')+'</nav>'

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

def page(key,title,desc,body,og=None):
    slug='/sport'+('/'+key if key else '')
    depth=key.count('/')+1 if key else 0
    h=page_head(title+' | The Mutapa Times',desc,BASE_URL+slug,'website',BASE_URL+(f'/img/sport/{og}-1800.jpg' if og else '/img/sport-desk.png'),depth=depth,robots='noindex, follow' if key=="caf" else 'index, follow',pfx='')
    h+=page_nav(active='sport',depth=depth,pfx='',region='zw')
    h=h.replace('</head>','<link rel="stylesheet" href="/css/sport-desk.css?v=7"></head>')
    h+=hubnav()+'<main class="desk mtdesk">'+body+'</main>'
    if TICKER:
        h+='<script>window.MT_SPORT_TICKER='+json.dumps(TICKER,ensure_ascii=False).replace('</','<\\/')+'</script>'
    h+=page_footer(depth=depth,extra_scripts='<script defer src="/js/sport-clock.js?v=2"></script><script defer src="/js/sport-desk.js?v=4"></script>',pfx='',region='zw')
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

def psl_pages(arts):
    d=psl_data()
    if not d:
        return
    champ=next((t['team'] for t in d['table'] if t.get('champions')),d['table'][0]['team'])
    rounds=sorted({m['round'] for m in d['results']},reverse=True)
    by=lambda r:[m for m in d['results'] if m['round']==r]
    path='<nav class="mt-path" aria-label="Breadcrumb"><a href="/sport">Sport</a><a href="/sport/football">Football</a></nav>'
    clubs={t['team'] for t in d['table']}
    news_=[a for a in arts if any(c.lower() in a[2].lower() for c in clubs)]
    body=(path+f'<h1>Castle Lager PSL</h1><p class="mtintro">{d["season"]} season · {e(champ)} champions</p>'+pic('psl','mtpic mtlead')
          +'<h2>Final table</h2>'+psl_table(d)+'<h2>Season in numbers</h2>'+psl_numbers(d)
          +f'<h2>Round {rounds[0]}</h2>'+result_rows(by(rounds[0]))
          +'<h2>All results</h2>'+''.join(f'<details class="mtround"><summary>Round {r}<small>{day(by(r)[0]["date"])}</small></summary>{result_rows(by(r))}</details>' for r in rounds[1:])
          +(('<h2>From the sports pages</h2>'+stories(news_[:6])) if news_ else ''))
    page('castle-lager-psl',f'Castle Lager PSL {d["season"]}: table, results and form',f'Castle Lager PSL {d["season"]} final table, form, results for every round and club records.',body,og='psl')
    for t in d['table']:
        rs=club_results(d,t['team'])
        h=[r for r in rs if r['home_side']]; a=[r for r in rs if not r['home_side']]
        split=lambda xs:[len(xs),sum(r['r']=='W' for r in xs),sum(r['r']=='D' for r in xs),sum(r['r']=='L' for r in xs),sum(r['f'] for r in xs),sum(r['a'] for r in xs),sum(3 if r['r']=='W' else r['r']=='D' for r in xs)]
        nums=[(t['pos'],'Position'),(t['pts'],'Points'),(f'{t["w"]}–{t["d"]}–{t["l"]}','Won, drawn, lost'),(f'{t["gf"]}–{t["ga"]}','Goals')]
        res='<div class="mttable mtresults mtclubres"><table><thead><tr><th>Date</th><th>Opponent</th><th></th><th>Score</th><th></th></tr></thead><tbody>'+''.join(
            f'<tr><td>{day(r["date"]).rsplit(",",1)[0]}</td><td><a href="/sport/club/{slug(r["opp"])}">{e(r["opp"])}</a></td><td>{"Home" if r["home_side"] else "Away"}</td><td>{r["f"]}–{r["a"]}</td><td><b class="mtf-{r["r"].lower()}">{r["r"]}</b></td></tr>' for r in reversed(rs))+'</tbody></table></div>'
        cn=[x for x in arts if t['team'].lower() in x[2].lower()]
        status=' · Champions' if t.get('champions') else ' · Relegated' if t.get('relegated') else ''
        body=(path.replace('</nav>','<a href="/sport/castle-lager-psl">Castle Lager PSL</a></nav>')+f'<h1>{e(t["team"])}</h1><p class="mtintro">Castle Lager PSL {d["season"]}{status}</p>'
              +'<div class="mtnumbers mtnumbers--4">'+''.join(f'<div><b>{a}</b><small>{b}</small></div>' for a,b in nums)+'</div>'
              +'<h2>Form</h2>'+mini_dots(rs[-5:])+'<h2>Home and away</h2>'+table('Venue P W D L GF GA Pts',[['Home',*split(h)],['Away',*split(a)]])
              +'<h2>Results</h2>'+res+(('<h2>From the sports pages</h2>'+stories(cn[:6])) if cn else ''))
        page('club/'+slug(t['team']),f'{t["team"]}: Castle Lager PSL {d["season"]} results and form',f'{t["team"]} in the Castle Lager PSL {d["season"]}: position, form, home and away record and every result.',body,og='psl')
    return [slug(t['team']) for t in d['table']]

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
    xml=sitemap.read_text()
    for sl in ['castle-lager-psl','dstv-premiership','premier-league',*('club/'+c for c in clubs)]:
        loc=BASE_URL+'/sport/'+sl
        if '<loc>'+loc+'</loc>' not in xml:
            xml=xml.replace('</urlset>',f'  <url><loc>{loc}</loc></url>\n</urlset>')
    sitemap.write_text(xml)
    for k,(sport,name,desc,url) in TOURS.items():
        batch=[g for g in gs if g['tour']==k]
        html=f'<nav class="mt-path" aria-label="Breadcrumb"><a href="/sport">Sport</a></nav><h1>{name}</h1><p class="mtintro">{desc}</p>'+pic(ART[k],'mtpic mtlead')
        if batch:html=ld([event_ld(g,desc) for g in batch])+html+actions+panel(batch)
        if k==CAF:
            relevant=[r for r in releases if re.search(r'AFCON|Africa Cup of Nations',r['title'],re.I) and '2027' in r['title']]
            html+=group()+'<h2>CAF announcements</h2>'+caf_links(relevant[:3])+'<p class="mtmore">'+link('caf','All CAF releases →')+'</p>'
        if k==RWC:html+=form_list('rugby')+h2h('Wales')+h2h('Tonga')+'<h2>Watching from Zimbabwe</h2><p>Adelaide changes its clocks between the Wales and England games. The opening match starts at 04:45 in Harare. England kick off against the Sables at 11:45. Townsville stays on Queensland time, putting the Tonga match at 12:15 in Zimbabwe.</p>'
        if k==INDIA:html+=watch(INDIA)+h2h('India')+form_list('cricket')+f'<h2>Zimbabwe’s ODI squad</h2><p>Sikandar Raza (captain), Brian Bennett, Ryan Burl, Ben Curran, Brad Evans, Innocent Kaia, Wessly Madhevere, Tadiwanashe Marumani, Wellington Masakadza, Ernest Masuku, Blessing Muzarabani, Antum Naqvi, Newman Nyamhuri, Brendan Taylor and Tafadzwa Tsiga.</p><p class="mtmore"><a href="{SQUAD}">ICC squad announcement ↗</a></p>'
        if k==CWC:html+='<h2>Following Zimbabwe across three cities</h2><p>Bulawayo hosts the first two games only two days apart. The team moves to Harare for Australia and Pakistan before the group finale in Victoria Falls.</p>'+''.join(f'<p><a href="/articles/2026-06-02-where-to-stay-in-{city.lower().replace(" ","-")}.html">Where to stay in {city} →</a></p>' for city in ['Bulawayo','Harare','Victoria Falls'])+'<p><a href="/flights/">Flights to Zimbabwe →</a></p>'
        html+=f'<p class="mtmore"><a href="{url}">Official schedule ↗</a></p>'+recent(sport)
        page(k,name+' · Zimbabwe',desc,html,og=ART[k])
    for g in gs:
        sport,name,desc,url=TOURS[g['tour']]
        title='Zimbabwe v '+g['opp']
        text=ld([event_ld(g,desc)])+f'<nav class="mt-path" aria-label="Breadcrumb">{link(g["tour"],name)}</nav><h1>{title}</h1><p class="mtclock"{clock_attrs(g)}><small>{g["kind"]} <em class="mtstate"></em></small></p><p class="mtintro">{stamp(g)}<br>{e(g["venue"])}</p>'+pic(ART[g['tour']],'mtpic mtlead')
        if g['result']:text+=f'<h2>{e(g["result"])}</h2>'
        if g['timed']:text+='<p><small>Local time '+g['start'].strftime('%H:%M %Z')+'</small></p>'
        code=form_code(g)
        text+=match_actions(g)+watch(g['tour'])+h2h(g['opp'])+(form_list(code) if code else '')+f'<p class="mtmore"><a href="{e(g["url"])}">Match details ↗</a></p>'
        text+='<h2>Also in this competition</h2>'+panel([a for a in gs if a!=g and a['tour']==g['tour']])+recent(sport)
        page(g['key'],title+' · '+name,desc,text,og=ART[g['tour']])

if __name__=='__main__':
    import sys
    if '--editions' in sys.argv:
        update_editions()
    else:
        build()
