#!/usr/bin/env python3
"""Turn the CJ link export into the partner-ad inventory.

Input : data/ads/cj-links.csv   (CJ → Links → export, dropped in as-is)
        data/ads/partners.json  (hand-edited: brand names and contexts)
Output: data/ads.json           (read by /js/partners.js)

To refresh the ads, replace data/ads/cj-links.csv with a new CJ export and
push. The scheduled workflow also re-runs this daily, so creatives drop out
on their own when their promotion or season ends.

Rules
  - Banner and Advanced Link rows only; relationship must be Active.
  - English only: names tagged with another language or EUR pricing go.
  - Logos, badges and giant social images (wider than 2600px) go.
  - Rows past PROMOTIONAL END DATE go; seasonal creatives run only in season.
  - Each banner is filed under a slot by aspect ratio, so @2x files
    (1458x180) count as their 1x size (728x90).
  - Weight follows the 3-month EPC, so better earners show more often.
"""
import csv
import json
import os
import re
import sys
from datetime import date, datetime, timezone
import urllib.request
import urllib.error

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
SRC = os.path.join(ROOT, "data", "ads", "cj-links.csv")
PARTNERS = os.path.join(ROOT, "data", "ads", "partners.json")
OUT = os.path.join(ROOT, "data", "ads.json")

REGIONAL_EN = re.compile(r"(?<![a-z])(en-au|en-ca)(?![a-z])", re.I)
FOREIGN = re.compile(
    r"(?<![a-z])(de|de-ch|fr|it|es|es-mx|pt|pt-br|nl|lt|ee|sk|br|"
    r"zh-cn|zh-tw|zh-hk|eur|euro)(?![a-z])",
    re.I,
)
DROP_NAME = re.compile(r"logo|badge|icotype|images$", re.I)

# (pattern, months it may run in)
SEASONS = [
    (re.compile(r"christmas|nye|new.?year", re.I), {11, 12}),
    (re.compile(r"valentin", re.I), {1, 2}),
    (re.compile(r"summer", re.I), {6, 7, 8}),
    (re.compile(r"cyber|black.?friday|-bf-", re.I), {11}),
    (re.compile(r"winter", re.I), {12, 1, 2}),
    (re.compile(r"birthday", re.I), {4, 5}),
    (re.compile(r"late escape", re.I), {9, 10, 11, 12, 1}),
]


def slot_for(w, h):
    if not w or not h:
        return None
    r = w / h
    if h >= 590 and r <= 0.3:
        return "skyscraper"
    if 0.45 <= r <= 0.55 and w >= 290:
        return "halfpage"
    if 0.9 <= r <= 1.35 and w >= 245:
        return "mrec"
    if 1.6 <= r < 2.1 and w >= 300:
        return "card"
    if 2.1 <= r < 3.3 and w >= 300:
        return "panorama"
    if 3.3 <= r < 5.6 and w >= 600:
        return "billboard"
    if 5.6 <= r < 7.0 and w >= 300:
        return "mobile"
    if 7.0 <= r <= 11.5 and w >= 460:
        return "leaderboard"
    return None


def parse_date(s):
    s = (s or "").strip()
    for fmt in ("%d-%b-%y", "%d-%b-%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            pass
    return None


def epc(s):
    s = (s or "").strip()
    if s.lower() == "new":
        return None
    m = re.search(r"([\d.]+)", s)
    return float(m.group(1)) if m else 0.0


def weight_for(three_month, seven_day):
    vals = [v for v in (epc(three_month), epc(seven_day)) if v is not None]
    if not vals:
        return 1.5  # new creative: give it a fair look
    best = max(vals)
    return round(1 + min(best, 200) / 50, 2)


def in_season(text, today):
    for pat, months in SEASONS:
        if pat.search(text):
            return today.month in months
    return True


def brand_key(advertiser, partners):
    a = advertiser.strip().lower()
    for key, p in partners.items():
        if any(m in a for m in p.get("match", [key])):
            return key
    return None


IMG_CACHE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "ads", "cj-images.json")


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


def secure_images(units):
    """CJ's image links redirect to plain-HTTP yceml.net, which browsers block on
    an HTTPS page. Resolve each to its HTTPS address once (cached), and drop any
    banner whose HTTPS image does not load."""
    try:
        cache = json.load(open(IMG_CACHE, encoding="utf-8"))
    except (OSError, ValueError):
        cache = {}
    opener = urllib.request.build_opener(_NoRedirect)
    ua = {"User-Agent": "Mozilla/5.0"}
    kept = []
    for u in units:
        src = u["img"]
        if not re.match(r"https?://[^/]+/image-\d+-\d+$", src):
            kept.append(u)
            continue
        if src not in cache:
            final = None
            try:
                opener.open(urllib.request.Request(src, headers=ua), timeout=15)
            except urllib.error.HTTPError as e:
                loc = e.headers.get("Location") if e.code in (301, 302, 303, 307, 308) else None
                if loc:
                    final = re.sub(r"^http://", "https://", loc)
            except (urllib.error.URLError, OSError):
                final = "retry"
            if final and final != "retry":
                try:
                    r = urllib.request.urlopen(urllib.request.Request(final, headers=ua), timeout=15)
                    if r.status != 200 or len(r.read(64)) < 16:
                        final = None
                except (urllib.error.URLError, OSError):
                    final = None
            if final == "retry":
                kept.append(u)  # network down: keep as is, try next build
                continue
            cache[src] = final
        if cache[src]:
            kept.append({**u, "img": cache[src]})
    with open(IMG_CACHE, "w", encoding="utf-8") as fh:
        json.dump(cache, fh, indent=0, sort_keys=True)
        fh.write("\n")
    return kept


def main():
    today = date.today()
    partners = json.load(open(PARTNERS, encoding="utf-8"))["partners"]
    units, widgets, skipped = [], [], {}

    def skip(reason):
        skipped[reason] = skipped.get(reason, 0) + 1

    seen = set()
    with open(SRC, encoding="utf-8-sig", newline="") as fh:
        for row in csv.DictReader(fh):
            link_id = (row.get("LINK ID") or "").strip()
            if not link_id or link_id in seen:
                skip("duplicate")
                continue
            seen.add(link_id)
            if (row.get("RELATIONSHIP STATUS") or "").strip().lower() != "active":
                skip("inactive")
                continue
            if (row.get("LANGUAGE") or "English").strip() != "English":
                skip("language")
                continue
            key = brand_key(row.get("ADVERTISER", ""), partners)
            if not key or partners[key].get("off"):
                skip("brand off")
                continue
            name = (row.get("NAME") or "").strip()
            desc = (row.get("DESCRIPTION") or "").strip()
            end = parse_date(row.get("PROMOTIONAL END DATE"))
            if end and end < today:
                skip("expired")
                continue
            if not in_season(name + " " + desc, today):
                skip("out of season")
                continue
            kind = (row.get("LINK TYPE") or "").strip()
            html = row.get("HTML LINKS") or ""

            if kind == "Advanced Link":
                m = re.search(r'destinationurloverride"?\s*:\s*"([^"?]+)', html)
                px = re.search(r'<img src="([^"]+)"', html)
                wid = re.search(r'bookingAffiliateWidget_([0-9a-f-]+)', html)
                if not m or not wid or "booking.com/affiliate" not in html:
                    skip("advanced unsupported")
                    continue
                lname = name.lower()
                wkind = ("multi" if "multi" in lname else
                         "flights" if "flight" in lname else
                         "cars" if "car" in lname else "stays")
                widgets.append({
                    "id": link_id, "p": key, "kind": wkind,
                    "href": m.group(1).replace("http://", "https://"),
                    "px": px.group(1) if px else None,
                    "wid": wid.group(1),
                    "until": end.isoformat() if end else None,
                })
                continue

            if kind != "Banner":
                skip("link type")
                continue
            if DROP_NAME.search(name):
                skip("logo or badge")
                continue
            if any(d in name.lower() for d in partners[key].get("drop", [])):
                skip("dropped by partner rule")
                continue
            if FOREIGN.search(name):
                skip("foreign or EUR")
                continue
            href = re.search(r'<a href="([^"]+)"', html)
            img = re.search(r'<img src="([^"]+)"[^>]*width="(\d+)"[^>]*height="(\d+)"', html)
            if not href or not img:
                skip("no markup")
                continue
            w, h = int(img.group(2)), int(img.group(3))
            if w > 2600:
                skip("oversize")
                continue
            slot = slot_for(w, h)
            if not slot:
                skip("odd size")
                continue
            units.append({
                "id": link_id, "p": key, "slot": slot, "w": w, "h": h,
                "img": img.group(1), "href": href.group(1),
                # Australian/Canadian English only fills formats the UK/US sets lack.
                "wt": (0.15 if REGIONAL_EN.search(name) else 1) * weight_for(row.get("THREE MONTH EPC"), row.get("SEVEN DAY EPC")),
                "until": end.isoformat() if end else None,
            })

    units = secure_images(units)

    # Partner-supplied creatives we host ourselves (partners.json "creatives").
    today_iso = datetime.now(timezone.utc).date().isoformat()
    for c in json.load(open(PARTNERS, encoding="utf-8")).get("creatives", []):
        if c.get("p") not in partners or partners[c["p"]].get("off"):
            continue
        if c.get("until") and c["until"] < today_iso:
            continue
        units.append({"wt": 1, "until": None, **c})

    out = {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "partners": {k: {kk: v[kk] for kk in ("name", "ctx", "boost") if kk in v}
                     for k, v in partners.items() if not v.get("off")},
        # One brand per page type, e.g. {"home": "nordvpn"}; others rotate.
        "pages": json.load(open(PARTNERS, encoding="utf-8")).get("pages", {}),
        "units": sorted(units, key=lambda u: (u["p"], u["slot"], u["id"])),
        "widgets": widgets,
    }
    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump(out, fh, separators=(",", ":"), ensure_ascii=False)
        fh.write("\n")

    by = {}
    for u in units:
        by.setdefault(u["p"], {}).setdefault(u["slot"], 0)
        by[u["p"]][u["slot"]] += 1
    print(f"ads.json: {len(units)} banners, {len(widgets)} widgets")
    for p, slots in sorted(by.items()):
        print(f"  {p:12s} " + ", ".join(f"{s} {n}" for s, n in sorted(slots.items())))
    print("  skipped: " + ", ".join(f"{k} {v}" for k, v in sorted(skipped.items())))
    return 0


if __name__ == "__main__":
    sys.exit(main())
