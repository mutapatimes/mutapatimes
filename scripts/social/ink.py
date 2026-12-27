"""Mutapa Times preview kit: palette, fonts, text helpers, image treatments."""
import math, os
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

HERE = os.path.dirname(os.path.abspath(__file__))
PAPER = (255, 252, 247)
NEWS = (244, 239, 228)      # newsprint tint for type-only / maps
INK = (32, 28, 28)
WINE = (174, 16, 29)
RULE = (216, 206, 196)
GREY = (110, 102, 98)


def font(name, size, wght=400):
    path = os.path.join(HERE, "fonts", {"serif": "Playfair.ttf", "italic": "PlayfairItalic.ttf", "sans": "Inter.ttf"}[name])
    f = ImageFont.truetype(path, size)
    try:
        axes = f.get_variation_axes()
        vals = []
        for a in axes:
            n = a.get("name", b"")
            n = n.decode() if isinstance(n, bytes) else n
            if "eight" in n or n == "wght":
                vals.append(wght)
            elif "ptical" in n or n == "opsz":
                vals.append(max(a["minimum"], min(a["maximum"], size if size < 32 else 32)))
            else:
                vals.append(a.get("default", a["minimum"]))
        f.set_variation_by_axes(vals)
    except Exception:
        pass
    return f


def wrap(draw, text, f, width):
    words, lines, cur = text.split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if draw.textlength(t, font=f) <= width:
            cur = t
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def text_block(draw, xy, text, f, width, fill=INK, leading=1.12, max_lines=None):
    x, y = xy
    lines = wrap(draw, text, f, width)
    if max_lines and len(lines) > max_lines:
        lines = lines[:max_lines]
        lines[-1] = lines[-1].rstrip(".,;:") + "…"
    asc, desc = f.getmetrics()
    lh = int((asc + desc) * leading)
    for ln in lines:
        draw.text((x, y), ln, font=f, fill=fill)
        y += lh
    return y


def fit_block(draw, text, name, wght, width, max_h, start, minsize=28, leading=1.08):
    size = start
    while size > minsize:
        f = font(name, size, wght)
        lines = wrap(draw, text, f, width)
        asc, desc = f.getmetrics()
        if len(lines) * (asc + desc) * leading <= max_h:
            return f
        size -= 2
    return font(name, minsize, wght)


def wordmark(draw, xy, size=44, fill=INK, anchor="la"):
    draw.text(xy, "The Mutapa Times", font=font("italic", size, 400), fill=fill, anchor=anchor)


def grain(img, amount=7, seed=3):
    rng = np.random.default_rng(seed)
    a = np.asarray(img).astype(np.int16)
    n = rng.normal(0, amount, a.shape[:2])[..., None]
    return Image.fromarray(np.clip(a + n, 0, 255).astype(np.uint8))


def cover(img, w, h, focus=(0.5, 0.5)):
    img = img.convert("RGB")
    s = max(w / img.width, h / img.height)
    im = img.resize((math.ceil(img.width * s), math.ceil(img.height * s)), Image.LANCZOS)
    x = int((im.width - w) * focus[0]); y = int((im.height - h) * focus[1])
    return im.crop((x, y, x + w, y + h))


def _tone(img, contrast=1.0, gamma=0.72):
    """Lift shadows and add local contrast so faces, darker skin included, keep detail."""
    g = img.convert("L").filter(ImageFilter.UnsharpMask(radius=4, percent=90, threshold=2))
    g = ImageOps.autocontrast(g, cutoff=0.5)
    eq = ImageOps.equalize(g)
    g = Image.blend(g, eq, 0.35)
    # local contrast: subtract a heavy blur (poor man's CLAHE)
    a = np.asarray(g).astype(np.float32) / 255.0
    blur = np.asarray(g.filter(ImageFilter.GaussianBlur(28))).astype(np.float32) / 255.0
    a = np.clip(a + (a - blur) * 0.55, 0, 1)
    a = np.clip((a - 0.5) * contrast + 0.5, 0, 1) ** gamma
    return a  # 1 = light


def ink_on(mask, ink=INK, paper=PAPER):
    """mask: float array 0..1 of ink coverage."""
    m = mask[..., None]
    out = np.array(paper, np.float32) * (1 - m) + np.array(ink, np.float32) * m
    return Image.fromarray(out.astype(np.uint8))


def halftone(img, cell=9, angle=45, ink=INK, paper=PAPER):
    w, h = img.size
    S = 3  # supersample
    light = _tone(img)
    dark = 1 - light
    big = Image.fromarray((dark * 255).astype(np.uint8)).resize((w * S, h * S), Image.BILINEAR)
    big = ImageOps.expand(big, border=cell * S * 2, fill=0)
    rot = big.rotate(angle, expand=True, fillcolor=0)
    a = np.asarray(rot).astype(np.float32) / 255
    c = cell * S
    H, W = a.shape
    canvas = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(canvas)
    for y in range(0, H, c):
        for x in range(0, W, c):
            v = a[y:y + c, x:x + c].mean()
            if v < 0.03:
                continue
            r = math.sqrt(v) * c * 0.62
            cx, cy = x + c / 2, y + c / 2
            d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=255)
    back = canvas.rotate(-angle, expand=False)
    bx = (back.width - w * S) // 2; by = (back.height - h * S) // 2  # centre crop
    back = back.crop((bx, by, bx + w * S, by + h * S)).resize((w, h), Image.LANCZOS)
    return ink_on(np.asarray(back).astype(np.float32) / 255, ink, paper)


def engrave(img, period=7.0, angle=-28, ink=INK, paper=PAPER, wave=1.6):
    w, h = img.size
    S = 2
    light = _tone(img, 1.1, 0.8)
    L = np.asarray(Image.fromarray((light * 255).astype(np.uint8)).resize((w * S, h * S), Image.BILINEAR)).astype(np.float32) / 255
    Lb = np.asarray(Image.fromarray((L * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(6 * S))).astype(np.float32) / 255
    yy, xx = np.mgrid[0:h * S, 0:w * S].astype(np.float32)
    t = math.radians(angle)
    u = (xx * math.sin(t) + yy * math.cos(t)) / (period * S) + wave * Lb
    frac = np.abs((u % 1.0) - 0.5) * 2  # 0 at line centre .. 1 between
    dark = 1 - L
    thick = np.clip(dark * 1.05, 0.0, 0.95)
    m = np.clip((thick - frac) * 6 + 0.5, 0, 1)
    # second cross-hatch in the deepest shadows
    u2 = (xx * math.sin(t + 1.2) + yy * math.cos(t + 1.2)) / (period * S)
    f2 = np.abs((u2 % 1.0) - 0.5) * 2
    m2 = np.clip(((dark - 0.62) * 1.6 - f2) * 6 + 0.5, 0, 1)
    m = np.maximum(m, m2)
    mk = Image.fromarray((m * 255).astype(np.uint8)).resize((w, h), Image.LANCZOS)
    return ink_on(np.asarray(mk).astype(np.float32) / 255, ink, paper)


def duotone(img, dark=INK, mid=WINE, light=PAPER):
    a = _tone(img, 1.0, 0.85)
    d, m, l = (np.array(c, np.float32) for c in (dark, mid, light))
    a3 = a[..., None]
    lo = d * (1 - a3 * 2) + m * (a3 * 2)
    hi = m * (1 - (a3 - 0.5) * 2) + l * ((a3 - 0.5) * 2)
    out = np.where(a3 < 0.5, lo, hi)
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8))


def misregister(img, dx=3, dy=2):
    """Two-plate print: wine plate offset under the ink plate."""
    L = np.asarray(img.convert("L")).astype(np.float32) / 255
    dark = 1 - L
    sh = np.roll(np.roll(dark, dy, 0), dx, 1)
    base = np.array(PAPER, np.float32)
    out = base * np.ones(L.shape + (3,), np.float32)
    out = out * (1 - (sh * 0.55)[..., None]) + np.array(WINE, np.float32) * (sh * 0.55)[..., None]
    out = out * (1 - dark[..., None]) + np.array(INK, np.float32) * dark[..., None]
    return grain(Image.fromarray(np.clip(out, 0, 255).astype(np.uint8)), 9)
