"""Hairline frame with the wordmark in the top rule and a section illustration
in the bottom rule, plus red text-only cards."""
import os
import sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ink import *
from formats import W, H, M, MT

NAV = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'assets/nav/')
FI = 54                      # frame inset
RED_LINE = (226, 62, 68)     # frame rule on photos
CREAM = (255, 244, 236)
ICON = None                  # set per card by the week script
URL = None                   # web address set into the bottom rule (x_feed sets it)


def icon(name, size, color=None):
    """Nav illustration. color=None keeps its own colours; otherwise one-colour line art."""
    im = Image.open(NAV + name + '.png').convert('RGB')
    im = im.crop(im.point(lambda v: 255 - v).getbbox() or (0, 0, im.width, im.height))
    im.thumbnail((size, size), Image.LANCZOS)
    a = np.asarray(im).astype(np.float32)
    lum = a.mean(axis=2)
    if color is None:
        alpha = np.clip((250 - a.min(axis=2)) * 6, 0, 255)
        rgba = np.dstack([a, alpha])
    else:
        alpha = np.clip((235 - lum) * 1.6, 0, 255)
        rgba = np.dstack([np.full_like(lum, color[0]), np.full_like(lum, color[1]), np.full_like(lum, color[2]), alpha])
    return Image.fromarray(rgba.astype(np.uint8), 'RGBA')


def frame(im, line=RED_LINE, mark=(255, 255, 255), ico=None, ico_color=None, width=2, inset=None, url=True):
    FI = inset or globals()['FI']
    d = ImageDraw.Draw(im); w, h = im.size; cx = w // 2
    f = font('italic', 44, 400); tw = d.textlength('The Mutapa Times', font=f); gap = 26
    d.line((FI, FI, cx - tw / 2 - gap, FI), fill=line, width=width)
    d.line((cx + tw / 2 + gap, FI, w - FI, FI), fill=line, width=width)
    d.text((cx, FI - 4), 'The Mutapa Times', font=f, fill=mark, anchor='mm')
    d.line((FI, FI, FI, h - FI), fill=line, width=width)
    d.line((w - FI - 1, FI, w - FI - 1, h - FI), fill=line, width=width)
    ico = ico or ICON
    if ico:
        ic = icon(ico, 112, ico_color or line)
        d.line((FI, h - FI, cx - ic.width / 2 - gap, h - FI), fill=line, width=width)
        d.line((cx + ic.width / 2 + gap, h - FI, w - FI, h - FI), fill=line, width=width)
        im.paste(ic, (cx - ic.width // 2, h - FI - ic.height // 2), ic)
    elif URL and url:
        uf = font('sans', 32, 500); uw = d.textlength(URL, font=uf)
        d.line((FI, h - FI, cx - uw / 2 - gap, h - FI), fill=line, width=width)
        d.line((cx + uw / 2 + gap, h - FI, w - FI, h - FI), fill=line, width=width)
        d.text((cx, h - FI), URL, font=uf, fill=mark, anchor='mm')
    else:
        d.line((FI, h - FI, w - FI, h - FI), fill=line, width=width)
    return im


def red_base(w=W, h=H):
    return grain(Image.new('RGB', (w, h), WINE), 6)


def _centred(d, text, f, y, width, fill, leading=1.08):
    lines = wrap(d, text, f, width); asc, desc = f.getmetrics(); lh = int((asc + desc) * leading)
    for ln in lines:
        d.text((W // 2, y), ln, font=f, fill=fill, anchor='ma'); y += lh
    return y


X0, X1 = 112, W - 112
DEEP = (152, 10, 22)        # tone-on-tone illustration
SOFT = (244, 206, 200)      # secondary type on red
HAIR = (205, 104, 104)      # hairlines on red


def _left(d, text, f, x, y, width, fill, leading=1.12):
    asc, desc = f.getmetrics(); lh = int((asc + desc) * leading)
    for ln in wrap(d, text, f, width):
        d.text((x, y), ln, font=f, fill=fill); y += lh
    return y


HARARE = ['img/break-1.jpg', 'img/break-4.jpg']


def harare(im, seed, band, step=11, color=(118, 4, 14)):
    """A Harare building photo in deep-red halftone across the bottom of a red card, fading out upwards."""
    import zlib, os
    w, h = im.size
    src = Image.open(os.path.join(MT, HARARE[zlib.crc32(seed.encode()) % len(HARARE)])).convert('L')
    src = cover(src.convert('RGB'), w, band, (0.5, 0.35)).convert('L')
    from PIL import ImageOps
    src = ImageOps.autocontrast(src, cutoff=2)
    a = np.asarray(src).astype(np.float32) / 255.0
    lay = Image.new('L', (w, band), 0); ld = ImageDraw.Draw(lay)
    for y in range(0, band, step):
        fade = min(1.0, (y / band) * 2.2)
        for x in range(0, w, step):
            r = (1 - a[y, x]) ** 0.8 * step * 0.72 * fade
            if r > 0.6:
                ld.ellipse((x - r, y - r, x + r, y + r), fill=255)
    im.paste(Image.new('RGB', (w, band), color), (0, h - band), lay)
    return im


def _red_page(date, label, ico):
    """Red ground, deep-red illustration cropped off the lower right, header band with a hairline."""
    im = red_base()
    harare(im, date + (label or ''), 700)
    d = ImageDraw.Draw(im)
    if date:
        d.text((X0, 112), date, font=font('sans', 22, 500), fill=CREAM)
    if label:
        d.text((X1, 106), label, font=font('serif', 30), fill=CREAM, anchor='ra')
    d.line((X0, 156, X1, 156), fill=HAIR, width=1)
    return im, d


def red_figure(fig, line1, line2, date, label=None, ico=None):
    im, d = _red_page(date, label, ico)
    size = 280
    while d.textlength(fig, font=font('serif', size, 400)) > X1 - X0 and size > 120:
        size -= 6
    ff = font('serif', size, 400)
    top = ff.getbbox(fig)[1]
    d.text((X0 - 6, 236 - top), fig, font=ff, fill=CREAM)
    y = 236 + (ff.getbbox(fig)[3] - top) + 56
    d.line((X0, y, X1, y), fill=HAIR, width=1); y += 40
    colw = 300; hw = X1 - X0 - colw - 48
    y1 = _left(d, line1, font('serif', 46, 400), X0, y, hw, CREAM, 1.16)
    y2 = _left(d, line2, font('sans', 23, 400), X1 - colw, y + 8, colw, SOFT, 1.45)
    d.line((X1 - colw - 24, y + 6, X1 - colw - 24, max(y1, y2) - 10), fill=HAIR, width=1)
    return frame(im, CREAM, CREAM, None, CREAM)


def red_text(title, dek, label=None, ico=None, date=''):
    im, d = _red_page(date, label, ico)
    f = fit_block(d, title, 'serif', 400, X1 - X0, 560, 96)
    y = _left(d, title, f, X0, 236, X1 - X0, CREAM, 1.06) + 40
    d.line((X0, y, X0 + 420, y), fill=HAIR, width=1); y += 36
    _left(d, dek, font('serif', 34, 400), X0, y, 640, SOFT, 1.3)
    return frame(im, CREAM, CREAM, None, CREAM)


def red_cover(big, line, date, ico=None):
    im, d = _red_page(date, None, ico)
    ff = font('serif', 360, 400); top = ff.getbbox(big)[1]
    d.text((X0 - 10, 250 - top), big, font=ff, fill=CREAM)
    y = 250 + ff.getbbox(big)[3] - top + 60
    d.line((X0, y, X1, y), fill=HAIR, width=1); y += 40
    d.text((X0, y), line, font=font('serif', 60, 400), fill=CREAM)
    return frame(im, CREAM, CREAM, None, CREAM)


PAPER_HAIR = (196, 186, 172)


def paper_text(title, dek, label=None, date=''):
    """The red text card's paper twin: newsprint ground, ink type, Harare in pale halftone."""
    im = grain(Image.new('RGB', (W, H), NEWS), 6)
    harare(im, date + (label or ''), 700, color=(226, 218, 204))
    d = ImageDraw.Draw(im)
    if date:
        d.text((X0, 112), date, font=font('sans', 22, 500), fill=INK)
    if label:
        d.text((X1, 106), label, font=font('serif', 30), fill=WINE, anchor='ra')
    d.line((X0, 156, X1, 156), fill=PAPER_HAIR, width=1)
    f = fit_block(d, title, 'serif', 400, X1 - X0, 560, 96)
    y = _left(d, title, f, X0, 236, X1 - X0, INK, 1.06) + 40
    d.line((X0, y, X0 + 420, y), fill=PAPER_HAIR, width=1); y += 36
    _left(d, dek, font('serif', 34, 400), X0, y, 640, GREY, 1.3)
    return frame(im, INK, INK, None, INK)


LW, LH = 1200, 630           # link preview: X, Threads, LinkedIn, Facebook


def link_text(title, dek, label=None, date='', style='red'):
    """The red or paper text card at 1.91:1 for link previews."""
    red = style == 'red'
    ground, ink, sub, hair = (WINE, CREAM, SOFT, HAIR) if red else (NEWS, INK, GREY, PAPER_HAIR)
    im = grain(Image.new('RGB', (LW, LH), ground), 6)
    harare(im, date + (label or ''), 330, step=9, color=(118, 4, 14) if red else (226, 218, 204))
    d = ImageDraw.Draw(im); x0, x1 = 96, LW - 96
    if date:
        d.text((x0, 86), date, font=font('sans', 20, 500), fill=ink)
    if label:
        d.text((x1, 80), label, font=font('serif', 28), fill=ink if red else WINE, anchor='ra')
    d.line((x0, 122, x1, 122), fill=hair, width=1)
    room = 330 if dek else 380
    f = fit_block(d, title, 'serif', 400, x1 - x0, room, 78, minsize=40)
    y = _left(d, title, f, x0, 158, x1 - x0, ink, 1.06)
    if dek:
        y += 22; d.line((x0, y, x0 + 300, y), fill=hair, width=1); y += 22
        _left(d, dek, font('serif', 28, 400), x0, y, 760, sub, 1.25)
    return frame(im, ink, ink, None, ink, inset=36, url=False)
