"""Vertical reels (1080x1920, H.264, 30fps) built frame by frame with Pillow and ffmpeg."""
import os, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ink import *
from formats import MT
import frame as _fr

W, H, FPS = 1080, 1920, 30
M = 80
TOP, BOT = 250, 1920 - 360
UP = MT + 'img/uploads/'
WHITE = (255, 255, 255)
PAPER_BG = grain(Image.new('RGB', (W, H), PAPER), 4)
RED_BG = grain(Image.new('RGB', (W, H), WINE), 5)


def ease(t):
    t = max(0.0, min(1.0, t)); return 1 - (1 - t) ** 3


def seg(t, a, b):
    return ease((t - a) / (b - a))


def mix(c1, c2, p):
    return tuple(int(c1[i] + (c2[i] - c1[i]) * p) for i in range(3))


def reveal(d, text, f, x, y, width, t, a, fill, bg, per=0.05, leading=1.08):
    lines = wrap(d, text, f, width); asc, desc = f.getmetrics(); lh = int((asc + desc) * leading); k = 0
    for ln in lines:
        xx = x
        for wd in ln.split():
            p = seg(t, a + k * per, a + k * per + 0.25)
            if p > 0:
                d.text((xx, y + (1 - p) * 16), wd, font=f, fill=mix(bg, fill, p))
            xx += d.textlength(wd + ' ', font=f); k += 1
        y += lh
    return y


def stamp_img(text):
    f = font('serif', 58)
    tw = int(ImageDraw.Draw(Image.new('L', (1, 1))).textlength(text, font=f))
    st = Image.new('RGBA', (tw + 90, 150), (0, 0, 0, 0)); sd = ImageDraw.Draw(st)
    sd.rounded_rectangle((6, 6, tw + 84, 144), radius=6, outline=WINE, width=6)
    sd.text(((tw + 90) // 2, 75), text, font=f, fill=WINE, anchor='mm')
    return st.rotate(-4, expand=True, resample=Image.BICUBIC)


def cold_open(stamp, date):
    st = stamp_img(stamp)

    def fn(t):
        im = PAPER_BG.copy(); d = ImageDraw.Draw(im); cy = 760
        p = seg(t, 0, 0.8); half = (W / 2 - M) * p
        d.line((W / 2 - half, cy + 180, W / 2 + half, cy + 180), fill=INK, width=4)
        d.line((W / 2 - half, cy + 190, W / 2 + half, cy + 190), fill=INK, width=1)
        q = seg(t, 0.2, 1.2)
        d.text((W // 2, cy + 30), 'The Mutapa Times', font=font('italic', 118), fill=mix(PAPER, INK, q), anchor='ma')
        r = seg(t, 1.0, 1.5)
        if r:
            d.text((W // 2, cy + 220), date, font=font('sans', 36, 500), fill=mix(PAPER, INK, r), anchor='ma')
        s = (t - 1.4) / 0.35
        if s > 0:
            k = 1 + 0.6 * (1 - ease(s)) if s < 1 else 1.0
            s2 = st.resize((int(st.width * k), int(st.height * k)), Image.BICUBIC)
            al = s2.split()[3].point(lambda v: int(v * min(1, s * 1.5)))
            im.paste(s2, (W // 2 - s2.width // 2, cy + 400 - s2.height // 2), al)
        return im
    return fn


def end_card(line='mutapatimes.com'):
    def fn(t):
        im = PAPER_BG.copy(); d = ImageDraw.Draw(im); p = seg(t, 0, 0.5)
        d.text((W // 2, 820), 'The Mutapa Times', font=font('italic', 118), fill=mix(PAPER, INK, p), anchor='ma')
        d.line((M, 990, W - M, 990), fill=mix(PAPER, INK, p), width=4); d.line((M, 1000, W - M, 1000), fill=mix(PAPER, INK, p), width=1)
        d.text((W // 2, 1040), line, font=font('sans', 44, 600), fill=mix(PAPER, WINE, seg(t, 0.4, 0.9)), anchor='ma')
        return im
    return fn


def poster_slide(poster, n, title, line, dur):
    p = Image.open(UP + 'holiday-films-prime/' + poster).convert('RGB')
    ph = 900; pw = int(p.width * ph / p.height)
    big = p.resize((int(pw * 1.08), int(ph * 1.08)), Image.LANCZOS)

    def fn(t):
        im = PAPER_BG.copy(); d = ImageDraw.Draw(im)
        wordmark(d, (M, TOP - 100), 46)
        d.text((W - M, TOP - 88), f'{n} of 10', font=font('sans', 26, 500), fill=GREY, anchor='ra')
        d.line((M, TOP - 28, W - M, TOP - 28), fill=INK, width=2)
        z = 1.0 + 0.08 * (t / dur)
        w2, h2 = int(pw * z), int(ph * z)
        src = big.resize((w2, h2), Image.BILINEAR).crop(((w2 - pw) // 2, (h2 - ph) // 2, (w2 - pw) // 2 + pw, (h2 - ph) // 2 + ph))
        im.paste(src, ((W - pw) // 2, TOP + 10))
        y = TOP + 10 + ph + 50
        y = reveal(d, title, font('serif', 72, 700), M, y, W - 2 * M, t, 0.2, INK, PAPER)
        pr = seg(t, 1.0, 1.5)
        if pr:
            text_block(d, (M, y + 16), line, font('sans', 36, 500), W - 2 * M, fill=mix(PAPER, GREY, pr), leading=1.3, max_lines=3)
        return im
    return fn


def photo_slide(img, focus, label, title, dur):
    big = cover(img, int(W * 1.08), int(H * 1.08), focus)
    shade = np.zeros((H, 1), np.float32); y0 = int(H * 0.42)
    shade[y0:, 0] = np.linspace(0, 0.9, H - y0); shade[:260, 0] = np.maximum(shade[:260, 0], np.linspace(0.5, 0, 260))

    def fn(t):
        z = 1.0 + 0.07 * (t / dur)
        src = big.resize((int(W * z), int(H * z)), Image.BILINEAR)
        ox = (src.width - W) // 2; oy = (src.height - H) // 2
        fr = src.crop((ox, oy, ox + W, oy + H))
        a = np.asarray(fr).astype(np.float32) * (1 - shade[..., None])
        im = Image.fromarray(a.astype(np.uint8)); d = ImageDraw.Draw(im)
        f = font('serif', 78, 400)
        lines = wrap(d, title, f, W - 2 * M); asc, desc = f.getmetrics(); lh = int((asc + desc) * 1.08)
        y = BOT - len(lines) * lh
        d.text((M, y - 78), label, font=font('serif', 40), fill=WHITE)
        reveal(d, title, f, M, y, W - 2 * M, t, 0.25, WHITE, (40, 36, 36))
        return _fr.frame(im, inset=110)
    return fn


def figure_slide(fig, line, dur):
    base, _ = _red_reel('fx', 'Most read in 2026')

    def fn(t):
        im = base.copy(); d = ImageDraw.Draw(im)
        size = 260
        while d.textlength(fig, font=font('serif', size, 400)) > W - 300 and size > 120:
            size -= 8
        p = seg(t, 0.1, 0.7)
        d.text((146, 560 + (1 - p) * 40), fig, font=font('serif', size, 400), fill=mix(WINE, _fr.CREAM, p))
        d.line((150, 900, W - 150, 900), fill=_fr.HAIR, width=1)
        reveal(d, line, font('serif', 58, 400), 150, 950, W - 300, t, 0.7, _fr.CREAM, WINE)
        return _fr.frame(im, _fr.CREAM, _fr.CREAM, None, _fr.CREAM, inset=110)
    return fn


def slide_over(a, b, p):
    p = ease(p); x = int(W * (1 - p)); out = a.copy()
    if x < W:
        out.paste(b.crop((0, 0, W - x, H)), (x, 0))
        sh = Image.new('L', (40, H), 0); sd = ImageDraw.Draw(sh)
        for i in range(40):
            sd.line((i, 0, i, H), fill=int(70 * (1 - i / 40)))
        if x >= 40:
            out.paste((0, 0, 0), (x - 40, 0), sh)
    return out


def render(segments, out, tr=0.4):
    T = []; t0 = 0.0
    for dur, fn in segments:
        T.append((t0, t0 + dur, fn)); t0 += dur
    ff = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                           '-f', 'lavfi', '-i', 'anullsrc=channel_layout=stereo:sample_rate=44100', '-shortest',
                           '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '23', '-preset', 'medium', '-c:a', 'aac', '-b:a', '96k',
                           '-movflags', '+faststart', out], stdin=subprocess.PIPE)
    n = int(t0 * FPS)
    for i in range(n):
        t = i / FPS
        for j, (a, b, fn) in enumerate(T):
            if a <= t < b:
                fr = fn(t - a)
                if j + 1 < len(T) and t > b - tr:
                    fr = slide_over(fr, T[j + 1][2](0), (t - (b - tr)) / tr)
                break
        else:
            fr = T[-1][2](t - T[-1][0])
        ff.stdin.write(fr.tobytes())
    ff.stdin.close(); ff.wait()
    return out


def _red_reel(ico, label):
    im = RED_BG.copy()
    _fr.harare(im, (label or '') + (ico or ''), 880)
    d = ImageDraw.Draw(im)
    d.line((150, 330, W - 150, 330), fill=_fr.HAIR, width=1)
    if label:
        d.text((W - 150, 280), label, font=font('serif', 36), fill=_fr.CREAM, anchor='ra')
    return im, d


def cover_slide(big, line, small, ico):
    """Red title card. It is the reel's first frame, so Instagram uses it as the grid cover."""
    im, d = _red_reel(ico, small)
    f = font('serif', 200 if '\n' in big else 330, 400)
    while max(d.textlength(w, font=f) for w in big.split('\n')) > W - 300 and f.size > 80:
        f = font('serif', f.size - 6, 400)
    y = 420
    for ln in big.split('\n'):
        d.text((146, y), ln, font=f, fill=_fr.CREAM); y += int(f.size * 1.05)
    y += 70
    d.line((150, y, W - 150, y), fill=_fr.HAIR, width=1)
    d.text((150, y + 44), line, font=font('serif', 58, 400), fill=_fr.CREAM)
    im = _fr.frame(im, _fr.CREAM, _fr.CREAM, None, _fr.CREAM, inset=110)
    return lambda t: im


def build_all(out_dir):
    from week_2026_53 import FILMS
    films = [(1.2, cover_slide('Holiday\nfilms', 'with a Zimbabwean link', 'Ten to watch', 'travel')), (3.0, cold_open('Holiday films', 'Ten with a Zimbabwean link'))]
    for i, (poster, title, meta, line, avail) in enumerate(FILMS):
        films.append((3.4, poster_slide(poster, i + 1, title, line, 3.4)))
    films.append((2.0, end_card()))
    render(films, os.path.join(out_dir, 'reel-films.mp4'))

    I = lambda p: Image.open(MT + p.lstrip('/'))
    year = [(1.2, cover_slide('2026', 'Our most read stories', 'Most read', 'briefing')), (3.0, cold_open('Most read', 'Our stories of 2026'))]
    for img, focus, title in [
        ('/img/uploads/venice-biennale-shumba-maasai.jpg', (0.5, 0.35), 'Shumba Maasai in Venice'),
        ('/img/uploads/ruka-launch/media/community.jpg', (0.5, 0.4), 'Henkel Ventures co-leads Ruka\u2019s US$4.5m round'),
        ('/img/flights/london-to-harare.jpg', (0.5, 0.5), 'Air Zimbabwe\u2019s deal to reopen the Harare\u2013London route'),
        ('/img/uploads/dr-rumbi/lead.jpg', (0.28, 0.3), 'Meet Dr Rumbi'),
        ('/img/articles/wales-bonner/grace-wales-bonner-liz-johnson-artur.jpg', (0.5, 0.25), 'Grace Wales Bonner is African design\u2019s greatest advocate'),
    ]:
        year.append((3.4, photo_slide(I(img), focus, 'Most read in 2026', title, 3.4)))
    year.append((3.4, figure_slide('US$8bn', 'The VFEX passed US$8 billion in market value', 3.4)))
    for img, focus, title in [
        ('/img/uploads/catala-warriors-jersey.jpg', (0.5, 0.45), 'Spaniard Catal\u00e1 handed the Warriors, and a ten-year promise'),
        ('/img/articles/hyatt-meikles/pool.jpg', (0.5, 0.5), 'Hyatt Regency Harare The Meikles review'),
        ('/img/uploads/new-generation/three-educators.jpg', (0.5, 0.3), 'Zimbabwe\u2019s new generation of financial educators'),
        ('/img/uploads/mwana-zeex-withdrawal/building.jpg', (0.62, 0.5), 'Mwana founder says \u2018all our plans and targets are still in play\u2019'),
    ]:
        year.append((3.4, photo_slide(I(img), focus, 'Most read in 2026', title, 3.4)))
    year.append((2.2, end_card('Thank you for reading')))
    render(year, os.path.join(out_dir, 'reel-year.mp4'))
