#!/usr/bin/env python3
"""Fill 404.html with the latest originals and a match list for the
broken address. Runs after build_static_pages.py."""
import html
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAGE = os.path.join(ROOT, "404.html")
INDEX = os.path.join(ROOT, "content", "articles", "index.json")
REDIRECTS = os.path.join(ROOT, "data", "article-redirects.json")
PICKS = 6

START, END = "<!-- nf:picks -->", "<!-- /nf:picks -->"
DSTART, DEND = "<!-- nf:data -->", "<!-- /nf:data -->"

MONTHS = ["January", "February", "March", "April", "May", "June", "July",
          "August", "September", "October", "November", "December"]


def nice_date(iso):
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})", iso or "")
    if not m:
        return ""
    return f"{int(m.group(3))} {MONTHS[int(m.group(2)) - 1]} {m.group(1)}"


def live_originals():
    with open(INDEX, encoding="utf-8") as f:
        items = json.load(f)
    out = []
    for a in items:
        if a.get("source_type") != "original" or a.get("draft") is True:
            continue
        slug = a.get("slug") or ""
        if not re.fullmatch(r"[\w.-]+", slug):
            continue
        if not os.path.exists(os.path.join(ROOT, "articles", slug + ".html")):
            continue
        out.append(a)
    out.sort(key=lambda a: a.get("date") or "", reverse=True)
    return out


def has_image(a):
    img = a.get("image") or ""
    return img.startswith("/") and os.path.exists(os.path.join(ROOT, img.lstrip("/")))


def card(a):
    url = f"/articles/{a['slug']}.html"
    title = html.escape(a.get("title") or "")
    cat = html.escape(a.get("category") or "")
    date = nice_date(a.get("date"))
    meta = " · ".join(x for x in (cat, date) if x)
    return (
        f'<a class="nf-card" href="{url}">'
        f'<span class="nf-card-img"><img src="{html.escape(a["image"])}" alt="" loading="lazy" decoding="async"></span>'
        f'<span class="nf-card-meta">{meta}</span>'
        f'<span class="nf-card-title">{title}</span></a>'
    )


def main():
    originals = live_originals()
    picks = [a for a in originals if has_image(a)][:PICKS]
    redirects = {}
    if os.path.exists(REDIRECTS):
        with open(REDIRECTS, encoding="utf-8") as f:
            redirects = json.load(f)
    data = {
        "a": [[a["slug"], a.get("title") or ""] for a in originals],
        "r": redirects,
    }
    with open(PAGE, encoding="utf-8") as f:
        page = f.read()
    block = START + "\n" + "\n".join(card(a) for a in picks) + "\n" + END
    page = re.sub(re.escape(START) + r".*?" + re.escape(END), lambda _: block, page, flags=re.S)
    blob = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    dblock = f'{DSTART}<script id="nf-data" type="application/json">{blob}</script>{DEND}'
    page = re.sub(re.escape(DSTART) + r".*?" + re.escape(DEND), lambda _: dblock, page, flags=re.S)
    with open(PAGE, "w", encoding="utf-8") as f:
        f.write(page)
    print(f"404: {len(picks)} picks, {len(originals)} originals for matching")


if __name__ == "__main__":
    main()
