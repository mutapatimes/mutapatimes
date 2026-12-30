"""Reference carousel: Zimbabwe's economy in numbers, from ZimStat and ZSE data in data/.

Every figure is computed here from the data files, never typed in, so the slides
match their sources. Output: img/social/2027-w01/economy-*.jpg
"""
import json
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import frame as _frame
from frame import red_figure, red_text
from formats import MT

_frame.URL = 'mutapatimes.com'
OUT = os.path.join(MT, 'img/social/2027-w01')


def load(name):
    return json.load(open(os.path.join(MT, 'data', name)))


def year_sum(quarters, values, year):
    vals = [v for q, v in zip(quarters, values) if q.startswith(year) and v is not None]
    assert len(vals) == 4, f'{year}: {len(vals)} quarters'
    return sum(vals)


def bn(x, scale=1e9):
    return f'US${x / scale:.1f}bn'


def slides():
    g = load('gdp-zimbabwe-quarterly.json')
    gdp24 = year_sum(g['quarters'], g['aggregates']['GDP at Market Prices'], '2024')
    gdp25 = year_sum(g['quarters'], g['aggregates']['GDP at Market Prices'], '2025')
    b = load('zimstat-bop-quarterly.json')
    ex24 = year_sum(b['quarters'], b['series']['exports_total'], '2024')
    ex25 = year_sum(b['quarters'], b['series']['exports_total'], '2025')
    ca24 = year_sum(b['quarters'], b['series']['current_account'], '2024')
    ca25 = year_sum(b['quarters'], b['series']['current_account'], '2025')
    z = load('zse-history.json')['series']
    first, last = z[0], z[-1]
    a0, a1 = first['idx']['ALL SHARE'], last['idx']['ALL SHARE']
    from datetime import date
    d0, d1 = (date.fromisoformat(s['d']) for s in (first, last))
    day = lambda d: f'{d.day} {d:%B}'
    return [
        ('cover', red_text("Zimbabwe's economy in four numbers",
                           'ZimStat figures for 2025 and Zimbabwe Stock Exchange closing levels for 2026', label='Economy')),
        ('gdp', red_figure(bn(gdp25), f'GDP at market prices in 2025, up from {bn(gdp24)} in 2024',
                           'ZimStat quarterly national accounts, in US dollars at current prices', '2025', 'Economy')),
        ('exports', red_figure(bn(ex25, 1e3), f'Exports of goods and services in 2025, up from {bn(ex24, 1e3)} in 2024',
                               'ZimStat and Reserve Bank of Zimbabwe, balance of payments', '2025', 'Trade')),
        ('current-account', red_figure(bn(ca25, 1e3), f'Current account surplus in 2025, up from {bn(ca24, 1e3)} in 2024',
                                       'ZimStat and Reserve Bank of Zimbabwe, balance of payments', '2025', 'Trade')),
        ('zse', red_figure(f'+{(a1 / a0 - 1) * 100:.1f}%', f'ZSE All Share Index from {day(d0)} to {day(d1)} {d1.year}',
                           f'Zimbabwe Stock Exchange closing levels, {a0:,.2f} to {a1:,.2f}', str(d1.year), 'Markets')),
        ('more', red_text("Zimbabwe's economy, quarter by quarter", 'GDP, trade and market data at mutapatimes.com/economy',
                          label='Economy')),
    ]


if __name__ == '__main__':
    os.makedirs(OUT, exist_ok=True)
    for key, im in slides():
        p = os.path.join(OUT, f'economy-{key}.jpg')
        im.convert('RGB').save(p, 'JPEG', quality=90, optimize=True, progressive=True)
        print(p)
