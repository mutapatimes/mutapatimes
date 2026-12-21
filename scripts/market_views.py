"""Render Zimbabwe market sections from the dated snapshots in the Pages build."""
from datetime import date, datetime
from functools import lru_cache
from html import escape
from pathlib import Path
import json
import re


def h(value):
    return escape(str(value))


@lru_cache(None)
def data(name):
    return json.loads(Path('data', name+'.json').read_text())


def stamp(value):
    if not value:
        return 'Date unavailable'
    day = date.fromisoformat(value[:10])
    return f'{day.day} {day:%B %Y}'


def move(value):
    if value is None:
        return '—'
    tone = 'rise' if value > 0 else 'fall' if value < 0 else ''
    return f'<span class="{tone}">{value:+.2f}%</span>'


def trend(exchange, index, day):
    path = Path('data', exchange+'-history.json')
    if not index or not path.exists() or not day:
        return ''
    series = [(row['d'], row['idx'][index['name']])
              for row in data(exchange+'-history')['series']
              if row['d'] <= day and isinstance(row.get('idx', {}).get(index['name']), (int,float))][-30:]
    if len(series)<2 or series[-1][0]!=day:
        return ''
    values = [v for _,v in series]
    low, high = min(values), max(values)
    points = ' '.join(f'{i*500/(len(values)-1):.1f},{108-96*(v-low)/(high-low):.1f}'
                      if high>low else f'{i*500/(len(values)-1):.1f},60'
                      for i,v in enumerate(values))
    return f"""<div class="closing-line">
      <svg viewBox="0 0 500 120" preserveAspectRatio="none" role="img"
        aria-label="{len(values)} closes, range {low:,.2f} to {high:,.2f} points">
        <path d="M0 12H500 M0 60H500 M0 108H500" stroke="currentColor" opacity=".18"/>
        <polygon points="0,120 {points} 500,120" fill="currentColor" opacity=".08"/>
        <polyline points="{points}" stroke="currentColor" fill="none" stroke-width="2" vector-effect="non-scaling-stroke"/>
      </svg><div><span>{stamp(series[0][0])}</span><span>{stamp(day)}</span></div></div>"""


def close_board(exchange):
    snapshot = data(exchange+'-market-activity')
    title = exchange.upper()
    index = next((r for r in snapshot.get('indices',[]) if 'ALLSHARE' in r['name'].replace(' ','').upper()),None)
    latest = stamp(snapshot.get('as_of'))
    value = f'{index["value"]:,.2f}' if index and index.get('value') is not None else '—'
    delta = move(index.get('change_pct')) if index else ''
    listings = data('mosi-directory')
    movers = []
    for item in snapshot.get('gainers',[]) + snapshot.get('losers',[]):
        symbol = item.get('symbol')
        label = h(item['name'])
        if symbol in listings:
            label = f'<a href="/companies/{h(listings[symbol]["slug"])}/">{label}</a>'
        movers.append(f'<li>{label}<b>{move(item.get("change_pct"))}</b></li>')
    activity = snapshot.get('activity') or {}
    figures = ''.join(f'<div><dt>{key}</dt><dd>{num:,.0f}</dd></div>'
                      for key,num in [('Trades',activity.get('trades')),('Volume',activity.get('volume'))]
                      if num is not None)
    summary = f"""<a class="closing-report" href="/{exchange}/">
        <div class="closing-type"><b>{title} All Share</b><time>{latest}</time></div>
        <div class="closing-value">{value} <small>{delta}</small></div>
        {trend(exchange,index,snapshot.get('as_of'))}
        <dl>{figures}</dl></a>"""
    detail = f'''<section><header><h2>{title} gainers and losers</h2><a href="/{exchange}/">All listings</a></header>
        <ul>{"".join(movers) or "<li>No moves reported</li>"}</ul></section>'''
    return summary, detail


def overview(doc):
    summaries, tables = zip(*(close_board(ex) for ex in ('zse','vfex')))
    overview = f'''<div class="closing-spread">{"".join(summaries)}</div>
       <div class="market-pair">{"".join(tables)}</div>
       <p class="market-source">Daily percentage changes from the <a href="/zse/">Zimbabwe Stock Exchange</a> and
       <a href="/vfex/">Victoria Falls Stock Exchange</a>. <a href="/companies/">Compare companies</a></p>'''
    doc = doc.replace('<h1>African markets</h1><p>Closing prices and daily changes across African exchanges.</p>', '<h1>Markets</h1>')
    doc = doc.replace('<!-- Continental indices band -->',overview,1)
    doc = re.sub(r'<section class="markets-band markets-zse".*?</section>', '', doc,flags=re.S)
    doc = re.sub(r'<section class="markets-band markets-vfex".*?</section>', '''<section class="markets-band markets-vfex">
      <h2 class="markets-section-h">VFEX notices</h2><div id="marketsVfexNotices"></div></section>''',doc,flags=re.S)
    doc = doc.replace('<script defer src="js/vfex-ticker-tape.js"></script>', '')
    for title, name in [('Pan-African indices','markets-indices'),('Commodities','commodities')]:
        marker = f'<h2 class="markets-section-h">{title}</h2>'
        doc = doc.replace(marker, marker+f'<p class="snapshot-date">Historical snapshot · {stamp(data(name).get("fetched_at"))}</p>')
    doc = re.sub(r'<p class="service-result">Historical quotes .*?</p>', '', doc)
    doc = doc.replace('js/markets.js"', 'js/markets.js?v=board1"')
    return re.sub(r'<p class="markets-foot-note markets-foot-note--lead">.*?</p>','',doc, flags=re.S)


@lru_cache(None)
def directory_dates():
    dates = {}
    for path in Path('zse').glob('*.html'):
        match = re.search(r'Data as of (\d{2}/\d{2}/\d{4})',path.read_text())
        if match:
            try:
                dates[path.name] = stamp(datetime.strptime(match[1],'%d/%m/%Y').date().isoformat())
            except ValueError:
                continue
    return dates


def zse(doc, raw):
    doc = re.sub(r'<section class="rr-rail".*?</section>', '''<nav class="finance-index" aria-label="Market research">
      <a href="/markets">Market overview</a><a href="/companies/">Compare companies</a>
      <a href="/dividends/">Dividend calendar</a><a href="/indicators/">Economic indicators</a></nav>''',doc,flags=re.S)
    doc = doc.replace('Latest closing price Data as of /2026.', 'Closing price unavailable.')
    doc = doc.replace('<main>', '<main><a href="/" class="section-brand">The Mutapa Times</a>',1)
    doc = doc.replace('Latest closing price is','Recorded closing price was').replace('Recent coverage','Company coverage')
    if raw!='/zse/index.html':
        return doc
    doc = re.sub(r'<header class="zse-section-header">.*?</header>', '''<header class="section-heading">
      <div><a class="finance-parent" href="/markets">Markets</a><h1>Zimbabwe Stock Exchange</h1>
      <p>Shares, funds and trading activity on the ZSE. Prices in Zimbabwe Gold (ZWG).</p></div></header>
      <nav class="finance-index" aria-label="ZSE sections"><a href="#zse-eod">Market activity</a>
      <a href="#zse-chart">Index history</a><a href="#listed">Listed companies</a>
      <a href="/companies/">Compare companies</a></nav>''',doc,flags=re.S)
    doc = re.sub(r'<figure class="zse-hub-img">.*?</figure>', '', doc, flags=re.S)
    doc = re.sub(r'<section class="zse-news".*?</section>', '', doc, flags=re.S)
    dates = directory_dates()
    def dated_name(match):
        day = dates.get(match[2], 'Date unavailable')
        return match[1] + '<small>' + h(day) + '</small></td>'
    doc = re.sub(r'(<td><a href="\./([^"]+)">.*?</a>)</td>', dated_name, doc)
    doc = doc.replace('<div class="zse-stats"', '''<header id="listed"><h2>Listed companies and funds</h2>
      <p class="snapshot-date">Historical prices and performance. Each company’s quote date appears below its name.</p></header><div class="zse-stats"''',1)
    doc = doc.replace('Search by company name…','Company or sector')
    doc = doc.replace("if (key === 'ytd')", """if (key === 'day') {
        var left = parseFloat(a.cells[3].textContent.replace('−','-'));
        var right = parseFloat(b.cells[3].textContent.replace('−','-'));
        if (isNaN(left) || isNaN(right)) return Number(isNaN(left))-Number(isNaN(right));
        return sortDir * (left-right);
      }
      if (key === 'ytd')""")
    return re.sub(r'(<th data-sort="[^"]+"[^>]*>)([^<]+)</th>',r'\1<button type="button">\2</button></th>',doc)


def render(doc, raw):
    if raw == '/markets.html':
        doc = overview(doc)
    elif raw.startswith('/zse/'):
        doc = zse(doc,raw)
        if raw == '/zse/index.html':
            doc = re.sub(r'<div class="zse-stats"[^>]*>.*?\n  </div>', '', doc, count=1, flags=re.S)
            panels = '<div id="zse-eod"></div>\n  <div id="zse-chart"></div>'
            if panels in doc and '</table>\n  </div>' in doc:
                doc = doc.replace(panels, close_board('zse')[0].replace('href="/zse/"','href="#zse-chart"'),1)
                doc = doc.replace('</table>\n  </div>', '</table>\n  </div>'+panels,1)
    elif raw.startswith('/vfex/'):
        if raw == '/vfex/index.html':
            report = close_board('vfex')[0].replace('href="/vfex/"','href="#quote-search"')
            doc = re.sub(r'<div class="vfex-stats"[^>]*>.*?\n  </div>', lambda _: report, doc, count=1, flags=re.S)
        return doc.replace('</head>','<link rel="stylesheet" href="/css/market-pages.css"></head>',1)
    elif raw.startswith('/companies/'):
        if raw=='/companies/index.html':
            doc = doc.replace('<h1>Companies</h1>','<h1>Listed companies</h1>')
    elif raw=='/dividends/index.html':
        doc = doc.replace('<details class="market-notices"', '''<input type="search" id="notice-filter" placeholder="Company or symbol" aria-label="Filter dividend notices">
            <p id="notice-count" role="status"></p><script defer src="/js/dividend-filter.js"></script><details class="market-notices"''',1)
    elif raw=='/indicators/index.html':
        doc = doc.replace('<div class="service-grid">','<p><a href="/economy">Explore the economy in six charts</a></p><div class="service-grid">',1)
    else:
        return doc
    doc = doc.replace('class="zse-tablewrap"', 'class="zse-tablewrap" role="region" tabindex="0" aria-label="Company prices and performance"')
    doc = re.sub(r'<body\b','<body data-market-page="true"',doc,count=1)
    return doc.replace('</head>','<link rel="stylesheet" href="/css/finance.css"><link rel="stylesheet" href="/css/market-pages.css"></head>',1)
