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
            "CEO", "MP", "MPS", "ZANU", "PF", "MDC", "CCC", "NGO", "ZBC", "ZTV", "POTRAZ"}


def _plain(text):
    # Unicode bold and italic letters fold back to ASCII under NFKC.
    return unicodedata.normalize("NFKC", text or "")


def shouting(title):
    letters = [c for c in _plain(title) if c.isalpha()]
    return len(letters) >= 8 and sum(c.isupper() for c in letters) / len(letters) > 0.8


def learn_casing(titles):
    """Map each lower-case word to its usual form mid-headline.

    Sentence-case headlines decide first. A capitalised word from a Title Case
    headline counts only if it never appears in lower case, which keeps names
    like Kamanga and drops words like Former.
    """
    sentence, titled, lower_seen = defaultdict(Counter), defaultdict(Counter), set()
    for t in titles:
        t = _plain(t)
        if not t or shouting(t):
            continue
        words = WORD.findall(t)[1:]
        if not words:
            continue
        caps = sum(w[0].isupper() for w in words if w[0].isalpha()) / len(words)
        bucket = titled if caps > 0.5 else sentence
        for w in words:
            bucket[w.lower()][w] += 1
            if w.islower():
                lower_seen.add(w.lower())
    casing = {k: c.most_common(1)[0][0] for k, c in sentence.items()}
    for k, c in titled.items():
        if k not in casing and k not in lower_seen:
            casing[k] = c.most_common(1)[0][0]
    return casing


def sentence_case(title, casing):
    """Sentence-case a shouted headline; leave normal ones untouched."""
    if not shouting(title):
        return title
    text = _plain(title)
    first = [True]

    def fix(m):
        w = m.group(0)
        low = w.lower()
        if w.upper() in ACRONYMS:
            out = w.upper()
        elif low in casing:
            out = casing[low]
        elif any(ch.isdigit() for ch in w):
            out = w.upper()
        else:
            out = low
        # A lone letter after an apostrophe ("ZIMBABWE'S") stays lower case.
        prev = text[m.start() - 1] if m.start() else ""
        if len(w) == 1 and prev in "'’" and low != "i":
            out = low
        if first[0]:
            out = out[0].upper() + out[1:]
            first[0] = False
        return out

    return WORD.sub(fix, text)
