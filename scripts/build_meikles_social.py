#!/usr/bin/env python3
"""
Social assets for the Hyatt Regency Harare The Meikles review.

Renders a 10-slide carousel in feed (1080x1350) and story (1080x1920)
formats. Every slide also works as a standalone post. Copy is lifted from
the published review; photographs are the hotel's own.

Output: img/cards/campaign/meikles/feed-{01..10}.png
        img/cards/campaign/meikles/story-{01..10}.png
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from card_lib import wrap_text  # noqa: E402
from PIL import Image, ImageDraw, ImageFont, ImageOps

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IMG = os.path.join(ROOT, "img", "articles", "hyatt-meikles")
OUT = os.path.join(ROOT, "img", "cards", "campaign", "meikles")
W = 1080
PAPER = (250, 250, 247)
INK = (26, 26, 26)
MUTED = (95, 92, 84)
ACCENT = (196, 30, 30)

FONTS = {
    "bold": ["/System/Library/Fonts/Supplemental/Georgia Bold.ttf",
             "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf"],
    "regular": ["/System/Library/Fonts/Supplemental/Georgia.ttf",
                "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf"],
}


def font(role, size):
    for p in FONTS[role]:
        if os.path.isfile(p):
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


BYLINE = "Hotel review by Valentine Eluwasi"
SLIDES = [
    {"photo": "pool.jpg", "text": "Hyatt Regency Harare The Meikles review",
     "sub": "Five stars. " + BYLINE},
    {"text": "Since 1915 the Meikles has stood on the corner of Africa Unity Square. In 111 years it has never once closed its doors for the night."},
    {"photo": "room-north.jpg", "text": "The older of the two towers is the north tower, with warm walls and leather-topped mahogany desks.",
     "sub": "North tower"},
    {"photo": "room-south.jpg", "text": "The brighter of the two is the south tower, whose tall windows look across the square to the city beyond.",
     "sub": "South tower"},
    {"text": "One tower looks back while the other looks forward.", "sub": "Valentine Eluwasi", "big": True},
    {"text": "From the twelfth floor you look straight down onto the Eastgate Centre, a building that keeps itself cool by borrowing the way termite mounds breathe."},
    {"text": "Jacaranda wallpaper covers the walls of the new tower, a nod to the trees that turn Harare's streets purple every October."},
    {"photo": "pool.jpg", "text": "The pool came down from the thirteenth floor. It is now heated all year.",
     "sub": "Pool, spa and gym", "crop": 0.35},
    {"text": "If you are in Harare for business, I honestly do not know of a better place to stay.", "sub": "Valentine Eluwasi", "big": True},
    {"text": "Read the full review at mutapatimes.com",
     "sub": "In partnership with Hyatt Regency Harare The Meikles", "cta": True},
]


def masthead(d, y, x=72):
    d.rectangle([x, y, x + 56, y + 6], fill=ACCENT)
    d.text((x, y + 22), "The Mutapa Times", font=font("bold", 34), fill=INK)


def text_block(d, s, x, y, width, size):
    f = font("bold", size)
    lines = wrap_text(s["text"], f, width, d)
    lh = int(size * 1.28)
    for ln in lines:
        d.text((x, y), ln, font=f, fill=INK)
        y += lh
    if s.get("sub"):
        y += 26
        d.text((x, y), s["sub"], font=font("regular", 32), fill=MUTED)
        y += 44
    return y


def render(s, h):
    im = Image.new("RGB", (W, h), PAPER)
    d = ImageDraw.Draw(im)
    pad = 72
    if s.get("photo"):
        ph = int(h * 0.60)
        photo = Image.open(os.path.join(IMG, s["photo"])).convert("RGB")
        photo = ImageOps.fit(photo, (W, ph), Image.LANCZOS, centering=(0.5, s.get("crop", 0.5)))
        im.paste(photo, (0, 0))
        masthead(d, ph + 56)
        size = 58 if len(s["text"]) < 60 else 46
        text_block(d, s, pad, ph + 150, W - 2 * pad, size)
    else:
        masthead(d, 90)
        size = 84 if s.get("big") else (64 if s.get("cta") else 56)
        f = font("bold", size)
        lines = wrap_text(s["text"], f, W - 2 * pad, d)
        block = len(lines) * int(size * 1.28) + (70 if s.get("sub") else 0)
        text_block(d, s, pad, max(260, (h - block) // 2), W - 2 * pad, size)
    return im


def main():
    os.makedirs(OUT, exist_ok=True)
    for i, s in enumerate(SLIDES, 1):
        for kind, h in (("feed", 1350), ("story", 1920)):
            render(s, h).save(os.path.join(OUT, f"{kind}-{i:02d}.png"), optimize=True)
    print(f"Wrote {len(SLIDES) * 2} images to {os.path.relpath(OUT, ROOT)}")


if __name__ == "__main__":
    main()
