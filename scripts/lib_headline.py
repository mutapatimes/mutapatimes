"""Turn shouted wire headlines into sentence case.

Some publishers send headlines in capitals ("FOREIGN INVESTORS: FOUR WAYS TO
ENTER ZIMBABWE'S MINING SECTOR") or in Unicode bold letters. Lowering them
loses names and acronyms, so the casing of each word is learnt from the
ordinary headlines already in the index: a word seen mid-headline as
"Zimbabwe" or "ZIFA" keeps that form.
"""
import re
import unicodedata
from collections import Counter, defaultdict

WORD = re.compile(r"[A-Za-z0-9]+")
# Always kept in capitals, whatever the index says.
ACRONYMS = {"US", "UK", "UN", "EU", "AU", "SADC", "ZSE", "VFEX", "RBZ", "IMF", "ZIMRA",
            "ZESA", "ZINWA", "ZIFA", "PSL", "COSAFA", "CAF", "FIFA", "ICC", "IPL", "GDP",
            "CEO", "MP", "ZANU", "PF", "MDC", "CCC", "NGO", "ZBC", "ZTV", "POTRAZ"}


SEED_PAIRS = {("stock", "exchange"), ("reserve", "bank"), ("world", "cup"), ("world", "bank"),
              ("high", "court"), ("supreme", "court"), ("constitutional", "court"), ("premier", "league"),
              ("victoria", "falls"), ("great", "zimbabwe"), ("south", "africa"), ("united", "states"),
              ("united", "kingdom"), ("air", "zimbabwe"), ("national", "assembly"), ("finance", "minister")}


def _plain(text):
    # Unicode bold and italic letters fold back to ASCII under NFKC.
    return unicodedata.normalize("NFKC", text or "")


def shouting(title):
    letters = [c for c in _plain(title) if c.isalpha()]
    return len(letters) >= 8 and sum(c.isupper() for c in letters) / len(letters) > 0.8


def title_cased(title):
    """Most words after the first start with a capital (Title Case)."""
    words = [w for w in WORD.findall(_plain(title))[1:] if w[0].isalpha() and len(w) > 3]
    return len(words) >= 3 and sum(w[0].isupper() for w in words) / len(words) > 0.6


_WORDS = None


def _english(low):
    """True for ordinary English words (plurals and verb forms included)."""
    global _WORDS
    if _WORDS is None:
        import gzip, os
        path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "english-words.txt.gz")
        try:
            with gzip.open(path, "rt") as f:
                _WORDS = set(f.read().split())
        except OSError:
            _WORDS = set()
    if low in _WORDS:
        return True
    for suffix, repl in (("ies", "y"), ("es", ""), ("s", ""), ("ed", ""), ("ed", "e"), ("ing", ""), ("ing", "e")):
        if low.endswith(suffix) and low[: -len(suffix)] + repl in _WORDS:
            return True
    return False


def learn_casing(titles):
    """Learn word casing from headlines already in sentence case.

    Returns (caps, lower, pairs): words usually capitalised mid-headline,
    words usually lower case, and two-word names such as "Cape Town".
    """
    up, down, pairs = Counter(), Counter(), Counter()
    for t in titles:
        t = _plain(t)
        if not t or shouting(t) or title_cased(t):
            continue
        matches = list(WORD.finditer(t))
        for i, m in enumerate(matches):
            if not i or re.search(r"[:–—-]\s*[‘'\"]?$", t[:m.start()]):
                continue  # first word, or first after a colon
            w = m.group(0)
            (up if w[0].isupper() else down)[w.lower()] += 1
            if w[0].isupper() and matches[i - 1].group(0)[0].isupper():
                pairs[(matches[i - 1].group(0).lower(), w.lower())] += 1
    caps = {w for w in up if up[w] > down[w]}
    lower = {w for w in down if down[w] >= up[w]}
    return caps, lower, {p for p, n in pairs.items() if n >= 2} | SEED_PAIRS


def sentence_case(title, learnt):
    """Sentence-case shouted or Title Case headlines; leave others untouched."""
    caps, lower, pairs = learnt
    loud = shouting(title)
    if not loud and not title_cased(title):
        return title
    text = _plain(title)
    matches = list(WORD.finditer(text))
    kinds = []  # keep / name / lower for each word
    for i, m in enumerate(matches):
        w, low = m.group(0), m.group(0).lower()
        prev = text[m.start() - 1] if m.start() else ""
        pair = (i and (matches[i - 1].group(0).lower(), low) in pairs) or \
               (i + 1 < len(matches) and (low, matches[i + 1].group(0).lower()) in pairs)
        if low == "mps":
            kinds.append(("keep", "MPs"))
        elif len(w) == 1 and prev in "'’":
            kinds.append(("lower", low))
        elif w.upper() in ACRONYMS or (not loud and len(w) > 1 and w.isupper()):
            kinds.append(("keep", w.upper()))
        elif any(ch.isdigit() for ch in w):
            kinds.append(("keep", w.upper() if loud else w))
        elif pair or low in caps:
            kinds.append(("keep", low.capitalize() if loud else w))
        elif low in lower or _english(low):
            kinds.append(("lower", low))
        else:
            kinds.append(("name", low.capitalize() if loud else w))
    out_parts, last = [], 0
    for i, m in enumerate(matches):
        kind, out = kinds[i]
        # A common word just before a name is usually part of it ("Port Louis").
        if (kind == "lower" and not loud and m.group(0)[0].isupper() and i + 1 < len(kinds)
                and text[m.end():matches[i + 1].start()] == " "
                and kinds[i + 1][0] in ("name", "keep") and not _english(matches[i + 1].group(0).lower())
                and matches[i + 1].group(0)[0].isupper()):
            out = m.group(0)
        if i == 0:
            out = out[0].upper() + out[1:]
        out_parts.append(text[last:m.start()] + out)
        last = m.end()
    return "".join(out_parts) + text[last:]
