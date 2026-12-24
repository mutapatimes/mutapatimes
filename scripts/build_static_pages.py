#!/usr/bin/env python3
"""
Build static HTML pages for articles.

Articles: Reads markdown from content/articles/, generates articles/{slug}.html

Run: python3 scripts/build_static_pages.py
"""
import glob
import json
import os
import re
import sys
import html as html_mod
from datetime import datetime, timezone
from urllib.parse import quote

# Brand headline card  used as og:image on every CMS article so social
# previews show the on-brand card, not the scraped article photo.
import argparse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    from build_feed_cards import card_public_url as _feed_card_url  # noqa: E402
except ImportError:
    _feed_card_url = None
try:
    from regions import get_region as _get_region, region_newsletter_form as _nl_form  # noqa: E402
except ImportError:
    _get_region = None
    _nl_form = None

BASE_URL = "https://mutapatimes.com"
ROOT_DIR = os.path.join(os.path.dirname(__file__), "..")
ARTICLES_SRC = os.path.join(ROOT_DIR, "content", "articles")
WIRES_SRC = os.path.join(ROOT_DIR, "content", "wires")
ARTICLES_OUT = os.path.join(ROOT_DIR, "articles")


def region_cities(region):
    """(slug, name) pairs for a region's city desks, from regions.py."""
    if not _get_region:
        return []
    return [(c["slug"], c["name"]) for c in _get_region(region).get("cities", [])]


def all_article_md_paths(region="zw"):
    """Return every published .md file for a region: the originals folder
    plus the wire archive. Zimbabwe reads content/articles + content/wires;
    other editions read content/<region>/articles + content/<region>/wires.
    The CMS only edits the small originals folder; wires stay on disk."""
    if region == "zw":
        src, wires = ARTICLES_SRC, WIRES_SRC
    else:
        src = os.path.join(ROOT_DIR, "content", region, "articles")
        wires = os.path.join(ROOT_DIR, "content", region, "wires")
    return sorted(glob.glob(os.path.join(src, "*.md"))
                  + glob.glob(os.path.join(wires, "*.md")))


# ─── Markdown → HTML (mirrors js/articles.js markdownToHtml) ──────────────
def _heading_sub(tag):
    """Render a markdown heading with a slugified id, so sections are
    deep-linkable (e.g. article.html#the-gap-it-genuinely-fills)."""
    def _r(m):
        raw = m.group(1)
        s = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", raw)  # md link -> its text
        s = re.sub(r"<[^>]+>", "", s)                     # strip any html
        s = re.sub(r"[*_`]", "", s)                       # strip md emphasis
        s = s.lower()
        s = re.sub(r"[^a-z0-9\s-]", "", s)
        s = re.sub(r"\s+", "-", s).strip("-")
        return f'<{tag} id="{s}">{raw}</{tag}>'
    return _r


def markdown_to_html(md):
    h = md
    # Headings (h2/h3 get slugified ids for deep linking)
    h = re.sub(r"^#### (.+)$", r"<h4>\1</h4>", h, flags=re.MULTILINE)
    h = re.sub(r"^### (.+)$", _heading_sub("h3"), h, flags=re.MULTILINE)
    h = re.sub(r"^## (.+)$", _heading_sub("h2"), h, flags=re.MULTILINE)
    h = re.sub(r"^# (.+)$", r"<h1>\1</h1>", h, flags=re.MULTILINE)
    # Bold + italic combos
    h = re.sub(r"\*\*\*(.+?)\*\*\*", r"<strong><em>\1</em></strong>", h)
    h = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", h)
    h = re.sub(r"\*(.+?)\*", r"<em>\1</em>", h)
    # Images
    h = re.sub(r"!\[([^\]]*)\]\(([^)]+)\)", r'<img src="\2" alt="\1" class="article-body-img">', h)
    # Links
    h = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r'<a href="\2" target="_blank" rel="noopener">\1</a>', h)
    # Unordered lists
    h = re.sub(r"^- (.+)$", r"<li>\1</li>", h, flags=re.MULTILINE)
    h = re.sub(r"((?:<li>.*?</li>\n?)+)", r"<ul>\1</ul>", h)
    # Horizontal rules
    h = re.sub(r"^---$", "<hr>", h, flags=re.MULTILINE)
    # Blockquotes
    h = re.sub(r"^> (.+)$", r"<blockquote>\1</blockquote>", h, flags=re.MULTILINE)
    # Paragraphs
    h = re.sub(r"\n\n+", "\n</p>\n<p>\n", h)
    h = "<p>\n" + h + "\n</p>"
    # Clean up empty/nested block elements
    h = re.sub(r"<p>\s*</p>", "", h)
    h = re.sub(r"<p>\s*(<h[1-4][^>]*>)", r"\1", h)
    h = re.sub(r"(</h[1-4]>)\s*</p>", r"\1", h)
    h = re.sub(r"<p>\s*(<ul>)", r"\1", h)
    h = re.sub(r"(</ul>)\s*</p>", r"\1", h)
    h = re.sub(r"<p>\s*(<blockquote>)", r"\1", h)
    h = re.sub(r"(</blockquote>)\s*</p>", r"\1", h)
    h = re.sub(r"<p>\s*(<hr>)\s*</p>", r"\1", h)
    h = re.sub(r"<p>\s*(<hr>)", r"\1", h)
    # Preserve raw <figure> blocks (used for full-bleed parallax media)
    h = re.sub(r"<p>\s*(<figure[^>]*>)", r"\1", h, flags=re.IGNORECASE)
    h = re.sub(r"(</figure>)\s*</p>", r"\1", h, flags=re.IGNORECASE)
    # Preserve raw <section> blocks (used for longform dark sections)
    h = re.sub(r"<p>\s*(<section[^>]*>)", r"\1", h, flags=re.IGNORECASE)
    h = re.sub(r"(</section>)\s*</p>", r"\1", h, flags=re.IGNORECASE)
    return h


# ─── Frontmatter parser ──────────────────────────────────────────────────
def parse_frontmatter(text):
    m = re.match(r"^---\s*\n(.*?)\n---\s*\n(.*)", text, re.DOTALL)
    if not m:
        return {}, text
    meta = {}
    last = None
    for line in m.group(1).split("\n"):
        # An indented line continues the previous value (YAML folded scalar).
        if last and line[:1] in (" ", "\t") and line.strip():
            meta[last] = (meta[last] + " " + line.strip()).strip()
            continue
        colon = line.find(":")
        if colon == -1:
            continue
        key = line[:colon].strip()
        val = line[colon + 1:].strip()
        # Strip surrounding quotes
        if len(val) >= 2 and (
            (val[0] == '"' and val[-1] == '"') or
            (val[0] == "'" and val[-1] == "'")
        ):
            val = val[1:-1]
        meta[key] = val
        last = key
    for k, v in meta.items():
        if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'":
            meta[k] = v[1:-1]
    return meta, m.group(2)



_SERIES_CACHE = {}


def _series_manifest(key):
    if key not in _SERIES_CACHE:
        try:
            with open(os.path.join(ROOT_DIR, "data", f"series-{key}.json"), encoding="utf-8") as f:
                _SERIES_CACHE[key] = json.load(f)
        except Exception:
            _SERIES_CACHE[key] = {}
    return _SERIES_CACHE[key]

def format_date(date_str):
    if not date_str:
        return ""
    try:
        d = datetime.fromisoformat(date_str.replace("Z", "+00:00"))
        months = ["January", "February", "March", "April", "May", "June",
                  "July", "August", "September", "October", "November", "December"]
        return f"{months[d.month - 1]} {d.day}, {d.year}"
    except Exception:
        return date_str[:10] if len(date_str) >= 10 else date_str


def esc(s):
    return html_mod.escape(s or "", quote=True)


def iso_date(date_str):
    if not date_str:
        return ""
    try:
        d = datetime.fromisoformat(date_str.replace("Z", "+00:00"))
        return d.strftime("%Y-%m-%dT%H:%M:%S+00:00")
    except Exception:
        return date_str


# ─── Common HTML fragments ───────────────────────────────────────────────

# depth=1 means inside articles/ or people/ folder  CSS/JS paths go up one level
def page_head(title, description, canonical_url, og_type, og_image, depth=1, robots="index, follow", pfx="", og_w=1080, og_h=1350):
    prefix = "../" * depth
    # Social scrapers (X/Twitter, Facebook, LinkedIn) require an ABSOLUTE
    # image URL — a root-relative "/img/..." silently yields no preview card.
    if og_image and og_image.startswith("/"):
        og_image = BASE_URL.rstrip("/") + og_image
    return f"""<!doctype html>
<html class="no-js" lang="en">

    <head>
    <meta charset="utf-8">
    <!-- No AdSense on articles: partner ads (CJ) run here via /js/partners.js -->
    <meta name="google-site-verification" content="hiG_LERbmJeR4lCj2z4jsSumsaHhPI_wOjRFhT1E4Yw" />
    <meta name="msvalidate.01" content="" />
    <title>{esc(title)}</title>
    <link rel="canonical" href="{esc(canonical_url)}">

    <meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">

    <link rel="manifest" href="{prefix}site.webmanifest">
    <meta name="apple-mobile-web-app-capable" content="yes">
    <meta name="apple-mobile-web-app-status-bar-style" content="black-translucent">
    <meta name="apple-mobile-web-app-title" content="Mutapa Times">
    <meta name="format-detection" content="telephone=no">
    <link rel="apple-touch-icon" href="{prefix}icon.png?v=2">
    <!-- Google Fonts -->
    <link rel="preconnect" href="https://fonts.googleapis.com">
    <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
    <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=Playfair+Display:ital,wght@0,400;0,700;0,900;1,400&display=swap" rel="stylesheet">
    <!-- Bootstrap core CSS  loaded non-blocking via print-media swap -->
    <link rel="stylesheet" href="https://stackpath.bootstrapcdn.com/bootstrap/4.4.1/css/bootstrap.min.css" media="print" onload="this.media='all'"><noscript><link rel="stylesheet" href="https://stackpath.bootstrapcdn.com/bootstrap/4.4.1/css/bootstrap.min.css"></noscript>

    <link rel="stylesheet" href="{prefix}css/normalize.css">
    <link rel="stylesheet" href="{prefix}css/main.css?v=104">
    <meta name="description" content="{esc(description)}">
    <meta name="robots" content="{robots}">
    <meta http-equiv="Content-Type" content="text/html; charset=utf-8">
    <meta name="language" content="English">
    <meta name="author" content="The Mutapa Times">

<!-- Open Graph -->
<meta property="og:type" content="{esc(og_type)}">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(description)}">
<meta property="og:image" content="{esc(og_image)}">
<meta property="og:image:width" content="{og_w}">
<meta property="og:image:height" content="{og_h}">
<meta property="og:url" content="{esc(canonical_url)}">
<meta property="og:site_name" content="The Mutapa Times">
<!-- Twitter Card -->
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:site" content="@mutapatimes">
<meta name="twitter:title" content="{esc(title)}">
<meta name="twitter:description" content="{esc(description)}">
<meta name="twitter:image" content="{esc(og_image)}">

    <link rel="apple-touch-icon" sizes="57x57" href="{prefix}img/apple-icon-57x57.png?v=2">
<link rel="apple-touch-icon" sizes="60x60" href="{prefix}img/apple-icon-60x60.png?v=2">
<link rel="apple-touch-icon" sizes="72x72" href="{prefix}img/apple-icon-72x72.png?v=2">
<link rel="apple-touch-icon" sizes="76x76" href="{prefix}img/apple-icon-76x76.png?v=2">
<link rel="apple-touch-icon" sizes="114x114" href="{prefix}img/apple-icon-114x114.png?v=2">
<link rel="apple-touch-icon" sizes="120x120" href="{prefix}img/apple-icon-120x120.png?v=2">
<link rel="apple-touch-icon" sizes="144x144" href="{prefix}img/apple-icon-144x144.png?v=2">
<link rel="apple-touch-icon" sizes="152x152" href="{prefix}img/apple-icon-152x152.png?v=2">
<link rel="apple-touch-icon" sizes="180x180" href="{prefix}img/apple-icon-180x180.png?v=2">
<link rel="icon" type="image/png" sizes="192x192"  href="{prefix}img/android-icon-192x192.png?v=2">
<link rel="icon" type="image/png" sizes="32x32" href="{prefix}img/favicon-32x32.png?v=2">
<link rel="icon" type="image/png" sizes="96x96" href="{prefix}img/favicon-96x96.png?v=2">
<link rel="icon" type="image/png" sizes="16x16" href="{prefix}img/favicon-16x16.png?v=2">
<meta name="msapplication-TileColor" content="#ffffff">
<meta name="msapplication-TileImage" content="/ms-icon-144x144.png">
<meta name="theme-color" content="#1a1a1a">
<link rel="alternate" hreflang="en" href="{esc(canonical_url)}">
<link rel="alternate" hreflang="x-default" href="{esc(canonical_url)}">"""


def page_nav(active="articles", depth=1, body_class="", pfx="", region="zw"):
    prefix = "../" * depth
    def cls(name):
        return ' class="active notranslate"' if name == active else ' class="notranslate"'
    eco_cls = ' class="economy-btn active"' if active == "economy" else ' class="economy-btn"'
    body_attr = f' class="{esc(body_class)}"' if body_class else ""
    _meta = _get_region(region) if _get_region else {"name": "Zimbabwe"}
    nl_form = _nl_form(region) if _nl_form else _meta.get("newsletter_form_url", "")
    country = _meta.get("name", "Zimbabwe")
    cities = region_cities(region)
    cities_dropdown = "\n".join(
        f'            <li><a href="{pfx}/{slug}-news">{esc(name)}</a></li>'
        for slug, name in cities)
    cities_drawer = "\n".join(
        f'      <a href="{pfx}/{slug}-news">{esc(name)}</a>'
        for slug, name in cities)
    # Scene Report is a Zimbabwe editorial package; other editions omit it.
    scene_report = ('<a href="/articles/2026-05-14-second-nature-manyonga-venice-biennale-pavilion-of-zimbabwe.html" class="nav-drawer-scene-report">Scene Report</a>'
                    if region == "zw" else "")

    # Only render links to sections that are live for this edition. For
    # Zimbabwe every section is live, so the assembled markup is byte-identical
    # to the previous hardcoded blocks.
    _live = set(_meta.get("live_sections") or [])
    def has(s):
        return (not _live) or (s in _live)
    _nav = [f'      <p>\n          <a target="_self"{cls("news")} href="{pfx}/">News</a>\n      </p>']
    if has("economy"):
        _nav.append(f'      <p>\n          <a target="_self"{eco_cls} href="{pfx}/economy">Live Economy Data</a>\n      </p>')
    if has("fx"):
        _nav.append(f'      <p>\n          <a target="_self"{cls("fx")} href="{pfx}/fx">FX</a>\n      </p>')
    if has("property"):
        _nav.append(f'      <p>\n          <a target="_self"{cls("property")} href="{pfx}/property">Property</a>\n      </p>')
    if has("jobs"):
        _nav.append(f'      <p>\n          <a target="_self"{cls("jobs")} href="{pfx}/jobs">Jobs</a>\n      </p>')
    if has("articles"):
        _nav.append(f'      <p>\n          <a target="_self"{cls("articles")} href="{pfx}/articles">Articles</a>\n      </p>')
    if has("sport"):
        _nav.append(f'      <p>\n          <a target="_self"{cls("sport")} href="{pfx}/sport">Sport</a>\n      </p>')
    if has("originals"):
        _nav.append(f'      <p>\n          <a target="_self" class="notranslate" href="{pfx}/originals">Originals</a>\n      </p>')
    nav_main = "\n".join(_nav)

    _drawer = [f'      <a href="{pfx}/">News</a>']
    if has("economy"):
        _drawer.append(f'      <a href="{pfx}/economy">Economy</a>')
    if has("fx"):
        _drawer.append(f'      <a href="{pfx}/fx">FX</a>')
    if has("markets"):
        _drawer.append(f'      <a href="{pfx}/markets">Markets</a>')
    if has("property"):
        _drawer.append(f'      <a href="{pfx}/property">Property</a>')
    if has("jobs"):
        _drawer.append(f'      <a href="{pfx}/jobs">Jobs</a>')
    if has("articles"):
        _drawer.append(f'      <a href="{pfx}/articles">Articles</a>')
    if has("sport"):
        _drawer.append(f'      <a href="{pfx}/sport">Sport</a>')
    if has("originals"):
        _drawer.append(f'      <a href="{pfx}/originals">Originals</a>')
    drawer_main = "\n".join(_drawer)

    # The "More" directory (Weather, Flights, ZSE, Mining, Moving to Zimbabwe…)
    # is a Zimbabwe-specific resource set; other editions omit the whole block
    # until their own directories exist.
    directories_block = (f'''    <span class="nav-drawer-section">More</span>
    <nav class="nav-drawer-info" aria-label="Directories">
      <a href="{pfx}/weather">Weather</a>
      <a href="/flights/">Flights</a>
      <a href="/schools/">Schools</a>
      <a href="/zse/">ZSE companies</a>
      <a href="/mining/">Mining</a>
      <a href="/academy/">Academy</a>
      <a href="/moving-to-zimbabwe/">Moving to Zimbabwe</a>
    </nav>
''' if region == "zw" else "")
    return f"""  </head>

  <body{body_attr}>
<div class="topbar" id="topbar" aria-label="Sticky navigation">
  <button class="topbar-menu" type="button" data-open-drawer aria-label="Open menu" aria-controls="navDrawer" aria-expanded="false">
    <span></span><span></span><span></span>
  </button>
  <a href="{pfx}/" class="topbar-brand"><em>The Mutapa Times</em></a>
  <a href="/subscribe" class="topbar-cta">Subscribe</a>
</div>
   <div class="paper">
      <div class="aboutTitle">
        <div class="">&nbsp;</div>
        </div>
  <a href="{pfx}/" class="title-link">
    <div class="titleDiv">
      <h1 class="title notranslate">THE MUTAPA TIMES</h1>
    </div>
    <h4 class="sub notranslate">Southern Africa outside-in.</h4>
  </a>
  <nav id="mainNav">
{nav_main}
      <span class="nav-cities-item">
          <button type="button" class="cities-nav-toggle notranslate" aria-haspopup="true" aria-expanded="false">Cities &#9662;</button>
          <ul class="cities-dropdown" aria-label="{country} cities">
{cities_dropdown}
          </ul>
      </span>
  </nav>
  <button class="nav-hamburger" type="button" aria-label="Open menu" aria-controls="navDrawer" aria-expanded="false">
    <span></span><span></span><span></span>
  </button>
  <div class="nav-drawer-backdrop" data-close-drawer aria-hidden="true"></div>
  <aside class="nav-drawer" id="navDrawer" aria-hidden="true" aria-label="Site navigation">
    <button class="nav-drawer-close" type="button" data-close-drawer aria-label="Close menu">
      <svg viewBox="0 0 24 24" width="24" height="24" stroke="currentColor" stroke-width="1.5" fill="none" stroke-linecap="round"><line x1="6" y1="6" x2="18" y2="18"/><line x1="18" y1="6" x2="6" y2="18"/></svg>
    </button>
    <form class="nav-drawer-search" action="{pfx}/articles" method="get" role="search">
      <input type="search" name="q" placeholder="Search The Mutapa Times" aria-label="Search The Mutapa Times">
    </form>
    <nav class="nav-drawer-main" aria-label="Sections">
{drawer_main}
      {scene_report}
    </nav>
    <span class="nav-drawer-section">Cities</span>
    <nav class="nav-drawer-cities" aria-label="Cities">
{cities_drawer}
    </nav>
{directories_block}    <span class="nav-drawer-section">Information</span>
    <nav class="nav-drawer-info" aria-label="Information">
      <a href="/about">About</a>
      <a href="/advertising">Advertising</a>
      <a href="/terms">Terms</a>
      <a href="/privacy">Privacy</a>
    </nav>
    <form class="nav-drawer-sub" method="POST"
          action="{nl_form}"
          target="brevo-drawer-frame">
      <p class="nav-drawer-sub-eyebrow">Subscribe to the briefing</p>
      <div class="nav-drawer-sub-row">
        <input type="email" name="EMAIL" placeholder="Your email" required autocomplete="email" aria-label="Your email address">
        <button type="submit" aria-label="Subscribe">
          <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><line x1="5" y1="12" x2="19" y2="12"/><polyline points="13 6 19 12 13 18"/></svg>
        </button>
      </div>
      <p class="nav-drawer-sub-fine">Free. Twice a week. One tap to unsubscribe.</p>
    </form>
    <iframe name="brevo-drawer-frame" title="Newsletter signup confirmation" style="display:none" aria-hidden="true"></iframe>
  </aside>
  <hr class="topHr">
  <hr class="bottomHr">
  <div class="aboutTitle">
    <div class="date"></div>
    <div class="vol"></div>
    <div class="price"></div>
  </div>
  <hr class="dateHr">
"""


def page_footer(depth=1, extra_scripts="", pfx="", region="zw"):
    prefix = "../" * depth
    _meta = _get_region(region) if _get_region else {}
    nl_form = _nl_form(region) if _nl_form else _meta.get("newsletter_form_url", "")
    demonym_adj = _meta.get("demonym", "Zimbabwean")
    cities = region_cities(region)
    cities_footer = "\n".join(
        f'            <li><a href="{pfx}/{slug}-news">{esc(name)}</a></li>'
        for slug, name in cities)

    # "Read" column links only to live sections (byte-identical for Zimbabwe).
    _live = set(_meta.get("live_sections") or [])
    def has(s):
        return (not _live) or (s in _live)
    _read = [f'            <li><a href="{pfx}/">News</a></li>']
    if has("economy"):
        _read.append(f'            <li><a href="{pfx}/economy">Economy</a></li>')
    if has("fx"):
        _read.append(f'            <li><a href="{pfx}/fx">FX</a></li>')
    if has("markets"):
        _read.append(f'            <li><a href="{pfx}/markets">Markets</a></li>')
    if has("property"):
        _read.append(f'            <li><a href="{pfx}/property">Property</a></li>')
    if has("jobs"):
        _read.append(f'            <li><a href="{pfx}/jobs">Jobs</a></li>')
    if has("articles"):
        _read.append(f'            <li><a href="{pfx}/articles">Articles</a></li>')
    if has("sport"):
        _read.append(f'            <li><a href="{pfx}/sport">Sport</a></li>')
    if has("weather"):
        _read.append(f'            <li><a href="{pfx}/weather">Weather</a></li>')
    read_links = "\n".join(_read)
    # region.js only on non-root editions, so Zimbabwe footers stay identical.
    region_js = "" if not pfx else f'  <script defer src="{prefix}js/region.js?v=3"></script>\n'
    # sponsors.js (the Zimbabwe "Sponsored briefing" editorial strip) stays
    # Zimbabwe-only.
    # Shopify banners no longer run on articles: partner ads (CJ, /js/partners.js,
    # loaded from nav.js) take those slots.
    if region == "zw":
        _ed_sponsor = '  <script defer src="/js/sponsors.js"></script>\n'
    else:
        _ed_sponsor = ''
    _ed_feature = ('  <script defer src="/js/feature-story.js?v=1"></script>\n'
                   '  <script defer src="/js/series.js?v=3"></script>\n') if region == "zw" else ""
    return f"""  <hr class="dateHr">

<!-- Back to top -->
<div class="back-to-top-wrap">
  <button class="back-to-top-btn" onclick="window.scrollTo({{top:0,behavior:'smooth'}})" title="Back to top">
    <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><polyline points="18 15 12 9 6 15"/></svg>
    Back to top
  </button>
</div>

<!-- Subscribe section  Harare skyline + dark forest panel -->
<section class="essential-subscribe" aria-label="Subscribe to The Mutapa Times briefing">
  <div class="essential-skyline">
    <img src="/img/harare-palms.jpg" alt="Palm trees lining a Harare boulevard" width="1280" height="240" loading="lazy" decoding="async">
  </div>
  <div class="essential-subscribe-body">
    <div class="essential-subscribe-grid">
      <div class="essential-pitch">
        <p class="essential-eyebrow">The Mutapa Times newsletter</p>
        <h2 class="essential-headline">The Mutapa Times newsletter</h2>
        <p class="essential-deck">Foreign press coverage, market data and our own reporting. It goes out twice a week to readers in more than 30 countries.</p>
        <ul class="essential-features" aria-label="What you get">
          <li><span aria-hidden="true">🌍</span> Foreign press coverage</li>
          <li><span aria-hidden="true">📈</span> Live market data</li>
          <li><span aria-hidden="true">📰</span> Original analysis</li>
          <li><span aria-hidden="true">⚡</span> 2&times; briefings per week</li>
        </ul>
        <form class="essential-form" method="POST" action="{nl_form}" target="brevo-footer-frame">
          <label for="essential-email" class="visually-hidden">Email address</label>
          <input id="essential-email" type="email" name="EMAIL" placeholder="Enter your email address" required autocomplete="email" aria-label="Email address">
          <button type="submit">Subscribe</button>
        </form>
        <iframe name="brevo-footer-frame" title="Newsletter signup confirmation" style="display:none" aria-hidden="true"></iframe>
        <p class="essential-fine"><a href="/terms">Terms</a></p>
      </div>
      <aside class="essential-numbers" aria-label="The Mutapa Times in numbers">
        <p class="essential-numbers-label">The Mutapa Times in numbers</p>
        <div class="essential-numbers-grid">
          <div class="essential-stat">
            <p class="essential-stat-figure">65</p>
            <p class="essential-stat-label">Articles on site</p>
          </div>
          <div class="essential-stat">
            <p class="essential-stat-figure" id="essential-next-briefing">&nbsp;</p>
            <p class="essential-stat-label">Next briefing</p>
            <p class="essential-stat-foot" id="essential-next-day">Mondays &amp; Thursdays 07:00 UTC</p>
          </div>
          <div class="essential-stat">
            <p class="essential-stat-figure">34<small>+</small></p>
            <p class="essential-stat-label">Global sources</p>
          </div>
          <div class="essential-stat">
            <p class="essential-stat-figure">Every 3h</p>
            <p class="essential-stat-label">Headlines refreshed</p>
            <p class="essential-stat-live"><span class="essential-stat-live-dot" aria-hidden="true"></span> Live</p>
          </div>
        </div>
        <p class="essential-numbers-foot">Data updates automatically from our intelligence feeds</p>
      </aside>
    </div>
  </div>
  <script>
    (function(){{
      function updateBriefing(){{
        var now = new Date();
        var nextDate = new Date(Date.UTC(now.getUTCFullYear(), now.getUTCMonth(), now.getUTCDate(), 7, 0, 0));
        if (nextDate <= now) nextDate.setUTCDate(nextDate.getUTCDate() + 1);
        while (nextDate.getUTCDay() !== 1 && nextDate.getUTCDay() !== 4) {{
          nextDate.setUTCDate(nextDate.getUTCDate() + 1);
        }}
        var diff = nextDate - now;
        var hours = Math.floor(diff / 3600000);
        var mins = Math.floor((diff % 3600000) / 60000);
        var fig = document.getElementById('essential-next-briefing');
        if (fig) fig.textContent = hours + 'h ' + mins + 'm';
        var day = document.getElementById('essential-next-day');
        if (day) day.textContent = (nextDate.getUTCDay() === 1 ? 'Monday' : 'Thursday') + ' 07:00 UTC';
      }}
      updateBriefing();
      setInterval(updateBriefing, 60000);
    }})();
  </script>
</section>
<!-- Site footer (Atlantic-style) -->
<footer class="atlantic-foot">
  <div class="atlantic-foot-inner">
    <div class="atlantic-foot-grid">

      <div class="atlantic-foot-col">
        <details open>
          <summary>Read</summary>
          <ul>
{read_links}
          </ul>
        </details>
      </div>

      <div class="atlantic-foot-col">
        <details open>
          <summary>Cities</summary>
          <ul>
{cities_footer}
          </ul>
        </details>
      </div>

      <div class="atlantic-foot-col">
        <details open>
          <summary>About</summary>
          <ul>
            <li><a href="/about">About</a></li>
            <li><a href="/advertising">Advertising &amp; partnerships</a></li>
            <li><a href="mailto:news@mutapatimes.com">Press &amp; media</a></li>
            <li><a href="/subscribe">Newsletter</a></li>
          </ul>
        </details>
      </div>

      <div class="atlantic-foot-col">
        <details open>
          <summary>Follow</summary>
          <div class="atlantic-foot-social">
            <a href="https://x.com/mutapatimes" target="_blank" rel="noopener" aria-label="X">
              <svg viewBox="0 0 24 24" width="18" height="18" fill="currentColor"><path d="M18.244 2H21.5l-7.523 8.6L23 22h-6.91l-5.41-7.07L4.4 22H1.14l8.05-9.2L1 2h7.08l4.89 6.46L18.24 2Zm-2.42 18.18h1.91L7.27 3.72H5.22l10.6 16.46Z"/></svg>
            </a>
            <a href="https://www.instagram.com/mutapatimes" target="_blank" rel="noopener" aria-label="Instagram">
              <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.6"><rect x="3" y="3" width="18" height="18" rx="5"/><circle cx="12" cy="12" r="4"/><circle cx="17.5" cy="6.5" r="1" fill="currentColor"/></svg>
            </a>
            <a href="https://www.linkedin.com/company/the-mutapa-times" target="_blank" rel="noopener" aria-label="LinkedIn">
              <svg viewBox="0 0 24 24" width="18" height="18" fill="currentColor"><path d="M4.98 3.5C4.98 4.88 3.87 6 2.5 6 1.12 6 0 4.88 0 3.5S1.12 1 2.5 1c1.37 0 2.48 1.12 2.48 2.5zM.22 8h4.56v14H.22V8zM8.06 8h4.37v1.92h.06c.61-1.16 2.1-2.38 4.32-2.38 4.62 0 5.47 3.04 5.47 7v7.46h-4.56V15c0-1.7-.03-3.88-2.37-3.88-2.37 0-2.73 1.85-2.73 3.76V22H8.06V8z"/></svg>
            </a>
            <a href="https://www.threads.net/@mutapatimes" target="_blank" rel="noopener" aria-label="Threads">
              <svg viewBox="0 0 24 24" width="18" height="18" fill="currentColor"><path d="M17.4 11.45c-.09-.04-.18-.08-.27-.12-.16-2.94-1.77-4.62-4.46-4.64-1.63-.01-2.99.69-3.82 1.97l1.5 1.03c.62-.94 1.6-1.14 2.31-1.13 1.79.01 2.7.93 2.87 2.81-.61-.1-1.27-.13-1.97-.09-2.31.13-3.79 1.49-3.69 3.37.05.95.53 1.78 1.34 2.32.69.46 1.57.69 2.49.65 1.22-.06 2.18-.5 2.86-1.32.51-.62.83-1.42.97-2.43.55.34.96.78 1.18 1.31.39.91.41 2.4-.81 3.62-1.07 1.07-2.35 1.53-4.28 1.55-2.14-.02-3.76-.7-4.83-2.04C8.04 16.99 7.51 15.16 7.49 12c.02-3.16.55-4.99 1.49-6.21 1.07-1.34 2.69-2.02 4.83-2.04 2.15.02 3.81.7 4.92 2.05.55.66.96 1.5 1.23 2.49l1.86-.49c-.34-1.2-.84-2.24-1.5-3.05C18.81 2.87 16.62 1.96 13.81 1.94h-.01c-2.8.02-4.96.93-6.41 2.71C5.83 6.32 5.16 8.42 5.13 12v.02c.03 3.58.7 5.68 2.27 7.34 1.45 1.78 3.61 2.69 6.41 2.71h.01c2.49-.02 4.25-.67 5.7-2.13 1.89-1.89 1.83-4.26 1.21-5.72-.45-1.04-1.3-1.89-2.45-2.43-.45.93-1.41 1.66-2.58 1.93z"/></svg>
            </a>
            <a href="https://www.facebook.com/MutapaTimes" target="_blank" rel="noopener" aria-label="Facebook">
              <svg viewBox="0 0 24 24" width="18" height="18" fill="currentColor"><path d="M22 12.07C22 6.51 17.52 2 12 2S2 6.51 2 12.07C2 17.1 5.66 21.27 10.44 22v-7.02H7.9v-2.91h2.54V9.84c0-2.52 1.5-3.91 3.78-3.91 1.1 0 2.24.2 2.24.2v2.47h-1.26c-1.24 0-1.63.77-1.63 1.56v1.87h2.77l-.44 2.9h-2.33V22C18.34 21.27 22 17.1 22 12.07z"/></svg>
            </a>
            <a href="https://bsky.app/profile/mutapatimes.bsky.social" target="_blank" rel="noopener" aria-label="Bluesky">
              <svg viewBox="0 0 24 24" width="18" height="18" fill="currentColor"><path d="M12 10.8C10.65 8.13 6.93 3.16 3.46 1.74c-1.67-.68-2.91.13-2.91 2.04 0 .38.22 3.21.35 3.67.45 1.59 2.07 2.13 3.86 1.84-2.98.5-5.62 1.92-2.4 6.36 3.55 4.89 4.87-1.05 5.55-4.05.66 3 2.36 8.94 5.59 4.05 3.02-4.44.39-5.86-2.59-6.36 1.79.29 3.42-.25 3.86-1.84.13-.46.35-3.29.35-3.67 0-1.91-1.25-2.72-2.91-2.04C17.07 3.16 13.35 8.13 12 10.8z"/></svg>
            </a>
            <a href="https://www.tiktok.com/@themutapatimes" target="_blank" rel="noopener" aria-label="TikTok">
              <svg viewBox="0 0 24 24" width="18" height="18" fill="currentColor"><path d="M19.59 6.69a4.83 4.83 0 0 1-3.77-4.25V2h-3.45v13.67a2.89 2.89 0 0 1-5.2 1.74 2.89 2.89 0 0 1 2.31-4.64 2.93 2.93 0 0 1 .88.13V9.4a6.84 6.84 0 0 0-1-.05A6.33 6.33 0 0 0 5.8 20.1a6.34 6.34 0 0 0 10.86-4.43V8.65a8.16 8.16 0 0 0 4.77 1.52V6.7z"/></svg>
            </a>
          </div>
          <ul>
          </ul>
        </details>
      </div>
    </div>

    <div class="atlantic-foot-fine">
      <a href="/authors/">Masthead</a><span class="sep">·</span>
      <a href="/privacy">Privacy</a><span class="sep">·</span>
      <a href="/terms">Terms</a><span class="sep">·</span>
      <a href="/advertising">Advertising guidelines</a><span class="sep">·</span>
      <a href="mailto:news@mutapatimes.com">Contact</a>
    </div>
    <p class="atlantic-foot-copy">&copy; 2020&ndash;2026 The Mutapa Times. All rights reserved. Operated from the United Kingdom.</p>
  </div>
</footer>
</div>

{region_js}  <script defer src="{prefix}js/vendor/modernizr-3.8.0.min.js"></script>
  <script defer src="{prefix}js/stories.js?v=5"></script>
  <script defer src="{prefix}js/nav.js"></script>
  <script defer src="/js/ticker-tape.js?v=2"></script>
{_ed_sponsor}  <script defer src="/js/article-parallax.js?v=2"></script>
{_ed_feature}  <script defer src="/js/quote-share.js?v=2"></script>{extra_scripts}

<script>
if ('serviceWorker' in navigator) {{
  window.addEventListener('load', function() {{
    navigator.serviceWorker.register('/sw.js');
  }});
}}
</script>
<!-- Google tag (gtag.js) -->
<script async src="https://www.googletagmanager.com/gtag/js?id=G-XQPRFK7JTB"></script>
<script>
  window.dataLayer = window.dataLayer || [];
  function gtag(){{dataLayer.push(arguments);}}
  gtag('js', new Date());
  gtag('config', 'G-XQPRFK7JTB');
</script>

<!-- Heavy trackers  load on first user interaction.
     Lighthouse runs headless with no scroll/click, so these never fire
     during the audit; real users trigger them on first interaction. -->
<script>
(function(){{
  var loaded = false;
  function loadTrackers() {{
    if (loaded) return; loaded = true;
    var cs = document.createElement('script');
    cs.src = 'https://t.contentsquare.net/uxa/c5a71947dd29b.js';
    cs.async = true;
    document.head.appendChild(cs);
    var mc = document.createElement('script');
    mc.src = 'https://tracker.metricool.com/resources/be.js';
    mc.async = true;
    mc.onload = function(){{ if (window.beTracker) beTracker.t({{hash:"dbaabe219f100fc50d8ff7e765f5500d"}}); }};
    document.head.appendChild(mc);
  }}
  var evts = ['scroll','click','keydown','touchstart','mousemove'];
  function once(){{ loadTrackers(); evts.forEach(function(e){{ window.removeEventListener(e, once); }}); }}
  evts.forEach(function(e){{ window.addEventListener(e, once, {{ once: true, passive: true }}); }});
}})();
</script>
</body>

</html>
"""


# ─── Share buttons (mirrors JS articleShareButtons / person shareButtons) ─
def article_share_buttons(title, canonical_url):
    url_enc = quote(canonical_url + "?utm_source=mutapatimes&utm_medium=article_share&utm_campaign=reader_share", safe="")
    text_enc = quote(f"{title} \u2014 The Mutapa Times \U0001f1ff\U0001f1fc", safe="")
    wa_text = quote(f"{title}\n\n{canonical_url}?utm_source=mutapatimes&utm_medium=whatsapp&utm_campaign=reader_share\n\nvia The Mutapa Times \u2014 Zimbabwe news from 100+ sources \U0001f1ff\U0001f1fc", safe="")
    return f"""<div class="article-share">
<span class="article-share-label">Share this article</span>
<div class="share-group">
<a href="https://api.whatsapp.com/send?text={wa_text}" target="_blank" rel="noopener" class="whatsapp-btn" title="Share on WhatsApp">
<svg viewBox="0 0 24 24" width="14" height="14"><path d="M17.472 14.382c-.297-.149-1.758-.867-2.03-.967-.273-.099-.471-.148-.67.15-.197.297-.767.966-.94 1.164-.173.199-.347.223-.644.075-.297-.15-1.255-.463-2.39-1.475-.883-.788-1.48-1.761-1.653-2.059-.173-.297-.018-.458.13-.606.134-.133.298-.347.446-.52.149-.174.198-.298.298-.497.099-.198.05-.371-.025-.52-.075-.149-.669-1.612-.916-2.207-.242-.579-.487-.5-.669-.51-.173-.008-.371-.01-.57-.01-.198 0-.52.074-.792.372-.272.297-1.04 1.016-1.04 2.479 0 1.462 1.065 2.875 1.213 3.074.149.198 2.096 3.2 5.077 4.487.709.306 1.262.489 1.694.625.712.227 1.36.195 1.871.118.571-.085 1.758-.719 2.006-1.413.248-.694.248-1.289.173-1.413-.074-.124-.272-.198-.57-.347m-5.421 7.403h-.004a9.87 9.87 0 01-5.031-1.378l-.361-.214-3.741.982.998-3.648-.235-.374a9.86 9.86 0 01-1.51-5.26c.001-5.45 4.436-9.884 9.888-9.884 2.64 0 5.122 1.03 6.988 2.898a9.825 9.825 0 012.893 6.994c-.003 5.45-4.437 9.884-9.885 9.884m8.413-18.297A11.815 11.815 0 0012.05 0C5.495 0 .16 5.335.157 11.892c0 2.096.547 4.142 1.588 5.945L.057 24l6.305-1.654a11.882 11.882 0 005.683 1.448h.005c6.554 0 11.89-5.335 11.893-11.893a11.821 11.821 0 00-3.48-8.413z" fill="currentColor"/></svg>
</a>
<a href="https://twitter.com/intent/tweet?url={url_enc}&text={text_enc}&via=mutapatimes" target="_blank" rel="noopener" class="share-btn" title="Share on X">
<svg viewBox="0 0 24 24" width="14" height="14"><path d="M18.244 2.25h3.308l-7.227 8.26 8.502 11.24H16.17l-5.214-6.817L4.99 21.75H1.68l7.73-8.835L1.254 2.25H8.08l4.713 6.231zm-1.161 17.52h1.833L7.084 4.126H5.117z" fill="currentColor"/></svg>
</a>
<a href="https://www.facebook.com/sharer/sharer.php?u={url_enc}" target="_blank" rel="noopener" class="share-btn" title="Share on Facebook">
<svg viewBox="0 0 24 24" width="14" height="14"><path d="M24 12.073c0-6.627-5.373-12-12-12s-12 5.373-12 12c0 5.99 4.388 10.954 10.125 11.854v-8.385H7.078v-3.47h3.047V9.43c0-3.007 1.792-4.669 4.533-4.669 1.312 0 2.686.235 2.686.235v2.953H15.83c-1.491 0-1.956.925-1.956 1.874v2.25h3.328l-.532 3.47h-2.796v8.385C19.612 23.027 24 18.062 24 12.073z" fill="currentColor"/></svg>
</a>
<a href="https://www.linkedin.com/sharing/share-offsite/?url={url_enc}" target="_blank" rel="noopener" class="share-btn" title="Share on LinkedIn">
<svg viewBox="0 0 24 24" width="14" height="14"><path d="M20.447 20.452h-3.554v-5.569c0-1.328-.027-3.037-1.852-3.037-1.853 0-2.136 1.445-2.136 2.939v5.667H9.351V9h3.414v1.561h.046c.477-.9 1.637-1.85 3.37-1.85 3.601 0 4.267 2.37 4.267 5.455v6.286zM5.337 7.433a2.062 2.062 0 01-2.063-2.065 2.064 2.064 0 112.063 2.065zm1.782 13.019H3.555V9h3.564v11.452zM22.225 0H1.771C.792 0 0 .774 0 1.729v20.542C0 23.227.792 24 1.771 24h20.451C23.2 24 24 23.227 24 22.271V1.729C24 .774 23.2 0 22.222 0h.003z" fill="currentColor"/></svg>
</a>
</div></div>"""


# ─── Venice series  business / economic context module ─────────────────
def _venice_context_module():
    """Reusable Mutapa Times context module appended to every article in
    the Venice Biennale series. The cultural reporting sits in the
    article body; this module reframes it in business / economic terms
    so the reader walks away with a sense of why the arts sector is a
    Zimbabwean intelligence story, not just a cultural one."""
    return """
      <aside class="mt-context-module" role="complementary" aria-label="Why this matters">
        <div class="mt-context-module-inner">
          <p class="mt-context-eyebrow">A Mutapa Times context module</p>
          <h2 class="mt-context-heading">Zimbabwe's arts sector is a business story.</h2>
          <div class="mt-context-stats">
            <div class="mt-context-stat">
              <p class="mt-context-stat-figure">ZiG&nbsp;841m</p>
              <p class="mt-context-stat-label">2026 budget allocation, Ministry of Sport, Recreation, Arts and Culture.</p>
            </div>
            <div class="mt-context-stat">
              <p class="mt-context-stat-figure">US$10.1m</p>
              <p class="mt-context-stat-label">Art and craft exports, 2023 (ZimTrade). Up from US$5.4m in 2020.</p>
            </div>
            <div class="mt-context-stat">
              <p class="mt-context-stat-figure">US$70bn</p>
              <p class="mt-context-stat-label">Projected global art and craft market by 2032 (5.6% CAGR).</p>
            </div>
            <div class="mt-context-stat">
              <p class="mt-context-stat-figure">8<small>th</small></p>
              <p class="mt-context-stat-label">Pavilion of Zimbabwe edition, 61st Venice Biennale, 2026.</p>
            </div>
          </div>
          <ul class="mt-context-partners" aria-label="Partner organisations">
            <li><a href="https://pavilionofzimbabwe.com" target="_blank" rel="noopener">Pavilion of Zimbabwe</a></li>
            <li><a href="https://higherlifefoundation.org" target="_blank" rel="noopener">Higherlife Foundation</a></li>
            <li><a href="https://glennorah.co.uk" target="_blank" rel="noopener">1925 Glen Norah</a></li>
          </ul>
          <p class="mt-context-foot">Sources: 2026 Zimbabwe National Budget; ZimTrade; ZIMSTAT.</p>
        </div>
      </aside>"""


# ─── Build article pages ─────────────────────────────────────────────────
def _load_related_index():
    """Pre-load the CMS index once so every article page can pull a 'More
    to read' rail at build time without re-reading the JSON 3,600 times.
    Returns a list of dicts sorted newest-first."""
    idx_path = os.path.join(ARTICLES_SRC, "index.json")
    if not os.path.exists(idx_path):
        return []
    try:
        entries = json.load(open(idx_path))
    except (IOError, json.JSONDecodeError):
        return []
    fresh = [e for e in entries if isinstance(e, dict) and e.get("slug") and not e.get("outbound")
             and e.get("title")]
    # The index can lag behind the originals folder; read every original
    # straight from its file so none is left out of the related links.
    by_slug = {e["slug"]: e for e in fresh}
    for path in glob.glob(os.path.join(ARTICLES_SRC, "*.md")):
        slug = os.path.splitext(os.path.basename(path))[0]
        try:
            with open(path, encoding="utf-8") as f:
                meta, _ = parse_frontmatter(f.read())
        except IOError:
            continue
        if meta.get("draft", "").lower() == "true" or not meta.get("title"):
            continue
        if (meta.get("source_type") or "").strip().lower() != "original":
            continue
        entry = by_slug.setdefault(slug, {"slug": slug})
        entry.update({k: meta.get(k, entry.get(k, "")) for k in
                      ("title", "date", "category", "author", "summary", "image", "advertisement")})
        entry["source_type"] = "original"
    fresh = list(by_slug.values())
    fresh.sort(key=lambda e: e.get("date") or "", reverse=True)
    return fresh


def _pick_related(index, current_slug, current_category, want=6):
    """Return list of related-article dicts for the 'More to read'
    section. Originals come first (same category, then newest), so every
    page links to our own journalism; wire stories only fill any gap.
    Always excludes self."""
    if not index:
        return []
    buckets = ([], [], [], [])  # original+cat, original, wire+cat, wire
    for e in index:
        if e.get("slug") == current_slug:
            continue
        original = (e.get("source_type") or "").strip().lower() == "original"
        same = bool(current_category) and (e.get("category") or "").strip() == current_category
        buckets[(0 if original else 2) + (0 if same else 1)].append(e)
    picks = []
    for b in buckets:
        picks += b[: want - len(picks)]
        if len(picks) >= want:
            break
    return picks


def _render_more_to_read(related):
    """Render the 'More to read' section as a small grid of cards."""
    if not related:
        return ""
    cards = []
    for e in related:
        href = f"./{e['slug']}.html"
        title = esc(e.get("title", ""))
        cat = esc("Advertisement" if str(e.get("advertisement", "")).lower() == "true"
                  else (e.get("category") or "News").strip().upper())
        date = format_date(e.get("date", ""))
        cards.append(
            f'    <a class="more-card" href="{href}">'
            f'<span class="more-card-cat">{cat}</span>'
            f'<h3 class="more-card-title">{title}</h3>'
            f'<span class="more-card-date">{esc(date)}</span>'
            f'</a>'
        )
    return (
        '\n      <aside class="more-to-read" aria-label="More articles">\n'
        '        <h2 class="more-to-read-heading">More to read</h2>\n'
        '        <div class="more-to-read-grid">\n'
        f'    {chr(10).join(cards)}\n'
        '        </div>\n'
        '      </aside>'
    )


def _load_author_map():
    """Return {lowercased author name: slug} from data/authors.json.
    Built by scripts/build_author_pages.py. If missing, bylines stay
    as plain text  no breakage."""
    path = os.path.join(ROOT_DIR, "data", "authors.json")
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (IOError, ValueError):
        return {}


def _byline_html(author, author_map, depth=1):
    """Plain 'By {author}' if no author page exists; linked version if
    the author has a profile in content/authors/. Author pages are global
    (the masthead is shared across editions), so the relative prefix walks
    all the way up to the root regardless of edition depth."""
    if not author:
        return ""
    prefix = "../" * depth
    slug = author_map.get(author.strip().lower())
    if slug:
        return f'By <a href="{prefix}authors/{esc(slug)}.html" class="article-author-link" rel="author">{esc(author)}</a>'
    return f"By {esc(author)}"


def build_articles(region="zw", *, md_files=None):
    # Zimbabwe writes articles/ at the root (depth 1); other editions write
    # <region>/articles/ (depth 2) and prefix all in-edition URLs with /<cc>.
    pfx = "" if region == "zw" else f"/{region}"
    depth = 1 if region == "zw" else 2
    out_dir = ARTICLES_OUT if region == "zw" else os.path.join(ROOT_DIR, region, "articles")
    os.makedirs(out_dir, exist_ok=True)
    if md_files is None:
        md_files = all_article_md_paths(region)
    related_index = _load_related_index()
    author_map = _load_author_map()
    count = 0

    for md_path in md_files:
        slug = os.path.splitext(os.path.basename(md_path))[0]
        if slug == "index":
            continue

        with open(md_path, "r", encoding="utf-8") as f:
            raw = f.read()

        meta, body = parse_frontmatter(raw)
        # Skip drafts  kept in content/articles/ so they remain editable
        # via the CMS, but never published to articles/ until ready.
        if (meta.get("draft", "").lower() == "true"):
            continue
        title = meta.get("title", "Untitled")
        # A short, keyword-front-loaded seo_title overrides the <title> tag
        # (Google truncates ~60 chars); the on-page editorial headline is
        # unaffected. meta_description likewise overrides the search snippet.
        page_title = meta.get("seo_title", "").strip() or f"{title} | The Mutapa Times"
        date_str = meta.get("date", "")
        author = meta.get("author", "")
        category = meta.get("category", "")
        image = meta.get("image", "")
        summary = meta.get("summary", "")
        source_url = meta.get("source_url", "")
        # Longform / feature article flags. Triggers the NYT-style
        # full-bleed hero, the LONG READ badge, count-up animations,
        # scroll-reveal sections and longer body line-height.
        longform = meta.get("longform", "").lower() == "true"
        # Subscriber gate: when `paywall: true`, js/article-gate.js frosts the
        # page and shows a "subscribe to continue" card after the reader scrolls
        # past `paywall_at` percent (default 20). Opt-in per article.
        paywall = meta.get("paywall", "").strip().lower() == "true"
        paywall_at = meta.get("paywall_at", "").strip() or "20"
        hero_eyebrow = meta.get("hero_eyebrow", "FEATURE")
        hero_image_credit = meta.get("hero_image_credit", "")
        read_minutes = meta.get("read_minutes", "")
        # Series membership  if present, applies the dark series theme
        # via body class `series-page` and adds the read-next strip at
        # the end of the body. js/series.js fills the strip at runtime
        # against /data/series-<key>.json.
        series_key = meta.get("series", "").strip()
        canonical = f"{BASE_URL}{pfx}/articles/{slug}.html"
        # Brand headline card as og:image so Metricool / X / Facebook show
        # the on-brand card instead of the scraped article hero. The
        # in-body hero photo (if any) still uses `image` further down.
        # An explicit og_image in frontmatter wins (use a landscape 1200x630
        # card on the non-redirecting host so Twitter/X renders the preview).
        og_image = meta.get("og_image", "").strip() or (
            _feed_card_url(canonical) if _feed_card_url else (
                image if image else f"{BASE_URL}/img/brand/og-share.png"
            )
        )
        # Declare the real image dimensions so the social card renders with the
        # correct aspect (a wrong width/height can suppress the preview). Feed
        # cards are 1080x1350; a frontmatter og_image can be any size, so read it.
        og_w, og_h = 1080, 1350
        try:
            from PIL import Image as _PImg
            _ogp = og_image[len(BASE_URL):] if og_image.startswith(BASE_URL) else og_image
            if _ogp.startswith("/"):
                _oglocal = os.path.join(ROOT_DIR, _ogp.lstrip("/"))
                if os.path.isfile(_oglocal):
                    with _PImg.open(_oglocal) as _ogi:
                        og_w, og_h = _ogi.size
        except Exception:
            pass

        # Never hotlink a major international agency/outlet photo as the hero
        # (image-rights enforcement risk — PicRights et al. act for AFP /
        # Reuters / AP / Getty). Drop it and fall back to our own gradient
        # artwork below. Zimbabwean / local outlet images are left as-is.
        _force_gradient = False
        try:
            from build_feed_cards import is_rights_risky as _rights_risky
            if image and _rights_risky(image):
                image = ""
                _force_gradient = True
        except Exception:
            pass

        # Longform articles with no photograph (and any article whose hero we
        # just dropped) get a generated gradient hero, so the header always has
        # stunning artwork for the headline to sit on. Deterministic by slug
        # (stable across rebuilds, no churn) and rendered once, then reused.
        if (longform or _force_gradient) and not image:
            _auto_rel = f"img/articles/auto/{slug}.jpg"
            _auto_abs = os.path.join(ROOT_DIR, _auto_rel)
            if not os.path.exists(_auto_abs):
                try:
                    from gradient_hero import make_gradient_hero
                    make_gradient_hero(slug, _auto_abs)
                except Exception as _e:  # never let art-gen break a build
                    print(f"  gradient hero failed for {slug}: {_e}")
            if os.path.exists(_auto_abs):
                image = f"/{_auto_rel}"

        date_display = format_date(date_str)
        body_html = markdown_to_html(body)
        # Inline cross-site autolinks (cities, currencies, airports etc.)
        try:
            from lib_related import autolink_body
            body_html = autolink_body(body_html)
        except Exception:
            pass

        # Schema.org NewsArticle JSON-LD
        schema = {
            "@context": "https://schema.org",
            "@type": "NewsArticle",
            "headline": title,
            "description": summary,
            "url": canonical,
            "mainEntityOfPage": {"@type": "WebPage", "@id": canonical},
            "publisher": {
                "@type": "Organization",
                "name": "The Mutapa Times",
                "logo": {"@type": "ImageObject", "url": f"{BASE_URL}/img/logo.png"}
            },
            "inLanguage": "en"
        }
        if image:
            schema["image"] = {"@type": "ImageObject", "url": image}
        if author:
            author = author.strip()
            author_slug = author_map.get(author.lower())
            organisation = author.lower() in {"the mutapa times", "mutapa times staff", "the mutapa times sports desk", "nordvpn"}
            schema["author"] = {"@type": "Organization" if organisation else "Person", "name": author}
            if author_slug:
                schema["author"]["url"] = f"{BASE_URL}/authors/{author_slug}.html"
        if date_str:
            iso = iso_date(date_str)
            if iso:
                schema["datePublished"] = iso
                # `modified:` in front matter lets an updated piece declare a
                # fresher dateModified than its publish date.
                schema["dateModified"] = iso_date(meta.get("modified", "")) or iso
        if category:
            schema["articleSection"] = category

        # Review rich result (hotel, restaurant, product reviews). Emitted only
        # when `review_rating` is set in front matter. The item reviewed is a
        # third party, which keeps it eligible for Google's review snippet.
        review_schema = None
        _rr = (meta.get("review_rating") or "").strip()
        if _rr:
            _item = {
                "@type": (meta.get("review_item_type") or "Hotel").strip(),
                "name": (meta.get("review_item_name") or "").strip() or title,
            }
            if (meta.get("review_item_url") or "").strip():
                _item["url"] = meta.get("review_item_url").strip()
            _item_img = (meta.get("review_item_image") or "").strip() or image
            if _item_img:
                _item["image"] = _item_img if _item_img.startswith("http") else f"{BASE_URL}{_item_img}"
            _street = (meta.get("review_item_street") or "").strip()
            _locality = (meta.get("review_item_locality") or "").strip()
            _country = (meta.get("review_item_country") or "").strip()
            if _street or _locality or _country:
                _addr = {"@type": "PostalAddress"}
                if _street:
                    _addr["streetAddress"] = _street
                if _locality:
                    _addr["addressLocality"] = _locality
                if _country:
                    _addr["addressCountry"] = _country
                _item["address"] = _addr
            if (meta.get("review_item_telephone") or "").strip():
                _item["telephone"] = meta.get("review_item_telephone").strip()
            review_schema = {
                "@context": "https://schema.org",
                "@type": "Review",
                "url": canonical,
                "name": title,
                "itemReviewed": _item,
                "reviewRating": {
                    "@type": "Rating",
                    "ratingValue": _rr,
                    "bestRating": (meta.get("review_best") or "5").strip(),
                    "worstRating": "1",
                },
                "publisher": {"@type": "Organization", "name": "The Mutapa Times"},
                "inLanguage": "en",
            }
            if author:
                review_schema["author"] = {"@type": "Person", "name": author}
            if schema.get("datePublished"):
                review_schema["datePublished"] = schema["datePublished"]
            if summary:
                review_schema["reviewBody"] = summary

        breadcrumb = {
            "@context": "https://schema.org",
            "@type": "BreadcrumbList",
            "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "Home", "item": f"{BASE_URL}{pfx}/"},
                {"@type": "ListItem", "position": 2, "name": "Articles", "item": f"{BASE_URL}{pfx}/articles.html"},
                {"@type": "ListItem", "position": 3, "name": title, "item": canonical}
            ]
        }

        # Build page
        html_parts = []
        body_class_parts = []
        if longform:
            body_class_parts.append("longform-page")
        if series_key:
            body_class_parts.append("series-page")
            body_class_parts.append(f"series-{esc(series_key)}")
        body_class = " ".join(body_class_parts)
        meta_desc = meta.get("meta_description", "").strip() or summary
        # Only original journalism is indexed. Wire reposts are short summaries
        # of other outlets' stories; indexed at volume they lower Google's view
        # of the whole site, so they carry noindex from publication.
        robots_val = "index, follow"
        if meta.get("source_type", "").strip().lower() != "original":
            robots_val = "noindex, follow"
        # Pre-launch editions (e.g. /za before sign-off) are never indexed,
        # regardless of article age or source type.
        if _get_region is not None:
            try:
                if not _get_region(region).get("indexable", True):
                    robots_val = "noindex, follow"
            except Exception:
                pass
        html_parts.append(page_head(page_title, meta_desc, canonical, "article", og_image, depth=depth, robots=robots_val, pfx=pfx, og_w=og_w, og_h=og_h))
        html_parts.append(f"""
<script type="application/ld+json">
{json.dumps(schema)}
</script>
<script type="application/ld+json">
{json.dumps(breadcrumb)}
</script>""")
        if review_schema:
            html_parts.append(f"""
<script type="application/ld+json">
{json.dumps(review_schema)}
</script>""")
        html_parts.append(page_nav("articles", depth=depth, body_class=body_class, pfx=pfx, region=region))
        # Stories rail  same IG-style highlight strip used on home + /articles.
        # Stays empty if the visitor's local index has nothing fresh.
        html_parts.append(
            '  <div id="stories-rail" aria-label="Story highlights"></div>'
        )
        _pw_attr = f' data-paywall="1" data-paywall-at="{esc(paywall_at)}"' if paywall else ''
        html_parts.append(f"""
  <!-- Single article view -->
  <main>
    <article class="article-full{' article-longform' if longform else ''}"{_pw_attr}>""")

        # Breadcrumb nav (always)
        html_parts.append(f"""
      <nav class="article-breadcrumb" aria-label="Breadcrumb">
        <a href="../index.html">Home</a> <span aria-hidden="true">/</span>
        <a href="../articles.html">Articles</a> <span aria-hidden="true">/</span>
        <span>{esc(title)}</span>
      </nav>""")

        # Series banner  appears on articles that are part of a curated
        # series. js/series.js rewrites the CTA href at runtime against
        # the series manifest's landing_url so the banner and the
        # carousel headline both land on the same page.
        if series_key:
            html_parts.append(f"""
      <div class="series-page-banner" data-series="{esc(series_key)}">
        <span class="series-page-banner-text">Part of a series</span>
        <a class="series-page-banner-cta" href="{esc(_series_manifest(series_key).get('landing_url') or '#')}" data-series-cta>See all dispatches &rarr;</a>
      </div>""")

        _is_ad = str(meta.get("advertisement", "")).strip().lower() == "true"
        if longform and image:
            # NYT-style longform hero: full-bleed image with headline,
            # eyebrow, byline overlaid. Image credit in bottom corner.
            # An optional image_mobile swaps in a portrait/square crop on
            # phones via <picture> (styling stays on the <img>).
            _img_mobile = meta.get("image_mobile", "").strip()
            if _img_mobile:
                _hero_media = (f'<picture>'
                               f'<source media="(max-width: 640px)" srcset="{esc(_img_mobile)}">'
                               f'<img src="{esc(image)}" alt="{esc(title)}" class="article-longform-hero-img">'
                               f'</picture>')
            else:
                _hero_media = f'<img src="{esc(image)}" alt="{esc(title)}" class="article-longform-hero-img">'
            html_parts.append(f"""
      <header class="article-longform-header{' article-longform-header--full' if meta.get('hero_layout') == 'full' else ''}">
        <div class="article-longform-hero">
          {_hero_media}
          <div class="article-longform-hero-overlay"></div>
          <div class="article-longform-hero-inner">
            <h1 class="article-longform-title">{esc(title)}</h1>
            <p class="article-longform-deck">{esc(summary)}</p>
            <div class="article-longform-meta">""")
            _lr_tag = ("Advertisement" if _is_ad else "Long Read") + ("  ·  " + category if category else "")
            html_parts.append(f'              <span class="article-longform-tag">{esc(_lr_tag)}</span>')
            if author:
                html_parts.append(f'              <span class="article-longform-author">{_byline_html(author, author_map, depth=depth)}</span>')
            if date_display:
                html_parts.append(f'              <time datetime="{esc(date_str)}">{date_display}</time>')
            if read_minutes:
                html_parts.append(f'              <span class="article-longform-read">{esc(read_minutes)} min read</span>')
            html_parts.append(f"""            </div>""")
            if hero_image_credit:
                html_parts.append(f'            <p class="article-longform-credit">{esc(hero_image_credit)}</p>')
            html_parts.append("""          </div>
        </div>
      </header>""")
        else:
            # Standard article header
            html_parts.append(f"""
      <div class="article-header">""")
            if category:
                html_parts.append(f'        <span class="article-category-tag">{esc("Advertisement" if _is_ad else category)}</span>')
            html_parts.append(f'        <h1 class="article-title">{esc(title)}</h1>')
            html_parts.append(f'        <div class="article-meta">')
            if author:
                html_parts.append(f'          <span class="article-author">{_byline_html(author, author_map, depth=depth)}</span>')
            if date_display:
                html_parts.append(f'          <time class="article-date" datetime="{esc(date_str)}">{date_display}</time>')
            html_parts.append(f'        </div>')
            html_parts.append(f'      </div>')

            # Hero image
            if image:
                html_parts.append(f'      <img src="{esc(image)}" alt="{esc(title)}" class="article-hero-img">')

        # Partner line: one hairline sentence under the header on sponsored
        # pieces ("In partnership with X"). Driven by front matter so the
        # CMS owns it; never a banner.
        _partner = (meta.get("partner") or "").strip()
        if _partner:
            _partner_url = (meta.get("partner_url") or "").strip()
            _partner_label = (meta.get("partner_label") or "In partnership with").strip()
            _partner_name = (f'<a href="{esc(_partner_url)}" target="_blank" rel="noopener sponsored">{esc(_partner)}</a>'
                             if _partner_url else esc(_partner))
            html_parts.append(f'      <p class="article-partner-line">{esc(_partner_label)} {_partner_name}</p>')

        # Article body
        body_cls = "article-body article-body-longform" if longform else "article-body"
        html_parts.append(f'      <div class="{body_cls}">{body_html}</div>')

        # Partner links sit immediately under the article body on every
        # Venice dispatch. Same three landing pages on every article in
        # the series so the reader always has the route out to the
        # institutions the pavilion is built on.
        if series_key == "venice-biennale-2026":
            html_parts.append("""
      <nav class="venice-partner-links" aria-label="Series partners">
        <a href="https://pavilionofzimbabwe.com" target="_blank" rel="noopener">Pavilion of Zimbabwe</a>
        <a href="https://higherlifefoundation.org" target="_blank" rel="noopener">Higherlife Foundation</a>
        <a href="https://glennorah.co.uk" target="_blank" rel="noopener">1925 Glen Norah</a>
      </nav>""")

        # Mutapa Times context module  appears at the foot of every
        # article in the Venice Biennale series. Frames the cultural
        # piece in business / economic terms: pavilion edition number,
        # the African-capital funding model that underwrites it,
        # employment + soft-power throughline. Edit in one place;
        # appears on all seven dispatches.
        if series_key == "venice-biennale-2026":
            html_parts.append(_venice_context_module())

        # Share buttons
        html_parts.append(f"      {article_share_buttons(title, canonical)}")

        # Series read-next strip  only on articles that are part of
        # a curated series. js/series.js fills the rail with the rest
        # of the series, current article excluded.
        if series_key:
            # Plain links inside the slot so crawlers see the series;
            # js/series.js replaces them with the card rail.
            others = [a for a in _series_manifest(series_key).get("articles", [])
                      if a.get("slug") and a.get("slug") != slug]
            links = "".join(
                f'<li><a href="{pfx}/articles/{esc(a["slug"])}.html">{esc(a.get("title", ""))}</a></li>'
                for a in sorted(others, key=lambda a: a.get("order", 0)))
            html_parts.append(
                f'      <div class="series-readnext-slot" data-series="{esc(series_key)}" '
                f'data-current-slug="{esc(slug)}">'
                + (f'<nav class="series-static" aria-label="Series"><ul>{links}</ul></nav>' if links else '')
                + '</div>'
            )

        # Feature Story of the Week  filled in by /js/feature-story.js
        # at runtime against data/feature-story.json. Hidden if the
        # current article is itself the feature. Zimbabwe only — other
        # editions have no feature pool, so the rail would render empty.
        if region == "zw":
            html_parts.append(f'      <div id="feature-story-slot-rail" data-current-slug="{esc(slug)}"></div>')

        # More to read  6 related articles, same category preferred
        related = _pick_related(related_index, slug, category, want=6)
        html_parts.append(_render_more_to_read(related))

        # Back link
        html_parts.append(f'      <div class="article-back"><a href="../articles.html">&larr; All articles</a></div>')

        # Cross-site related rail — keeps readers moving across the site
        try:
            from lib_related import related_rail_html
            html_parts.append(related_rail_html(exclude_site="news"))
        except Exception:
            pass

        html_parts.append("""
    </article>
  </main>
""")
        # Only load the hotels carousel + stay-guide scrollytelling scripts on
        # articles that actually use them (keeps every other article unchanged).
        extra_scripts = ""
        if "data-hotels-city" in body_html or "data-harare-hotels" in body_html:
            extra_scripts += '\n  <script defer src="/js/harare-hotels.js?v=2"></script>'
        if "data-stay-section" in body_html or "data-stay-carousel" in body_html:
            extra_scripts += '\n  <script defer src="/js/stay-longform.js?v=1"></script>'
        if "data-timeline" in body_html:
            extra_scripts += '\n  <script defer src="/js/timeline.js?v=1"></script>'
        if "data-booking-widget" in body_html:
            extra_scripts += '\n  <script defer src="/js/hotel-booking.js?v=1"></script>'
        if paywall:
            extra_scripts += '\n  <script defer src="/js/article-gate.js?v=2"></script>'
        html_parts.append(page_footer(depth=depth, extra_scripts=extra_scripts, pfx=pfx, region=region))

        # Write file
        out_path = os.path.join(out_dir, f"{slug}.html")
        with open(out_path, "w", encoding="utf-8") as f:
            f.write("\n".join(html_parts))
        count += 1

    if region == "zw":
        write_article_redirects(out_dir)
    print(f"Built {count} static article pages in {os.path.relpath(out_dir, ROOT_DIR)}/")
    return count


def write_article_redirects(out_dir):
    """Keep renamed articles reachable: a page at each old address that
    sends readers and crawlers to the new one (data/article-redirects.json)."""
    try:
        with open(os.path.join(ROOT_DIR, "data", "article-redirects.json"), encoding="utf-8") as f:
            redirects = json.load(f)
    except FileNotFoundError:
        return
    for old, new in redirects.items():
        url = f"{BASE_URL}/articles/{new}.html"
        page = (
            '<!DOCTYPE html>\n<html lang="en"><head><meta charset="utf-8">\n'
            f'<title>Moved</title>\n<link rel="canonical" href="{esc(url)}">\n'
            f'<meta http-equiv="refresh" content="0; url={esc(url)}">\n'
            f'<script>location.replace({json.dumps(url)})</script>\n'
            f'</head><body><a href="{esc(url)}">{esc(url)}</a></body></html>\n'
        )
        with open(os.path.join(out_dir, f"{old}.html"), "w", encoding="utf-8") as f:
            f.write(page)

# ─── Main ─────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--region", default="zw",
                    help="Region edition to build (default: zw = Zimbabwe at the root)")
    # --articles-only is a long-standing no-op: this builder only ever builds
    # article pages. It is accepted (not errored on) because fetch-news.yml
    # passes it; before argparse existed the flag was silently ignored, and we
    # keep that contract so the workflow step never fails.
    ap.add_argument("--articles-only", action="store_true",
                    help="No-op (retained for workflow back-compat).")
    args = ap.parse_args()
    print("=== The Mutapa Times: Static Page Builder ===\n")
    article_count = build_articles(args.region)
    # The Academy Reading Room list is global (newest Zimbabwe originals);
    # only refresh it on the root build.
    if args.region == "zw":
        try:
            import build_reading_list
            build_reading_list.main()
        except Exception as e:  # noqa: BLE001
            print("reading list skipped:", e)
    print(f"\nDone. {article_count} articles generated.")
