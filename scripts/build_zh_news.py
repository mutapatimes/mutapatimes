"""Build the Chinese edition from public HTML. Collect before Pages pruning, resolve after."""
from pathlib import Path
from datetime import datetime,timezone
from email.utils import parsedate_to_datetime
from html import unescape
from unicodedata import normalize
import argparse,json,re,subprocess

TOPICS={
'中国':r'china|chinese|sino[-–— ](?:zim\w*|africa\w*)|prc|beijing|shanghai|guangzhou|shenzhen|chongqing|tianjin|chengdu|hangzhou|wuhan|ningbo|guangdong|hunan|zhejiang|yunnan|xinjiang|tibet|mandarin|renminbi|yuan|cny|xi jinping|zhou ding|focac|belt and road|chinafrica|zimbabwe[-– ]china',
'台湾':r'taiwan(?:ese)?|taipei|kaohsiung|tsmc|formosa',
'香港':r'hong[ -]?kong(?:ers?)?|hkex',
'澳门':r'maca[ou]',
'中资企业':r'huayou|tsingshan|dinson|sinosteel|sinomine|sinomach|sinohydro|sinopharm|sinovac|huawei|byd|chery|xiaomi|tencent|alibaba|zijin|zhejiang huayou|prospect lithium zimbabwe|anhui|great wall motor[s]?|sinotruk|ecoflow|tian ze tobacco'
}
RULES={k:re.compile(r'\b(?:'+v+r')\b',re.I) for k,v in TOPICS.items()}
HAN={'中国':'中国|中國|中资|中資|中津|北京|上海|人民币','台湾':'台灣|台湾|臺灣|台北','香港':'香港','澳门':'澳门|澳門'}
def text(s):
    return ' '.join(unescape(re.sub('<[^>]*>',' ',s)).split())
def part(s,beg,end):
    i=s.find(beg)
    if i<0:return ''
    i+=len(beg)
    return s[i:].split(end,1)[0]
def classify(s):
    return [k for k,pat in RULES.items() if pat.search(s) or (k in HAN and re.search(HAN[k],s))]
REGION=re.compile(r'\b(?:zim(?:babwe\w*)?|harare|bulawayo|south africa\w*|southern africa|sadc|johannesburg|pretoria|cape town|botswana|zambia\w*|namibia\w*|mozambique|malawi|angola|lesotho|eswatini|sino-african|focac)\b|中津|津巴布韦|南非',re.I)

def regional_tags(title):
    if not REGION.search(title) or re.search(r'\b(?:drawn against|world cup draw)\b',title,re.I):
        return []
    return classify(title)

def stamp(raw):
    try:d=datetime.fromisoformat(raw.replace('Z','+00:00'))
    except ValueError:
        try:d=parsedate_to_datetime(raw)
        except (ValueError,TypeError,OverflowError):return 0
    return int((d if d.tzinfo else d.replace(tzinfo=timezone.utc)).timestamp())
def pages(root,git):
    folders=['articles','news','za/articles','za/news']
    if not git:
        for folder in folders:
            for p in (root/folder).glob('*.html'):
                yield normalize('NFC',p.relative_to(root).as_posix()),p.read_bytes()
        return
    # Local sparse previews can read tracked stories without expanding the checkout.
    tree=subprocess.check_output(['git','-c','core.quotePath=false','ls-tree','-r','HEAD','--',*folders],cwd=root,text=True)
    proc=subprocess.Popen(['git','cat-file','--batch'],cwd=root,stdin=subprocess.PIPE,stdout=subprocess.PIPE)
    try:
        for line in tree.splitlines():
            meta,path=line.split('\t',1)
            if not path.endswith('.html'):continue
            proc.stdin.write((meta.split()[-1]+'\n').encode());proc.stdin.flush()
            length=int(proc.stdout.readline().split()[-1])
            yield path,proc.stdout.read(length)
            assert proc.stdout.read(1)==b'\n'
    finally:
        proc.stdin.close();proc.wait()

def parse(path,page,meta,cutoff):
    landing='/news/' in '/'+path
    if landing:
        article=part(page,'<main class="news-landing">','<section class="news-related">')
        title=text(part(article,'class="news-headline">','</h1>'))
        source=text(part(article,'class="news-source-line">','</p>')).removeprefix('VIA ')
        category=text(part(article,'class="news-category">','</span>'))
        ext=unescape(part(article,'class="news-cta-btn" href="','"'))
        rawdate=part(article,'datetime="','"')
    else:
        article=part(page,'<article class="article-full','</article>')
        title=meta.get('title') or unescape(part(page,'property="og:title" content="','"')).split(' | The Mutapa Times')[0]
        source=meta.get('author') or 'The Mutapa Times'
        category=meta.get('category','')
        rawdate=meta.get('date') or part(article,'datetime="','"')
        body=part(article,'<div class="article-body','<div class="article-share')
        if not article:return
        ext=unescape(part(body.partition('Originally published by')[2],'href="','"'))
    if not title:return
    match=regional_tags(title)
    date=stamp(rawdate) or stamp(Path(path).name[:10])
    if not date or (not match and (date<cutoff or path.startswith('za/'))):return
    if not re.match(r'^https?://[a-zA-Z0-9]',ext):ext=''
    return dict(t=title,s=source,d=date,c=category,u='/'+path,tags=match,region='ZA' if path.startswith('za/') else 'ZW',external=ext)

def gather(root,git):
    lookup={}
    for prefix in ('','za/'):
        index=root/('content/'+prefix+'articles/index.json')
        for r in json.loads(index.read_text()):
            if not r.get('draft'):lookup[prefix+'articles/'+r['slug']+'.html']=r
    rows=[]
    now=datetime.now(timezone.utc)
    for path,data in pages(root,git):
        item=parse(path,data.decode(errors='replace'),lookup.get(path,{}),int(now.timestamp())-35*86400)
        if item and item['d']<=now.timestamp():rows.append(item)
    return rows

def finish(rows,root,dest,git):
    translations=json.loads((dest/'titles.json').read_text())
    chosen={}
    for r in sorted(rows,key=lambda x:(x['d'],'/articles/' in x['u']),reverse=True):
        external=r.pop('external')
        if not git and not (root/r['u'][1:]).is_file():
            if not external:continue
            r['u']=external
        key=re.sub(r'[^\w]','',r['t'].casefold())
        if not key:continue
        if r['t'] in translations:r['zh']=translations[r['t']]
        if key in chosen:
            prev=chosen[key]
            tags=list(dict.fromkeys(prev['tags']+r['tags']))
            if prev['u'].startswith('http') and r['u'].startswith('/'):
                chosen[key]=r
            chosen[key]['tags']=tags
            continue
        chosen[key]=r
    items=sorted(chosen.values(),key=lambda x:x['d'],reverse=True)
    if not items:raise ValueError('Empty archive')
    data={'updated':items[0]['d'],'items':items}
    (dest/'news.json').write_text(json.dumps(data,ensure_ascii=False,separators=(',',':')))
    print(len(items),'headlines;',sum(bool(r['tags']) for r in items),'China-related')

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--root',type=Path,default=Path('.'))
    p.add_argument('--dest',type=Path,default=Path('zh'))
    p.add_argument('--git',action='store_true')
    p.add_argument('--collect',type=Path)
    p.add_argument('--finish',type=Path)
    args=p.parse_args()
    items=json.loads(args.finish.read_text()) if args.finish else gather(args.root,args.git)
    if args.collect:args.collect.write_text(json.dumps(items))
    else:finish(items,args.root,args.dest,args.git)
