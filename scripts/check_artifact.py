#!/usr/bin/env python3
"""
Check the final Pages artifact (run from its root, after every HTML step).

Reports, as GitHub annotations:
  - internal links, scripts, styles and images pointing at files the
    artifact doesn't contain
  - malformed addresses ("[object Object]", "undefined", "null")
  - image paths in content/**/articles/index.json that don't exist
  - sitemap entries without a file

Exits 0 unless --strict, so a finding never blocks publishing.
"""
import glob
import json
import os
import re
import sys
from collections import Counter, defaultdict
from urllib.parse import unquote, urlsplit

ATTR = re.compile(r'\b(?:href|src)="([^"]+)"', re.I)
BAD = re.compile(r'\[object |/undefined(?:[/"?.]|$)|/null(?:[/"?.]|$)')
SKIP_EXT = (".xml", ".txt", ".pdf")


def exists(path):
    """Resolve the way GitHub Pages does: file, file.html, dir/index.html."""
    p = unquote(path).lstrip("/")
    if not p:
        return True
    if os.path.isfile(p):
        return True
    if os.path.isfile(p + ".html"):
        return True
    return os.path.isfile(os.path.join(p, "index.html"))


def local(url, page_dir):
    if url.startswith(("#", "mailto:", "tel:", "javascript:", "data:", "//")) or "{" in url or "$" in url:
        return None
    parts = urlsplit(url)
    if parts.scheme or parts.netloc:
        if parts.netloc != "mutapatimes.com":
            return None
    path = parts.path
    if not path:
        return None
    if not path.startswith("/"):
        path = "/" + os.path.normpath(os.path.join(page_dir, path)).lstrip("./")
    return path


def main():
    strict = "--strict" in sys.argv
    missing = defaultdict(set)   # target -> pages
    malformed = Counter()
    pages = glob.glob("**/*.html", recursive=True)
    for page in pages:
        try:
            text = open(page, encoding="utf-8", errors="ignore").read()
        except OSError:
            continue
        for m in BAD.finditer(text):
            malformed[page] += 1
        page_dir = os.path.dirname(page)
        for url in ATTR.findall(text):
            path = local(url, page_dir)
            if path and not path.endswith(SKIP_EXT) and not exists(path):
                missing[path].add(page)

    images = []
    for idx in glob.glob("content/**/articles/index.json", recursive=True):
        try:
            rows = json.load(open(idx, encoding="utf-8"))
        except (OSError, ValueError):
            continue
        for r in rows if isinstance(rows, list) else []:
            if not isinstance(r, dict):
                continue
            for k in ("image", "card_image"):
                v = r.get(k) or ""
                if v.startswith("/") and not v.startswith("//") and not exists(v.split("?")[0]):
                    images.append((idx, r.get("slug"), v))

    sitemap = []
    for sm in glob.glob("*sitemap*.xml") + glob.glob("*/*sitemap*.xml"):
        text = open(sm, encoding="utf-8", errors="ignore").read()
        for u in re.findall(r"<loc>https://mutapatimes\.com(/[^<]*)</loc>", text):
            if not exists(u):
                sitemap.append((sm, u))

    by_kind = Counter()
    for target in missing:
        kind = target.strip("/").split("/")[0] or "/"
        by_kind[kind] += 1
    worst = sorted(missing.items(), key=lambda kv: -len(kv[1]))[:40]
    for target, srcs in worst:
        print(f"::warning::Missing {target} (linked from {len(srcs)} pages, e.g. {sorted(srcs)[0]})")
    for page, n in malformed.most_common(20):
        print(f"::error file={page}::Malformed address in page ({n})")
    for idx, slug, v in images[:20]:
        print(f"::warning file={idx}::{slug}: image not in site: {v}")
    for sm, u in sitemap[:20]:
        print(f"::error file={sm}::Sitemap lists a missing page: {u}")

    print(f"Checked {len(pages)} pages")
    print(f"  Missing link targets: {len(missing)} "
          f"({', '.join(f'{k} {v}' for k, v in by_kind.most_common(8))})")
    print(f"  Pages with malformed addresses: {len(malformed)}")
    print(f"  Index images not in site: {len(images)}")
    print(f"  Sitemap entries without a page: {len(sitemap)}")
    bad = bool(malformed or sitemap)
    sys.exit(1 if (strict and bad) else 0)


if __name__ == "__main__":
    main()
