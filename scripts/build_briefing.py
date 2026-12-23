#!/usr/bin/env python3
"""
Daily briefing: one page per day listing other outlets' stories.

  /briefing/YYYY-MM-DD.html   the day's stories by section, each linking
                              to its source, each with a fixed anchor
                              (#s-<6-char md5 of the source URL>)
  /briefing/index.html        the latest day

Stories accumulate in data/briefing/YYYY-MM-DD.json across runs, so a
story shared on social keeps its anchor even after the feeds roll on.
Days run on Zimbabwe time (UTC+2).

share_url(article) gives the briefing link for a story, or None when the
story isn't in a briefing yet; social scripts use it in place of a
/news/ page.

Pages are noindex, follow: other outlets' reporting, listed.
"""
import glob
import hashlib
import html
import json
import os
import re
import sys
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_static_pages import BASE_URL, page_footer, page_head, page_nav  # noqa: E402

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
STORE = os.path.join(ROOT, "data", "briefing")
OUT = os.path.join(ROOT, "briefing")
CAT_FILES = ["business", "technology", "entertainment", "sports", "science", "health"]
ZW = timezone(timedelta(hours=2))
NEW_DAYS = 2          # stories older than this (by Zimbabwe date) don't start a day
KEEP_DAYS = 60        # store and pages kept this long
LIST_DAYS = 14        # other days listed at the foot of a page
OG_IMAGE = f"{BASE_URL}/img/brand/og-share.png"
EXCLUDE = re.compile(r"\b(?:rape|raping|raped|murder\w*|sexual assault|kidnap\w*|lotto|betting|advertorial)\b", re.I)

SECTIONS = [  # (key, heading)
    ("news", "News"),
    ("business", "Business"),
    ("policy", "Policy"),
    ("tech", "Technology"),
    ("health", "Health"),
    ("education", "Education"),
    ("environment", "Environment"),
    ("culture", "Culture"),
    ("sport", "Sport"),
]
SECTION_OF = {
    "business": "business", "policy": "policy", "politics": "policy",
    "tech": "tech", "technology": "tech", "science": "tech",
    "health": "health", "education": "education", "environment": "environment",
    "culture": "culture", "entertainment": "culture",
    "sport": "sport", "sports": "sport",
}


def story_id(url):
    return hashlib.md5((url or "").encode("utf-8")).hexdigest()[:6]


def parse_time(s):
    s = (s or "").strip()
    if not s:
        return None
    try:
        dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
    except ValueError:
        try:
            dt = parsedate_to_datetime(s)
        except (TypeError, ValueError):
            return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(ZW)


def clean(text):
    text = html.unescape(re.sub(r"<[^>]+>", " ", text or ""))
    return re.sub(r"\s+", " ", text).strip()


def norm_title(t):
    return re.sub(r"[^a-z0-9]+", " ", (t or "").lower()).strip()


def summary_for(title, desc, source):
    d = clean(desc)
    d = re.sub(r"\s*The post .{0,200}? appeared first on .{0,80}?\.?$", "", d)
    d = re.sub(r"^\[[^\]]{1,40}\]\s*", "", d).strip()
    if not d:
        return ""
    nt, nd = norm_title(title), norm_title(d)
    # Google News descriptions repeat the headline and outlet.
    if nd.startswith(nt[:60]) or nd == norm_title(f"{title} {source}"):
        return ""
    return d[:280].rsplit(" ", 1)[0] + "…" if len(d) > 280 else d


def source_name(src):
    if isinstance(src, dict):
        src = src.get("name") or ""
    return str(src or "").strip()


# ── Collect ────────────────────────────────────────────────────
def feed_items():
    files = [os.path.join(ROOT, "data", "spotlight.json")]
    files += [os.path.join(ROOT, "data", f"{c}.json") for c in CAT_FILES]
    files.append(os.path.join(ROOT, "data", "archive.json"))
    for path in files:
        label = os.path.splitext(os.path.basename(path))[0]
        try:
            rows = json.load(open(path, encoding="utf-8")).get("articles", [])
        except (OSError, ValueError, AttributeError):
            continue
        for a in rows:
            url = (a.get("url") or "").strip()
            title = clean(a.get("title"))
            if not url.startswith("http") or not title or "mutapatimes.com" in url:
                continue
            if a.get("cms") or a.get("feature_story"):
                continue
            src = source_name(a.get("source"))
            yield {
                "url": url, "title": title, "source": src,
                "summary": summary_for(title, a.get("description"), src),
                "section": SECTION_OF.get(label, "news"),
                "when": parse_time(a.get("publishedAt")),
            }


_SRC_LINK = re.compile(r'href="(https?://(?!(?:[^"/]*\.)?(?:mutapatimes\.com|googleapis\.com|gstatic\.com|'
                       r'bootstrapcdn\.com|facebook\.com|linkedin\.com|twitter\.com|x\.com|instagram\.com|'
                       r'tiktok\.com|youtube\.com|cloudflare\.com|jsdelivr\.net)[/"])[^"]+)"')


def wire_source_url(entry):
    if entry.get("source_url"):
        return entry["source_url"]
    page = os.path.join(ROOT, "articles", f"{entry['slug']}.html")
    try:
        text = open(page, encoding="utf-8", errors="ignore").read()
    except OSError:
        return ""
    m = _SRC_LINK.search(text)
    return html.unescape(m.group(1)) if m else ""


def wire_items(since):
    try:
        rows = json.load(open(os.path.join(ROOT, "content", "articles", "index.json"), encoding="utf-8"))
    except (OSError, ValueError):
        return
    for a in rows:
        if not isinstance(a, dict) or a.get("source_type") != "wire" or a.get("draft") is True:
            continue
        when = parse_time(a.get("date"))
        if not when or when.date() < since:
            continue
        url = wire_source_url(a)
        title = clean(a.get("title"))
        if not url or not title:
            continue
        src = source_name(a.get("author"))
        yield {
            "url": url, "title": title, "source": src,
            "summary": summary_for(title, a.get("summary"), src),
            "section": SECTION_OF.get((a.get("category") or "").lower(), "news"),
            "when": when,
        }


def load_day(day):
    path = os.path.join(STORE, f"{day}.json")
    try:
        return json.load(open(path, encoding="utf-8"))
    except (OSError, ValueError):
        return {"date": day, "items": []}


def save_day(data):
    os.makedirs(STORE, exist_ok=True)
    data["items"].sort(key=lambda i: i["time"], reverse=True)
    with open(os.path.join(STORE, f"{data['date']}.json"), "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=0, separators=(",", ":"))


def collect(today):
    since = today - timedelta(days=NEW_DAYS)
    days, seen_titles = {}, {}
    for item in list(wire_items(since)) + list(feed_items()):
        when = item["when"]
        if not when or when.date() < since or when.date() > today or EXCLUDE.search(item["title"]):
            continue
        day = when.date().isoformat()
        if day not in days:
            days[day] = load_day(day)
            seen_titles[day] = {norm_title(i["title"]) for i in days[day]["items"]}
        data = days[day]
        sid = story_id(item["url"])
        existing = next((i for i in data["items"] if i["id"] == sid), None)
        if existing:
            if item["summary"] and not existing.get("summary"):
                existing["summary"] = item["summary"]
            continue
        nt = norm_title(item["title"])
        if nt in seen_titles[day]:
            continue
        seen_titles[day].add(nt)
        data["items"].append({
            "id": sid, "title": item["title"], "url": item["url"], "source": item["source"],
            "summary": item["summary"], "section": item["section"],
            "time": when.isoformat(timespec="minutes"),
        })
    for data in days.values():
        save_day(data)
    return sorted(days)


# ── Share links ────────────────────────────────────────────────
_INDEX = None


def share_url(article):
    """Briefing link for a story (by its source URL), or None."""
    global _INDEX
    if _INDEX is None:
        _INDEX = {}
        for path in sorted(glob.glob(os.path.join(STORE, "*.json"))):
            day = os.path.splitext(os.path.basename(path))[0]
            try:
                for i in json.load(open(path, encoding="utf-8")).get("items", []):
                    _INDEX.setdefault(i["id"], day)
            except (OSError, ValueError, KeyError):
                continue
    sid = story_id((article.get("url") or "").strip())
    day = _INDEX.get(sid)
    return f"{BASE_URL}/briefing/{day}.html#s-{sid}" if day else None


# ── Render ─────────────────────────────────────────────────────
STYLE = """<style>
.briefing{max-width:760px;margin:0 auto;padding:32px 20px 64px;font-family:var(--roman,Georgia,serif);color:#201c1c}
.briefing h1{font:400 40px/1.1 var(--roman,Georgia,serif);margin:0 0 6px}
.briefing-date{color:#6b6462;font:15px/1.4 Inter,system-ui,sans-serif;margin:0 0 28px}
.briefing h2{font:600 15px/1.3 Inter,system-ui,sans-serif;margin:36px 0 0;padding-bottom:8px;border-bottom:1px solid #201c1c}
.briefing-item{padding:16px 0;border-bottom:1px solid #e4dfdc;scroll-margin-top:96px}
.briefing-item:target{background:#f4f1ec;box-shadow:0 0 0 12px #f4f1ec}
.briefing-item h3{font:400 21px/1.3 var(--roman,Georgia,serif);margin:0}
.briefing-item h3 a{color:inherit;text-decoration:none}
.briefing-item h3 a:hover{text-decoration:underline}
.briefing-meta{font:13px/1.4 Inter,system-ui,sans-serif;color:#6b6462;margin:4px 0 0}
.briefing-summary{font-size:16px;line-height:1.5;margin:8px 0 0;color:#3a3433}
.briefing-days{margin-top:48px;font:14px/1.8 Inter,system-ui,sans-serif}
.briefing-days h2{margin-bottom:8px}
.briefing-days a{color:#201c1c;margin-right:16px;white-space:nowrap}
@media (max-width:600px){.briefing h1{font-size:32px}.briefing-item h3{font-size:19px}}
</style>"""


def human_day(day):
    d = datetime.fromisoformat(day)
    return f"{d.day} {d.strftime('%B %Y')}"


def render(day, items, days_list, canonical_day):
    esc = html.escape
    title = f"Zimbabwe news, {human_day(day)}"
    desc = ". ".join(i["title"] for i in items[:2])[:200]
    canonical = f"{BASE_URL}/briefing/{canonical_day}.html"
    parts = [page_head(f"{title} | The Mutapa Times", desc, canonical, "website", OG_IMAGE,
                       depth=1, robots="noindex, follow", og_w=1200, og_h=630)]
    parts.append(STYLE)
    parts.append(page_nav(active="articles", depth=1))
    parts.append('<main class="briefing">')
    parts.append("<h1>Zimbabwe news</h1>")
    parts.append(f'<p class="briefing-date"><time datetime="{day}">{esc(human_day(day))}</time></p>')
    by_section = {}
    for i in items:
        by_section.setdefault(i.get("section") or "news", []).append(i)
    for key, heading in SECTIONS:
        rows = by_section.get(key)
        if not rows:
            continue
        parts.append(f'<section id="{key}" aria-labelledby="h-{key}"><h2 id="h-{key}">{heading}</h2>')
        for i in rows:
            t = i["time"][11:16]
            meta = esc(i["source"]) + (f" · {t}" if t else "")
            parts.append(f'<article class="briefing-item" id="s-{i["id"]}">')
            parts.append(f'<h3><a href="{esc(i["url"])}" target="_blank" rel="noopener">{esc(i["title"])}</a></h3>')
            parts.append(f'<p class="briefing-meta">{meta}</p>')
            if i.get("summary"):
                parts.append(f'<p class="briefing-summary">{esc(i["summary"])}</p>')
            parts.append("</article>")
        parts.append("</section>")
    others = [d for d in days_list if d != day][:LIST_DAYS]
    if others:
        parts.append('<nav class="briefing-days" aria-labelledby="h-days"><h2 id="h-days">Days</h2>')
        parts.append(" ".join(f'<a href="/briefing/{d}.html">{esc(human_day(d))}</a>' for d in others))
        parts.append("</nav>")
    parts.append("</main>")
    parts.append(page_footer(depth=1))
    return "\n".join(parts)


def main():
    today = datetime.now(ZW).date()
    touched = collect(today)
    cutoff = (today - timedelta(days=KEEP_DAYS)).isoformat()
    for path in glob.glob(os.path.join(STORE, "*.json")):
        if os.path.basename(path)[:10] < cutoff:
            os.remove(path)
    for path in glob.glob(os.path.join(OUT, "????-??-??.html")):
        if os.path.basename(path)[:10] < cutoff:
            os.remove(path)
    days = sorted((os.path.splitext(os.path.basename(p))[0] for p in glob.glob(os.path.join(STORE, "*.json"))),
                  reverse=True)
    days = [d for d in days if load_day(d)["items"]]
    os.makedirs(OUT, exist_ok=True)
    for day in days:
        items = load_day(day)["items"]
        if not items:
            continue
        with open(os.path.join(OUT, f"{day}.html"), "w", encoding="utf-8") as f:
            f.write(render(day, items, days, day))
    if days:
        latest = days[0]
        with open(os.path.join(OUT, "index.html"), "w", encoding="utf-8") as f:
            f.write(render(latest, load_day(latest)["items"], days, latest))
    total = sum(len(load_day(d)["items"]) for d in touched)
    print(f"Briefing: {len(touched)} days updated ({total} stories), latest {days[0] if days else '-'}")


if __name__ == "__main__":
    main()
