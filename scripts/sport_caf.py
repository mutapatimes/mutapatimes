"""Refresh the English CAF press index. Write only after all pages validate."""
from pathlib import Path
import json, subprocess
from datetime import date
from urllib.parse import urljoin,urlsplit
from html import unescape

OUT=Path(__file__).resolve().parents[1]/'data/sport/caf-press.json'
HOST='https://www.cafonline.com'
API=HOST+'/umbraco/api/ContentCluster/Items?contentClusterId=116153&culture=en-GB&ItemsPerPage=100&PageNumber='

def fetch(page):
    return json.loads(subprocess.check_output(['curl','-fsSL','--retry','2','--max-time','15',API+str(page)]))

def collect(get):
    first=get(1)
    total=first['totalItems']
    rows={}
    count=0
    for page in range(1,first['totalPagesCount']+1):
        data=get(page) if page>1 else first
        if data['pageNumber']!=page or data['totalItems']!=total:
            raise ValueError('CAF pagination changed mid-refresh')
        for item in data['items']:
            count+=1
            url=urljoin(HOST,item['url'])
            title=' '.join(unescape(item['title']).split())
            stamp=date.fromisoformat(item['date'][:10]).isoformat()
            if not title or not url.startswith(HOST+'/') or urlsplit(url).path in ('','/'):
                raise ValueError((page,url,title))
            rows.setdefault(url,dict(date=stamp,title=title,url=url))
    if count!=total or not rows:
        raise ValueError('Incomplete CAF index')
    return sorted(rows.values(),key=lambda r:r['date'],reverse=True)

if __name__=='__main__':
    rows=collect(fetch)
    if OUT.exists() and len(rows)<len(json.loads(OUT.read_text()))*.95:
        raise ValueError('Large unexpected drop in CAF releases')
    tmp=OUT.with_suffix('.tmp')
    tmp.write_text(json.dumps(rows,ensure_ascii=False,indent=1)+'\n')
    tmp.replace(OUT)
    print(len(rows),rows[-1]['date'],rows[0]['date'])
