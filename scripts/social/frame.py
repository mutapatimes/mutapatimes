"""Hairline frame with the wordmark in the top rule and a section illustration
in the bottom rule, plus red text-only cards."""
import os
import sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ink import *
from formats import W, H, M

NAV = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'assets/nav/')
FI = 54                      # frame inset
RED_LINE = (226, 62, 68)     # frame rule on photos
CREAM = (255, 244, 236)
ICON = None                  # set per card by the week script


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


def frame(im, line=RED_LINE, mark=(255, 255, 255), ico=None, ico_color=None, width=2, inset=None):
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


def red_figure(fig, line1, line2, date, label=None, ico=None):
    im = red_base(); d = ImageDraw.Draw(im)
    d.text((W // 2, 112), date + (f'  \u00b7  {label}' if label else ''), font=font('sans', 24, 500), fill=CREAM, anchor='ma')
    size = 320
    while d.textlength(fig, font=font('serif', size, 900)) > W - 2 * M - 40 and size > 120:
        size -= 8
    d.text((W // 2, 330 + (320 - size) // 2), fig, font=font('serif', size, 900), fill=CREAM, anchor='ma')
    y = _centred(d, line1, font('serif', 56, 700), 760, W - 2 * M - 60, CREAM) + 26
    _centred(d, line2, font('sans', 30), y, W - 2 * M - 100, (246, 214, 210), 1.35)
    return frame(im, CREAM, CREAM, ico, CREAM)


def red_text(title, dek, label=None, ico=None):
    im = red_base(); d = ImageDraw.Draw(im)
    if label:
        d.text((W // 2, 130), label, font=font('italic', 36), fill=CREAM, anchor='ma')
    f = fit_block(d, title, 'serif', 700, W - 2 * M - 80, 620, 104)
    lines = wrap(d, title, f, W - 2 * M - 80); asc, desc = f.getmetrics(); lh = int((asc + desc) * 1.04)
    y = (H - len(lines) * lh) // 2 - 110
    y = _centred(d, title, f, y, W - 2 * M - 80, CREAM, 1.04) + 40
    _centred(d, dek, font('serif', 36, 400), y, W - 2 * M - 120, (246, 214, 210), 1.3)
    return frame(im, CREAM, CREAM, ico, CREAM)


def red_cover(big, line, date, ico=None):
    im = red_base(); d = ImageDraw.Draw(im)
    d.text((W // 2, 150), date, font=font('sans', 26, 500), fill=CREAM, anchor='ma')
    d.text((W // 2, 360), big, font=font('serif', 340, 900), fill=CREAM, anchor='ma')
    d.text((W // 2, 790), line, font=font('italic', 72), fill=CREAM, anchor='ma')
    return frame(im, CREAM, CREAM, ico, CREAM)
