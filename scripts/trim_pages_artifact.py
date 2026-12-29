#!/usr/bin/env python3
"""
Trim a fresh checkout down to what GitHub Pages needs to serve.

Run by .github/workflows/deploy-pages.yml on a throwaway checkout. It deletes
files, so never run it in a working copy you care about (it refuses unless
GITHUB_ACTIONS is set or --force is passed).

Left out of the published site:
  - folders the site never serves (app shells, build scripts, templates)
  - Markdown sources under content/ (lists read index.json; single articles
    load Markdown from raw.githubusercontent.com)
  - wire news pages older than KEEP_DAYS
  - wire article reposts (noindex + "Originally published by") older than KEEP_DAYS
  - story share pages that only point at a removed article
Anything a sitemap lists is always kept. js/articles.js hides wire items older
than the same window so the articles list never links to a removed page.
"""
import glob
import os
from pathlib import Path
import json
import re
import shutil
import sys
from datetime import date, timedelta

KEEP_DAYS = int(os.environ.get("NEWS_KEEP_DAYS", "45"))
DEV_DIRS = [".git", ".github", "android", "ios", "ci_scripts", "templates", "node_modules"]
NOINDEX = re.compile(r'name="robots"\s+content="noindex')
WIRE_CREDIT = "Originally published by"
DATED = re.compile(r"(\d{4}-\d{2}-\d{2})-")


def main():
    if not os.environ.get("GITHUB_ACTIONS") and "--force" not in sys.argv:
        sys.exit("Refusing to delete files outside GitHub Actions (pass --force to override).")
    cutoff = (date.today() - timedelta(days=KEEP_DAYS)).isoformat()

    listed = set()
    for sm in glob.glob("*sitemap*.xml") + glob.glob("za/*sitemap*.xml"):
        text = open(sm, encoding="utf-8").read()
        for u in re.findall(r"mutapatimes\.com/((?:za/)?(?:news|articles)/[^<\s]+)", text):
            listed.add(u if u.endswith(".html") else u + ".html")

    def old(path):
        m = DATED.match(os.path.basename(path))
        return bool(m) and m.group(1) < cutoff and path not in listed

    for d in DEV_DIRS:
        shutil.rmtree(d, ignore_errors=True)

    md = glob.glob("content/**/*.md", recursive=True)
    paid = sorted(Path(f).stem for f in glob.glob("content/articles/*.md")
                  if re.search(r'^partner: *\S|^format: *"?Advertisement', Path(f).read_text(encoding="utf-8"), re.M))
    Path(os.environ.get("RUNNER_TEMP", "."), "paid-originals.json").write_text(json.dumps(paid))
    for f in md:
        os.remove(f)

    news = [f for folder in ("news", "za/news") for f in glob.glob(f"{folder}/*.html") if old(f)]
    for f in news:
        os.remove(f)

    dropped_articles = set()
    for folder in ("articles", "za/articles"):
        for f in glob.glob(f"{folder}/*.html"):
            if not old(f):
                continue
            with open(f, encoding="utf-8", errors="ignore") as h:
                page = h.read()
            # Only wire reposts: noindex and credited to another outlet.
            if NOINDEX.search(page[:8000]) and WIRE_CREDIT in page:
                dropped_articles.add(f[:-5])
    for stem in dropped_articles:
        os.remove(stem + ".html")

    link = re.compile(r'href="(?:https://mutapatimes\.com)?/((?:za/)?articles/[^"#?]+?)(?:\.html)?["#?]')
    stories = 0
    for f in glob.glob("stories/*.html") + glob.glob("za/stories/*.html"):
        with open(f, encoding="utf-8", errors="ignore") as h:
            targets = {m.group(1) for m in link.finditer(h.read())}
        if targets and targets <= dropped_articles:
            os.remove(f)
            stories += 1

    # Build scripts go last: this file lives there.
    shutil.rmtree("scripts", ignore_errors=True)

    total = sum(len(fs) for _, _, fs in os.walk("."))
    print(f"Cutoff {cutoff}: removed {len(md)} Markdown sources, {len(news)} news pages, "
          f"{len(dropped_articles)} wire articles, {stories} story pages")
    print(f"Publishing {total} files")


if __name__ == "__main__":
    main()
