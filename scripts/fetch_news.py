#!/usr/bin/env python3
"""
Fetch Zimbabwe news from Google News RSS for all categories.
Replaces GNews API (unreliable free tier) with free, unlimited RSS.
Optionally generates AI descriptions via Gemini free tier.
"""
import hashlib
import json
import os
import re
import sys
import time
import urllib.request
import urllib.error
import urllib.parse
import xml.etree.ElementTree as ET

# ── Region awareness ────────────────────────────────────────────────────────
# Zimbabwe is the DEFAULT region and runs on the in-file literals below, so its
# behaviour is byte-for-byte unchanged (_load_region("zw") returns early without
# touching a single global). Other regions (--region za) override these globals
# from scripts/regions.py: data/content dirs, query sets, keywords, sources and
# the canonical/card URL bases all shift to the /za edition.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    from regions import (
        get_region as _get_region,
        region_path_prefix as _region_path_prefix,
        DEFAULT_REGION as _DEFAULT_REGION,
    )
except ImportError:
    _get_region = None
    _region_path_prefix = None
    _DEFAULT_REGION = "zw"

REGION_CODE = "zw"
# Same-origin / output locations (ZW defaults; overridden for other regions).
DATA_DIR = "data"
CONTENT_DIR = "content"
WIRES_DIR = "content/wires"
ARTICLES_GLOB = "content/articles/*.md"
WIRES_GLOB = "content/wires/*.md"
INDEX_PATH = os.path.join("content", "articles", "index.json")
# Absolute canonical base + branded-card URL bases.
CANON_BASE = "https://mutapatimes.com"
CARD_URL_BASE = "https://mutapatimes.com/img/cards/news/"  # absolute (og fallback)
CARD_PATH_BASE = "/img/cards/news/"                          # root-relative (index)
# Query tuning for the spotlight API cascade.
SPOTLIGHT_QUERY = "Zimbabwe"
API_COUNTRY = "zw"


def _load_region(code):
    """Point all region-dependent globals at the given region's edition.

    Zimbabwe (the default) keeps the in-file literals untouched so its pipeline
    is provably unchanged; only non-default regions read overrides from
    regions.py."""
    global REGION_CODE, DATA_DIR, CONTENT_DIR, WIRES_DIR, ARTICLES_GLOB
    global WIRES_GLOB, INDEX_PATH, CANON_BASE, CARD_URL_BASE, CARD_PATH_BASE
    global SPOTLIGHT_QUERY, API_COUNTRY
    global CATEGORIES, ALL_RSS_FEEDS, GNEWS_QUERIES, SPOTLIGHT_RSS
    global _ZW_KEYWORDS, _ZW_SOURCES

    REGION_CODE = (code or _DEFAULT_REGION).lower()
    if REGION_CODE == _DEFAULT_REGION or _get_region is None:
        return  # Zimbabwe: leave every literal exactly as defined in this file.

    r = _get_region(REGION_CODE)
    prefix = _region_path_prefix(REGION_CODE)        # e.g. "/za"
    DATA_DIR = r["data_dir"]                          # e.g. "data/za"
    CONTENT_DIR = r["content_dir"]                    # e.g. "content/za"
    WIRES_DIR = f"{CONTENT_DIR}/wires"
    ARTICLES_GLOB = f"{CONTENT_DIR}/articles/*.md"
    WIRES_GLOB = f"{CONTENT_DIR}/wires/*.md"
    INDEX_PATH = os.path.join(CONTENT_DIR, "articles", "index.json")
    CANON_BASE = f"https://mutapatimes.com{prefix}"
    CARD_URL_BASE = f"https://mutapatimes.com/img/cards{prefix}/news/"
    CARD_PATH_BASE = f"/img/cards{prefix}/news/"
    SPOTLIGHT_QUERY = r.get("spotlight_query", SPOTLIGHT_QUERY)
    API_COUNTRY = r.get("api_country", API_COUNTRY)
    CATEGORIES = r.get("category_queries", CATEGORIES)
    ALL_RSS_FEEDS = r.get("all_rss_feeds", ALL_RSS_FEEDS)
    GNEWS_QUERIES = r.get("gnews_queries", GNEWS_QUERIES)
    SPOTLIGHT_RSS = r.get("spotlight_rss", SPOTLIGHT_RSS)
    _ZW_KEYWORDS = r.get("keywords", _ZW_KEYWORDS)
    _ZW_SOURCES = r.get("sources", _ZW_SOURCES)
    print(f"[region] {REGION_CODE}: data={DATA_DIR} content={CONTENT_DIR} "
          f"canon={CANON_BASE}")


def _card_image_for(url):
    """Return public URL of the branded card for this article, used as a
    guaranteed-image fallback when the source image fails to load."""
    h = hashlib.md5((url or "").encode("utf-8")).hexdigest()[:12]
    return f"{CARD_URL_BASE}{h}.png"

GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "")
GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent"
GNEWS_API_KEY = os.environ.get("GNEWS_API_KEY", "")
NEWSDATA_API_KEY = os.environ.get("NEWSDATA_API_KEY", "")
NEWSAPI_API_KEY = os.environ.get("NEWSAPI_API_KEY", "")
MEDIASTACK_API_KEY = os.environ.get("MEDIASTACK_API_KEY", "")
PERIGON_API_KEY = os.environ.get("PERIGON_API_KEY", "")

# Minimum articles from cascade before stopping early
MIN_SPOTLIGHT_ARTICLES = 10

# Category-specific Google News RSS feeds (replace GNews API)
# Primary categories listed first — these are the editorial focus
CATEGORIES = {
    "business": [
        "https://news.google.com/rss/search?q=Zimbabwe+business+OR+Zimbabwe+economy+OR+Zimbabwe+finance+OR+Zimbabwe+investment+OR+Zimbabwe+mining&hl=en&gl=US&ceid=US:en",
    ],
    # NOTE: Crime + Politics intentionally excluded — editorial choice not
    # to cover those beats. See _infer_cms_category(): any article inferred
    # into Crime/Politics is dropped at import time.
    "policy": [
        "https://news.google.com/rss/search?q=Zimbabwe+policy+OR+Zimbabwe+regulation+OR+Zimbabwe+law+OR+Zimbabwe+reform+OR+Zimbabwe+sanctions+OR+Zimbabwe+SADC&hl=en&gl=US&ceid=US:en",
    ],
    "technology": [
        "https://news.google.com/rss/search?q=Zimbabwe+technology+OR+Zimbabwe+tech+OR+Zimbabwe+digital+OR+Zimbabwe+startup+OR+Zimbabwe+telecoms&hl=en&gl=US&ceid=US:en",
    ],
    "health": [
        "https://news.google.com/rss/search?q=Zimbabwe+health+OR+Zimbabwe+medical+OR+Zimbabwe+hospital&hl=en&gl=US&ceid=US:en",
    ],
    "entertainment": [
        "https://news.google.com/rss/search?q=Zimbabwe+entertainment+OR+Zimbabwe+music+OR+Zimbabwe+arts+OR+Zimbabwe+culture&hl=en&gl=US&ceid=US:en",
    ],
    "sports": [
        "https://news.google.com/rss/search?q=Zimbabwe+sports+OR+Zimbabwe+cricket+OR+Zimbabwe+football+OR+Zimbabwe+rugby&hl=en&gl=US&ceid=US:en",
    ],
    "science": [
        "https://news.google.com/rss/search?q=Zimbabwe+science+OR+Zimbabwe+research+OR+Zimbabwe+environment+OR+Zimbabwe+wildlife&hl=en&gl=US&ceid=US:en",
    ],
}

# All RSS feeds for description generation (same as config.js)
ALL_RSS_FEEDS = [
    "https://news.google.com/rss/search?q=Zimbabwe&hl=en&gl=US&ceid=US:en",
    "https://news.google.com/rss/search?q=Zimbabwe+news+today&hl=en&gl=US&ceid=US:en",
    "https://news.google.com/rss/search?q=Harare+OR+Bulawayo+OR+Mutare&hl=en&gl=US&ceid=US:en",
    "https://news.google.com/rss/search?q=Zimbabwe+politics+government+economy&hl=en&gl=US&ceid=US:en",
    "https://news.google.com/rss/search?q=site:zimlive.com+OR+site:newsday.co.zw+OR+site:herald.co.zw+OR+site:bulawayo24.com+OR+site:263chat.com&hl=en&gl=US&ceid=US:en",
    "https://news.google.com/rss/search?q=site:pindula.co.zw+OR+site:nehanda+radio+OR+site:newzimbabwe.com+OR+site:thezimbabwemail.com&hl=en&gl=US&ceid=US:en",
    "https://news.google.com/rss/search?q=Zimbabwe+local+news&hl=en&gl=US&ceid=US:en",
    "https://news.google.com/rss/search?q=Zimbabwe+business+sports+entertainment+health&hl=en&gl=US&ceid=US:en",
    "https://news.google.com/rss/search?q=Harare+Bulawayo+Gweru+Masvingo+Mutare+Chitungwiza&hl=en&gl=US&ceid=US:en",
    "https://news.google.com/rss/search?q=Zimbabwe+site:bbc.com+OR+site:reuters.com+OR+site:nytimes.com+OR+site:theguardian.com+OR+site:aljazeera.com+OR+site:ft.com+OR+site:economist.com+OR+site:bloomberg.com+OR+site:apnews.com&hl=en&gl=US&ceid=US:en",
]

# Raw GNews API query strings (URL-encoded at call time). ZW defaults; the
# region loader swaps these for the active edition.
GNEWS_QUERIES = [
    "Zimbabwe business economy finance investment",
    "Zimbabwe politics government policy reform",
    "Zimbabwe technology digital",
    "Zimbabwe",
    'Zimbabwe OR "Southern Africa" OR SADC',
]

# Reputable-source spotlight RSS (Google News site: queries). ZW defaults.
SPOTLIGHT_RSS = [
    "https://news.google.com/rss/search?q=Zimbabwe+site:bbc.com+OR+site:reuters.com+OR+site:nytimes.com+OR+site:theguardian.com+OR+site:aljazeera.com+OR+site:bloomberg.com+OR+site:apnews.com+OR+site:cnn.com&hl=en&gl=US&ceid=US:en",
    "https://news.google.com/rss/search?q=Zimbabwe+site:voanews.com+OR+site:africanews.com+OR+site:france24.com+OR+site:dw.com+OR+site:news24.com+OR+site:dailymaverick.co.za+OR+site:allafrica.com&hl=en&gl=US&ceid=US:en",
    'https://news.google.com/rss/search?q="Southern+Africa"+OR+SADC+OR+Zimbabwe+site:reuters.com+OR+site:bbc.com+OR+site:theguardian.com+OR+site:aljazeera.com&hl=en&gl=US&ceid=US:en',
]

MAX_NEW_DESCRIPTIONS = 10  # Cap per run to stay within Gemini free-tier rate limits


def fetch_url(url):
    """Fetch raw bytes from URL."""
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "MutapaTimes/1.0"})
        with urllib.request.urlopen(req, timeout=15) as resp:
            return resp.read()
    except Exception as e:
        print(f"    fetch error: {e}")
        return None


def parse_rss_feed(xml_bytes):
    """Parse Google News RSS XML into article dicts matching GNews format."""
    articles = []
    try:
        root = ET.fromstring(xml_bytes)
        for item in root.iter("item"):
            title_el = item.find("title")
            link_el = item.find("link")
            pub_el = item.find("pubDate")
            if title_el is None or link_el is None:
                continue

            raw_title = title_el.text or ""
            # Google News format: "Headline - Source Name"
            parts = raw_title.rsplit(" - ", 1)
            headline = parts[0].strip()
            source_name = parts[1].strip() if len(parts) > 1 else ""
            url = (link_el.text or "").strip()
            pub_date = (pub_el.text or "").strip() if pub_el is not None else ""

            if headline and url:
                articles.append({
                    "title": headline,
                    "url": url,
                    "description": "",
                    "publishedAt": pub_date,
                    "source": {"name": source_name, "url": ""},
                })
    except ET.ParseError as e:
        print(f"    XML parse error: {e}")
    return articles


def normalize_title(title):
    """Lowercase, strip punctuation/whitespace for comparison."""
    t = title.lower().strip()
    t = re.sub(r"[^\w\s]", "", t)          # strip punctuation
    t = re.sub(r"\s+", " ", t).strip()      # collapse whitespace
    return t


def titles_are_similar(t1, t2, threshold=0.65):
    """Check if two titles are about the same story using word overlap (Jaccard)."""
    w1 = set(normalize_title(t1).split())
    w2 = set(normalize_title(t2).split())
    if not w1 or not w2:
        return False
    # Also catch substring matches (wire stories with minor edits)
    n1, n2 = normalize_title(t1), normalize_title(t2)
    if n1 in n2 or n2 in n1:
        return True
    intersection = w1 & w2
    union = w1 | w2
    return len(intersection) / len(union) >= threshold


def deduplicate(articles, limit=10):
    """Deduplicate by URL AND title similarity, sort by date descending, return top N."""
    seen_urls = set()
    unique = []
    for a in articles:
        url = a.get("url", "")
        title = a.get("title", "")
        # Skip exact URL dupes
        if url and url in seen_urls:
            continue
        # Skip if a very similar headline already accepted
        if title and any(titles_are_similar(title, u.get("title", "")) for u in unique):
            continue
        if url:
            seen_urls.add(url)
        unique.append(a)
    unique.sort(key=lambda a: a.get("publishedAt", ""), reverse=True)
    return unique[:limit]


# Keywords that indicate an article is about Zimbabwe / relevant region
_ZW_KEYWORDS = [
    "zimbabwe", "harare", "bulawayo", "mutare", "gweru", "masvingo",
    "chitungwiza", "kwekwe", "kadoma", "chegutu", "chinhoyi", "bindura",
    "mnangagwa", "zanu", "zanupf", "mdc", "chamisa", "chiwenga",
    "mugabe",
    "zim", "zimra", "potraz", "rbz", "zimdollar", "zig", "ziggold",
    "sadc", "southern africa",
    "nyamandlovu", "hwange", "kariba", "victoria falls", "great zimbabwe",
    "mthuli ncube", "mushayavanhu",
]

# Zimbabwean publishers — articles from these sources pass without keyword check
_ZW_SOURCES = [
    "herald", "newsday", "zimbabwe mail", "bulawayo24", "263chat",
    "pindula", "nehanda", "newzimbabwe", "zimlive", "chronicle",
    "b-metro", "the standard", "daily news", "zbcnews", "cite",
    "the mutapa times",
]


def _parse_date(datestr):
    """Parse ISO 8601 or RFC 2822 date string into a timezone-aware datetime, or None."""
    from datetime import datetime, timezone
    if not datestr:
        return None
    # Try ISO 8601 first (API responses)
    try:
        return datetime.fromisoformat(datestr.replace("Z", "+00:00"))
    except (ValueError, TypeError):
        pass
    # Try RFC 2822 (RSS feeds: "Wed, 28 Nov 2018 12:00:00 GMT")
    try:
        from email.utils import parsedate_to_datetime
        return parsedate_to_datetime(datestr)
    except Exception:
        pass
    return None


# Patterns that indicate a homepage / landing page / recurring show, not a real article
_JUNK_TITLE_PATTERNS = [
    "latest breaking news",
    "latest news & updates",
    "live & breaking",
    "breaking world and u.s. news",
    "top stories today",
    "| latest news",
    "| breaking news",
    "| top stories",
    "| home",
    "live talk: the connection",
    "livetalk: the connection",
]


# Reject personal crime headlines before syndication, regardless of feed category.
PERSONAL_CRIME = re.compile(r"\b(?:rape[ds]?|raping|rapists?|gang[- ]?rape[ds]?|sexual(?:ly)?[- ](?:assault(?:ed|s|ing)?|abuse[ds]?|abusing|offen[cs]es?)|molest(?:ed|ing|ation|s)?|child (?:abuse|defilement)|defil(?:ed|ement|ing)|incest|domestic violence|wife[- ]beating|murder(?:ed|s|ing)?|homicide|manslaughter|armed robbery|kidnapp(?:ed|ing))\b", re.I)


def is_zw_relevant(article):
    """Check if an article is a real Zimbabwe story published within the last 30 days."""
    from datetime import datetime, timezone

    title = (article.get("title", "") or "").strip()

    if not title or PERSONAL_CRIME.search(title):
        return False

    # Reject homepage/landing-page titles (not real articles)
    title_lower = title.lower()
    if any(pat in title_lower for pat in _JUNK_TITLE_PATTERNS):
        return False

    # Reject articles older than 30 days (handles both ISO 8601 and RFC 2822)
    pub = article.get("publishedAt", "") or ""
    dt = _parse_date(pub)
    if dt:
        try:
            if (datetime.now(timezone.utc) - dt).days > 30:
                return False
        except Exception:
            pass

    raw_source = article.get("source") or ""
    if isinstance(raw_source, dict):
        raw_source = raw_source.get("name") or ""
    source = str(raw_source).lower()
    if any(s in source for s in _ZW_SOURCES):
        return True
    text = (title_lower + " " + ((article.get("description", "") or "")).lower())
    return any(kw in text for kw in _ZW_KEYWORDS)


def is_spotlight_relevant(article):
    """Stricter relevance for the homepage spotlight, which pulls broad foreign
    wires (Guardian/NYT q='<country>', reputable-source RSS). A culture review
    that merely name-drops the country in its body should NOT headline the
    edition. For non-default editions we therefore require the region term in
    the TITLE (or a regional source); the Zimbabwe default keeps its existing
    title+description behaviour unchanged, and the geo-scoped category feeds are
    untouched (they already query by country)."""
    if not is_zw_relevant(article):
        return False
    if REGION_CODE == _DEFAULT_REGION:
        return True
    raw_source = article.get("source") or ""
    if isinstance(raw_source, dict):
        raw_source = raw_source.get("name") or ""
    source = str(raw_source).lower()
    if any(s in source for s in _ZW_SOURCES):
        return True
    title_lower = (article.get("title", "") or "").lower()
    return any(kw in title_lower for kw in _ZW_KEYWORDS)


def generate_description(title, content=""):
    """Generate a 1-2 sentence summary using Gemini free tier with rate limiting."""
    if not GEMINI_API_KEY:
        return ""

    source_text = content[:1500] if content else title
    prompt = (
        "You are a Financial Times sub-editor writing a brief for the digest. "
        "Paraphrase the headline below into a 1-2 sentence summary (under 200 characters). "
        "Tone: authoritative, concise, matter-of-fact. No editorialising. "
        "Preserve the core meaning — do not add, speculate, or omit key facts. "
        "Do not start with 'This article' or 'The article'. "
        "Just state what happened or what is happening.\n\n"
        f"Headline: {title}\n"
        f"Context: {source_text}"
    )

    payload = json.dumps({
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"thinkingConfig": {"thinkingBudget": 0}, "maxOutputTokens": 100, "temperature": 0.2}
    }).encode("utf-8")

    try:
        req = urllib.request.Request(
            f"{GEMINI_URL}?key={GEMINI_API_KEY}",
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST"
        )
        with urllib.request.urlopen(req, timeout=15) as resp:
            result = json.loads(resp.read().decode("utf-8"))
            text = result["candidates"][0]["content"]["parts"][0]["text"].strip()
            text = text.strip('"\'')
            # Rate limit: wait 5s between calls (free tier ~15 RPM)
            time.sleep(5)
            return text[:250] if len(text) > 250 else text
    except urllib.error.HTTPError as e:
        if e.code == 429:
            # Don't retry — just skip this article and slow down for the next one
            print(f"    Rate limited, skipping: {title[:50]}")
            time.sleep(10)
        else:
            print(f"    Gemini error: {e}")
    except Exception as e:
        print(f"    Gemini error: {e}")
    return ""


def diplomat_articles(raw):
    """Read The Diplomat's WordPress feed without copying full articles."""
    from datetime import datetime, timezone
    from html import unescape

    if not raw:
        return []
    try:
        items = ET.fromstring(raw).findall("./channel/item")
    except ET.ParseError as exc:
        print(f"Skipping The Diplomat News: {exc}")
        return []
    articles = []
    seen = set()
    for item in items:
        url = item.findtext("link", "").strip()
        title = " ".join(item.findtext("title", "").split())
        dt = _parse_date(item.findtext("pubDate", ""))
        if not dt or not dt.tzinfo or dt > datetime.now(timezone.utc):
            continue
        if not re.fullmatch(r"https://thediplomat\.co\.zw/[a-zA-Z0-9_-]+/?", url) or url in seen:
            continue
        intro = item.findtext("description", "").split("The post <a")[0]
        intro = unescape(re.sub(r"<[^>]+>", " ", intro))
        row = dict(title=title, url=url, description=intro,
                   publishedAt=dt.astimezone(timezone.utc).isoformat(),
                   source={"name": "The Diplomat News", "url": "https://thediplomat.co.zw/"})
        if not is_zw_relevant(row) or _is_banned_topic(title):
            continue
        words = intro.split()
        row["description"] = " ".join(words[:20]) + ("…" if len(words) > 20 else "")
        seen.add(url)
        articles.append(row)
    return articles


def fetch_category(name, feed_urls):
    """Fetch Zimbabwe articles for a category via Google News RSS."""
    print(f"\n=== {name.upper()} ===")

    all_articles = []
    for feed_url in feed_urls:
        xml_data = fetch_url(feed_url)
        if xml_data:
            all_articles.extend(parse_rss_feed(xml_data))

    if not all_articles:
        print(f"  FAIL: {name} — no articles found")
        # Write empty so file exists
        outpath = os.path.join(DATA_DIR, f"{name}.json")
        with open(outpath, "w") as f:
            json.dump({"articles": []}, f)
        return False

    # Drop stale Google News resurfaces (it sometimes returns 5+ year-old
    # stories in the RSS feed for niche queries). is_zw_relevant() enforces
    # the 30-day publishedAt window.
    before = len(all_articles)
    all_articles = [a for a in all_articles if is_zw_relevant(a)]
    dropped = before - len(all_articles)
    if dropped:
        print(f"  >> filtered {dropped} stale/off-topic articles (kept {len(all_articles)})")

    articles = deduplicate(all_articles)

    outpath = os.path.join(DATA_DIR, f"{name}.json")
    with open(outpath, "w") as f:
        json.dump({"articles": articles}, f)
    print(f"  OK: {name} — {len(articles)} articles saved")
    return articles or []


def fetch_rss_descriptions():
    """Generate AI descriptions for main/sidebar RSS articles."""
    if not GEMINI_API_KEY:
        print("\n=== RSS DESCRIPTIONS ===")
        print("  SKIP: GEMINI_API_KEY not set")
        return

    print("\n=== RSS DESCRIPTIONS ===")

    # Load existing lookup to avoid re-generating
    lookup_path = os.path.join(DATA_DIR, "rss_descriptions.json")
    existing = {}
    if os.path.exists(lookup_path):
        try:
            with open(lookup_path) as f:
                existing = json.load(f)
        except (json.JSONDecodeError, IOError):
            existing = {}

    # Collect unique articles from all RSS feeds
    all_articles = {}
    for feed_url in ALL_RSS_FEEDS:
        xml_data = fetch_url(feed_url)
        if xml_data:
            for a in parse_rss_feed(xml_data):
                if a["url"] not in all_articles:
                    all_articles[a["url"]] = a["title"]

    print(f"  Found {len(all_articles)} unique RSS articles")

    # Generate descriptions for new articles (capped)
    new_count = 0
    descriptions = {}
    for url, title in all_articles.items():
        if url in existing and existing[url]:
            descriptions[url] = existing[url]
            continue
        if new_count >= MAX_NEW_DESCRIPTIONS:
            continue
        generated = generate_description(title)
        if generated:
            descriptions[url] = generated
            new_count += 1
            print(f"    AI desc: {title[:50]}...")

    with open(lookup_path, "w") as f:
        json.dump(descriptions, f)
    print(f"  OK: {len(descriptions)} descriptions ({new_count} new)")


def get_cms_spotlight_articles():
    """Scan content/articles/*.md (originals, CMS-editable) for articles
    with spotlight: true in frontmatter. Wires live in content/wires/
    and are not eligible to be Spotlight picks - they're handled by
    the reputable-source wire picker further up the pipeline."""
    import glob as glob_mod
    articles = []
    for filepath in sorted(glob_mod.glob(ARTICLES_GLOB)):
        try:
            with open(filepath) as f:
                content = f.read()
        except IOError:
            continue

        match = re.match(r'^---\s*\n(.*?)\n---\s*\n', content, re.DOTALL)
        if not match:
            continue

        meta = {}
        for line in match.group(1).split('\n'):
            idx = line.find(':')
            if idx == -1:
                continue
            key = line[:idx].strip()
            val = line[idx + 1:].strip().strip('"').strip("'")
            meta[key] = val

        if meta.get('spotlight', '').lower() != 'true':
            continue
        if meta.get('draft', '').lower() == 'true':
            continue

        slug = os.path.basename(filepath).replace('.md', '')
        # Honour the alternate spotlight title + image if set in
        # frontmatter (so the rail doesn't duplicate the Feature Story
        # banner). Mark feature_story so the sort below puts it first.
        articles.append({
            "title": meta.get('spotlight_title') or meta.get('title', ''),
            "description": meta.get('summary', ''),
            "url": "article.html?slug=" + slug,
            "image": meta.get('spotlight_image') or meta.get('image', ''),
            "publishedAt": meta.get('date', ''),
            "source": "The Mutapa Times",
            "cms": True,
            "feature_story": meta.get('feature_story', '').lower() == 'true',
        })
        print(f"  CMS spotlight: {meta.get('title', filepath)}")
    return articles


### ---------------------------------------------------------------------------
### Spotlight API fetchers — each returns list[dict] in standard schema or []
### Schema: {title, description, url, image, publishedAt, source}
### ---------------------------------------------------------------------------


### --- Direct publisher APIs (highest quality, used first) ---


def fetch_from_guardian():
    """Fetch Zimbabwe articles from The Guardian Open Platform API."""
    api_key = os.environ.get("GUARDIAN_API_KEY", "")
    if not api_key:
        print("  Guardian: API key not set, skipping")
        return []

    # Search for Zimbabwe content, show fields needed for spotlight
    url = (
        f"https://content.guardianapis.com/search"
        f"?q={urllib.parse.quote(SPOTLIGHT_QUERY)}&order-by=newest&page-size=20"
        f"&show-fields=headline,trailText,thumbnail,byline"
        f"&api-key={api_key}"
    )
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "MutapaTimes/1.0"})
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        if e.code == 429:
            print("  Guardian: rate limited (429)")
        else:
            print(f"  Guardian: HTTP error {e.code}")
        return []
    except Exception as e:
        print(f"  Guardian: error: {e}")
        return []

    results = data.get("response", {}).get("results", [])
    if not results:
        print("  Guardian: returned 0 articles")
        return []

    articles = []
    for r in results:
        fields = r.get("fields", {})
        articles.append({
            "title": fields.get("headline", r.get("webTitle", "")),
            "description": fields.get("trailText", ""),
            "url": r.get("webUrl", ""),
            "image": fields.get("thumbnail", ""),
            "publishedAt": r.get("webPublicationDate", ""),
            "source": "The Guardian",
        })

    print(f"  Guardian: {len(articles)} articles")
    return articles


def fetch_from_nyt():
    """Fetch Zimbabwe articles from NYT Article Search API."""
    api_key = os.environ.get("NYT_API_KEY", "")
    if not api_key:
        print("  NYT: API key not set, skipping")
        return []

    url = (
        f"https://api.nytimes.com/svc/search/v2/articlesearch.json"
        f"?q={urllib.parse.quote(SPOTLIGHT_QUERY)}&sort=newest&fl=headline,abstract,web_url,pub_date,multimedia,source"
        f"&api-key={api_key}"
    )
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "MutapaTimes/1.0"})
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        if e.code == 429:
            print("  NYT: rate limited (429)")
        else:
            print(f"  NYT: HTTP error {e.code}")
        return []
    except Exception as e:
        print(f"  NYT: error: {e}")
        return []

    docs = data.get("response", {}).get("docs", [])
    if not docs:
        print("  NYT: returned 0 articles")
        return []

    NYT_IMAGE_BASE = "https://static01.nyt.com/"
    articles = []
    for d in docs:
        headline = d.get("headline", {})
        title = headline.get("main", "") if isinstance(headline, dict) else str(headline)

        # Find the best image from multimedia array (items can be dicts or strings)
        image_url = ""
        media = [m for m in d.get("multimedia", []) if isinstance(m, dict)]
        for m in media:
            if m.get("subtype") in ("xlarge", "superJumbo", "master675"):
                image_url = NYT_IMAGE_BASE + m.get("url", "")
                break
        if not image_url:
            for m in media:
                if m.get("url"):
                    image_url = NYT_IMAGE_BASE + m.get("url", "")
                    break

        articles.append({
            "title": title,
            "description": d.get("abstract", ""),
            "url": d.get("web_url", ""),
            "image": image_url,
            "publishedAt": d.get("pub_date", ""),
            "source": "The New York Times",
        })

    print(f"  NYT: {len(articles)} articles")
    return articles


### --- Aggregator APIs (GNews, Newsdata, etc.) ---


def fetch_from_gnews():
    """Fetch Zimbabwe articles from GNews API (5 queries, up to 100 articles)."""
    if not GNEWS_API_KEY:
        print("  GNews: API key not set, skipping")
        return []

    reputable_domains = [
        "bbc.com", "bbc.co.uk", "reuters.com", "nytimes.com",
        "theguardian.com", "aljazeera.com", "ft.com", "economist.com",
        "bloomberg.com", "apnews.com", "washingtonpost.com", "cnn.com",
        "news.sky.com", "telegraph.co.uk", "independent.co.uk",
        "france24.com", "dw.com", "npr.org", "pbs.org", "abcnews.go.com",
        "time.com", "foreignpolicy.com", "theconversation.com",
        "voanews.com", "rfi.fr", "africanews.com",
        "allafrica.com", "dailymaverick.co.za", "mg.co.za",
        "news24.com", "theeastafrican.co.ke", "sabc.co.za",
        "nation.africa", "citizen.co.za", "ewn.co.za",
        "iol.co.za", "timeslive.co.za",
    ]

    queries = [urllib.parse.quote(q) for q in GNEWS_QUERIES]

    raw_articles = []
    for q in queries:
        url = (
            f"https://gnews.io/api/v4/search?q={q}&lang=en&max=20"
            f"&apikey={GNEWS_API_KEY}"
        )
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "MutapaTimes/1.0"})
            with urllib.request.urlopen(req, timeout=15) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            batch = data.get("articles", [])
            raw_articles.extend(batch)
            print(f"  GNews: {len(batch)} articles for query: {q[:40]}...")
        except urllib.error.HTTPError as e:
            if e.code == 429:
                print("  GNews: rate limited (429), stopping queries")
                break
            print(f"  GNews: HTTP error {e.code}")
        except Exception as e:
            print(f"  GNews: error: {e}")

    if not raw_articles:
        print("  GNews: returned 0 articles")
        return []

    print(f"\n  --- All {len(raw_articles)} raw headlines from GNews ---")
    for i, a in enumerate(raw_articles):
        src = a.get("source", {}).get("name", "?")
        title = a.get("title", "")[:100]
        print(f"  [{i+1:2d}] {src:<30s} | {title}")
    print("  ---\n")

    # Normalise and sort reputable sources first
    reputable = []
    others = []
    for a in raw_articles:
        item = {
            "title": a.get("title", ""),
            "description": a.get("description", ""),
            "url": a.get("url", ""),
            "image": a.get("image", ""),
            "publishedAt": a.get("publishedAt", ""),
            "source": a.get("source", {}).get("name", ""),
        }
        source_url = a.get("source", {}).get("url", "")
        if any(d in source_url for d in reputable_domains):
            reputable.append(item)
        else:
            others.append(item)
    return reputable + others


def fetch_from_newsdata():
    """Fetch Zimbabwe articles from Newsdata.io (1 query, up to 50 articles)."""
    if not NEWSDATA_API_KEY:
        print("  Newsdata.io: API key not set, skipping")
        return []

    url = (
        f"https://newsdata.io/api/1/latest?country={API_COUNTRY}&language=en"
        f"&q={urllib.parse.quote(SPOTLIGHT_QUERY)}&apikey={NEWSDATA_API_KEY}"
    )
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "MutapaTimes/1.0"})
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        if e.code == 429:
            print("  Newsdata.io: rate limited (429)")
        else:
            print(f"  Newsdata.io: HTTP error {e.code}")
        return []
    except Exception as e:
        print(f"  Newsdata.io: error: {e}")
        return []

    results = data.get("results", [])
    if not results:
        print("  Newsdata.io: returned 0 articles")
        return []

    normalized = []
    for a in results:
        normalized.append({
            "title": a.get("title", "") or "",
            "description": a.get("description", "") or "",
            "url": a.get("link", "") or "",
            "image": a.get("image_url", "") or "",
            "publishedAt": a.get("pubDate", "") or "",
            "source": a.get("source_name", "") or a.get("source_id", "") or "",
        })
    print(f"  Newsdata.io: {len(normalized)} articles fetched")
    return normalized


def fetch_from_newsapi():
    """Fetch Zimbabwe articles from NewsAPI.org (1 query, up to 50 articles)."""
    if not NEWSAPI_API_KEY:
        print("  NewsAPI.org: API key not set, skipping")
        return []

    url = (
        f"https://newsapi.org/v2/everything?q={urllib.parse.quote(SPOTLIGHT_QUERY)}&language=en"
        f"&sortBy=publishedAt&pageSize=50&apiKey={NEWSAPI_API_KEY}"
    )
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "MutapaTimes/1.0"})
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        if e.code == 429:
            print("  NewsAPI.org: rate limited (429)")
        elif e.code == 426:
            print("  NewsAPI.org: requires paid plan for this endpoint")
        else:
            print(f"  NewsAPI.org: HTTP error {e.code}")
        return []
    except Exception as e:
        print(f"  NewsAPI.org: error: {e}")
        return []

    if data.get("status") != "ok":
        print(f"  NewsAPI.org: status={data.get('status')}, message={data.get('message', '')}")
        return []

    raw_articles = data.get("articles", [])
    if not raw_articles:
        print("  NewsAPI.org: returned 0 articles")
        return []

    normalized = []
    for a in raw_articles:
        title = a.get("title", "") or ""
        if title == "[Removed]":
            continue
        source_obj = a.get("source", {}) or {}
        normalized.append({
            "title": title,
            "description": a.get("description", "") or "",
            "url": a.get("url", "") or "",
            "image": a.get("urlToImage", "") or "",
            "publishedAt": a.get("publishedAt", "") or "",
            "source": source_obj.get("name", "") or "",
        })
    print(f"  NewsAPI.org: {len(normalized)} articles fetched")
    return normalized


def fetch_from_mediastack():
    """Fetch Zimbabwe articles from Mediastack (1 query). NOTE: 100 requests/month."""
    if not MEDIASTACK_API_KEY:
        print("  Mediastack: API key not set, skipping")
        return []

    # Mediastack free tier uses HTTP only (no HTTPS)
    url = (
        f"http://api.mediastack.com/v1/news?access_key={MEDIASTACK_API_KEY}"
        f"&countries={API_COUNTRY}&languages=en&limit=50"
    )
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "MutapaTimes/1.0"})
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        if e.code == 429:
            print("  Mediastack: rate limited (429)")
        else:
            print(f"  Mediastack: HTTP error {e.code}")
        return []
    except Exception as e:
        print(f"  Mediastack: error: {e}")
        return []

    if "error" in data:
        print(f"  Mediastack: API error: {data['error'].get('message', '')}")
        return []

    raw_articles = data.get("data", [])
    if not raw_articles:
        print("  Mediastack: returned 0 articles")
        return []

    normalized = []
    for a in raw_articles:
        normalized.append({
            "title": a.get("title", "") or "",
            "description": a.get("description", "") or "",
            "url": a.get("url", "") or "",
            "image": a.get("image", "") or "",
            "publishedAt": a.get("published_at", "") or "",
            "source": a.get("source", "") or "",
        })
    print(f"  Mediastack: {len(normalized)} articles fetched")
    return normalized


def fetch_from_perigon():
    """Fetch Zimbabwe articles from Perigon (1 query). NOTE: 150 requests/month."""
    if not PERIGON_API_KEY:
        print("  Perigon: API key not set, skipping")
        return []

    url = (
        f"https://api.goperigon.com/v1/all?q={urllib.parse.quote(SPOTLIGHT_QUERY)}&language=en"
        f"&sortBy=date&size=50&apiKey={PERIGON_API_KEY}"
    )
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "MutapaTimes/1.0"})
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        if e.code == 429:
            print("  Perigon: rate limited (429)")
        else:
            print(f"  Perigon: HTTP error {e.code}")
        return []
    except Exception as e:
        print(f"  Perigon: error: {e}")
        return []

    raw_articles = data.get("articles", [])
    if not raw_articles:
        print("  Perigon: returned 0 articles")
        return []

    normalized = []
    for a in raw_articles:
        source_obj = a.get("source", {}) or {}
        normalized.append({
            "title": a.get("title", "") or "",
            "description": a.get("description", "") or "",
            "url": a.get("url", "") or "",
            "image": a.get("imageUrl", "") or "",
            "publishedAt": a.get("pubDate", "") or "",
            "source": source_obj.get("domain", "") or "",
        })
    print(f"  Perigon: {len(normalized)} articles fetched")
    return normalized


def fetch_from_rss():
    """Fetch spotlight articles from Google News RSS. Always works (no API key)."""
    print("  RSS fallback: fetching from Google News RSS...")
    spotlight_rss = SPOTLIGHT_RSS
    articles = []
    for rss_url in spotlight_rss:
        raw = fetch_url(rss_url)
        if raw:
            parsed = parse_rss_feed(raw)
            for a in parsed:
                src_name = a.get("source", {}).get("name", "") if isinstance(a.get("source"), dict) else a.get("source", "")
                articles.append({
                    "title": a.get("title", ""),
                    "description": a.get("description", ""),
                    "url": a.get("url", ""),
                    "image": "",
                    "publishedAt": a.get("publishedAt", ""),
                    "source": src_name,
                })
    print(f"  RSS fallback: {len(articles)} articles collected")
    return articles


def fetch_spotlight():
    """Fetch spotlight articles using multi-API cascade with RSS fallback."""
    print("\n=== SPOTLIGHT ===")

    # Reputable source keywords for filtering
    reputable_kw = [
        # International
        "bbc", "reuters", "nytimes", "new york times", "guardian", "al jazeera",
        "bloomberg", "ap news", "associated press", "financial times", "economist",
        "cnn", "washington post", "sky news", "france 24", "dw", "deutsche welle",
        "npr", "pbs", "abc news", "time magazine", "foreign policy", "the conversation",
        "voa", "voice of america", "rfi",
        "the independent", "the telegraph", "cbs news", "nbc news",
        "politico", "the atlantic", "axios", "euronews",
        # Africa-focused
        "africanews", "allafrica", "daily maverick", "mail & guardian", "news24",
        "the east african", "sabc", "nation africa", "the citizen", "eyewitness news",
        "iol", "timeslive", "sunday times",
        "africa confidential", "the africa report", "business day", "ground up",
        # Zimbabwe
        "herald",
    ]

    # --- API Cascade: try each publisher API until we have enough articles ---
    # Publisher APIs first (highest quality), then aggregators. The RSS
    # reputable-source scan runs AFTER this tier unconditionally so Reuters,
    # Bloomberg, BBC, AP — none of which we have API keys for — never get
    # missed even when Newsdata/Guardian fill the slate first.
    api_cascade = [
        (fetch_from_guardian,   "Guardian"),
        (fetch_from_nyt,        "NYT"),
        (fetch_from_gnews,      "GNews"),
        (fetch_from_newsdata,   "Newsdata.io"),
        (fetch_from_newsapi,    "NewsAPI.org"),
        (fetch_from_mediastack, "Mediastack"),
        (fetch_from_perigon,    "Perigon"),
    ]

    articles = []
    source_used = "none"

    for fetcher, name in api_cascade:
        result = fetcher()
        if result:
            # Filter out non-Zimbabwe articles (game trailers, foreign sports, etc.)
            before = len(result)
            result = [a for a in result if is_spotlight_relevant(a)]
            if before != len(result):
                print(f"  >> {name}: {before - len(result)} non-Zimbabwe articles filtered out")
            for a in result:
                a["_source_api"] = name
            articles.extend(result)
            if not source_used or source_used == "none":
                source_used = name
            else:
                source_used += f" + {name}"
            print(f"  >> {name}: {len(result)} articles (total: {len(articles)})")
            if len(articles) >= MIN_SPOTLIGHT_ARTICLES:
                print(f"  >> Sufficient articles ({len(articles)}) — skipping remaining APIs")
                break

    # --- Mandatory: reputable-source RSS scan (Reuters/Bloomberg/BBC/AP) ---
    # This NEVER short-circuits. Google News RSS site: queries are the only
    # way we see Reuters / Bloomberg / BBC / AP content, since we don't have
    # API keys for those publishers. Always run it so a fresh Reuters story
    # can land in the spotlight on every refresh.
    print("  >> Running mandatory reputable-RSS scan…")
    rss_result = fetch_from_rss()
    if rss_result:
        before = len(rss_result)
        rss_result = [a for a in rss_result if is_spotlight_relevant(a)]
        if before != len(rss_result):
            print(f"  >> RSS reputable: {before - len(rss_result)} non-Zimbabwe articles filtered out")
        for a in rss_result:
            a["_source_api"] = "RSS reputable"
        articles.extend(rss_result)
        source_used += " + RSS reputable" if source_used != "none" else "RSS reputable"
        print(f"  >> RSS reputable: {len(rss_result)} articles (total: {len(articles)})")

    if not articles:
        print("  FAIL: no articles from any API or RSS — writing empty spotlight")
        outpath = os.path.join(DATA_DIR, "spotlight.json")
        with open(outpath, "w") as f:
            json.dump({"articles": [], "more": []}, f)
        return

    # Load existing spotlight to preserve stories that are still fresh
    outpath = os.path.join(DATA_DIR, "spotlight.json")
    existing = []
    if os.path.exists(outpath):
        try:
            with open(outpath) as f:
                prev = json.load(f)
                existing = prev.get("articles", []) + prev.get("more", [])
        except (json.JSONDecodeError, IOError):
            existing = []

    # Filter existing/cached articles through relevance check too (purges stale junk)
    existing = [a for a in existing if is_spotlight_relevant(a)]

    # Merge: new articles first, then existing ones (deduped by URL + title similarity)
    seen_urls = set()
    merged = []
    for a in articles + existing:
        url = a.get("url", "")
        title = a.get("title", "")
        if url in seen_urls:
            continue
        if title and any(titles_are_similar(title, m.get("title", "")) for m in merged):
            continue
        seen_urls.add(url)
        # Drop articles older than 30 days (handles ISO 8601 + RFC 2822)
        dt = _parse_date(a.get("publishedAt", ""))
        if dt:
            from datetime import datetime, timezone
            try:
                age_days = (datetime.now(timezone.utc) - dt).days
                if age_days > 30:
                    continue
                # Obituaries age out faster — they sit oddly on the front
                # page once the moment has passed.
                title_lc = (a.get("title") or "").lower()
                if "obituary" in title_lc and age_days > 3:
                    continue
            except Exception:
                pass
        merged.append(a)

    # Sort by date (newest first)
    merged.sort(key=lambda a: a.get("publishedAt", ""), reverse=True)

    reputable_merged = [a for a in merged if any(d in a.get("source", "").lower() for d in reputable_kw)]
    # Float articles with images to the top (stable sort preserves date order within each group)
    reputable_merged.sort(key=lambda a: (0 if a.get("image", "").strip() else 1))
    others_merged = []
    for a in merged:
        if a in reputable_merged:
            continue
        if any(titles_are_similar(a.get("title", ""), r.get("title", "")) for r in reputable_merged):
            continue
        others_merged.append(a)

    print(f"  Reputable matches: {len(reputable_merged)}, Non-reputable: {len(others_merged)}")
    for a in reputable_merged[:10]:
        print(f"    PASS: {a.get('source', '?'):<30s} | {a.get('title', '')[:80]}")

    # Spotlight requires images — drop anything without an image URL,
    # EXCEPT for tier-1 wires (Reuters, Bloomberg, BBC, AP, FT, Economist,
    # WSJ, Washington Post, Al Jazeera). Google News RSS doesn't carry
    # thumbnails for those, but the branded butter card stamped later at
    # `card_image` fills in. Without this bypass, Reuters/Bloomberg
    # coverage of Zimbabwe gets silently dropped from spotlight.
    TIER1_WIRES = (
        "reuters", "bloomberg", "bbc", "ap news", "associated press",
        "financial times", "ft.com", "economist", "wsj",
        "wall street journal", "washington post", "al jazeera",
    )

    def _has_image(a):
        img = (a.get("image") or "").strip()
        if bool(img) and not img.startswith("data:"):
            return True
        src_raw = a.get("source") or ""
        if isinstance(src_raw, dict):
            src_raw = src_raw.get("name") or ""
        src = str(src_raw).lower()
        return any(tier in src for tier in TIER1_WIRES)

    reputable_with_images = [a for a in reputable_merged if _has_image(a)]
    others_with_images = [a for a in others_merged if _has_image(a)]
    dropped = (len(reputable_merged) - len(reputable_with_images)) + (len(others_merged) - len(others_with_images))
    if dropped:
        print(f"  Filtered {dropped} articles missing images out of spotlight")

    # Spotlight rail is capped at three. CMS-flagged originals get the
    # top slots; reputable wires fill the remainder. Anything else
    # (extra CMS items, extra reputable wires, non-reputable) drops to
    # the green 'more' section below.
    SPOTLIGHT_CAP = 3
    cms_spotlight = get_cms_spotlight_articles()

    # Sort CMS spotlight: feature_story first, then by publishedAt desc.
    def _cms_sort_key(a):
        try:
            from datetime import datetime as _dt
            d = a.get("publishedAt", "")
            ts = _dt.fromisoformat(d.replace("Z", "+00:00")).timestamp() if d else 0
        except Exception:
            ts = 0
        return (not a.get("feature_story"), -ts)
    cms_spotlight = sorted(cms_spotlight, key=_cms_sort_key)

    spotlight = cms_spotlight[:SPOTLIGHT_CAP]
    remaining = SPOTLIGHT_CAP - len(spotlight)
    cms_urls = {c.get("url") for c in cms_spotlight}
    if remaining > 0:
        wire_picks = [a for a in reputable_with_images if a.get("url") not in cms_urls][:remaining]
        spotlight = spotlight + wire_picks

    cms_overflow = cms_spotlight[SPOTLIGHT_CAP:]
    overflow_reputable = [a for a in reputable_with_images if a.get("url") not in {s.get("url") for s in spotlight}][:18]
    more = cms_overflow + (others_with_images[:15] if others_with_images else overflow_reputable[:15])

    if not spotlight:
        print("  WARN: no reputable articles found — spotlight will be empty")

    # Import all spotlight + overflow articles into CMS as wire content.
    # Previously we excluded RSS-fallback articles, but that left articles.html
    # starved when API quotas were exhausted (RSS is most of the volume).
    # write_articles_to_cms() dedupes by URL so re-imports are safe.
    write_articles_to_cms(merged, label="CMS WIRE IMPORT (spotlight)")

    # Stamp every item with the branded card URL so the front-end has a
    # guaranteed image to fall back to when the source photo 404s/hotlink-blocks.
    for a in spotlight + more:
        if a.get("url"):
            a["card_image"] = _card_image_for(a["url"])

    with open(outpath, "w") as f:
        json.dump({"articles": spotlight, "more": more}, f)
    print(f"  OK: {len(spotlight)} spotlight + {len(more)} more ({source_used})")


def update_archive(new_articles):
    """Append new articles to archive.json, deduplicating by URL and title similarity."""
    archive_path = os.path.join(DATA_DIR, "archive.json")
    existing = []
    if os.path.exists(archive_path):
        try:
            with open(archive_path) as f:
                existing = json.load(f).get("articles", [])
        except (json.JSONDecodeError, IOError):
            existing = []

    # Build URL index of existing archive
    seen_urls = {a.get("url", "") for a in existing if a.get("url")}

    added = 0
    for a in new_articles:
        if PERSONAL_CRIME.search(a.get("title") or ""):
            continue
        url = a.get("url", "")
        title = a.get("title", "")
        if not url or url in seen_urls:
            continue
        # Skip near-duplicate headlines already in archive
        if title and any(titles_are_similar(title, e.get("title", "")) for e in existing[-200:]):
            continue
        seen_urls.add(url)
        existing.append(a)
        added += 1

    # Sort by date descending
    existing.sort(key=lambda a: a.get("publishedAt", ""), reverse=True)

    with open(archive_path, "w") as f:
        json.dump({"articles": existing}, f)
    print(f"\n=== ARCHIVE ===")
    print(f"  Added {added} new articles, total archive: {len(existing)}")


### ---------------------------------------------------------------------------
### CMS wire article import
### ---------------------------------------------------------------------------

# Category inference rules — mirrors js/config.js CATEGORY_RULES
# Editorial choice: no Crime, no Politics. These keyword sets exist so we
# can recognise an article that drifts into those beats and DROP it at
# import time (see write_articles_to_cms).
_BANNED_CATEGORY_KEYWORDS = {
    "Crime": ["arrest", "police", "court", "murder", "crime", "prison", "jail", "suspect", "charged", "robbery", "fraud", "corruption", "trial", "convicted", "shooting", "stolen", "detained", "bail"],
    "Politics": ["politics", "political", "election", "parliament", "government", "minister", "president", "opposition", "zanu", "mdc", "ccc ", "party vote", "campaign", "diplomat", "embassy", "mnangagwa", "chamisa", "mugabe", "senator", "cabinet", "coalition", "constitutional amendment", "constitution amendment", "cab3", "cab 3", "amendment bill", "amendment no.3", "amendment no 3", "amendment number 3", "amendment no3", "term limit", "term extension", "2030 agenda", "2030 bill", "2030 plot", "ed2030", "constitutional coup", "7-year term", "seven-year term"],
    # Road-fatality coverage is off the editorial menu (same logic as Crime).
    # Phrase-based to avoid false positives on "Crash Game" / "stock crash".
    "Accidents": [
        "road crash", "bus crash", "horror crash", "fatal crash", "deadly crash",
        "horror road", "road accident", "bus accident", "horror accident",
        "fatal accident", "head-on collision", "head on collision",
        "killed in crash", "killed in a crash", "killed in accident",
        "killed in an accident", "killed in collision", "killed in road",
        "killed in a road", "perish in road", "perish in crash",
        "road fatalities", "road fatality", "bus overturn", "fatal collision",
        "highway crash", "highway accident", "minibus crash", "kombi crash",
        "kombi accident", "truck collision", "truck plunge",
    ],
}

_CMS_CATEGORY_RULES = [
    ("Business", ["economy", "economic", "business", "trade", "inflation", "currency", "dollar", "market", "stock", "bank", "finance", "investment", "gdp", "revenue", "profit", "company", "mining", "export", "import", "tax", "budget", "debt", "imf", "reserve", "industry", "commerce", "entrepreneur"]),
    ("Policy", ["policy", "regulation", "reform", "legislation", "bill", "amendment", "sanctions", "sadc", "african union", "treaty", "compliance", "governance", "mandate", "directive", "statutory"]),
    ("Tech", ["technology", "digital", "internet", "mobile", "app", "startup", "cyber", "software", "ai ", "telecom", "econet", "telecash", "fintech", "innovation"]),
    ("Health", ["health", "hospital", "disease", "covid", "cholera", "malaria", "medical", "doctor", "vaccine", "outbreak", "patient", "clinic", "drug", "treatment", "who", "death toll", "epidemic"]),
    ("Sport", ["cricket", "football", "soccer", "rugby", "match", "score", "championship", "tournament", "athlete", "stadium", "coach", "team", "league", "olympic", "fifa", "icc", "qualifier", "wicket", "goal"]),
    ("Culture", ["music", "film", "artist", "culture", "festival", "concert", "album", "entertainment", "award", "celebrity", "dance", "theatre", "theater"]),
    ("Environment", ["climate", "drought", "flood", "wildlife", "conservation", "environment", "cyclone", "rainfall", "dam", "water crisis", "deforestation", "national park", "safari", "poach"]),
    ("Education", ["school", "university", "student", "teacher", "education", "exam", "graduate", "scholarship", "literacy"]),
]


def _is_banned_topic(title, description=""):
    """True when an article looks like Crime or Politics. Used to skip
    imports — those beats are off the editorial menu."""
    if PERSONAL_CRIME.search(title or ""):
        return True
    t = " " + (title or "").lower() + " " + (description or "").lower() + " "
    for words in _BANNED_CATEGORY_KEYWORDS.values():
        if any(w in t for w in words):
            return True
    return False


def _slugify(text, max_len=60):
    """Convert text to a URL-safe slug."""
    s = text.lower().strip()
    s = re.sub(r'[^\w\s-]', '', s)
    s = re.sub(r'[\s_]+', '-', s)
    s = re.sub(r'-+', '-', s).strip('-')
    return s[:max_len].rstrip('-')


def _infer_cms_category(title):
    """Infer CMS category from title keywords (mirrors frontend inferCategory)."""
    t = " " + title.lower() + " "
    for tag, words in _CMS_CATEGORY_RULES:
        for w in words:
            if w in t:
                return tag
    return "Business"  # default for Zimbabwe news


def _get_existing_source_urls():
    """Scan both content/articles (originals) and content/wires
    (auto-imported archive) for source_url values, so we never
    re-import an article we already have anywhere on disk."""
    import glob as glob_mod
    urls = set()
    for filepath in (glob_mod.glob(ARTICLES_GLOB)
                     + glob_mod.glob(WIRES_GLOB)):
        try:
            with open(filepath) as f:
                for line in f:
                    if line.startswith("---") and urls:
                        break
                    if line.startswith("source_url:"):
                        val = line.split(":", 1)[1].strip().strip('"').strip("'")
                        if val:
                            urls.add(val)
        except IOError:
            continue
    return urls


def write_articles_to_cms(api_articles, label="CMS WIRE IMPORT", category_hint=None):
    """Import wire articles as CMS markdown files.

    All articles are written with source_type: wire so they are never
    displayed as original Mutapa Times content. Wires now land in
    content/wires/ (not content/articles/) so they don't crowd the
    CMS editor. category_hint, if given, overrides title-based
    inference (used by category RSS imports where we already know
    the bucket).
    """
    from datetime import datetime, timezone
    print(f"\n=== {label} ===")
    cms_dir = WIRES_DIR
    os.makedirs(cms_dir, exist_ok=True)

    existing_urls = _get_existing_source_urls()
    # The article index lives in <content>/articles/index.json regardless
    # of which folder a given .md actually sits in - the front-end JS
    # (js/articles.js) fetches that single path, so all entries (both
    # originals and wires) must be merged into it.
    index_path = INDEX_PATH
    os.makedirs(os.path.dirname(index_path), exist_ok=True)
    # Slugs of articles newly written in this run — used after the loop to
    # ping IndexNow so each one gets indexed within minutes.
    new_slugs_this_run = []
    # New format: array of metadata objects (one entry per article).
    # Old format was an array of filenames — handle the migration by
    # promoting any string entries to dicts as we go.
    try:
        with open(index_path) as f:
            index = json.load(f)
    except (IOError, json.JSONDecodeError):
        index = []
    if index and isinstance(index[0], str):
        # Legacy data: drop and rebuild from on-disk frontmatter at end of run.
        index = []
    # Stored slug format is "<date_prefix>-<bare_slug>" (see the
    # index.append below). Seed the dedup set in that same shape so the
    # subsequent check actually matches existing entries — the old code
    # seeded with dated slugs but compared against bare slugs, which
    # made every existing entry invisible to dedup and the same article
    # got re-appended once per category run.
    indexed_slugs = {e.get("slug") for e in index if isinstance(e, dict)}
    # Also pre-compute normalised existing wire titles so we can catch
    # the case where the same wire article surfaces with two different
    # URLs from two different feeds within the same run.
    def _norm_title_outer(s):
        return re.sub(r"[^a-z0-9]+", "", (s or "").lower())
    existing_wire_titles_by_date = {}
    for e in index:
        if not isinstance(e, dict):
            continue
        nt_existing = _norm_title_outer(e.get("title", ""))
        d = (e.get("date") or "")[:10]
        if nt_existing and d:
            existing_wire_titles_by_date.setdefault(d, set()).add(nt_existing)

    imported = 0
    # Match either a reporter contact email (jsmith@herald.co.zw) or
    # newsroom mailto links. Source descriptions sometimes embed these,
    # and they leak into our captions, body, summary and feed.
    email_re = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")

    def _scrub(s):
        if not s:
            return s
        s = email_re.sub("", s)
        s = re.sub(r"[ \t]+", " ", s)
        s = re.sub(r"\s+([,.;:])", r"\1", s)
        return s.strip()

    for a in api_articles:
        url = a.get("url", "")
        title = _scrub(a.get("title", ""))
        image = (a.get("image") or "").strip()
        desc = _scrub((a.get("description") or "").strip())
        # source comes through as either a string (Guardian/NYT/etc.) or as
        # {"name": ..., "url": ...} (NewsAPI / Google News RSS shape).
        raw_source = a.get("source") or ""
        if isinstance(raw_source, dict):
            source = (raw_source.get("name") or "").strip()
        else:
            source = str(raw_source).strip()

        if not url or not title:
            continue
        if url in existing_urls:
            continue
        # Never re-import our own published content from a Google News
        # crawl. The RSS surfaces mutapatimes.com a few hours after we
        # publish; without this guard, every original piece gets a wire
        # duplicate with a broken 'Read original article' link.
        url_lower = url.lower()
        if 'mutapatimes.com' in url_lower or url_lower.startswith('article.html?') or url_lower.startswith('/article.html?'):
            continue
        # Editorial filter: skip Crime + Politics beats entirely.
        if _is_banned_topic(title, desc):
            continue
        # Title-based dedupe across all source types. Previously this
        # only checked against source_type == 'original', so the same
        # wire piece surfacing from two different category feeds with
        # different URLs would re-import. We now drop it whenever a
        # matching title already exists, regardless of source_type.
        nt = _norm_title_outer(title)
        if nt and any(_norm_title_outer(e.get('title','')) == nt
                      for e in index if isinstance(e, dict)):
            continue

        # Parse date for slug and frontmatter
        dt = _parse_date(a.get("publishedAt", ""))
        if not dt:
            dt = datetime.now(timezone.utc)
        date_str = dt.strftime("%Y-%m-%dT%H:%M:%S.000Z")
        date_prefix = dt.strftime("%Y-%m-%d")

        slug = _slugify(title)
        dated_slug = f"{date_prefix}-{slug}"
        filename = f"{date_prefix}-{slug}.md"
        filepath = os.path.join(cms_dir, filename)

        # Belt-and-braces: also dedupe by the dated slug itself, since
        # the title check above misses normalisation drift (e.g. one
        # feed adds "- The Herald" suffix while another doesn't, but
        # _slugify collapses both to the same stem).
        if dated_slug in indexed_slugs:
            continue

        # Skip if file already exists
        if os.path.exists(filepath):
            continue

        category = category_hint or _infer_cms_category(title)
        # Escape quotes in YAML values
        safe_title = title.replace('"', '\\"')
        safe_desc = desc[:280].replace('"', '\\"') if desc else safe_title[:280]

        body_lines = []
        if desc:
            body_lines.append(desc)
            body_lines.append("")
        body_lines.append(f"*Originally published by {source}.*")
        body_lines.append(f"[Read original article]({url})")
        body = "\n".join(body_lines)

        frontmatter = f'''---
title: "{safe_title}"
date: {date_str}
author: {source}
category: {category}
image: {image}
summary: "{safe_desc}"
featured: false
headline_position: 0
source_url: "{url}"
source_type: wire
spotlight: false
---

{body}
'''

        with open(filepath, "w") as f:
            f.write(frontmatter)

        if dated_slug not in indexed_slugs:
            # Card path matches build_feed_cards.py's hash for CMS articles
            # (md5 of the canonical mutapatimes.com URL).
            canonical = f"{CANON_BASE}/articles/{dated_slug}.html"
            card_hash = hashlib.md5(canonical.encode("utf-8")).hexdigest()[:12]
            index.append({
                "slug": dated_slug,
                "title": title,
                "date": date_str,
                "category": category,
                "author": source,
                "summary": desc[:280] if desc else "",
                "source_type": "wire",
                "image": image,
                "card_image": f"{CARD_PATH_BASE}{card_hash}.png",
                "featured": False,
            })
            # Track the dated slug so the next iteration in this loop
            # AND the dated-slug check at the top of the loop both work.
            indexed_slugs.add(dated_slug)
            # Update the title set so a follow-up surfacing of the same
            # title (different URL, same date) hits the title dedup.
            existing_wire_titles_by_date.setdefault(date_prefix, set()).add(nt)
            new_slugs_this_run.append(dated_slug)
        existing_urls.add(url)
        imported += 1
        print(f"  Imported: {source} — {title[:60]}")

    # Sort newest-first by date so the front-end can render without sorting.
    index.sort(key=lambda e: (e.get("date") or "") if isinstance(e, dict) else "", reverse=True)
    with open(index_path, "w") as f:
        json.dump(index, f, separators=(",", ":"))

    print(f"  Total imported this run: {imported}")

    # IndexNow: tell Bing/Yandex/etc. about every newly imported article
    # so they crawl + index within minutes instead of waiting for the next
    # sitemap sweep. Idempotent — pings are deduped against past runs.
    #
    # GATED to the default region. Non-default editions (e.g. /za) are NOT
    # announced to search engines until they are explicitly flipped to
    # indexable (the Phase 3 sign-off gate); pinging /za URLs now would
    # surface an unfinished edition. Remove this guard at /za go-live.
    if new_slugs_this_run and REGION_CODE == _DEFAULT_REGION:
        try:
            from indexnow_ping import ping_urls
            urls = [f"{CANON_BASE}/articles/{s}.html"
                    for s in new_slugs_this_run]
            ping_urls(urls)
        except Exception as e:
            print(f"  IndexNow ping skipped: {e}")


def import_guardian_nyt_to_cms():
    """Fetch ALL Guardian and NYT Zimbabwe articles and import them to CMS.

    Articles are interleaved (NYT first in each pair, as the more reputable
    source) so the CMS doesn't end up with a block of one source at the top.
    All articles are written as wire (source_type: wire).
    """
    print("\n=== GUARDIAN + NYT FULL IMPORT ===")

    guardian = fetch_from_guardian()
    guardian = [a for a in guardian if is_spotlight_relevant(a)] if guardian else []
    print(f"  Guardian: {len(guardian)} Zimbabwe articles")

    nyt = fetch_from_nyt()
    nyt = [a for a in nyt if is_spotlight_relevant(a)] if nyt else []
    print(f"  NYT: {len(nyt)} Zimbabwe articles")

    # Interleave with NYT first in each pair (more reputable)
    wire_articles = []
    gi, ni = 0, 0
    while gi < len(guardian) or ni < len(nyt):
        if ni < len(nyt):
            wire_articles.append(nyt[ni])
            ni += 1
        if gi < len(guardian):
            wire_articles.append(guardian[gi])
            gi += 1

    if wire_articles:
        write_articles_to_cms(wire_articles, label="CMS WIRE IMPORT (Guardian + NYT)")
    else:
        print("  No Guardian/NYT articles to import")


def main(region=None):
    if region is None:
        import argparse
        parser = argparse.ArgumentParser(description="Fetch news for a region edition.")
        parser.add_argument("--region", default=_DEFAULT_REGION,
                            help="Region code (zw=default/root, za=South Africa).")
        args = parser.parse_args()
        region = args.region
    _load_region(region)

    os.makedirs(DATA_DIR, exist_ok=True)

    # Fetch category articles from Google News RSS
    all_new = []
    if region == "zw":
        all_new.extend(diplomat_articles(fetch_url("https://thediplomat.co.zw/feed/")))
    # Categories come from Google News and feed both data/{cat}.json (used by
    # the homepage feed) AND content/articles/ (used by /articles.html).
    # Map fetch_news category labels to the category buckets shown in the
    # articles UI (Title-cased to match articles.html chip labels).
    CATEGORY_LABEL_MAP = {
        "business": "Business",
        "technology": "Tech",
        "entertainment": "Culture",
        "sports": "Sport",
        "science": "Tech",
        "health": "Health",
        "politics": "Politics",
        "policy": "Policy",
    }
    for name, feeds in CATEGORIES.items():
        result = fetch_category(name, feeds)
        if result:
            all_new.extend(result)
            # Also import these to the CMS so /articles.html has volume.
            cat_label = CATEGORY_LABEL_MAP.get(name, name.title())
            write_articles_to_cms(
                result,
                label=f"CMS WIRE IMPORT ({name})",
                category_hint=cat_label,
            )

    # Import ALL Guardian + NYT articles to CMS as wire content
    import_guardian_nyt_to_cms()

    # Fetch spotlight articles from multi-API cascade
    fetch_spotlight()

    # Append all new articles to persistent archive
    update_archive(all_new)

    # NOTE: AI preview generation (fetch_rss_descriptions) is deliberately
    # NOT called here. Its per-article Gemini rate-limit sleeps pushed this
    # job past the 15-minute timeout, cancelling the run and stalling the
    # news feeds + autoposting. If reinstated, run it in a SEPARATE workflow
    # so it can never block the news pipeline. Homepage previews fall back to
    # the dedup-merge in js/config.js (no AI needed).

    print("\nDone.")


if __name__ == "__main__":
    main()
