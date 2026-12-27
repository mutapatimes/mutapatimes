import os
import sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ink import *
from formats import *
UP = MT + 'img/uploads/'
WHITE = (255, 255, 255)

def shade(im, start=0.30, strength=0.93, top=False):
    w, h = im.size
    g = np.zeros((h, 1), np.float32)
    y0 = int(h * start)
    g[y0:, 0] = np.linspace(0, 1, h - y0) ** 1.4 * strength
    if top:
        g[:200, 0] = np.maximum(g[:200, 0], np.linspace(0.45, 0, 200))
    a = np.asarray(im).astype(np.float32) * (1 - g[..., None])
    return Image.fromarray(a.astype(np.uint8))

def photo_overlay(img, title, label=None, focus=(0.5, 0.4), credit=None, sub=None, w=W, h=H):
    im = shade(cover(img, w, h, focus), top=True); d = ImageDraw.Draw(im)
    wordmark(d, (M, 56), 40, fill=WHITE)
    y_end = h - 96
    if credit:
        d.text((w - M, h - 54), credit, font=font('sans', 17), fill=(220, 214, 208), anchor='ra')
    f = fit_block(d, title, 'serif', 400, w - 2 * M, 330, 76)
    lines = wrap(d, title, f, w - 2 * M); asc, desc = f.getmetrics(); lh = int((asc + desc) * 1.08)
    sub_h = 0
    if sub:
        sf = font('sans', 26, 400); sl = wrap(d, sub, sf, w - 2 * M)[:2]; sub_h = len(sl) * 36 + 18
    y = y_end - len(lines) * lh - sub_h
    top = max(0, y - (130 if label else 60) - 160)
    a = np.asarray(im).astype(np.float32)
    ramp = np.zeros((h, 1), np.float32)
    ramp[top:top + 160, 0] = np.linspace(0, 0.5, 160)[: max(0, min(160, h - top))]
    ramp[top + 160:, 0] = 0.5
    im = Image.fromarray((a * (1 - ramp[..., None])).astype(np.uint8)); d = ImageDraw.Draw(im)
    wordmark(d, (M, 56), 40, fill=WHITE)
    if credit:
        d.text((w - M, h - 54), credit, font=font('sans', 17), fill=(220, 214, 208), anchor='ra')
    if label:
        d.rectangle((M, y - 70, M + 56, y - 64), fill=WINE)
        d.text((M, y - 54), label, font=font('italic', 30), fill=WHITE)
    for ln in lines:
        d.text((M, y), ln, font=f, fill=WHITE); y += lh
    if sub:
        y += 12
        for ln in sl:
            d.text((M, y), ln, font=sf, fill=(232, 226, 220)); y += 36
    return im

def photo_quote(img, text, name, role, focus=(0.5, 0.3), w=W, h=H):
    im = shade(cover(img, w, h, focus), 0.32, 0.88, top=True); d = ImageDraw.Draw(im)
    wordmark(d, (M, 56), 40, fill=WHITE)
    f = fit_block(d, text, 'italic', 400, w - 2 * M, 380, 64)
    lines = wrap(d, text, f, w - 2 * M); asc, desc = f.getmetrics(); lh = int((asc + desc) * 1.1)
    y = h - 110 - 70 - len(lines) * lh
    d.text((M - 4, y - 150), '\u201c', font=font('serif', 220, 700), fill=(230, 70, 70))
    for ln in lines:
        d.text((M, y), ln, font=f, fill=WHITE); y += lh
    y += 18
    d.text((M, y), name, font=font('sans', 26, 600), fill=WHITE)
    d.text((M, y + 36), role, font=font('sans', 22), fill=(220, 214, 208))
    return im

def paper_engraved(img, title, fact, focus=(0.5, 0.5), label=None):
    im = base(); d = ImageDraw.Draw(im)
    ph_h = 760
    im.paste(engrave(cover(img, W, ph_h, focus), 6), (0, 0))
    y = ph_h + 48
    if label:
        d.rectangle((M, y, M + 64, y + 6), fill=WINE); d.text((M, y + 22), label, font=font('italic', 32), fill=WINE); y += 82
    y = text_block(d, (M, y), title, fit_block(d, title, 'serif', 700, W - 2 * M, 150, 64), W - 2 * M, leading=1.06) + 14
    text_block(d, (M, y), fact, font('sans', 26), W - 2 * M, fill=GREY, leading=1.35, max_lines=3)
    footer(d, W, H)
    return im

def big_figure(fig, line1, line2, date):
    im = base(); d = ImageDraw.Draw(im)
    d.text((M, 80), date, font=font('sans', 24, 500), fill=GREY)
    d.line((M, 128, W - M, 128), fill=INK, width=3); d.line((M, 136, W - M, 136), fill=INK, width=1)
    size = 300
    while d.textlength(fig, font=font('serif', size, 900)) > W - 2 * M and size > 120:
        size -= 8
    d.text((M - 8, 250 + (300 - size) // 2), fig, font=font('serif', size, 900), fill=INK)
    y = 640
    d.rectangle((M, y, M + 120, y + 6), fill=WINE); y += 40
    y = text_block(d, (M, y), line1, font('serif', 54, 700), W - 2 * M, leading=1.08) + 18
    text_block(d, (M, y), line2, font('sans', 30), W - 2 * M, fill=GREY, leading=1.35)
    footer(d, W, H)
    return im

if __name__ == '__main__':
    B = Image.open(UP + 'mwana-zeex-withdrawal/building.jpg')
    P = Image.open(UP + 'mwana-zeex-withdrawal/mutenda.jpg')
    FAC = Image.open(UP + 'mwana-zeex-withdrawal/factory.jpg')
    FIL = Image.open(UP + 'mwana-zeex-withdrawal/filter-fitted.jpg')
    DAN = Image.open(UP + 'new-generation/daniel.jpg')
    EDU = Image.open(UP + 'new-generation/three-educators.jpg')
    RUM = Image.open(UP + 'dr-rumbi/lead.jpg')
    HEAD = "Mwana founder says \u2018all our plans and targets are still in play\u2019"

    week = [
     ('Mon', photo_overlay(B, HEAD, 'Exclusive', (0.62, 0.5), 'Photo: Mwana Group')),
     ('Tue', quote('All our plans and targets are still in play.', 'Kudakwashe Mutenda', 'Founder and managing director, Mwana Group', P)),
     ('Wed', paper_engraved(FAC, 'The only filter maker in Zimbabwe with its own brand', 'Mwana makes filters for trucks and farm machinery in Msasa, and already exports some to neighbouring countries.', (0.5, 0.5), 'Mwana Group')),
     ('Thu', big_figure('US$1m', 'Mwana\u2019s ZEEX offer raised less than half its target', 'Subscriptions came in below US$500,000, and investors get their money back in full.', 'Thursday 24 December 2026')),
     ('Fri', photo_overlay(FIL, 'New filter equipment arrives in January, and the first tractors early in 2027', 'Mwana Group', (0.5, 0.45), 'Photo: Mwana Group')),
    ]
    for k, (dname, im) in enumerate(week):
        im.save(f'out/mwana-week-{k+1}-{dname}.jpg', quality=90)
    w2, h2 = 432, 540
    c = Image.new('RGB', (5 * (w2 + 16) + 16, h2 + 80), PAPER); d = ImageDraw.Draw(c)
    for k, (dname, im) in enumerate(week):
        d.text((16 + k * (w2 + 16), 18), {'Mon':'Monday','Tue':'Tuesday','Wed':'Wednesday','Thu':'Thursday','Fri':'Friday'}[dname], font=font('sans', 26, 600), fill=INK)
        c.paste(im.resize((w2, h2)), (16 + k * (w2 + 16), 64))
    c.save('sheet-mwana-week.jpg', quality=88)

    grid = [
     week[0][1],
     Image.open('out/3-quote.jpg'),
     photo_quote(DAN, 'On a good day, Zimbabwe records only about 600 trades across its four capital markets.', 'Daniel Nharaunda', 'That +263 Accountant', (0.5, 0.2)),
     Image.open('out/4-number.jpg'),
     photo_overlay(EDU, 'Zimbabwe\u2019s new generation of financial educators', 'Feature', (0.5, 0.3)),
     Image.open('out/5-map.jpg'),
     Image.open('out/1-front-page.jpg'),
     photo_overlay(RUM, 'Meet Dr Rumbi', 'Interview', (0.5, 0.3), sub='The Zimbabwean-British doctor who founded the women’s health venture Glacie Health.'),
     Image.open('out/6-type-only.jpg'),
    ]
    gw, gh = 480, 600
    c = Image.new('RGB', (3 * gw + 8, 3 * gh + 8), (255, 255, 255))
    for i, im in enumerate(grid):
        c.paste(im.resize((gw, gh)), ((i % 3) * (gw + 4), (i // 3) * (gh + 4)))
    c.save('sheet-grid.jpg', quality=88)
    print('ok')
