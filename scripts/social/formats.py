import os
import json, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ink import *

MT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..') + '/'
U = MT + 'img/uploads/mwana-zeex-withdrawal/'
W, H = 1080, 1350
M = 72
DATE = 'Sunday 27 December 2026'
BUILDING = Image.open(U + 'building.jpg')
PORTRAIT = Image.open(U + 'mutenda.jpg')


def base(w=W, h=H, bg=PAPER, g=4):
    return grain(Image.new('RGB', (w, h), bg), g)


def footer(d, w, h, left='mutapatimes.com', bottom=None):
    y = (bottom or h) - 96
    d.line((M, y, w - M, y), fill=INK, width=2)
    wordmark(d, (M, y + 22), 40)
    d.text((w - M, y + 34), left, font=font('sans', 24, 500), fill=GREY, anchor='ra')


# 1. Front page ----------------------------------------------------------
def front_page(stories, w=W, h=H):
    im = base(w, h); d = ImageDraw.Draw(im)
    wordmark(d, (w // 2, 52), 92, anchor='ma')
    y = 172
    d.line((M, y, w - M, y), fill=INK, width=3); d.line((M, y + 7, w - M, y + 7), fill=INK, width=1)
    f = font('sans', 22, 500)
    d.text((M, y + 20), DATE, font=f, fill=INK)
    d.text((w - M, y + 20), 'Today in Zimbabwe', font=font('italic', 26), fill=WINE, anchor='ra')
    y += 60; d.line((M, y, w - M, y), fill=INK, width=1)
    lead = stories[0]
    ph_h = 340 if h < 1600 else 560
    ph = halftone(cover(BUILDING, w - 2 * M, ph_h, (0.6, 0.6)), 6)
    im.paste(ph, (M, y + 22)); y += 22 + ph_h + 10
    d.text((M, y), 'Photo: Mwana Group', font=font('sans', 17, 400), fill=GREY); y += 34
    y = text_block(d, (M, y), lead['title'], font('serif', 50, 700), w - 2 * M, leading=1.06) + 8
    y = text_block(d, (M, y), lead['dek'], font('sans', 23, 400), w - 2 * M, fill=GREY, leading=1.3, max_lines=2) + 18
    d.line((M, y, w - M, y), fill=INK, width=1)
    colw = (w - 2 * M - 48) // 2
    top = y + 22
    cells = stories[1:5]
    fb = font('serif', 27, 700); fs = font('sans', 17, 500)
    rows = [cells[0:2], cells[2:4]]
    yy = top
    for r, row in enumerate(rows):
        hmax = 0
        for c, s in enumerate(row):
            cx = M + c * (colw + 48)
            end = text_block(d, (cx, yy), s['title'], fb, colw, leading=1.1, max_lines=3) + 6
            d.text((cx, end), s['source'], font=fs, fill=GREY)
            hmax = max(hmax, end + 26 - yy)
        d.line((M + colw + 24, yy, M + colw + 24, yy + hmax - 8), fill=RULE, width=1)
        yy += hmax + 14
        if r == 0:
            d.line((M, yy - 8, w - M, yy - 8), fill=RULE, width=1); yy += 10
    footer(d, w, h)
    return im


# 2. Photo lead ----------------------------------------------------------
def photo_lead(title, credit, img, w=W, h=H, treat='halftone', kicker='Exclusive'):
    im = base(w, h); d = ImageDraw.Draw(im)
    ph_h = int(h * (0.58 if h < 1600 else 0.52))
    src = cover(img, w, ph_h, (0.6, 0.6))
    ph = halftone(src, 7) if treat == 'halftone' else engrave(src, 6.5)
    im.paste(ph, (0, 0))
    y = ph_h + 10
    d.text((w - M, y), credit, font=font('sans', 17), fill=GREY, anchor='ra')
    y += 46
    d.rectangle((M, y, M + 64, y + 6), fill=WINE); y += 28
    d.text((M, y), kicker, font=font('italic', 32), fill=WINE); y += 54
    bottom = h - 120 - (200 if h > 1600 else 0)
    f = fit_block(d, title, 'serif', 700, w - 2 * M, bottom - y, 84)
    text_block(d, (M, y), title, f, w - 2 * M, leading=1.06)
    footer(d, w, h, bottom=h - (200 if h > 1600 else 0))
    return im


# 3. Quote ---------------------------------------------------------------
def quote(text, name, role, img, w=W, h=H):
    im = base(w, h); d = ImageDraw.Draw(im)
    ph_h = int(h * 0.46)
    ph = engrave(cover(img, w, ph_h, (0.78, 0.18)), 6)
    im.paste(ph, (0, 0))
    y = ph_h + 20
    d.text((M - 6, y - 40), '\u201c', font=font('serif', 260, 700), fill=WINE)
    y += 120
    f = fit_block(d, text, 'italic', 400, w - 2 * M, 360, 80)
    y = text_block(d, (M, y), text, f, w - 2 * M, leading=1.1) + 26
    d.text((M, y), name, font=font('sans', 28, 600), fill=INK); y += 40
    d.text((M, y), role, font=font('sans', 23, 400), fill=GREY)
    footer(d, w, h)
    return im


# 4. Number --------------------------------------------------------------
def number(w=W, h=H):
    hist = json.load(open(MT + 'data/zse-history.json'))['series']
    pts = [(r['d'], r['idx'].get('ALL SHARE')) for r in hist if r['idx'].get('ALL SHARE')][-60:]
    last_d, last = pts[-1]; prev = pts[-2][1]
    ch = (last - prev) / prev * 100
    im = base(w, h); d = ImageDraw.Draw(im)
    d.text((M, 70), 'ZSE All Share at the close', font=font('italic', 44), fill=INK)
    from datetime import date
    dd = date.fromisoformat(last_d)
    d.text((M, 132), dd.strftime('%A %-d %B %Y'), font=font('sans', 24, 500), fill=GREY)
    big = font('serif', 230, 900)
    d.text((M - 8, 190), f'{last:,.2f}', font=big, fill=INK)
    arrow = '\u25b2' if ch >= 0 else '\u25bc'
    col = (22, 110, 60) if ch >= 0 else WINE
    d.text((M, 520), f'{arrow} {ch:+.2f}% on the day', font=font('sans', 44, 600), fill=col)
    # sparkline
    x0, y0, x1, y1 = M, 640, w - M, 980
    vals = [v for _, v in pts]; lo, hi = min(vals), max(vals)
    xy = [(x0 + (x1 - x0) * i / (len(vals) - 1), y1 - (y1 - y0) * (v - lo) / (hi - lo)) for i, v in enumerate(vals)]
    for gy in range(4):
        yy = y0 + (y1 - y0) * gy / 3
        d.line((x0, yy, x1, yy), fill=RULE, width=1)
    d.line(xy, fill=INK, width=5, joint='curve')
    ex, ey = xy[-1]; d.ellipse((ex - 11, ey - 11, ex + 11, ey + 11), fill=WINE)
    d.text((x0, y1 + 16), date.fromisoformat(pts[0][0]).strftime('%-d %b'), font=font('sans', 20), fill=GREY)
    d.text((x1, y1 + 16), dd.strftime('%-d %b'), font=font('sans', 20), fill=GREY, anchor='ra')
    d.text((x0, y0 - 34), f'{hi:,.0f}', font=font('sans', 20), fill=GREY)
    y = 1070
    first = vals[0]
    d.text((M, y), f'{(last - first) / first * 100:+.1f}% over 60 sessions', font=font('serif', 40, 700), fill=INK)
    footer(d, w, h, left='mutapatimes.com/zse')
    return im


# 5. Map locator ---------------------------------------------------------
def map_locator(title, place, lon, lat, sub, w=W, h=H):
    im = base(w, h, NEWS, 6); d = ImageDraw.Draw(im)
    geo = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'assets', 'zwe.geo.json')))['features'][0]['geometry']['coordinates'][0]
    xs = [p[0] for p in geo]; ys = [p[1] for p in geo]
    box = (M + 40, 110, w - M - 40, 760)
    sx = (box[2] - box[0]) / (max(xs) - min(xs)); sy = (box[3] - box[1]) / (max(ys) - min(ys))
    s = min(sx, sy)
    ox = box[0] + ((box[2] - box[0]) - (max(xs) - min(xs)) * s) / 2
    oy = box[1] + ((box[3] - box[1]) - (max(ys) - min(ys)) * s) / 2
    P = lambda lo, la: (ox + (lo - min(xs)) * s, oy + (max(ys) - la) * s)
    poly = [P(*p) for p in geo]
    # hatched fill inside the outline
    mask = Image.new('L', (w, h), 0); ImageDraw.Draw(mask).polygon(poly, fill=255)
    hatch = Image.new('L', (w, h), 0); hd = ImageDraw.Draw(hatch)
    for k in range(-h, w, 11):
        hd.line((k, 0, k + h, h), fill=150, width=1)
    from PIL import ImageChops
    hatch = ImageChops.multiply(hatch, mask)
    im.paste(Image.new('RGB', (w, h), INK), (0, 0), hatch.point(lambda v: int(v * 0.55)))
    d.line(poly + [poly[0]], fill=INK, width=4, joint='curve')
    # Harare reference
    hx, hy = P(31.05, -17.83)
    d.ellipse((hx - 6, hy - 6, hx + 6, hy + 6), fill=INK)
    d.text((hx + 14, hy - 16), 'Harare', font=font('sans', 22, 500), fill=INK)
    px, py = P(lon, lat)
    for r, a in ((46, 60), (30, 110)):
        d.ellipse((px - r, py - r, px + r, py + r), outline=WINE, width=3)
    d.ellipse((px - 13, py - 13, px + 13, py + 13), fill=WINE)
    lf = font('italic', 52); sf = font('sans', 22, 500)
    lx = px - 60 - max(d.textlength(place, font=lf), d.textlength(sub, font=sf)); ly = py + 40
    d.rectangle((lx - 14, ly - 6, px - 46, ly + 104), fill=NEWS)
    d.line((px - 46, ly + 20, px - 18, py + 8), fill=WINE, width=2)
    d.text((lx, ly), place, font=lf, fill=WINE)
    d.text((lx + 2, ly + 66), sub, font=sf, fill=INK)
    y = 830
    d.line((M, y, w - M, y), fill=INK, width=1); y += 30
    f = fit_block(d, title, 'serif', 700, w - 2 * M, h - 130 - y, 70)
    text_block(d, (M, y), title, f, w - 2 * M, leading=1.06)
    footer(d, w, h)
    return im


# 6. Type only -----------------------------------------------------------
def type_only(title, dek, source, w=W, h=H):
    im = base(w, h, NEWS, 7); d = ImageDraw.Draw(im)
    d.text((M, 80), DATE, font=font('sans', 24, 500), fill=INK)
    d.line((M, 130, w - M, 130), fill=INK, width=3)
    d.line((M, 138, w - M, 138), fill=INK, width=1)
    y = 190
    f = fit_block(d, title, 'serif', 900, w - 2 * M, 760, 136)
    y = text_block(d, (M, y), title, f, w - 2 * M, leading=1.02) + 30
    d.line((M, y, M + 120, y), fill=WINE, width=6); y += 36
    y = text_block(d, (M, y), dek, font('serif', 34, 400), w - 2 * M, fill=INK, leading=1.3, max_lines=5) + 26
    d.text((M, y), f'Source: {source}', font=font('sans', 22, 500), fill=GREY)
    footer(d, w, h)
    return im


def clean(t):
    t = re.sub(r'^\[[^\]]+\]\s*', '', t)
    t = re.sub(r'\s+-\s+[A-Z][\w .]+$', '', t)
    return t.strip()


if __name__ == '__main__':
    biz = json.load(open(MT + 'data/business.json'))
    biz = biz.get('articles', biz) if isinstance(biz, dict) else biz
    src = lambda x: (x.get('source') or {}).get('name', '') if isinstance(x.get('source'), dict) else x.get('source', '')
    wires = [dict(title=clean(x['title']), source=src(x)) for x in biz[:6]]
    lead = dict(title="Mwana founder says \u2018all our plans and targets are still in play\u2019",
                dek="Kudakwashe Mutenda says new filter equipment arrives in January and the first tractors are due early in 2027.")
    briefs = [wires[0], wires[4], wires[3], dict(title='Zimbabwean AI safety lab finds agents keep retrying blocked actions', source='The Mutapa Times')]
    out = {}
    out['1-front-page'] = front_page([lead] + briefs)
    out['2-photo-lead'] = photo_lead(lead['title'], 'Photo: Mwana Group', BUILDING)
    out['3-quote'] = quote('All our plans and targets are still in play.', 'Kudakwashe Mutenda', 'Founder and managing director, Mwana Group', PORTRAIT)
    out['4-number'] = number()
    out['5-map'] = map_locator(wires[4]['title'], 'Bikita', 31.63, -20.08, 'Masvingo Province')
    mine = [x for x in biz if 'collapse' in x['title'].lower()][0]
    outlet = mine['title'].rsplit(' - ', 1)[-1] if ' - ' in mine['title'] else src(mine)
    out['6-type-only'] = type_only(clean(mine['title']), (mine.get('description') or '')[:300], outlet)
    out['7-photo-lead-story'] = photo_lead(lead['title'], 'Photo: Mwana Group', BUILDING, 1080, 1920)
    out['8-front-page-story'] = front_page([lead] + briefs, 1080, 1920)
    import os
    os.makedirs('out', exist_ok=True)
    for k, v in out.items():
        v.save(f'out/{k}.jpg', quality=90)
    print('done', list(out))
