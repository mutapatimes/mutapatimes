#!/usr/bin/env python3
"""
Choose an image for a story without ever publishing something misleading.

    pick_image(title, summary="", slug="", network=True) ->
        {"kind": "photo" | "library" | "none", "url": str, "topic": str,
         "entity": str, "credit": str, "credit_html": str, "caption": str,
         "provider": str, "reason": str}

Order:
  1. Named place or person (scripts/image_library/entities.yml) in the
     headline: the lead photo of its Wikipedia article if that file is freely
     licensed on Commons, else a filtered Commons search result. Places work
     for any story; people only for non-sensitive stories.
  2. Sensitive stories stop here with "none" (deaths, remains, violence,
     crime, courts, protests and disputes, security forces, disasters,
     outbreaks, children, elections and party politics). They keep their own
     rights-safe photo, or the gradient / text card.
  3. Topic match against scripts/image_library/topics.yml (exclude words
     respected, MIN_SCORE needed). Use a reviewed library illustration;
     for UNSPLASH_SHARE of stories, or when the topic has no approved
     illustration yet, use an Unsplash photo instead (needs a key).
  4. Otherwise "none".

Choices hash on the slug, so a story keeps its image across rebuilds.
Network lookups are cached in data/image-cache.json (lib_image_sources.py).
"""
import hashlib
import json
import os
import re
from functools import lru_cache

import yaml

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOPICS_YML = os.path.join(ROOT, "scripts", "image_library", "topics.yml")
INDEX_JSON = os.path.join(ROOT, "img", "library", "index.json")
MIN_SCORE = 4
CAPTION = "Illustration: The Mutapa Times"
ENTITIES_YML = os.path.join(ROOT, "scripts", "image_library", "entities.yml")
UNSPLASH_SHARE = float(os.environ.get("UNSPLASH_SHARE", "0.25"))

# Word stems. Matched at a word start, so "kill" catches killed/killing.
SENSITIVE = [
    # death and remains
    "dead", "death", "deaths", "die", "dies", "died", "dying", "kill", "murder", "homicide",
    "funeral", "burial", "buried", "mourn", "remains", "body", "bodies", "corpse", "skull",
    "massacre", "fatal", "fatalit", "suicide", "hanged", "exhum", "repatriat", "ancestral",
    # violence and crime
    "violen", "attack", "assault", "shoot", "shot", "gun", "stab", "rape", "abuse", "abduct",
    "kidnap", "torture", "robber", "theft", "stolen", "fraud", "corrupt", "smuggl", "traffick",
    "terror", "xenophob", "gang", "crime", "criminal", "drug",
    # courts and allegations
    "court", "trial", "judge", "magistrate", "arrest", "charged", "convict", "sentenc", "jail",
    "prison", "accus", "alleg", "lawsuit", "sued", "suing", "prosecut", "bail", "acquit",
    # protest and disputes
    "protest", "demonstrat", "riot", "strike", "displace", "evict", "demolish", "demolition",
    "dispute", "clash", "row over", "challenged over", "boycott", "sanction",
    # security forces and conflict
    "army", "military", "soldier", "troops", "police", "zrp", "cio", "war", "militia",
    "ukraine", "russia", "israel", "gaza", "coup",
    # disasters and outbreaks
    "disaster", "accident", "crash", "collapse", "flood", "cyclone", "fire", "blaze",
    "drown", "outbreak", "cholera", "anthrax", "epidemic", "pandemic", "mpox", "ebola",
    # children
    "child", "children", "minor", "minors", "girl", "boy", "pupil", "baby", "babies", "teen",
    # elections and party politics
    "election", "vote", "voting", "zanu", "zanu-pf", "ccc", "mdc", "opposition", "campaign",
    "rally", "candidate", "by-election", "zec", "party",
]
# Most entries match as stems ("kill" -> killed, killing). EXACT ones must
# match a whole word ("war" is not "Warriors"). SAFE words are removed first.
EXACT = {"war", "gun", "guns", "die", "dies", "died", "shot", "boy", "boys", "teen", "teens",
         "vote", "votes", "cio", "zec", "mdc", "ccc", "zrp", "dead", "fire", "fires", "minor",
         "minors", "body", "bodies", "rally", "party", "girl", "girls", "baby", "flood", "floods"}
SAFE = ["deadline", "deadlines", "warrior", "warriors", "striker", "strikers", "shootout",
        "shoot-out", "courtesy", "body-building", "bodybuilding", "partner", "partners",
        "partnership", "partnerships", "firewall", "fireworks"]
_SAFE_RE = re.compile(r"\b(?:" + "|".join(re.escape(w) for w in SAFE) + r")\b", re.I)
_SENSITIVE_RE = re.compile(r"\b(?:" + "|".join(
    re.escape(w) + (r"\b" if w in EXACT else "") for w in SENSITIVE) + r")", re.I)


@lru_cache(maxsize=1)
def _topics():
    return yaml.safe_load(open(TOPICS_YML))["topics"]


@lru_cache(maxsize=1)
def _approved():
    try:
        return json.load(open(INDEX_JSON))
    except (FileNotFoundError, ValueError):
        return {}


def sensitive_reason(text):
    m = _SENSITIVE_RE.search(_SAFE_RE.sub(" ", text or ""))
    return m.group(0).lower() if m else ""


def _hits(text, kw):
    return len(re.findall(r"\b" + re.escape(kw.lower()) + r"\b", text))


def score_topics(title, summary=""):
    t, s = (title or "").lower(), (summary or "").lower()
    scores = {}
    for key, topic in _topics().items():
        if any(_hits(t, x) or _hits(s, x) for x in topic.get("exclude") or []):
            continue
        sc = 0
        for kw, w in (topic.get("keywords") or {}).items():
            sc += w * (2 * min(_hits(t, kw), 1) + min(_hits(s, kw), 2))
        if sc:
            scores[key] = sc
    return sorted(scores.items(), key=lambda kv: -kv[1])


@lru_cache(maxsize=1)
def _entities():
    data = yaml.safe_load(open(ENTITIES_YML)) or {}
    out = []
    for kind in ("places", "people"):
        for name, opt in (data.get(kind) or {}).items():
            opt = opt or {}
            wiki = opt.get("wiki", name)  # wiki: false skips the Wikipedia lead image
            out.append((name, kind, opt.get("query") or name, opt.get("must") or name,
                        wiki if wiki else ""))
    # Longest names first, so "NoViolet Bulawayo" wins over "Bulawayo".
    return sorted(out, key=lambda e: -len(e[0]))


def find_entities(title):
    found, taken = [], []
    for name, kind, query, must, wiki in _entities():
        for m in re.finditer(r"(?<!\w)" + re.escape(name) + r"(?!\w)", title or "", re.I):
            if any(a < m.end() and m.start() < b for a, b in taken):
                continue
            taken.append(m.span())
            found.append({"name": name, "kind": kind, "query": query, "must": must, "wiki": wiki,
                          "pos": m.start()})
    return sorted(found, key=lambda e: e["pos"])


def _hash01(key, salt=""):
    return int(hashlib.md5(f"{salt}{key}".encode("utf-8")).hexdigest()[:8], 16) / 0xFFFFFFFF


def _result(kind, reason, **kw):
    r = {"kind": kind, "url": "", "topic": "", "entity": "", "credit": "", "credit_html": "",
         "caption": "", "provider": "", "reason": reason}
    r.update(kw)
    return r


def _photo_result(photo, reason, **kw):
    return _result("photo", reason, url=photo["url"], credit=photo["credit"],
                   credit_html=photo["credit_html"], caption=photo["credit"],
                   provider=photo["provider"], photo=photo, **kw)


def pick_image(title, summary="", slug="", network=True, require_approved=True):
    from lib_image_sources import commons_photo, unsplash_photo, wikipedia_photo

    key = slug or title
    why = sensitive_reason(f"{title} {summary}")

    # 1. Named place or person: a real Commons photo.
    for ent in find_entities(title):
        if why and ent["kind"] == "people":
            continue
        people = ent["kind"] == "people"
        photo = wikipedia_photo(ent["wiki"], key, offline=not network, people=people) if ent["wiki"] else None
        src = "wikipedia lead"
        if not photo:
            photo = commons_photo(ent["query"], ent["must"], key, offline=not network, people=people)
            src = "commons search"
        if photo:
            return _photo_result(photo, f"{src} {ent['kind']}: {ent['name']}", entity=ent["name"])

    # 2. Sensitive: never an illustration or stock photo.
    if why:
        return _result("none", f"sensitive: {why}")

    # 3. Topic: reviewed illustration, sometimes Unsplash.
    approved = _approved()
    for topic, sc in score_topics(title, summary):
        if sc < MIN_SCORE:
            break
        paths = approved.get(topic, [])
        use_unsplash = not paths or _hash01(key, "unsplash") < UNSPLASH_SHARE
        if use_unsplash and network is not None:
            photo = unsplash_photo(topic.replace("-", " "), key, offline=not network)
            if photo:
                return _photo_result(photo, f"unsplash topic {topic} (score {sc})", topic=topic)
        if paths:
            path = paths[int(_hash01(key) * len(paths)) % len(paths)]
            return _result("library", f"library topic {topic} (score {sc})", url=path, topic=topic,
                           caption=CAPTION, credit=CAPTION, credit_html=CAPTION, provider="library")
        if not require_approved:
            return _result("library", f"library topic {topic} (score {sc}, none approved yet)", topic=topic)
    return _result("none", "no confident topic")


def social_path(path):
    """The 1080x810 crop made for card bands: /img/library/x/1.jpg -> x/1-social.jpg."""
    return path[:-4] + "-social.jpg" if path.endswith(".jpg") else path
