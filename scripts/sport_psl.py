"""Castle Lager PSL results and final table from the RSSSF season page."""
import json
import re
import sys
import urllib.request
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data/sport'
NAMES = {'Hardrock FC': 'Hardrock', 'Scottland FC': 'Scottland', 'MWOS FC': 'MWOS', 'Herentals College': 'Herentals',
         'Agama FC': 'Agama', 'Triangle United FC': 'Triangle United', 'TelOne FC': 'TelOne'}
MONTHS = {m: i for i, m in enumerate('Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split(), 1)}


def name(n):
    n = re.sub(r'\s+', ' ', n).strip()
    return NAMES.get(n, n)


def parse(text, year):
    pre = re.search(r'<a name="psl">.*?<pre>(.*?)</pre>', text, re.S | re.I)
    if not pre:
        return None
    body = re.sub(r'<[^>]+>', '', pre.group(1))
    table, rounds, rnd, date = [], [], None, None
    for line in body.splitlines():
        t = re.match(r'\s*(\d+)\.(.+?)\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)-(\d+)\s+(\d+)(.*)', line)
        if t and rnd is None:
            note = t.group(10)
            table.append({'pos': int(t.group(1)), 'team': name(t.group(2)), 'p': int(t.group(3)), 'w': int(t.group(4)),
                          'd': int(t.group(5)), 'l': int(t.group(6)), 'gf': int(t.group(7)), 'ga': int(t.group(8)),
                          'pts': int(t.group(9)), 'champions': 'Champions' in note, 'relegated': 'Relegated' in note})
            continue
        r = re.match(r'\s*Round (\d+)', line)
        if r:
            rnd = int(r.group(1))
            continue
        d = re.match(r'\s*\[(\w{3}) (\d+)\]', line)
        if d and d.group(1) in MONTHS:
            date = f'{year}-{MONTHS[d.group(1)]:02d}-{int(d.group(2)):02d}'
            continue
        m = re.match(r'\s*([A-Za-z][^\[\]]*?\S)\s+(\d+)-(\d+)\s+([A-Za-z][^\[\]]*?)\s*(\[.*)?$', line)
        if m and rnd and date and ' abd ' not in line:
            rounds.append({'round': rnd, 'date': date, 'home': name(m.group(1)), 'away': name(m.group(4)),
                           'hs': int(m.group(2)), 'as': int(m.group(3))})
    return {'season': str(year), 'table': table, 'results': rounds}


def main():
    year = int(sys.argv[1]) if len(sys.argv) > 1 else datetime.now().year
    for y in (year, year - 1):
        try:
            with urllib.request.urlopen(urllib.request.Request(f'https://rsssf.org/tablesz/zimb{y}.html', headers={'User-Agent': 'Mozilla/5.0'}), timeout=30) as r:
                text = r.read().decode('latin-1')
        except Exception as ex:
            print('  no page for', y, ex)
            continue
        data = parse(text, y)
        if data and data['results']:
            (DATA / f'psl-{y}.json').write_text(json.dumps(data, indent=1, ensure_ascii=False))
            print(f'  psl {y}: {len(data["table"])} clubs, {len(data["results"])} results')
            return


if __name__ == '__main__':
    main()
