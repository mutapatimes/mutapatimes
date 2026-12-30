#!/usr/bin/env python3
"""Zimbabwe international cricket records from Cricsheet ball-by-ball data.

Cricsheet data is under the Open Data Commons Attribution License; the credit
sits on /terms.html. Writes data/sport/cricket-stats.json.
Full names come from Wikidata, then Cricsheet's names register.
Usage: sport_cricket.py [--zip local.zip] [--names names.csv] [--people people.csv]
"""
import csv, io, json, re, sys, time, urllib.parse, urllib.request, zipfile
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'data/sport/cricket-stats.json'
ZIP = 'https://cricsheet.org/downloads/zimbabwe_json.zip'
NAMES = 'https://cricsheet.org/register/names.csv'
PEOPLE = 'https://cricsheet.org/register/people.csv'
CACHE = ROOT / 'data/sport/cricket-names.json'
IDS = ROOT / 'data/sport/cricket-ids.json'
WIKIDATA = 'https://query.wikidata.org/sparql'
ZW = 'Zimbabwe'
FORMATS = {('male', 'ODI'): 'odi', ('male', 'T20'): 't20i', ('male', 'Test'): 'test',
           ('female', 'ODI'): 'women-odi', ('female', 'T20'): 'women-t20i'}
BOWLED = {'bowled', 'caught', 'caught and bowled', 'lbw', 'stumped', 'hit wicket'}
HOME_CITIES = {'Harare', 'Bulawayo', 'Kwekwe', 'Mutare', 'Victoria Falls', 'Masvingo'}
HOME_GROUNDS = ('Harare Sports Club', 'Queens Sports Club', 'Takashinga', 'Old Hararians', 'Kwekwe Sports Club', 'Mutare Sports Club', 'Bulawayo Athletic Club')
CITY_FIX = {'Chattogram': 'Chittagong', 'Dhaka': 'Mirpur', 'Bengaluru': 'Bangalore'}


def fetch(url):
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 (compatible; news site build)'})
    with urllib.request.urlopen(req, timeout=120) as r:
        return r.read()


def arg(flag):
    return sys.argv[sys.argv.index(flag) + 1] if flag in sys.argv else None


def full_names(raw):
    """Cricsheet id -> longest plain alternative name that keeps the surname."""
    alts = defaultdict(list)
    for row in csv.reader(io.StringIO(raw)):
        if len(row) == 2 and row[0] != 'identifier':
            alts[row[0]].append(row[1])
    return alts


def initials(n):
    first = n.split()[0]
    return len(first) == 1 or (first.isupper() and len(first) <= 4)


def pick_name(short, ident, alts):
    last = short.split()[-1].lower()
    good = [a for a in [short, *alts.get(ident, [])] if ' ' in a and a.split()[-1].lower() == last and not initials(a) and '.' not in a]
    return max(good, key=len) if good else short


def wikidata(keys):
    """ESPNcricinfo player id -> English label, from Wikidata (P2697)."""
    out = {}
    for i in range(0, len(keys), 120):
        if i:
            time.sleep(65)
        q = 'SELECT ?id ?l WHERE { VALUES ?id {%s} ?p wdt:P2697 ?id; rdfs:label ?l. FILTER(lang(?l)="en") }' % ' '.join('"%s"' % k for k in keys[i:i + 120])
        req = urllib.request.Request(WIKIDATA, data=urllib.parse.urlencode({'query': q}).encode(),
                                     headers={'User-Agent': 'MutapaTimesSportDesk/1.0 (https://mutapatimes.com)', 'Accept': 'application/sparql-results+json',
                                              'Content-Type': 'application/x-www-form-urlencoded'})
        for attempt in range(3):
            try:
                with urllib.request.urlopen(req, timeout=60) as r:
                    for b in json.load(r)['results']['bindings']:
                        out[b['id']['value']] = re.sub(r'\s*\(.*?\)', '', b['l']['value']).strip()
                break
            except Exception as err:
                print('Wikidata:', err)
                time.sleep(65)
    return out


def resolve(files, npath=None, ppath=None):
    """Cricsheet id -> display name for Zimbabwe players; full names kept in a cache."""
    short = {}
    for _, data in files:
        try:
            info = json.loads(data)['info']
        except ValueError:
            continue
        reg = info.get('registry', {}).get('people', {})
        for p in info.get('players', {}).get(ZW, []):
            if reg.get(p):
                short[reg[p]] = p
    cache = json.loads(CACHE.read_text()) if CACHE.exists() else {}
    need = [i for i in short if i not in cache]
    if need:
        alts = full_names(Path(npath).read_text() if npath else fetch(NAMES).decode('utf-8'))
        people = {r['identifier']: r.get('key_cricinfo', '') for r in csv.DictReader(io.StringIO(Path(ppath).read_text() if ppath else fetch(PEOPLE).decode('utf-8')))}
        labels = wikidata(sorted({people[i] for i in need if people.get(i)}))
        for i in need:
            last = short[i].split()[-1].lower()
            label = labels.get(people.get(i, ''), '')
            if label and label.split()[-1].lower() == last:
                cache[i] = label
            else:
                full = pick_name(short[i], i, alts)
                if full != short[i]:
                    cache[i] = full
        CACHE.write_text(json.dumps(dict(sorted(cache.items())), ensure_ascii=False, indent=0))
    return {i: cache.get(i, s) for i, s in short.items()}


def profiles(files, names, ppath=None):
    """Display name -> ESPNcricinfo and Wikidata ids, cached by Cricsheet id."""
    ids = {}
    for _, data in files:
        try:
            info = json.loads(data)['info']
        except ValueError:
            continue
        reg = info.get('registry', {}).get('people', {})
        for p in info.get('players', {}).get(ZW, []):
            if reg.get(p):
                ids[reg[p]] = p
    cache = json.loads(IDS.read_text()) if IDS.exists() else {}
    need = [i for i in ids if i not in cache]
    if need:
        people = {r['identifier']: r.get('key_cricinfo', '') for r in csv.DictReader(io.StringIO(Path(ppath).read_text() if ppath else fetch(PEOPLE).decode('utf-8')))}
        keys = sorted({people[i] for i in need if people.get(i)})
        qids = {}
        for n in range(0, len(keys), 120):
            if n:
                time.sleep(65)
            q = 'SELECT ?id ?p WHERE { VALUES ?id {%s} ?p wdt:P2697 ?id. }' % ' '.join('"%s"' % k for k in keys[n:n + 120])
            req = urllib.request.Request(WIKIDATA, data=urllib.parse.urlencode({'query': q}).encode(),
                                         headers={'User-Agent': 'MutapaTimesSportDesk/1.0 (https://mutapatimes.com)', 'Accept': 'application/sparql-results+json',
                                                  'Content-Type': 'application/x-www-form-urlencoded'})
            try:
                with urllib.request.urlopen(req, timeout=60) as r:
                    for b in json.load(r)['results']['bindings']:
                        qids[b['id']['value']] = b['p']['value'].rsplit('/', 1)[-1]
            except Exception as err:
                print('Wikidata ids:', err)
        for i in need:
            c = people.get(i, '')
            if c:
                cache[i] = {'cricinfo': c, 'wikidata': qids.get(c, '')}
        IDS.write_text(json.dumps(dict(sorted(cache.items())), indent=0))
    return {names.get(i, s): cache[i] for i, s in ids.items() if i in cache}


def overs(balls):
    return f'{balls // 6}.{balls % 6}' if balls % 6 else str(balls // 6)


def venue_of(info):
    v = info.get('venue', '')
    name = v.split(',')[0].strip()
    city = info.get('city') or (v.split(',')[-1].strip() if ',' in v else '')
    if not city and 'Harare' in name:
        city = 'Harare'
    city = CITY_FIX.get(city, city)
    home = city in HOME_CITIES or name.startswith(HOME_GROUNDS)
    return name, city, home


def parse(match, names):
    info = match['info']
    fmt = FORMATS.get((info['gender'], info['match_type']))
    teams = info.get('teams', [])
    if not fmt or ZW not in teams or info.get('team_type') != 'international':
        return None
    opp = next(t for t in teams if t != ZW)
    reg = info.get('registry', {}).get('people', {})
    nm = lambda p: names.get(reg.get(p), p)
    o = info['outcome']
    if o.get('winner'):
        res = 'W' if o['winner'] == ZW else 'L'
        by = o.get('by', {})
        if 'innings' in by:
            margin = f"an innings and {by.get('runs', 0)} runs"
        elif 'runs' in by:
            margin = f"{by['runs']} run{'s' if by['runs'] != 1 else ''}"
        elif 'wickets' in by:
            margin = f"{by['wickets']} wicket{'s' if by['wickets'] != 1 else ''}"
        else:
            margin = ''
        if o.get('method') == 'D/L':
            margin += ' (DLS)'
    else:
        r = o.get('result')
        res = {'tie': 'T', 'no result': 'NR', 'draw': 'D'}.get(r, 'NR')
        margin = ''
        if r == 'tie' and o.get('eliminator'):
            margin = ('Zimbabwe' if o['eliminator'] == ZW else opp) + ' won the super over'
    name, city, home = venue_of(info)
    rec = {'id': '', 'd': info['dates'][0], 'f': fmt, 'opp': opp, 'venue': name, 'city': city, 'home': home,
           'res': res, 'by': margin, 'event': (info.get('event') or {}).get('name', ''),
           'pom': [nm(p) for p in info.get('player_of_match', [])], 'zw': [], 'op': []}
    bat, bowl, inns_out = [], [], []
    for inn in match.get('innings', []):
        if inn.get('super_over'):
            continue
        team = inn['team']
        runs = wk = legal = 0
        b_runs, b_balls, b_out, fours, sixes = Counter(), Counter(), set(), Counter(), Counter()
        seen = []
        w_runs, w_balls, w_wk = Counter(), Counter(), Counter()
        for ov in inn.get('overs', []):
            for dl in ov['deliveries']:
                bt, bw = nm(dl['batter']), nm(dl['bowler'])
                for p in (bt, nm(dl['non_striker'])):
                    if p not in seen:
                        seen.append(p)
                ex = dl.get('extras', {})
                runs += dl['runs']['total']
                if 'wides' not in ex:
                    b_balls[bt] += 1
                b_runs[bt] += dl['runs']['batter']
                if dl['runs']['batter'] == 4 and not dl['runs'].get('non_boundary'):
                    fours[bt] += 1
                if dl['runs']['batter'] == 6:
                    sixes[bt] += 1
                if 'wides' not in ex and 'noballs' not in ex:
                    legal += 1
                    w_balls[bw] += 1
                w_runs[bw] += dl['runs']['batter'] + ex.get('wides', 0) + ex.get('noballs', 0)
                for w in dl.get('wickets', []):
                    out = nm(w['player_out'])
                    if w['kind'] in ('retired hurt', 'retired not out'):
                        continue
                    wk += 1
                    b_out.add(out)
                    if out not in seen:
                        seen.append(out)
                    if w['kind'] in BOWLED:
                        w_wk[bw] += 1
        score = f'{runs}' if wk == 10 else f'{runs}/{wk}'
        limited = fmt != 'test'
        side = 'zw' if team == ZW else 'op'
        rec[side].append(score + (f' ({overs(legal)})' if limited and wk < 10 else ''))
        inns_out.append({'team': team, 'runs': runs, 'wk': wk, 'balls': legal, 'declared': bool(inn.get('declared'))})
        if team == ZW:
            for p in seen:
                bat.append({'p': p, 'r': b_runs[p], 'b': b_balls[p], 'out': p in b_out, '4': fours[p], '6': sixes[p]})
        else:
            for p in w_balls | w_runs:
                bowl.append({'p': p, 'w': w_wk[p], 'r': w_runs[p], 'b': w_balls[p]})
    return rec, bat, bowl, inns_out, [nm(p) for p in info.get('players', {}).get(ZW, [])]


def build(files, names):
    formats = defaultdict(lambda: {'matches': [], 'players': defaultdict(lambda: Counter()), 'best_bat': [], 'best_bowl': [], 'totals': []})
    best = {}
    for fname, data in files:
        try:
            m = json.loads(data)
        except ValueError:
            continue
        got = parse(m, names)
        if not got:
            continue
        rec, bat, bowl, inns, xi = got
        rec['id'] = fname.rsplit('/', 1)[-1].split('.')[0]
        F = formats[rec['f']]
        F['matches'].append(rec)
        for p in xi:
            F['players'][p]['m'] += 1
            F['players'][p]['first'] = 0
            best.setdefault((rec['f'], p), {'first': rec['d'], 'last': rec['d']})
            best[(rec['f'], p)]['first'] = min(best[(rec['f'], p)]['first'], rec['d'])
            best[(rec['f'], p)]['last'] = max(best[(rec['f'], p)]['last'], rec['d'])
        top_bat = max(bat, key=lambda x: (x['r'], -x['b']), default=None)
        top_bowl = max(bowl, key=lambda x: (x['w'], -x['r']), default=None)
        if top_bat:
            rec['bat'] = [top_bat['p'], top_bat['r'], top_bat['b'], not top_bat['out']]
        if top_bowl and top_bowl['w']:
            rec['bowl'] = [top_bowl['p'], top_bowl['w'], top_bowl['r']]
        for x in bat:
            c = F['players'][x['p']]
            c['inn'] += 1; c['runs'] += x['r']; c['bf'] += x['b']; c['outs'] += x['out']
            c['100'] += x['r'] >= 100; c['50'] += 50 <= x['r'] < 100; c['4s'] += x['4']; c['6s'] += x['6']
            hs = (x['r'], not x['out'])
            if hs > tuple(best[(rec['f'], x['p'])].get('hs', (-1, False))):
                best[(rec['f'], x['p'])]['hs'] = hs
            if x['r'] >= 50:
                F['best_bat'].append([x['p'], x['r'], x['b'], not x['out'], rec['opp'], rec['venue'], rec['d'], rec['id']])
        for x in bowl:
            c = F['players'][x['p']]
            c['wk'] += x['w']; c['bb'] += x['b']; c['rc'] += x['r']; c['5w'] += x['w'] >= 5
            bb = (x['w'], -x['r'])
            if x['w'] and bb > tuple(best[(rec['f'], x['p'])].get('bb', (0, 0))):
                best[(rec['f'], x['p'])]['bb'] = bb
            if x['w'] >= 4:
                F['best_bowl'].append([x['p'], x['w'], x['r'], x['b'], rec['opp'], rec['venue'], rec['d'], rec['id']])
        for i in inns:
            if i['team'] == ZW:
                F['totals'].append([i['runs'], i['wk'], i['balls'], i['declared'], rec['opp'], rec['venue'], rec['d'], rec['id']])
    out = {}
    for fmt, F in formats.items():
        ms = sorted(F['matches'], key=lambda r: r['d'])
        players = []
        for p, c in F['players'].items():
            b = best.get((fmt, p), {})
            hs = b.get('hs'); bb = b.get('bb')
            players.append({'p': p, 'm': c['m'], 'inn': c['inn'], 'runs': c['runs'], 'no': c['inn'] - c['outs'], 'bf': c['bf'],
                            'hs': f"{hs[0]}{'*' if hs[1] else ''}" if hs else '', '100': c['100'], '50': c['50'], '6s': c['6s'],
                            'wk': c['wk'], 'bb': c['bb'], 'rc': c['rc'], 'best': f'{bb[0]}/{-bb[1]}' if bb else '', '5w': c['5w'],
                            'first': b.get('first', ''), 'last': b.get('last', '')})
        complete = [t for t in F['totals'] if t[1] == 10 or (fmt != 'test' and t[2] >= {'odi': 300, 'women-odi': 300}.get(fmt, 120))]
        out[fmt] = {
            'matches': ms,
            'players': sorted(players, key=lambda x: (-x['m'], x['p'])),
            'top_innings': sorted(F['best_bat'], key=lambda x: (-x[1], x[2]))[:15],
            'top_bowling': sorted(F['best_bowl'], key=lambda x: (-x[1], x[2]))[:15],
            'high_totals': sorted(F['totals'], key=lambda x: -x[0])[:10],
            'low_totals': sorted(complete, key=lambda x: x[0])[:10],
        }
    return out


if __name__ == '__main__':
    zpath = arg('--zip')
    raw_zip = Path(zpath).read_bytes() if zpath else fetch(ZIP)
    with zipfile.ZipFile(io.BytesIO(raw_zip)) as z:
        files = [(n, z.read(n)) for n in z.namelist() if n.endswith('.json')]
    names = resolve(files, arg('--names'), arg('--people'))
    stats = build(files, names)
    ids = profiles(files, names, arg('--people'))
    if sum(len(v['matches']) for v in stats.values()) < 400:
        sys.exit('Too few matches parsed; keeping the old file')
    stats = {'source': 'Cricsheet', 'updated': max(m['d'] for v in stats.values() for m in v['matches']), 'formats': stats, 'ids': ids}
    OUT.write_text(json.dumps(stats, ensure_ascii=False, separators=(',', ':')))
    for k, v in stats['formats'].items():
        print(k, len(v['matches']), v['matches'][0]['d'], v['matches'][-1]['d'])
