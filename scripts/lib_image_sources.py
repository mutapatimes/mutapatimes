#!/usr/bin/env python3
"""
Real-photo sources for story images: Wikimedia Commons and Unsplash.

commons_photo(query, must, pick_key) -> photo dict or None
unsplash_photo(query, pick_key)       -> photo dict or None

A photo dict is {"url", "width", "height", "credit", "credit_html",
"license", "source_url", "provider"}. Results are cached in
data/image-cache.json (committed by the news job) so each query hits the
network at most once every CACHE_DAYS days.

Commons: only freely licensed bitmaps (CC0, public domain, CC BY, CC BY-SA;
never NC or ND), landscape, at least MIN_W wide, whose file title contains the
required words, and that are not maps, flags, emblems, logos or diagrams.
Images are hotlinked from upload.wikimedia.org at 1600px with attribution.

Unsplash: needs UNSPLASH_ACCESS_KEY (skipped without it). Follows the API
guidelines: hotlink the returned URL, credit "Photo by X on Unsplash" with
links, and call the download_location endpoint when a photo is used.

Requests identify as a generic client; set IMAGE_USER_AGENT to add contact
details if Wikimedia asks for them.
"""
import hashlib
import html
import json
import os
import re
import time

import requests

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE = os.path.join(ROOT, "data", "image-cache.json")
CACHE_DAYS = 30
MIN_W, MIN_H = 1200, 600
UA = os.environ.get("IMAGE_USER_AGENT", "news-image-picker/1.0 (python-requests)")
COMMONS_API = "https://commons.wikimedia.org/w/api.php"
UNSPLASH_API = "https://api.unsplash.com"
UTM = "utm_source=mutapa_times&utm_medium=referral"

OK_LICENSE = re.compile(r"^(cc0|public domain|pd\b|cc by(-sa)? [0-9.]+|cc by(-sa)?$)", re.I)
BAD_TITLE = re.compile(r"\b(map|maps|locator|location|flag|flags|coat of arms|emblem|seal|logo|"
                       r"diagram|chart|graph|svg|stamp|banknote|coin|signature|plan|scan|montage|collage|"
                       r"sculpture|statue detail|interior detail)\b", re.I)
PEOPLE_TITLE = re.compile(r"\b(people|person|movers|shakers|man|men|woman|women|boy|boys|girl|girls|"
                          r"child|children|kids|vendor|vendors|portrait|family|families|worker|workers)\b", re.I)
# Photos of events or groups show real people at an unrelated occasion.
EVENT_TITLE = re.compile(r"(wiki|launch|meetup|meet-up|workshop|conference|summit|forum|ceremony|"
                         r"rally|protest|march|funeral|wedding|party|students|class|team|group|"
                         r"crowd|delegation|visit|meeting|award|selfie|editathon|edit-a-thon)", re.I)

_cache = None


def _load():
    global _cache
    if _cache is None:
        try:
            _cache = json.load(open(CACHE))
        except (FileNotFoundError, ValueError):
            _cache = {}
    return _cache


def _save():
    if _cache is not None:
        os.makedirs(os.path.dirname(CACHE), exist_ok=True)
        with open(CACHE, "w") as f:
            json.dump(_cache, f, indent=0, sort_keys=True, ensure_ascii=False)


def _cached(key, fetch, offline=False):
    c = _load()
    hit = c.get(key)
    if hit and time.time() - hit.get("t", 0) < CACHE_DAYS * 86400:
        return hit.get("r")
    if offline:
        return hit.get("r") if hit else None
    try:
        r = fetch()
    except Exception as e:  # network trouble never breaks a build
        print(f"  image source error for {key}: {e}")
        return hit.get("r") if hit else None
    c[key] = {"t": int(time.time()), "r": r}
    _save()
    return r


_last_call = [0.0]


def _get(url, **kw):
    """GET with at most one request a second and polite retries on 429/503."""
    for attempt in range(4):
        wait = 1.0 - (time.time() - _last_call[0])
        if wait > 0:
            time.sleep(wait)
        _last_call[0] = time.time()
        r = requests.get(url, **kw)
        if r.status_code not in (429, 503):
            r.raise_for_status()
            return r
        retry = r.headers.get("Retry-After", "")
        time.sleep(min(int(retry) if retry.isdigit() else 5 * (attempt + 1), 60))
    r.raise_for_status()
    return r


def _pick(items, pick_key):
    if not items:
        return None
    top = items[:3]
    h = int(hashlib.md5((pick_key or "").encode("utf-8")).hexdigest()[:8], 16)
    return top[h % len(top)]


def _plain(s):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", s or ""))).strip()


def _commons_search(query, must, people=False):
    params = {
        "action": "query", "format": "json", "formatversion": 2,
        "generator": "search", "gsrnamespace": 6, "gsrlimit": 20,
        "gsrsearch": f"{query} filetype:bitmap",
        "prop": "imageinfo", "iiprop": "url|size|mime|extmetadata", "iiurlwidth": 1600,
    }
    r = _get(COMMONS_API, params=params, headers={"User-Agent": UA}, timeout=20)
    r.raise_for_status()
    pages = sorted(r.json().get("query", {}).get("pages", []), key=lambda p: p.get("index", 99))
    need = [w.lower() for w in re.findall(r"[\w-]+", must or query)]
    out = []
    for p in pages:
        title = p.get("title", "")
        ii = (p.get("imageinfo") or [{}])[0]
        meta = ii.get("extmetadata") or {}
        lic = _plain((meta.get("LicenseShortName") or {}).get("value"))
        w, h = ii.get("width", 0), ii.get("height", 0)
        name = title.lower()
        if not all(n in name for n in need) or BAD_TITLE.search(title):
            continue
        if EVENT_TITLE.search(title):
            continue
        # Places: no photos about people. People: solo portraits only, so a
        # story never implies a meeting with someone else.
        if not people and PEOPLE_TITLE.search(title):
            continue
        if people and re.search(r"(\band\b|\bwith\b|&|\bvs?\b|vote|campaign|election|court|trial|"
                                r"arrest|talks|bilateral)", title, re.I):
            continue
        if ii.get("mime") not in ("image/jpeg", "image/png") or w < MIN_W or h < MIN_H or w < h:
            continue
        if not OK_LICENSE.search(lic) or re.search(r"\b(nc|nd)\b", lic, re.I):
            continue
        artist = _plain((meta.get("Artist") or {}).get("value")) or "Unknown author"
        artist = artist[:80]
        page = ii.get("descriptionurl", "")
        out.append({
            "provider": "commons", "url": ii.get("thumburl") or ii.get("url"),
            "width": ii.get("thumbwidth") or w, "height": ii.get("thumbheight") or h,
            "license": lic, "source_url": page,
            "credit": f"Photo: {artist} / Wikimedia Commons, {lic}",
            "credit_html": (f'Photo: {html.escape(artist)} / <a href="{html.escape(page)}" rel="noopener">'
                            f'Wikimedia Commons</a>, {html.escape(lic)}'),
        })
    return out


def _record(title, ii, people):
    """Turn one Commons imageinfo record into a photo dict, or None if its
    licence, size or type is not acceptable. Used for Wikipedia lead images,
    which editors chose, so title filters are not applied."""
    meta = ii.get("extmetadata") or {}
    lic = _plain((meta.get("LicenseShortName") or {}).get("value"))
    w, h = ii.get("width", 0), ii.get("height", 0)
    if ii.get("mime") not in ("image/jpeg", "image/png") or BAD_TITLE.search(title):
        return None
    if not OK_LICENSE.search(lic) or re.search(r"\b(nc|nd)\b", lic, re.I):
        return None
    if people:
        if w < 500 or h < 500:
            return None
    elif w < MIN_W or h < MIN_H or w < h:
        return None
    artist = (_plain((meta.get("Artist") or {}).get("value")) or "Unknown author")[:80]
    page = ii.get("descriptionurl", "")
    return {
        "provider": "commons", "url": ii.get("thumburl") or ii.get("url"),
        "width": ii.get("thumbwidth") or w, "height": ii.get("thumbheight") or h,
        "license": lic, "source_url": page, "focus": "top" if people else "center",
        "credit": f"Photo: {artist} / Wikimedia Commons, {lic}",
        "credit_html": (f'Photo: {html.escape(artist)} / <a href="{html.escape(page)}" rel="noopener">'
                        f'Wikimedia Commons</a>, {html.escape(lic)}'),
    }


def _wikipedia_lead(article, people):
    r = _get("https://en.wikipedia.org/w/api.php", headers={"User-Agent": UA}, timeout=20, params={
        "action": "query", "format": "json", "formatversion": 2, "redirects": 1,
        "titles": article, "prop": "pageimages", "piprop": "name"})
    pages = r.json().get("query", {}).get("pages", [])
    name = pages[0].get("pageimage") if pages else None
    if not name:
        return []
    # Only files hosted on Commons are freely licensed; enwiki-local files are
    # often non-free and are skipped because Commons returns nothing for them.
    r = _get(COMMONS_API, headers={"User-Agent": UA}, timeout=20, params={
        "action": "query", "format": "json", "formatversion": 2, "titles": f"File:{name}",
        "prop": "imageinfo", "iiprop": "url|size|mime|extmetadata", "iiurlwidth": 1600})
    pages = r.json().get("query", {}).get("pages", [])
    if not pages or pages[0].get("missing") or not pages[0].get("imageinfo"):
        return []
    rec = _record(pages[0]["title"], pages[0]["imageinfo"][0], people)
    return [rec] if rec else []


def wikipedia_photo(article, pick_key="", offline=False, people=False):
    return _pick(_cached(f"wikipedia:{article}|{int(people)}",
                         lambda: _wikipedia_lead(article, people), offline), pick_key)


def commons_photo(query, must="", pick_key="", offline=False, people=False):
    results = _cached(f"commons:{query}|{must}|{int(people)}",
                      lambda: _commons_search(query, must, people), offline)
    return _pick(results, pick_key)


def _unsplash_search(query):
    key = os.environ.get("UNSPLASH_ACCESS_KEY", "")
    r = _get(f"{UNSPLASH_API}/search/photos",
                     params={"query": query, "per_page": 10, "orientation": "landscape",
                             "content_filter": "high"},
                     headers={"Authorization": f"Client-ID {key}", "Accept-Version": "v1", "User-Agent": UA},
                     timeout=20)
    r.raise_for_status()
    out = []
    for p in r.json().get("results", []):
        u = p.get("user") or {}
        name = u.get("name") or "Unknown"
        prof = f'{(u.get("links") or {}).get("html", "https://unsplash.com")}?{UTM}'
        out.append({
            "provider": "unsplash", "url": f'{p["urls"]["raw"]}&w=1600&fit=crop&q=80',
            "width": 1600, "height": int(1600 * p.get("height", 1) / max(p.get("width", 1), 1)),
            "license": "Unsplash License", "source_url": f'{p["links"]["html"]}?{UTM}',
            "download_location": p["links"].get("download_location", ""),
            "credit": f"Photo by {name} on Unsplash",
            "credit_html": (f'Photo by <a href="{html.escape(prof)}" rel="noopener">{html.escape(name)}</a> on '
                            f'<a href="https://unsplash.com/?{UTM}" rel="noopener">Unsplash</a>'),
        })
    return out


def unsplash_photo(query, pick_key="", offline=False):
    if not os.environ.get("UNSPLASH_ACCESS_KEY") and not offline:
        offline = True  # use only what is cached
    return _pick(_cached(f"unsplash:{query}", lambda: _unsplash_search(query), offline), pick_key)


def unsplash_track_download(photo):
    """Required by Unsplash's API guidelines when a photo is actually used."""
    key = os.environ.get("UNSPLASH_ACCESS_KEY", "")
    loc = (photo or {}).get("download_location")
    if key and loc:
        try:
            requests.get(loc, headers={"Authorization": f"Client-ID {key}", "User-Agent": UA}, timeout=10)
        except Exception:
            pass
