"""Normalize the final Pages artifact, including every generated SA story."""
from pathlib import Path
import re

SCRIPT = re.compile(r'<script\b[^>]*>.*?</script>', re.S | re.I)
COOKIE = re.compile(r'<div class="cookie-consent" id="cookieConsent">.*?</div>', re.S)
OLD = ('googletagmanager.com/gtag/js', "gtag('config', 'G-XQPRFK7JTB'",
       'tracker.metricool.com/resources/be.js', "getElementById('cookieConsent')")
LOADER = '/za/analytics.js'
CS = 'https://t.contentsquare.net/uxa/c5a71947dd29b.js'


def normalize(page):
    use_cs = CS in page or 'data-contentsquare="yes"' in page
    def replace(match):
        tag = match.group()
        if LOADER in tag or any(marker in tag for marker in OLD):
            return ''
        return tag
    page = SCRIPT.sub(replace, COOKIE.sub('', page))
    page = re.sub(r'<!-- (?:Google tag \(gtag.js\)|Heavy trackers [^>]*?|Cookie Consent) -->', '', page)
    flag = ' data-contentsquare="yes"' if use_cs else ''
    tag = f'<script defer src="{LOADER}"{flag}></script>'
    page = page.replace('</head>', tag + '</head>', 1)
    if page.count(tag) != 1 or any(s in page for s in ('G-XQPRFK7JTB','tracker.metricool.com','beTracker.t(',CS,'id="cookieConsent"')):
        raise ValueError('missing loader or conflicting inline analytics')
    return page


if __name__ == '__main__':
    root = Path('za')
    if not (root/'analytics.js').is_file() or not (root/'index.html').is_file():
        raise SystemExit('Missing South Africa homepage or tracker')
    count = 0
    for path in root.rglob('*.html'):
        original = path.read_text(encoding='utf-8')
        try:
            result = normalize(original)
        except ValueError as error:
            raise SystemExit(f'{path}: {error}')
        if original != result:
            path.write_text(result,encoding='utf-8')
        count += 1
    print(f'Checked {count} South African HTML pages for a single analytics loader')
