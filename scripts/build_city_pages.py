#!/usr/bin/env python3
"""Generate dedicated city news pages for Zimbabwe's six largest cities.

One page per city — pre-rendered static HTML so Google crawls a fully
populated article list at the canonical URL. JS hydration on top adds
a live weather card and refreshes the article list against the latest
CMS index.

URL pattern:  /<city>-news.html  →  served at /<city>-news (no .html)
              by GitHub Pages' default extension stripping.

SEO surfaces:
  • Hyper-specific <title>, <meta description>, <meta keywords>
  • Schema.org CollectionPage + Place + ItemList JSON-LD
  • Long-form keyword-rich body intro
  • Internal links from related cities + main nav
  • Canonical + hreflang anchors

Run on every fetch-news cron so the article list stays fresh in the
static HTML (separate from the JS hydration layer, which is for
visitors arriving between crons).
"""
import argparse
import html as html_mod
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    from build_feed_cards import card_public_url as _feed_card_url
except ImportError:
    _feed_card_url = None
from regions import get_region, all_region_codes, region_newsletter_form  # noqa: E402

BASE_URL = "https://mutapatimes.com"
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")


def index_path(region):
    """CMS index for a region. Zimbabwe at the root, others under content/<cc>."""
    if region == "zw":
        return os.path.join(ROOT, "content", "articles", "index.json")
    return os.path.join(ROOT, "content", region, "articles", "index.json")


# Back-compat default (Zimbabwe). main() recomputes per region.
INDEX_PATH = index_path("zw")

def _region_meta(code):
    """City-template metadata for a region, derived from regions.py (the single
    source of truth). Replaces the old hardcoded REGION_META/CITIES/ZA_CITIES."""
    r = get_region(code)
    return {
        "cities": r["cities"],
        "country": r["name"],
        "demonym_pl": r.get("demonym_plural", r["demonym"] + "s"),
        "demonym_adj": r["demonym"],
        "geo": r["code"].upper(),
        "local_sources": r.get("city_local_sources", ""),
        "scene_report": r.get("scene_report_html", ""),
        "newsletter_form": region_newsletter_form(code),
    }


def esc(s):
    return html_mod.escape(s or "", quote=True)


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


def load_articles(region="zw"):
    try:
        entries = json.load(open(index_path(region)))
    except (IOError, json.JSONDecodeError):
        return []
    fresh = [e for e in entries if isinstance(e, dict) and e.get("slug") and e.get("title")]
    fresh.sort(key=lambda e: e.get("date") or "", reverse=True)
    return fresh


def articles_for_city(all_articles, city):
    """Filter articles whose title OR summary mentions any city matcher."""
    matchers = [re.compile(p, re.IGNORECASE) for p in city["matchers"]]
    out = []
    for a in all_articles:
        text = f"{a.get('title','')} {a.get('summary','')}"
        if any(m.search(text) for m in matchers):
            out.append(a)
    return out


# Tendai Kuwanda's "where to stay" longform guide pinned at the top of
# each city feed, and the slug the mid-feed carousel is keyed to.
STAY_DATE = "2026-06-02"
def stay_slug(city_slug):
    return f"{STAY_DATE}-where-to-stay-in-{city_slug}"


def render_pinned_stay(a, pfx="", photo=True):
    """A pinned 'Where to stay' guide row at the top of the city feed."""
    slug = a["slug"]
    title = a["title"]
    summary = (a.get("summary") or "")[:240]
    href = a["source_url"] if a.get("outbound") else f"{pfx}/articles/{slug}.html"
    summary_block = f'  <p class="city-article-summary">{esc(summary)}</p>' if summary else ""
    return (
        f'<article class="city-article city-article--pinned">{city_photo(a) if photo else ""}<div class="city-article-body">'
        f'<span class="city-article-cat">Where to stay</span>'
        f'<h3 class="city-article-title"><a href="{esc(href)}">{esc(title)}</a></h3>'
        f'{summary_block}'
        f'<p class="city-article-meta"><time>Tendai Kuwanda</time></p>'
        f'</div></article>'
    )



# Right-hand column facts: province only where it is certain.
PROVINCES = {
    "harare": "Harare", "bulawayo": "Bulawayo", "mutare": "Manicaland",
    "gweru": "Midlands", "masvingo": "Masvingo", "victoria-falls": "Matabeleland North",
    "johannesburg": "Gauteng", "pretoria": "Gauteng", "cape-town": "Western Cape",
    "durban": "KwaZulu-Natal", "gqeberha": "Eastern Cape",
}
CITY_PHOTOS = {
    "harare": ("/img/harare-palms.jpg", "Palm trees in Harare"),
    "bulawayo": ("/img/flights/_bulawayo-cbd.jpg", "Central Bulawayo"),
    "victoria-falls": ("/img/flights/london-to-victoria-falls.jpg", "Victoria Falls"),
}


def render_side(city, other_cities, pfx):
    photo = CITY_PHOTOS.get(city["slug"]) if not pfx else None
    pic = (f'<img class="city-side-pic" src="{photo[0]}" alt="{esc(photo[1])}" '
           f'loading="lazy" decoding="async">') if photo else ""
    prov = PROVINCES.get(city["slug"])
    prov_row = f'<div><dt>Province</dt><dd>{esc(prov)}</dd></div>' if prov else ""
    # Jobs and homes for this city, filled by js/city.js (Zimbabwe data only).
    local = ('<section id="cityJobs" class="city-side-block" hidden></section>'
             '<section id="cityHomes" class="city-side-block" hidden></section>') if not pfx else ""
    schools = []
    if not pfx:
        try:
            schools = [x for x in json.loads(Path("data/ats-schools.json").read_text())["schools"]
                       if x.get("city", "").lower() == city["name"].lower()
                       and Path("schools", x["slug"] + ".html").is_file()]
        except (OSError, ValueError, KeyError):
            schools = []
    school_html = (
        '<h2>Schools</h2><ul class="city-side-list">'
        + "".join(f'<li><a href="/schools/{x["slug"]}.html">{esc(x["name"])}</a></li>' for x in schools[:6])
        + f'</ul><p class="city-side-more"><a href="/schools/?city={quote(city["name"])}">All schools</a></p>'
    ) if schools else ""
    others = "".join(
        f'<li><a href="{pfx}/{c["slug"]}-news">{esc(c["name"])}</a></li>' for c in other_cities)
    return (
        f'<aside class="city-side" aria-label="{esc(city["name"])}">{pic}'
        f'<h2>{esc(city["name"])}</h2>'
        f'<dl class="city-facts">{prov_row}'
        f'<div class="city-wx" id="cityWeather" hidden><dt>Now</dt><dd id="cityWxNow"></dd></div>'
        f'<div class="city-wx" hidden><dt>High / low</dt><dd id="cityWxRange"></dd></div>'
        f'<div class="city-wx" hidden><dt>Rain</dt><dd id="cityWxRain"></dd></div>'
        f'<div class="city-wx" hidden><dt>Wind</dt><dd id="cityWxWind"></dd></div>'
        f'</dl>'
        f'{local}{school_html}'
        f'<h2>Cities</h2><ul class="city-side-list">{others}</ul>'
        f'</aside>'
    )


def plain_context(text):
    """City context without the sentences about the newspaper itself."""
    return ' '.join(x for x in re.split(r'(?<=\.) ', text) if 'Mutapa Times' not in x)

def city_photo(a):
    image = a.get("image") or ""
    if not re.match(r"(https://|/img/)", image):
        return ""
    return (f'<img class="archive-photo" loading="lazy" referrerpolicy="no-referrer" '
            f'src="{esc(image)}" alt="" onerror="this.remove()">')


def render_article_row(a, idx, pfx=""):
    slug = a["slug"]
    title = a["title"]
    summary = (a.get("summary") or "")[:240]
    cat = (a.get("category") or "").strip()
    when = format_date(a.get("date", ""))
    href = a["source_url"] if a.get("outbound") else f"{pfx}/articles/{slug}.html"
    summary_block = f'<p class="city-article-summary">{esc(summary)}</p>' if summary else ""
    cat_block = f'<span class="city-article-cat">{esc(cat)}</span>' if cat else ""
    time_block = f'<p class="city-article-meta"><time>{esc(when)}</time></p>' if when else ""
    return (
        f'<article class="city-article">{city_photo(a)}<div class="city-article-body">'
        f'{cat_block}'
        f'<h3 class="city-article-title"><a href="{esc(href)}">{esc(title)}</a></h3>'
        f'{summary_block}{time_block}'
        f'</div></article>'
    )


def build_schema(city, articles, meta, pfx):
    items = []
    for i, a in enumerate(articles[:30], start=1):
        items.append({
            "@type": "ListItem",
            "position": i,
            "url": a["source_url"] if a.get("outbound") else f"{BASE_URL}{pfx}/articles/{a['slug']}.html",
            "name": a["title"],
        })
    return [
        {
            "@context": "https://schema.org",
            "@type": "CollectionPage",
            "name": f"{city['name']} news",
            "description": (
                f"Latest {city['name']} news, business, politics, weather "
                f"and culture — daily updates from {meta['country']}. The Mutapa Times."
            ),
            "url": f"{BASE_URL}{pfx}/{city['slug']}-news",
            "inLanguage": "en",
            "isPartOf": {"@type": "WebSite", "name": "The Mutapa Times",
                         "url": BASE_URL},
            "about": {
                "@type": "Place",
                "name": city["name"],
                "address": {"@type": "PostalAddress",
                            "addressLocality": city["name"],
                            "addressCountry": meta["geo"]},
                "geo": {"@type": "GeoCoordinates",
                        "latitude": city["lat"], "longitude": city["lon"]},
            },
            "publisher": {
                "@type": "NewsMediaOrganization",
                "name": "The Mutapa Times",
                "logo": {"@type": "ImageObject",
                         "url": f"{BASE_URL}/img/brand/mark-512.png"},
            },
        },
        {
            "@context": "https://schema.org",
            "@type": "ItemList",
            "name": f"Latest {city['name']} news",
            "itemListElement": items,
        },
        {
            "@context": "https://schema.org",
            "@type": "BreadcrumbList",
            "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "Home",
                 "item": f"{BASE_URL}{pfx}/"},
                {"@type": "ListItem", "position": 2, "name": "Cities",
                 "item": f"{BASE_URL}{pfx}/"},
                {"@type": "ListItem", "position": 3,
                 "name": f"{city['name']} news",
                 "item": f"{BASE_URL}{pfx}/{city['slug']}-news"},
            ],
        },
    ]


def build_page(city, all_articles, other_cities, meta, pfx):
    articles = articles_for_city(all_articles, city)
    print(f"  {city['name']:<16s}  {len(articles):>4d} articles")

    # Pin Tendai Kuwanda's "where to stay" guide at the top, and pull it
    # out of the normal matched list so it is not listed twice.
    sslug = stay_slug(city["slug"])
    stay_article = next((a for a in all_articles if a["slug"] == sslug), None)
    articles = [a for a in articles if a["slug"] != sslug]

    if stay_article:
        articles = [a for a in articles if a.get("slug") != stay_article.get("slug")]
    row_list = [render_article_row(a, i, pfx) for i, a in enumerate(articles[:60])]

    # Mid-feed sponsored stays carousel — sits amongst the articles as a
    # feed item (js/harare-hotels.js, "feed" variant keyed to this city).
    carousel = (
        '<!-- Sponsored stays — mid-feed hotels carousel (js/harare-hotels.js) -->\n'
        f'<section class="city-feed-stays" data-hotels-city="{esc(city["slug"])}" '
        f'data-hotels-variant="feed" data-count="8" '
        f'aria-label="Sponsored hotel stays in {esc(city["name"])}"></section>'
    )
    # Hotels carousel is Zimbabwe-only monetisation; other editions skip it.
    if not pfx:
        insert_at = min(10, len(row_list))
        row_list.insert(insert_at, carousel)

    rows = "\n".join(row_list)
    if stay_article:
        side_pic = CITY_PHOTOS.get(city["slug"]) if not pfx else None
        same = bool(side_pic) and stay_article.get("image") == side_pic[0]
        rows = render_pinned_stay(stay_article, pfx, photo=not same) + "\n" + rows
    if not row_list:
        rows = '<p class="loading-msg">Fresh coverage will appear here as news comes in.</p>'

    schema_blocks = "\n".join(
        f'<script type="application/ld+json">{json.dumps(s)}</script>'
        for s in build_schema(city, articles, meta, pfx)
    )

    side = render_side(city, other_cities, pfx)

    related = "\n".join(
        f'<li><a href="{pfx}/{c["slug"]}-news">{esc(c["name"])} news</a></li>'
        for c in other_cities
    )

    # Region-aware copy + identifiers (Zimbabwe values reproduce the
    # existing pages exactly; other editions supply their own).
    country = meta["country"]
    geo = meta["geo"]
    cities = meta["cities"]
    local_sources = meta["local_sources"]
    demonym_pl = meta["demonym_pl"]
    demonym_adj = meta["demonym_adj"]
    scene_report = meta["scene_report"]
    # region.js only on non-root editions, so the Zimbabwe pages stay byte-identical.
    region_js = "" if not pfx else '<script defer src="/js/region.js?v=3"></script>\n'
    # City link lists, generated from this edition's cities at three indents.
    cities_dropdown = "\n".join(
        f'          <li><a href="{pfx}/{c["slug"]}-news">{esc(c["name"])}</a></li>'
        for c in cities)
    cities_drawer = "\n".join(
        f'      <a href="{pfx}/{c["slug"]}-news">{esc(c["name"])}</a>'
        for c in cities)
    cities_footer = "\n".join(
        f'            <li><a href="{pfx}/{c["slug"]}-news">{esc(c["name"])}</a></li>'
        for c in cities)

    # The sponsored stays carousel is now spliced mid-feed (see above) for
    # every city, so the after-list slot is gone; only the script remains.
    # Sponsors + Harare-hotels are Zimbabwe monetisation; other editions omit
    # them (no SA sponsor strip / hotel feed yet), so pfx-gate both.
    hotels_rail = ""
    hotels_script = '<script defer src="/js/harare-hotels.js?v=2"></script>\n' if not pfx else ''
    sponsors_script = '<script defer src="/js/sponsors.js"></script>\n' if not pfx else ''

    canonical = f"{BASE_URL}{pfx}/{city['slug']}-news"
    title = (f"{city['name']} news latest — today's headlines from "
             f"{city['title_short']}, {country} | The Mutapa Times")
    description = (
        f"Latest {city['name']} news today — business, politics, weather, "
        f"sport and culture from {city['name']}, {country}. Updated daily by "
        f"The Mutapa Times. Includes today's {city['name']} weather forecast."
    )
    keywords = ", ".join(city["keywords_extra"])

    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="google-site-verification" content="hiG_LERbmJeR4lCj2z4jsSumsaHhPI_wOjRFhT1E4Yw" />
<!-- Google Reader Revenue Manager (open-access) -->
<script async type="application/javascript" src="https://news.google.com/swg/js/v1/swg-basic.js"></script>
<script>
  (self.SWG_BASIC = self.SWG_BASIC || []).push(basicSubscriptions => {{
    basicSubscriptions.init({{
      type: "NewsArticle",
      isPartOfType: ["Product"],
      isPartOfProductId: "CAow56S3DA:openaccess",
      clientOptions: {{ theme: "light", lang: "en-GB" }}
    }});
  }});
</script>
<title>{esc(title)}</title>
<link rel="canonical" href="{esc(canonical)}">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<meta name="description" content="{esc(description)}">
<meta name="keywords" content="{esc(keywords)}">
<meta name="robots" content="{meta['robots']}">
<meta http-equiv="Content-Type" content="text/html; charset=utf-8">
<meta name="language" content="English">
<meta name="geo.region" content="{geo}">
<meta name="geo.placename" content="{esc(city['name'])}">
<meta name="geo.position" content="{city['lat']};{city['lon']}">
<meta name="ICBM" content="{city['lat']},{city['lon']}">
<meta name="news_keywords" content="{esc(keywords)}">

<meta property="og:type" content="website">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(description)}">
<meta property="og:url" content="{esc(canonical)}">
<meta property="og:site_name" content="The Mutapa Times">
<meta property="og:image" content="{BASE_URL}/img/brand/og-share.png">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:locale" content="en_GB">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:site" content="@mutapatimes">
<meta name="twitter:title" content="{esc(title)}">
<meta name="twitter:description" content="{esc(description)}">
<meta name="twitter:image" content="{BASE_URL}/img/brand/og-share.png">
<link rel="alternate" hreflang="en" href="{esc(canonical)}">
<link rel="alternate" hreflang="x-default" href="{esc(canonical)}">

<link rel="manifest" href="/site.webmanifest">
<link rel="apple-touch-icon" sizes="180x180" href="/img/apple-icon-180x180.png?v=2">
<link rel="icon" type="image/png" sizes="32x32" href="/img/favicon-32x32.png?v=2">
<link rel="icon" type="image/png" sizes="96x96" href="/img/favicon-96x96.png?v=2">

<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=Playfair+Display:ital,wght@0,400;0,700;0,900;1,400&display=swap" rel="stylesheet">
<link rel="stylesheet" href="/css/normalize.css">
<link rel="stylesheet" href="/css/main.css?v=102">

{schema_blocks}
</head>
<body>
<div class="topbar" id="topbar" aria-label="Sticky navigation">
  <button class="topbar-menu" type="button" data-open-drawer aria-label="Open menu" aria-controls="navDrawer" aria-expanded="false">
    <span></span><span></span><span></span>
  </button>
  <a href="{pfx}/" class="topbar-brand"><em>The Mutapa Times</em></a>
  <a href="/subscribe" class="topbar-cta">Subscribe</a>
</div>
<div class="paper">
  <a href="{pfx}/" class="title-link">
    <div class="titleDiv">
      <h1 class="title notranslate">THE MUTAPA TIMES</h1>
    </div>
    <h4 class="sub notranslate">Southern Africa outside-in</h4>
  </a>
  <nav id="mainNav">
{meta['city_nav_main']}
      <span class="nav-cities-item">
        <button type="button" class="cities-nav-toggle notranslate active" aria-haspopup="true" aria-expanded="false">Cities &#9662;</button>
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
{meta['city_drawer_main']}
      {scene_report}
    </nav>
    <span class="nav-drawer-section">Cities</span>
    <nav class="nav-drawer-cities" aria-label="Cities">
{cities_drawer}
    </nav>
    <span class="nav-drawer-section">Information</span>
    <nav class="nav-drawer-info" aria-label="Information">
      <a href="/about">About</a>
      <a href="/advertising">Advertising</a>
      <a href="/terms">Terms</a>
      <a href="/privacy">Privacy</a>
    </nav>
    <form class="nav-drawer-sub" method="POST"
          action="{meta['newsletter_form']}"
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
    <iframe name="brevo-drawer-frame" style="display:none" aria-hidden="true"></iframe>
  </aside>
  <hr class="topHr">
  <hr class="bottomHr">
  <div class="aboutTitle">
    <div class="date"></div>
    <div class="vol"></div>
    <div class="price"></div>
  </div>
  <hr class="dateHr">

  <div id="stories-rail" aria-label="Story highlights"></div>

  <main class="city-page"
        data-city-slug="{esc(city['slug'])}"
        data-city-name="{esc(city['name'])}"
        data-city-lat="{city['lat']}"
        data-city-lon="{city['lon']}">

    <header class="page-hero">
      <h1 class="page-hero-headline">{esc(city['name'])}</h1>
    </header>

    <section class="city-context">
      <p>{esc(plain_context(city['context']))}</p>
    </section>

    <div class="city-cols">
    <div class="city-main">
    <h2 class="city-section-heading">Latest</h2>

    <!-- Search across this city's coverage — wired in js/city.js -->
    <div class="articles-search-wrap">
      <input type="search" id="citySearch" class="articles-search"
             placeholder="Search {esc(city['name'])} news…"
             aria-label="Search {esc(city['name'])} news">
    </div>

    <!-- Category filter — narrows the city's article list by topic.
         Wired in js/city.js; "All" is the default selection. -->
    <div class="articles-category-chips city-filter-chips" id="cityFilterChips" role="navigation" aria-label="Filter by category">
      <button class="articles-chip active" data-cat="all">All</button>
      <button class="articles-chip" data-cat="Business">Business</button>
      <button class="articles-chip" data-cat="Tech">Tech</button>
      <button class="articles-chip" data-cat="Health">Health</button>
      <button class="articles-chip" data-cat="Sport">Sport</button>
      <button class="articles-chip" data-cat="Culture">Culture</button>
      <button class="articles-chip" data-cat="Policy">Policy</button>
      <button class="articles-chip" data-cat="Opinion">Opinion</button>
      <button class="articles-chip" data-cat="Environment">Environment</button>
    </div>

    <div class="city-articles" id="cityArticles">
{rows}
    </div>
{hotels_rail}
    </div>
    {side}
    </div>

  </main>

  <hr class="dateHr">
  <div class="back-to-top-wrap">
    <button class="back-to-top-btn" onclick="window.scrollTo({{top:0,behavior:'smooth'}})">Back to top</button>
  </div>
</div>

<script defer src="/js/vendor/modernizr-3.8.0.min.js"></script>
{region_js}<script defer src="/js/stories.js"></script>
<script defer src="/js/nav.js"></script>
{sponsors_script}<script defer src="/js/city.js?v=side2"></script>
{hotels_script}<script>
if ('serviceWorker' in navigator) {{
  window.addEventListener('load', function() {{ navigator.serviceWorker.register('/sw.js'); }});
}}
</script>

<footer class="atlantic-foot">
  <div class="atlantic-foot-inner">
    <div class="atlantic-foot-grid">

      <div class="atlantic-foot-col">
        <details open>
          <summary>Read</summary>
          <ul>
{meta['city_read_links']}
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
      <a href="/privacy">Privacy</a><span class="sep">·</span>
      <a href="/terms">Terms</a><span class="sep">·</span>
      <a href="/advertising">Advertising guidelines</a><span class="sep">·</span>
      <a href="mailto:news@mutapatimes.com">Contact</a>
    </div>
    <p class="atlantic-foot-copy">© 2020–2026 The Mutapa Times. All rights reserved. Operated from the United Kingdom.</p>
  </div>
</footer>
</body>
</html>
"""


_CITY_ROBOTS = "index,follow,max-image-preview:large,max-snippet:-1,max-video-preview:-1"


def build_region(region):
    meta = _region_meta(region)
    # Pre-launch editions (e.g. /za before sign-off) carry noindex.
    try:
        from regions import region_robots as _region_robots
        meta["robots"] = _region_robots(region, _CITY_ROBOTS)
    except ImportError:
        meta["robots"] = _CITY_ROBOTS
    pfx = "" if region == "zw" else f"/{region}"

    # Nav/footer only link to sections that are live for this edition. For
    # Zimbabwe every section is live, so the assembled markup is byte-identical
    # to the previous hardcoded blocks; /za drops dead vertical links.
    try:
        from regions import region_has_section as _has_sec
        def _has(s):
            return _has_sec(region, s)
    except ImportError:
        def _has(s):
            return True
    _nav = [f'      <p><a target="_self" class="notranslate" href="{pfx}/">News</a></p>']
    if _has("economy"):
        _nav.append(f'      <p><a target="_self" class="economy-btn" href="{pfx}/economy">Economy</a></p>')
    if _has("fx"):
        _nav.append(f'      <p><a target="_self" class="notranslate" href="{pfx}/fx">FX</a></p>')
    if _has("markets"):
        _nav.append(f'      <p><a target="_self" class="notranslate" href="{pfx}/markets">Markets</a></p>')
    if _has("property"):
        _nav.append(f'      <p><a target="_self" class="notranslate" href="{pfx}/property">Property</a></p>')
    if _has("jobs"):
        _nav.append(f'      <p><a target="_self" class="notranslate" href="{pfx}/jobs">Jobs</a></p>')
    if _has("articles"):
        _nav.append(f'      <p><a target="_self" class="notranslate" href="{pfx}/articles">Articles</a></p>')
    if _has("originals"):
        _nav.append(f'      <p>\n          <a target="_self" class="notranslate" href="{pfx}/originals">Originals</a>\n      </p>')
    meta["city_nav_main"] = "\n".join(_nav)

    _drawer = [f'      <a href="{pfx}/">News</a>']
    for _s, _label in [("economy", "Economy"), ("fx", "FX"), ("markets", "Markets"),
                       ("property", "Property"), ("jobs", "Jobs"),
                       ("articles", "Articles"), ("originals", "Originals")]:
        if _has(_s):
            _drawer.append(f'      <a href="{pfx}/{_s}">{_label}</a>')
    meta["city_drawer_main"] = "\n".join(_drawer)

    _read = [f'            <li><a href="{pfx}/">News</a></li>']
    for _s, _label in [("economy", "Economy"), ("fx", "FX"), ("markets", "Markets"),
                       ("property", "Property"), ("jobs", "Jobs"),
                       ("articles", "Articles"), ("weather", "Weather")]:
        if _has(_s):
            _read.append(f'            <li><a href="{pfx}/{_s}">{_label}</a></li>')
    meta["city_read_links"] = "\n".join(_read)
    cities = meta["cities"]
    out_dir = ROOT if region == "zw" else os.path.join(ROOT, region)
    os.makedirs(out_dir, exist_ok=True)
    all_articles = load_articles(region)
    print(f"  [{region}] Loaded {len(all_articles)} CMS articles")
    for city in cities:
        others = [c for c in cities if c["slug"] != city["slug"]]
        page = build_page(city, all_articles, others, meta, pfx)
        out = os.path.join(out_dir, f"{city['slug']}-news.html")
        with open(out, "w") as f:
            f.write(page)
    print(f"  [{region}] Wrote {len(cities)} city pages to {out_dir}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--region", default="zw", choices=all_region_codes(),
                    help="Region edition to build (default: zw = Zimbabwe at the root)")
    args = ap.parse_args()
    print("=== BUILD CITY PAGES ===")
    build_region(args.region)
    print("=== DONE ===")


if __name__ == "__main__":
    main()
