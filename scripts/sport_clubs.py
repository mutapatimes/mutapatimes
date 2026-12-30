"""Next and last fixtures for the clubs of Zimbabwean players abroad (TheSportsDB)."""
import json
import os
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data/sport'
KEY = (os.environ.get('THESPORTSDB_KEY') or '123').strip()
API = 'https://www.thesportsdb.com/api/v1/json/' + KEY


def get(path):
    for wait in (0, 30, 60):
        time.sleep(wait)
        try:
            req = urllib.request.Request(API + path, headers={'User-Agent': 'Mozilla/5.0'})
            with urllib.request.urlopen(req, timeout=25) as r:
                return json.loads(r.read() or b'{}')
        except Exception as ex:
            print('  retry', path, ex)
    return {}


def event(e):
    when = e.get('strTimestamp') or ((e.get('dateEvent') or '') + 'T' + (e.get('strTime') or '00:00:00'))
    return {'utc': when[:19], 'home': e.get('strHomeTeam'), 'away': e.get('strAwayTeam'),
            'hs': e.get('intHomeScore'), 'as': e.get('intAwayScore'), 'league': e.get('strLeague'),
            'venue': e.get('strVenue') or ''}


def main():
    teams = sorted({p['team'] for p in json.loads((DATA / 'players.json').read_text())['players'] if p.get('team')})
    old = json.loads((DATA / 'clubs.json').read_text()) if (DATA / 'clubs.json').exists() else {}
    out = {}
    for t in teams:
        nxt = get(f'/eventsnext.php?id={t}').get('events') or []
        time.sleep(4)
        last = get(f'/eventslast.php?id={t}').get('results') or []
        time.sleep(4)
        if not nxt and not last and t in old:
            out[t] = old[t]
            continue
        out[t] = {'next': [event(e) for e in nxt[:3]], 'last': [event(e) for e in last[:3]]}
        print(' ', t, len(out[t]['next']), len(out[t]['last']))
    (DATA / 'clubs.json').write_text(json.dumps(out, indent=1, ensure_ascii=False))


if __name__ == '__main__':
    main()
