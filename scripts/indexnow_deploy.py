#!/usr/bin/env python3
"""Tell IndexNow (Bing, Yandex, Seznam, Naver) about pages a deploy published.

Run from the deploy workflow after the Pages upload. It reads the sitemap and
the daily briefing pages in the working tree, and pings a URL when it is new
or its lastmod date has changed since the last ping. Each URL goes at most
once a day, so the half-hourly deploys never resend unchanged pages.

State lives in the file given by --state, which the workflow keeps in the
Actions cache between runs.
"""
import argparse
import datetime as dt
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from indexnow_ping import BATCH_SIZE, HOST, ping  # noqa: E402

BASE = f"https://{HOST}"
MIN_GAP = dt.timedelta(hours=20)


def sitemap_urls(path):
    try:
        xml = open(path, encoding="utf-8").read()
    except OSError:
        return {}
    out = {}
    for block in re.findall(r"<url>(.*?)</url>", xml, re.S):
        loc = re.search(r"<loc>\s*([^<\s]+)\s*</loc>", block)
        if not loc or not loc.group(1).startswith(BASE):
            continue
        mod = re.search(r"<lastmod>\s*([^<\s]+)", block)
        out[loc.group(1)] = (mod.group(1)[:10] if mod else "")
    return out


def briefing_urls(root):
    out = {}
    folder = os.path.join(root, "briefing")
    if not os.path.isdir(folder):
        return out
    for name in os.listdir(folder):
        m = re.fullmatch(r"(\d{4}-\d{2}-\d{2})\.html", name)
        if m:
            out[f"{BASE}/briefing/{name}"] = m.group(1)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    ap.add_argument("--state", default=".indexnow-state.json")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    pages = sitemap_urls(os.path.join(args.root, "sitemap.xml"))
    pages.update(briefing_urls(args.root))

    try:
        state = json.load(open(args.state))
    except (OSError, json.JSONDecodeError):
        state = {}

    now = dt.datetime.now(dt.timezone.utc)
    due = []
    for url, mod in sorted(pages.items()):
        seen = state.get(url)
        if seen is None:
            due.append(url)
            continue
        if seen.get("lastmod") == mod:
            continue
        last = dt.datetime.fromisoformat(seen.get("pinged", "1970-01-01T00:00:00+00:00"))
        if now - last >= MIN_GAP:
            due.append(url)

    print(f"IndexNow: {len(pages)} pages known, {len(due)} to send.")
    if args.dry_run:
        for url in due[:50]:
            print("  ", url)
        return

    sent = 0
    for i in range(0, len(due), BATCH_SIZE):
        batch = due[i:i + BATCH_SIZE]
        ok, msg = ping(batch)
        print(f"  batch of {len(batch)}: {msg}")
        if ok:
            sent += len(batch)
            for url in batch:
                state[url] = {"lastmod": pages[url], "pinged": now.isoformat()}

    with open(args.state, "w") as f:
        json.dump(state, f, separators=(",", ":"))
    print(f"IndexNow: sent {sent}.")


if __name__ == "__main__":
    main()
