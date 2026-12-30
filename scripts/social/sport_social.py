"""Sport posts for the X feed: a preview card the day before each timed match and a
result card once the host board publishes the result. Facts come only from the
fixture list and the board's result line."""
import json, os, sys
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, '..'))
from ink import Image
from formats import MT
from overlay import photo_overlay
from frame import red_text
from sport_desk import matches, TOURS, CAT, ART, CODE

BASE = 'https://mutapatimes.com'
OUT = os.path.join(MT, 'img/social/x')
STATE = os.path.join(MT, 'data/social/sport-feed-state.json')
TAGS = {'Cricket': '#Zimbabwe #Chevrons', 'Rugby': '#Zimbabwe #Sables', 'Football': '#Zimbabwe #Warriors'}
START = {'Cricket': 'Play starts', 'Rugby': 'Kick-off', 'Football': 'Kick-off'}


def _save(im, key):
    path = os.path.join(OUT, key + '.jpg')
    im.convert('RGB').save(path, 'JPEG', quality=86, optimize=True, progressive=True)
    return os.path.getsize(path)


def items(now=None):
    now = now or datetime.now(timezone.utc)
    state = json.load(open(STATE)) if os.path.exists(STATE) else {}
    out = []
    for g in matches():
        if not g['timed']:
            continue
        code = CODE[g['tour']]
        title = f"Zimbabwe v {g['opp']}"
        local = g['start'].astimezone(CAT)
        page = f"{BASE}/sport/{g['key']}"
        where = g['venue']
        post = g['start'] - timedelta(hours=20)
        if not g['result'] and post <= now <= g['start'] + timedelta(hours=2):
            key = f"sport-{g['key']}-preview"
            if not os.path.exists(os.path.join(OUT, key + '.jpg')):
                photo = Image.open(os.path.join(MT, 'img/sport', ART[g['tour']] + '-1800.jpg')).convert('RGB')
                sub = f"{local.strftime('%A %-d %B')} · {local.strftime('%H:%M')} CAT · {where}"
                _save(photo_overlay(photo, title, label=f"{code} · {g['kind']}", sub=sub, focus=(0.5, 0.55)), key)
            out.append(dict(key=key, title=f"{title} · {g['kind']}", link=page, date=post, label=code,
                            text=f"{title}, {g['kind']} at {where}. {START[code]} {local.strftime('%H:%M')} CAT. {TAGS[code]}"))
        if g['result']:
            key = f"sport-{g['key']}-result"
            first = datetime.fromisoformat(state.setdefault(key, now.isoformat()))
            if now - first > timedelta(days=2):
                continue
            if not os.path.exists(os.path.join(OUT, key + '.jpg')):
                _save(red_text(g['result'], f"{title} · {g['kind']} · {where}", label=code,
                               date=local.strftime('%A %-d %B %Y')), key)
            out.append(dict(key=key, title=g['result'], link=page, date=first, label=code,
                            text=f"{g['result']}. {title}, {g['kind']} at {where}. {TAGS[code]}"))
    os.makedirs(os.path.dirname(STATE), exist_ok=True)
    json.dump(state, open(STATE, 'w'), indent=1, sort_keys=True)
    for it in out:
        it['size'] = os.path.getsize(os.path.join(OUT, it['key'] + '.jpg'))
    return out


if __name__ == '__main__':
    when = datetime.fromisoformat(sys.argv[1]) if len(sys.argv) > 1 else None
    for it in items(when):
        print(it['date'].isoformat(), it['key'], '|', it['text'])
