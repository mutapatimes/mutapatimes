"""Refresh the three ODIs from the host board. Never guess a result."""
import json
import re
import urllib.request
from datetime import datetime, timezone

from sport_desk import DATA, BCCI, read

def refresh(get):
    path=DATA/'india.json'
    rows=read(path) if path.exists() else {}
    found=set()
    for suffix in ('','?status=results'):
        html=get(BCCI+suffix).replace(r'\"','"')
        for m in re.finditer(r'\{"id":"[0-9]+","gid":"[a-f0-9-]+","competitionId":"9062"',html):
            try:
                x,_=json.JSONDecoder().raw_decode(html[m.start():])
            except ValueError:
                continue
            key=x.get('title')
            if key not in ('1st ODI','2nd ODI','3rd ODI') or x.get('matchupLabel')!='India vs Zimbabwe':continue
            url=x.get('matchCentrePath','')
            if not url.startswith('/matches/'):continue
            utc=x['startDateTimeUtc']
            dt=datetime.fromisoformat(utc.replace('Z','+00:00'))
            if dt.year!=2027 or not dt.tzinfo: continue
            found.add(key)
            result=rows.get(key,{}).get('result','')
            final=x.get('resultString') or ''
            if dt<datetime.now(timezone.utc) and re.search(r'\b(won by|tied|abandoned|no result)\b',final,re.I):
                result=final[:150]
            rows[key]=dict(utc=utc,venue=x['groundName'],url='https://www.bcci.tv'+url,result=result)
    if not found:raise ValueError("No fixtures found on BCCI. Keeping the previous schedule.")
    if len(rows)!=3:raise ValueError('Incomplete BCCI schedule')
    path.write_text(json.dumps(rows,sort_keys=True,indent=2)+'\n')

if __name__=='__main__' and datetime.now(timezone.utc).date().isoformat()<='2027-01-15':
    refresh(lambda url:urllib.request.urlopen(url,timeout=15).read().decode())
