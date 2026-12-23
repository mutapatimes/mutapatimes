#!/usr/bin/env python3
"""Rename original articles whose filename has no usable slug.

The CMS names files "{date}-{title | slugify}.md". When the slug comes out
empty (e.g. "2026-09-07-.md") the article ends up at /articles/2026-09-07-.html.
This renames such files to "{date}-{slugified title}.md" and records the old
slug in data/article-redirects.json so build_static_pages.py keeps the old
address alive as a redirect page.
"""
import glob
import json
import os
import re
import sys
import unicodedata

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "content", "articles")
REDIRECTS = os.path.join(ROOT, "data", "article-redirects.json")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_static_pages import parse_frontmatter  # noqa: E402


def slugify(text, limit=80):
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    text = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return text[:limit].rstrip("-")


def bad_slug(stem):
    m = re.match(r"^(\d{4}-\d{2}-\d{2})-?(.*)$", stem)
    if not m:
        return False
    rest = m.group(2)
    return not re.search(r"[a-z]", rest) or rest != rest.strip("-")


def main():
    try:
        with open(REDIRECTS, encoding="utf-8") as f:
            redirects = json.load(f)
    except FileNotFoundError:
        redirects = {}
    changed = False
    for path in sorted(glob.glob(os.path.join(SRC, "*.md"))):
        stem = os.path.splitext(os.path.basename(path))[0]
        if not bad_slug(stem):
            continue
        with open(path, encoding="utf-8") as f:
            meta, _ = parse_frontmatter(f.read())
        words = slugify(meta.get("title", ""))
        if not words:
            print(f"::error file={os.path.relpath(path, ROOT)}::No title to build a slug from")
            continue
        new_stem = f"{stem[:10]}-{words}"
        new_path = os.path.join(SRC, new_stem + ".md")
        if os.path.exists(new_path):
            print(f"::error file={os.path.relpath(path, ROOT)}::{new_stem}.md already exists")
            continue
        os.rename(path, new_path)
        redirects[stem] = new_stem
        changed = True
        print(f"Renamed {stem}.md -> {new_stem}.md")
    if changed:
        with open(REDIRECTS, "w", encoding="utf-8") as f:
            json.dump(redirects, f, indent=2, sort_keys=True)
            f.write("\n")


if __name__ == "__main__":
    main()
