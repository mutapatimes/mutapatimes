"""Eligible Zimbabwe listings, shared by the homepage, directory and visit counts."""
import re
from decimal import Decimal


def ranked(rows, rental=False):
    prefix = 'https://www.property.co.zw/for-' + ('rent/' if rental else 'sale/')
    prices = {}
    for row in rows:
        url = row.get('url') or ''
        match = re.fullmatch(r'USD\s+([0-9]+(?:,[0-9]{3})*(?:\.\d{1,2})?)', (row.get('price') or '').strip())
        if not match or not url.startswith(prefix) or not row.get('title'):
            continue
        price = Decimal(match[1].replace(',', ''))
        if price <= (0 if rental else 300_000):
            continue
        if url not in prices or price > prices[url][0]:
            prices[url] = (price, row)
    return [row for _, row in sorted(prices.values(), key=lambda item: item[0], reverse=True)]


def selection(data):
    return {**data, 'listings': ranked(data['listings']), 'rentals': ranked(data['rentals'], rental=True)}
