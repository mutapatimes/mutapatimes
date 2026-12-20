"""Render static navigation and a crawlable lead on each Pages build."""
from pathlib import Path
from html import escape as h
import json

root=Path('zh')
pages={'':'首页','business':'商业财经','china':'中国相关','property':'房产','fx':'汇率换算','mining':'矿山名录','schools':'ATS 学校'}
labels={'business':'津巴布韦商业财经新闻','':'津巴布韦新闻与生活服务','china':'中国相关报道','property':'津巴布韦买房与租房','fx':'货币换算与参考汇率','mining':'津巴布韦矿山名录','schools':'津巴布韦 ATS 独立学校名录'}
import re
from datetime import datetime,timezone
from html import unescape

def business_topic(row):
    if row['region']!='ZW':
        return ''
    title=row['t']
    if re.search(r'\b(?:wins? gold|bank of the|share experiences|power-share|gold digger|ticket prices|cancer machines|contractor-bid|child protection|special investigating unit|public broadcaster)\b',title,re.I):return ''
    if row['c'].lower() in ('sport','sports','health','entertainment'):return ''
    if re.search(r'\b(?:betting|rugby|springbok|botswana|Mossel Bay)\b',title,re.I) and not re.search('Zimbabwe|Zim-',title,re.I):return ''
    if re.search(r'\b(?:GBV|scam|gold medal|FC Platinum|cup final|homecoming)\b',title,re.I):return ''
    topics=[
        ('金融市场', r'bank\w*|CBZ|CABS|ZSE|VFEX|stocks?|equities|exchange|forex|ZiG|ZWG|currency|currencies|dividends?|pensions?|bonds?|securities|insurance|fintech|capital markets?|interest rates?'),
        ('矿业能源', r'mining|miners?|mines?|lithium|coal|diamonds?|gold|platinum|chrome|copper|energy|electricity|solar|fuel|ZESA|oil|power plant'),
        ('经济贸易', r'econom\w+|inflation|trade|imports?|exports?|tariffs?|tax\w*|fiscal|GDP|budget|debt|tobacco|agricultur\w+|farmers?|maize|ZimTrade|cotton|sugar|wheat|cattle|harvest|commodities|remittances|tourism'),
        ('企业动态', r'compan(?:y|ies)|manufactur\w*|industrial\w*|industries|industri(?:al|es)|invest\w*|capital|revenue|earnings|shares?|profits?|mergers?|acquisition|retail\w*|business\w*|production|entrepreneurs?|enterprises?|exports?|property|real estate|housing|telecom\w*|data cost|airline\w*|Econet|Delta|Dairibord|Innscor|Kavango|OK Zimbabwe|Meikles|Seed Co|Simbisa|SMEs?|NetOne|Telecel|Zimplats|infrastructure|BYD|Tanganda'),
    ]
    if re.search(r'\b(?:funeral|obituary|dies|killed|rape|murder|deaths?|football|match report|arrested|suicide)\b',title,re.I):
        return ''
    for label,pattern in topics:
        if re.search(r'\b(?:'+pattern+r')\b',title,re.I):return label
    if row['c'].lower() in ('business','economy') and re.search(r'\$|%|\b(?:deal|prices?|sales|funding|loans?|funds?|operations?|factory|output|brand|supply|financ\w+|turnover|finances?|entrepreneurship)\b',title,re.I):
        return '企业动态'
    return ''

# Keep both the static listing and browser filters on the same classifications.
payload=json.loads((root/'news.json').read_text())
translations=json.loads((root/'titles.json').read_text())
news=payload['items']
for r in news:
    if r['t'] in translations:r['zh']=translations[r['t']]
    r.pop('biz',None)
    if payload['updated']-r['d']<=35*86400:
        topic=business_topic(r)
        if topic:r['biz']=topic
(root/'news.json').write_text(json.dumps(payload,ensure_ascii=False,separators=(',',':')))
business=[r for r in news if r.get('biz')]

index=Path('index.html').read_text()
endpoint=unescape(re.search(r'<form class="essential-form"[^>]*action="(https://[^"]+\.sibforms\.com/serve/[^"]+)"',index)[1])
groups=[
 ('新闻与财经',[('中文首页','/zh/'),('津巴布韦商业','/zh/business/'),('中国相关报道','/zh/china/'),('股票行情 · ZSE','/zse/'),('英文版 · English','/')]),
 ('生活与投资',[('房产与历史价格','/zh/property/'),('汇率换算','/zh/fx/'),('矿山名录','/zh/mining/'),('ATS 学校名录','/zh/schools/'),('哈拉雷生活指南','/zh/settle/')]),
 ('关于本报',[('关于我们','/about.html'),('广告合作','/advertising.html'),('联系编辑部','mailto:news@mutapatimes.com'),('电子报订阅','#subscribe')]),
 ('关注我们',[('LinkedIn','https://www.linkedin.com/company/the-mutapa-times'),('Instagram','https://www.instagram.com/mutapatimes'),('Facebook','https://www.facebook.com/MutapaTimes'),('X','https://x.com/mutapatimes')])
]
columns=''
for title,links in groups:
    entries=''.join(f'<li><a href="{h(url)}">{h(name)}</a></li>' for name,url in links)
    columns+=f'<div class="atlantic-foot-col"><details open><summary>{title}</summary><ul>{entries}</ul></details></div>'
common='<link rel="stylesheet" href="/zh/publication.css"><link rel="stylesheet" href="/css/chinese-house.css?v=2"><script defer src="/js/ticker-tape.js?v=3"></script>'
ticker='<div id="zh-market" role="region" aria-label="津巴布韦证券交易所收盘行情"></div>'
foot=f'''<section id="subscribe" class="zh-signup" aria-labelledby="subscribe-heading">
<img src="/img/harare-palms.jpg" alt="" loading="lazy">
<div class="signup-grid"><div><p class="signup-label" lang="en">THE MUTAPA TIMES NEWSLETTER</p>
<h2 id="subscribe-heading">订阅穆塔帕时报英文电子报</h2>
<p>免费获取津巴布韦商业新闻、市场数据与本报原创分析。</p></div>
<div><form action="{h(endpoint)}" method="post" target="_blank" rel="noopener noreferrer">
<label for="subscriber-email">电子邮箱</label>
<div><input type="email" name="EMAIL" id="subscriber-email" placeholder="you@example.com" autocomplete="email" required>
<button type="submit">免费订阅</button></div></form>
<p class="policy">提交后将在新窗口显示订阅结果。可随时退订。 <a href="/privacy.html">隐私政策</a></p></div></div></section>
<footer class="atlantic-foot zh-foot"><div class="atlantic-foot-inner">
<a class="signature" href="/zh/">The Mutapa Times <span>穆塔帕时报</span></a>
<p>津巴布韦商业、投资与生活指南 · <a href="/zh/rentals/">哈拉雷租房</a> · <a href="/zh/lithium/">津巴布韦锂矿</a></p>
<div class="atlantic-foot-grid">{columns}</div>
<div class="atlantic-foot-fine"><a href="/terms.html">使用条款</a><a href="/privacy.html">隐私政策</a><a href="/advertising.html">广告政策</a><a href="mailto:news@mutapatimes.com">news@mutapatimes.com</a></div>
<p class="atlantic-foot-copy">© 2020–{datetime.now(timezone.utc).year} The Mutapa Times. 版权所有 · 本报在英国运营</p>
<p class="atlantic-foot-copy">时间为哈拉雷当地时间（UTC+2）。标题为中文选译或原文。ZSE 行情为收盘数据。</p></div></footer>'''
for guide in ('settle','renting','admissions'):
    p=root/guide/'index.html'
    doc=p.read_text()
    if '/zh/publication.css' not in doc:
        doc=doc.replace('</head>',common+'</head>')
    if 'id="zh-market"' not in doc:
        doc=doc.replace('</main>', '</main>'+ticker)
    start=doc.index(ticker)+len(ticker)
    doc=doc[:start]+foot+doc[doc.index('</footer>',start)+len('</footer>'):]
    p.write_text(doc)

focus=[r for r in news if r['tags'] and r['region']=='ZW']
lead=next((r for r in focus[:10] if any(k in r['t'].lower() for k in ['lithium','gold mine','mining'])),None)
def headline(r):
    return f'<a href="{h(r["u"])}">{h(r.get("zh") or r["t"])}</a>'
def cover():
    if not lead:return ''
    return f'''<figure class="lead"><img src="/img/mining/_hero.jpg" alt="矿区资料图片"><figcaption>
    <small>中津经贸　/　矿业</small><h2>{headline(lead)}</h2><span>{h(lead["s"])}　·　矿区资料图片</span></figcaption></figure>'''
def fallback(key):
    items=business if key=='business' else ([r for r in news if r['region']=='ZW'] if key=='' else [r for r in news if r['tags']])
    return ''.join('<p>'+headline(r)+'</p>' for r in items[:8])
def home():
    return f'''<div class="feature">{cover()}<div class="headlines"><div class="section"><h2>津巴布韦商业</h2><a href="/zh/business/">全部报道 →</a></div>
    <div id="heads">{''.join('<p>'+headline(r)+'</p>' for r in [x for x in business if x!=lead][:5])}</div></div></div>'''
def rail():
    return '''<aside><div class="section"><h2>汇率换算</h2><a href="/zh/fx/">所有币种 →</a></div><div id="convert"></div>
    <div class="section"><h2>最新房源</h2><a href="/zh/property/">查看全部 →</a></div><div id="picks">读取房源…</div>
    <div class="section"><h2>实用指南</h2></div><div class="guides">
    <a href="/zh/settle/"><img src="/img/airports/harare.webp" alt="">带孩子搬到哈拉雷，第一周住哪里？</a>
    <a href="/zh/renting/"><img src="/img/harare-palms.jpg" alt="">在哈拉雷租房，首月要准备多少钱？</a>
    <a href="/zh/admissions/"><img src="/img/schools/st-george-s-college.jpg" alt="">转学前怎样确认学位与学费？</a></div></aside>'''
topics = {'rentals':'哈拉雷租房', 'lithium':'津巴布韦锂矿'}
labels.update(rentals='哈拉雷租房：各区月租与出租房源', lithium='津巴布韦锂矿：主要矿区与行业新闻')

def rental_guide():
    data = json.loads(Path('data/property-listings.json').read_text())
    homes = [r for r in data.get('rentals',[]) if 'harare' in r['location'].lower()
             and r['url'].startswith('https://www.property.co.zw/for-rent/')]
    cards = []
    for r in sorted(homes,key=lambda row:row['location']):
        beds = h(str(r['beds']))+' 卧室' if r.get('beds') else '卧室数量待确认'
        cards.append(f'<a class="entry" href="{h(r["url"])}"><em>月租 {h(r["price"] or "面议")}</em>'
                     f'<h3>{h(r["location"])}</h3><p>{beds} · {h(r["title"])}</p><small>查看原始房源与联系方式 ↗</small></a>')
    date = data.get('rentals_fetched_at','')[:10]
    return f"""<p>在哈拉雷找长租房，可以先按社区比较月租，再向房东确认押金、物业费、供水和备用电源费用。下列价格是挂牌报价，不代表各区平均租金。</p>
    <div class="section"><h2>哈拉雷出租房源（{len(cards)} 套）</h2><a href="/zh/property/?type=rent">按卧室数量和价格筛选 →</a></div>
    <p id="count">来源：Property.co.zw · {h(date)} · USD 为美元，房源状态以原始页面为准。</p>
    <div class="grid">{''.join(cards) or '暂未收录哈拉雷出租房源。'}</div>
    <div class="section"><h2>签约前怎样估算首月开支？</h2></div>
    <p>把首月租金、押金和一次性费用分开列出。例如月租 750 美元，若房东要求一个月押金，入住时仅这两项就需要 1,500 美元。还要确认水电和网络是否单独计费。</p>
    <p><a href="/zh/renting/">查看租房询价中英文模板 →</a>　<a href="/zh/fx/">美元换算人民币 →</a></p>"""

def lithium_guide():
    mines = json.loads(Path('data/mines.json').read_text())['mines']
    cards = []
    for mine in mines:
        if mine['commodity'] != 'Lithium':
            continue
        location = mine.get('wp',{}).get('location_label') or ''
        cards.append(f'<a class="entry" href="/mining/{h(mine["slug"])}.html"><h3>{h(mine["name"])}</h3>'
                     f'<p>{h(location)}</p><small>英文矿区资料 →</small></a>')
    stories = [r for r in news if r['region']=='ZW' and re.search(r'lithium|spodumene|锂',r['t'],re.I)
               and re.search(r'Zimbabwe|Bikita|Arcadia|Kamativi|Sandawana|津巴布韦',r['t'],re.I)]
    links = ''.join('<p>'+headline(r)+' · '+h(r['s'])+'</p>' for r in stories[:12])
    return f"""<p>用矿区英文名查找津巴布韦锂矿资料，追踪锂精矿加工、出口和矿业企业动态。名录包含历史矿区，收录并不表示矿山目前仍在生产。</p>
    <div class="section"><h2>锂矿与矿区资料</h2><a href="/zh/mining/">浏览全部矿种 →</a></div>
    <div class="grid">{''.join(cards)}</div>
    <div class="section"><h2>津巴布韦锂矿新闻</h2><a href="/zh/china/">中津经贸报道 →</a></div>
    <div class="headlines">{links or '暂无相关报道。'}</div>
    <div class="section"><h2>怎样读懂锂矿产量数据？</h2></div>
    <p>原矿、锂精矿和碳酸锂当量是不同的统计口径。比较两座矿山前，先核对产品类型、品位和报告期，再区分设计年产能与实际产量。</p>"""

for key,name in {**pages,**topics}.items():
    tagline='津巴布韦商业、投资与生活指南'
    seo={
      '':'津巴布韦中文新闻与哈拉雷生活指南｜穆塔帕时报',
      'property':'津巴布韦房产：哈拉雷租房、买房与房价｜穆塔帕时报',
      'schools':'津巴布韦国际学校与私立学校名录｜穆塔帕时报',
      'mining':'津巴布韦矿山名录：锂矿、金矿与铂矿｜穆塔帕时报',
      'china':'中津关系与中非经贸新闻｜穆塔帕时报',
      'fx':'津巴布韦汇率换算：美元、人民币与津巴布韦金元｜穆塔帕时报 Mutapa Times',
    }.get(key,labels[key]+'｜穆塔帕时报 Mutapa Times')
    description={
      'rentals':'查看津巴布韦哈拉雷各区出租房源、美元月租与卧室数量，比较首月预算，获取联系房东的中英文询价模板。',
      'lithium':'查阅津巴布韦 Arcadia、Bikita、Kamativi 和 Sandawana 锂矿资料，追踪锂矿开采、加工与出口新闻。',
      '':'阅读津巴布韦商业与投资新闻，查询汇率、房价、租金、矿山和 ATS 学校，了解哈拉雷生活。',
      'business':'按发布时间浏览津巴布韦企业、金融市场、矿业能源和经济贸易报道。',
      'china':'追踪中国与津巴布韦、南非的经贸往来，阅读中国驻津巴布韦大使馆消息、中资企业动态和矿业投资报道。',
      'property':'浏览津巴布韦出售及出租房屋，按地区、卧室和价格筛选，以美元或人民币查看报价，对比历年租金与售价。',
      'fx':'查询津巴布韦金元、人民币、美元及南非兰特的参考汇率，输入金额即可双向换算。',
      'mining':'按矿种和名称检索津巴布韦矿山，查阅锂矿、金矿、铂族金属及其他矿区资料。',
      'schools':'查询津巴布韦 ATS 独立学校，按省份、学段、寄宿或走读条件查找学校和入学指南。'
    }[key]
    english={
        'rentals':('/property','Property'),
        'lithium':('/mining/','Mining'),
        'schools':('/schools/','Schools'),
        'property':('/property.html','Property'),
        'mining':('/mining/','Mining'),
        'fx':('/fx.html','FX'),
        'business':('/economy.html','Economy'),
        'china':('/articles.html','Articles'),
        '':('/','Home')
    }[key]
    path=root/key
    path.mkdir(exist_ok=True)
    nav=''.join(f'<a href="/{root/k}/"'+(' aria-current="page"' if k==key else '')+f'>{v}</a>' for k,v in pages.items())
    title=labels[key]
    body=f'<h1>{title}</h1>' if key else '<h1 class="sr">穆塔帕时报：津巴布韦商业、投资与生活指南</h1>'
    if key in ('','china','business'):
        body+='<div class="layout"><div>'+(home() if not key else '<p>来自津巴布韦版的企业、金融市场、矿业能源与经济贸易报道。按原文发布时间排列。</p>' if key=='business' else '<p>汇集津巴布韦版与南非版中提及中国、台湾、香港、澳门及中资企业的报道。按原文发布时间排列，点击查看原文。</p>')
        body+=f'''<section id="feed"><div class="section"><h2>{'最新报道' if not key or key=='business' else '新闻档案'}</h2><button id="refresh">刷新 ↻</button></div>
        <div id="tabs"></div><div id="feedStatus" role="status"></div><div id="stories">{fallback(key)}</div><button hidden id="more">加载更多</button></section></div>{rail()}</div>'''
    elif key=='rentals':
        body+=rental_guide()
    elif key=='lithium':
        body+=lithium_guide()
    elif key=='fx':
        body+='''<div class="layout fx"><section><div id="convert">读取汇率…</div><div id="table"></div></section><aside><h2>如何换算</h2><p>以美元为基准，先将原币种折算为美元，再换成目标币种。人民币、津巴布韦金元和南非兰特可双向换算。</p><p>结果仅供参考，不含银行费用或买卖价差。实际成交价请以交易机构为准。</p><a href="/fx.html">英文汇率页 →</a></aside></div>'''
    else:
        if key=='mining':body+='<p><a href="/zh/lithium/">津巴布韦锂矿资料与行业新闻 →</a></p>'
        if key=='property':body+='<p><a href="/zh/rentals/">按社区查看哈拉雷出租房源与月租 →</a></p>'
        note={'property':'<a href="/zh/renting/">租房指南与首月预算 →</a>','schools':'<a href="/zh/admissions/">入学指南与英文询问信 →</a>','mining':'<a href="/mining/">英文矿山名录 →</a>'}[key]
        if key=='property':
            body+='<div id="tabs" role="group" aria-label="交易类型"><button id="sale" aria-pressed="true">买房</button><button id="rent" aria-pressed="false">租房</button></div>'
        body+=f'''<div class="subline">{note}<span id="source"></span></div><div id="filters"></div><p role="status" id="count">读取目录…</p><h2 class="sr">{title}查询结果</h2><div id="results" class="grid"></div>'''
        if key=='property':body+='<section id="history"><h2>历年房产价格</h2><div id="market"></div></section>'
    (path/'index.html').write_text(f'''<!doctype html>
<html lang="zh-Hans"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{seo}</title><meta name="description" content="{description}">
<meta property="og:site_name" content="穆塔帕时报 Mutapa Times"><meta property="og:title" content="{seo}">
<meta property="og:locale" content="zh_CN"><meta property="og:type" content="website">
<meta property="og:description" content="{description}"><meta property="og:url" content="https://mutapatimes.com/{path}/">
<meta property="og:image" content="https://mutapatimes.com/img/harare-palms.jpg">
<link rel="canonical" href="https://mutapatimes.com/{path}/"><link rel="icon" href="/img/brand/mark-favicon-256.png">
<link rel="stylesheet" href="/zh/desk.css">{'<script defer src="/js/property-data.js"></script>' if key=='property' else ''}
<script defer src="/zh/desk.js?v=20261219rent"></script>{common}</head>
<body data-page="{key}"><a class="sr" href="#main">跳到正文</a>
<header><div class="wrap"><div class="mini"><span id="date">津巴布韦</span><span id="clock"></span><a class="subscribe-jump" href="#subscribe">订阅</a><a class="counterpart" hreflang="en" lang="en" href="{english[0]}">English · {english[1]}</a></div>
<div class="mast"><div class="identity"><a href="/zh/" class="brand"><span lang="en">The Mutapa Times</span><b>穆塔帕时报</b></a><p>{tagline}</p></div>
<form role="search" action="/zh/#feed"><input type="search" name="q" aria-label="搜索新闻" placeholder="搜索新闻 · Search news" maxlength="100"><button aria-label="搜索">搜索</button></form></div></div>
<nav aria-label="中文版"><div class="wrap">{nav}<a href="/zh/settle/">生活指南</a><a href="/" class="english-home" lang="en" hreflang="en">English</a></div></nav></header>{ticker}
<div class="strip" role="region" aria-label="哈拉雷天气和汇率"><div class="wrap" id="rates"><span id="weather"></span><span id="quotes"></span></div></div>
<main class="wrap" id="main">{body}<noscript>启用 JavaScript 后可使用实时数据及查询功能。</noscript></main>
{foot}</body></html>''')

# Render meaningful directory content before the interactive filters load.
def snapshot(key):
    files = {'property':'property-listings', 'mining':'mines', 'schools':'ats-schools', 'fx':'fx-rates'}
    data = json.loads(Path('data', files[key]+'.json').read_text())
    if key == 'fx':
        rows = ''.join(f'<tr><th>{name}</th><td>{data["rates"][code]}</td></tr>'
                       for code,name in [('CNY','人民币 CNY'),('ZWG','津巴布韦金元 ZWG'),('ZAR','南非兰特 ZAR')]
                       if code in data['rates'])
        return f'<h2>1 美元可兑换</h2><table>{rows}</table><p>参考汇率 · {h(data["as_of"])}</p>'
    cards = []
    if key == 'property':
        for field,kind in [('listings','售价'),('rentals','月租')]:
            for item in data.get(field,[]):
                if not item['url'].startswith('https://www.property.co.zw/'):
                    continue
                cards.append(f'<a class="entry" href="{h(item["url"])}"><em>{kind} {h(item["price"] or "面议")}</em>'
                             f'<h3>{h(item["location"] or item["title"])}</h3><p>{h(item["title"])}</p></a>')
    else:
        for item in data['schools' if key=='schools' else 'mines']:
            detail = item.get('city') or item.get('commodity') or ''
            cards.append(f'<a class="entry" href="/{key}/{h(item["slug"])}.html">'
                         f'<h3>{h(item["name"])}</h3><p>{h(detail)}</p><small>英文详情 ↗</small></a>')
    return ''.join(cards)

origin = 'https://mutapatimes.com'
pairs = {'':('index.html','/'), 'property':('property.html','/property'),
         'schools':('schools/index.html','/schools/'), 'mining':('mining/index.html','/mining/'),
         'fx':('fx.html','/fx')}

def language_links(doc, en, zh):
    head, rest = doc.split('</head>',1)
    head = re.sub(r'<link\b[^>]*hreflang="(?:en|zh-Hans|x-default)"[^>]*>', '', head, flags=re.I)
    links = ''.join(f'<link rel="alternate" hreflang="{lang}" href="{url}">\n'
                    for lang,url in [('en',en),('zh-Hans',zh),('x-default',en)])
    return head.rstrip()+'\n'+links+'</head>'+rest

sections = [*pages,*topics,'renting','admissions','settle']
for key in sections:
    file = root/key/'index.html'
    doc = file.read_text()
    tracking = '<script defer src="/zh/analytics.js"></script>'
    if tracking not in doc:
        doc = doc.replace('</head>', tracking + '</head>', 1)
    canonical = origin+'/'+str(file.parent)+'/'
    if key in pairs:
        filename, en = pairs[key]
        peer = Path(filename)
        peer.write_text(language_links(peer.read_text(),origin+en,canonical))
        doc = language_links(doc,origin+en,canonical)
    if key in ('schools','mining','property','fx'):
        target = '<div id="table">' if key=='fx' else '<div id="results" class="grid">'
        doc = doc.replace(target+'</div>',target+snapshot(key)+'</div>')
        doc = doc.replace('读取目录…','房价与出租状态请向发布方核实。' if key=='property' else '点击条目查看英文详情。')
        doc = doc.replace('读取汇率…','美元兑人民币、津巴布韦金元及南非兰特')
    title = unescape(re.search(r'<title>(.*?)</title>',doc).group(1))
    description = unescape(re.search(r'<meta name="description" content="([^"]+)"',doc).group(1))
    schema = {'@context':'https://schema.org','@type':'CollectionPage' if key in (*pages,*topics) and key!='fx' else 'WebPage',
              'name':title,'url':canonical,'description':description,'inLanguage':'zh-Hans',
              'isPartOf':{'@type':'WebSite','name':'穆塔帕时报 Mutapa Times','url':origin+'/zh/'}}
    doc = re.sub(r'<script id="zh-schema"[^>]*>.*?</script>', '', doc)
    encoded = json.dumps(schema,ensure_ascii=False).replace('<',r'\u003c')
    file.write_text(doc.replace('</head>',f'<script id="zh-schema" type="application/ld+json">{encoded}</script></head>'))

# Keep the language-specific sitemap aligned with the pages just rendered.
urls = [origin+'/'+str(root/key)+'/' for key in sections]
(root/'sitemap.xml').write_text('<?xml version="1.0" encoding="UTF-8"?>\n'
    '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
    + ''.join(f'  <url><loc>{url}</loc></url>\n' for url in urls) + '</urlset>\n')

# Only these newsroom-authored guides are cleared for full-text syndication.
# The general news feed contains links to third-party reporting.
def publish_originals():
    from email.utils import format_datetime
    from xml.dom.minidom import Document

    doc = Document()
    def element(parent, name, value=None, cdata=False):
        node = parent.appendChild(doc.createElement(name))
        if value is not None:
            node.appendChild(doc.createCDATASection(value) if cdata else doc.createTextNode(value))
        return node

    rss = element(doc,'rss')
    rss.setAttribute('version','2.0')
    channel = element(rss,'channel')
    element(channel,'title','穆塔帕时报 · 中文原创')
    element(channel,'link',origin+'/zh/')
    element(channel,'description','津巴布韦商业和生活指南')
    element(channel,'language','zh-CN')
    for slug in ('settle','renting','admissions'):
        page = (root/slug/'index.html').read_text()
        title = re.search(r'<h1[^>]*>(.*?)</h1>',page,re.S)[1]
        day = re.search(r'<time datetime="(\d{4}-\d{2}-\d{2})"',page)[1]
        body = page.split('class="article-body article-body-longform">',1)[1].split('<hr>',1)[0]
        body = re.split(r'<section[^>]*><h2>(?:查询短住价格|访校期间的住宿|哈拉雷英文资讯)',body)[0]
        body = re.sub(r'<(form|button|script|style)\b.*?</\1>', '',body,flags=re.S)
        parts = []
        for tag, fragment in re.findall(r'<(h2|h3|p|li|blockquote)\b[^>]*>(.*?)</\1>',body,re.S):
            fragment = re.sub(r'<br\s*/?>','\n',fragment)
            for line in fragment.splitlines():
                text = unescape(re.sub('<[^>]*>','',line)).strip()
                if text and '→' not in text and '↗' not in text:
                    parts.append('<p>'+h(text)+'</p>')
        if not parts:
            continue
        item = element(channel,'item')
        element(item,'title',unescape(re.sub('<[^>]*>','',title)),True)
        element(item,'link',origin+'/zh/'+slug+'/')
        element(item,'description',''.join(parts),True)
        element(item,'source','穆塔帕时报')
        element(item,'pubDate',format_datetime(datetime.fromisoformat(day).replace(tzinfo=timezone.utc),usegmt=True))
    (root/'originals.xml').write_bytes(doc.toxml(encoding='utf-8'))

publish_originals()
