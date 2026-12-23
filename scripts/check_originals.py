#!/usr/bin/env python3
"""Publishing checks for original articles.

Reads every published original in content/articles and its built page in
articles/, and reports anything that would hurt how the piece shows up in
search: broken addresses, missing or cut-off descriptions, missing images,
missing structured data, wrong canonicals, and too few links to other
originals. Prints GitHub annotations; exits 0 unless --strict is given and
an error was found.

  --site https://mutapatimes.com   audit the pages the live site serves
                                   (after every deploy transformation)
                                   instead of the local build.
"""
import glob
import json
import os
import re
import sys
import time
import urllib.request
from datetime import datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_static_pages import parse_frontmatter, BASE_URL  # noqa: E402
from fix_article_slugs import bad_slug  # noqa: E402

MIN_LINKS = 2


def main():
    strict = "--strict" in sys.argv
    site = sys.argv[sys.argv.index("--site") + 1].rstrip("/") if "--site" in sys.argv else None

    def fetch(path):
        req = urllib.request.Request(f"{site}{path}?audit={int(time.time())}",
                                     headers={"User-Agent": "MutapaTimes-audit"})
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.read().decode("utf-8", "replace")

    listed = None
    if site:
        listed = {e.get("slug") for e in json.loads(fetch("/content/articles/index.json"))
                  if e.get("source_type") == "original"}
    paths = sorted(glob.glob(os.path.join(ROOT, "content", "articles", "*.md")))
    metas = {}
    for p in paths:
        with open(p, encoding="utf-8") as f:
            meta, _ = parse_frontmatter(f.read())
        if meta.get("draft", "").lower() == "true":
            continue
        metas[os.path.splitext(os.path.basename(p))[0]] = (p, meta)
    slugs = set(metas)
    errors = warnings = 0

    def report(level, path, msg):
        nonlocal errors, warnings
        if level == "error":
            errors += 1
        else:
            warnings += 1
        print(f"::{level} file={os.path.relpath(path, ROOT)}::{msg}")

    for slug, (path, meta) in metas.items():
        if bad_slug(slug):
            report("error", path, "Filename has no words after the date")
        if not meta.get("title"):
            report("error", path, "Missing title")
        summary = meta.get("summary", "").strip()
        if not summary:
            report("error", path, "Missing summary")
        elif len(summary) < 50:
            report("warning", path, f"Summary is only {len(summary)} characters")
        elif summary[-1] not in ".!?\"'”’)":
            report("error", path, "Summary looks cut off (no closing punctuation)")
        image = meta.get("image", "").strip()
        if not image:
            report("warning", path, "No lead image")
        elif image.startswith("/") and not os.path.exists(os.path.join(ROOT, image.lstrip("/"))):
            report("error", path, f"Lead image not found: {image}")
        try:
            datetime.fromisoformat(meta.get("date", "").replace("Z", "+00:00"))
        except ValueError:
            report("error", path, f"Date does not parse: {meta.get('date')!r}")
        for key in ("author", "category"):
            if not meta.get(key, "").strip():
                report("warning", path, f"Missing {key}")

        if site:
            if slug not in listed:
                report("error", path, "Not in the live originals index (missing from lists and recommendations)")
            try:
                html = fetch(f"/articles/{slug}.html")
            except Exception as exc:
                report("error", path, f"Live page did not load: {exc}")
                continue
        else:
            page = os.path.join(ROOT, "articles", slug + ".html")
            if not os.path.exists(page):
                report("error", path, "No built page in articles/")
                continue
            with open(page, encoding="utf-8") as f:
                html = f.read()
        url = f"{BASE_URL}/articles/{slug}.html"
        if f'<link rel="canonical" href="{url}">' not in html:
            report("error", path, "Canonical does not point at the article address")
        if 'content="noindex' in html:
            report("error", path, "Page is marked noindex")
        desc = re.search(r'<meta name="description" content="([^"]*)"', html)
        if not desc or not desc.group(1).strip():
            report("error", path, "Page has no meta description")
        types = []
        for block in re.findall(r'<script type="application/ld\+json">(.*?)</script>', html, re.S):
            try:
                data = json.loads(block)
            except ValueError:
                report("error", path, "Structured data does not parse")
                continue
            for item in data if isinstance(data, list) else [data]:
                types.append(item.get("@type"))
        if not {"NewsArticle", "Article", "Review"} & set(types):
            report("error", path, "No article structured data")
        linked = {s for s in re.findall(r'href="(?:https://mutapatimes\.com/articles/|/articles/|\.\./articles/|\./)([^"#?/]+?)\.html"', html)
                  if s in slugs and s != slug}
        if len(linked) < MIN_LINKS:
            report("warning", path, f"Links to {len(linked)} other original(s) in the page HTML")

    print(f"Checked {len(metas)} originals: {errors} errors, {warnings} warnings")
    return 1 if strict and errors else 0


if __name__ == "__main__":
    sys.exit(main())
