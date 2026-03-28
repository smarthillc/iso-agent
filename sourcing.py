import re
import urllib.parse
import requests
from datetime import datetime

# Shipping cost estimates by category
SHIP_COST = {
    'PC Hardware': 15, 'Keyboards': 8, 'Watches': 12, 'Cameras': 12,
    'Audio': 20, 'Knives': 8, 'Sneakers': 15, 'Games': 5,
    'Homelab': 25, 'Apple': 12,
}

# Platform-specific sourcing links by category
CATEGORY_SOURCES = {
    'PC Hardware': [
        ('eBay', 'https://www.ebay.com/sch/i.html?_nkw={q}&_sop=15&LH_BIN=1'),
        ('eBay Sold', 'https://www.ebay.com/sch/i.html?_nkw={q}&LH_Complete=1&LH_Sold=1&_sop=13'),
        ('Amazon', 'https://www.amazon.com/s?k={q}'),
        ('Swappa', 'https://swappa.com/search?q={q}'),
        ('BackMarket', 'https://www.backmarket.com/en-us/search?q={q}'),
        ('Newegg', 'https://www.newegg.com/p/pl?d={q}'),
        ('Google Shopping', 'https://www.google.com/search?tbm=shop&q={q}'),
    ],
    'Keyboards': [
        ('eBay', 'https://www.ebay.com/sch/i.html?_nkw={q}&_sop=15&LH_BIN=1'),
        ('eBay Sold', 'https://www.ebay.com/sch/i.html?_nkw={q}&LH_Complete=1&LH_Sold=1&_sop=13'),
        ('Amazon', 'https://www.amazon.com/s?k={q}'),
        ('AliExpress', 'https://www.aliexpress.com/wholesale?SearchText={q}'),
        ('Drop', 'https://drop.com/search/result/keyword/{q}'),
        ('Google Shopping', 'https://www.google.com/search?tbm=shop&q={q}'),
    ],
    'Watches': [
        ('eBay', 'https://www.ebay.com/sch/i.html?_nkw={q}&_sop=15&LH_BIN=1'),
        ('eBay Sold', 'https://www.ebay.com/sch/i.html?_nkw={q}&LH_Complete=1&LH_Sold=1&_sop=13'),
        ('Chrono24', 'https://www.chrono24.com/search/index.htm?query={q}&dosearch=true'),
        ('Jomashop', 'https://www.jomashop.com/catalogsearch/result?q={q}'),
        ('Amazon', 'https://www.amazon.com/s?k={q}'),
        ('Google Shopping', 'https://www.google.com/search?tbm=shop&q={q}'),
    ],
    'Cameras': [
        ('eBay', 'https://www.ebay.com/sch/i.html?_nkw={q}&_sop=15&LH_BIN=1'),
        ('eBay Sold', 'https://www.ebay.com/sch/i.html?_nkw={q}&LH_Complete=1&LH_Sold=1&_sop=13'),
        ('KEH', 'https://www.keh.com/shop/catalogsearch/result/?q={q}'),
        ('MPB', 'https://www.mpb.com/en-us/search?query={q}'),
        ('Adorama Used', 'https://www.adorama.com/l/?searchinfo={q}&sel=Used'),
        ('Amazon', 'https://www.amazon.com/s?k={q}'),
        ('Google Shopping', 'https://www.google.com/search?tbm=shop&q={q}'),
    ],
    'Audio': [
        ('eBay', 'https://www.ebay.com/sch/i.html?_nkw={q}&_sop=15&LH_BIN=1'),
        ('eBay Sold', 'https://www.ebay.com/sch/i.html?_nkw={q}&LH_Complete=1&LH_Sold=1&_sop=13'),
        ('Amazon', 'https://www.amazon.com/s?k={q}'),
        ('AliExpress', 'https://www.aliexpress.com/wholesale?SearchText={q}'),
        ('Headphones.com', 'https://headphones.com/pages/search-results?q={q}'),
        ('Google Shopping', 'https://www.google.com/search?tbm=shop&q={q}'),
    ],
    'Knives': [
        ('eBay', 'https://www.ebay.com/sch/i.html?_nkw={q}&_sop=15&LH_BIN=1'),
        ('eBay Sold', 'https://www.ebay.com/sch/i.html?_nkw={q}&LH_Complete=1&LH_Sold=1&_sop=13'),
        ('BladeHQ', 'https://www.bladehq.com/cat--All--1--1--search={q}'),
        ('KnifeCenter', 'https://www.knifecenter.com/listing?search_query={q}'),
        ('Amazon', 'https://www.amazon.com/s?k={q}'),
        ('Google Shopping', 'https://www.google.com/search?tbm=shop&q={q}'),
    ],
    'Sneakers': [
        ('eBay', 'https://www.ebay.com/sch/i.html?_nkw={q}&_sop=15&LH_BIN=1'),
        ('eBay Sold', 'https://www.ebay.com/sch/i.html?_nkw={q}&LH_Complete=1&LH_Sold=1&_sop=13'),
        ('StockX', 'https://stockx.com/search?s={q}'),
        ('GOAT', 'https://www.goat.com/search?query={q}'),
        ('Amazon', 'https://www.amazon.com/s?k={q}'),
        ('Google Shopping', 'https://www.google.com/search?tbm=shop&q={q}'),
    ],
    'Games': [
        ('eBay', 'https://www.ebay.com/sch/i.html?_nkw={q}&_sop=15&LH_BIN=1'),
        ('eBay Sold', 'https://www.ebay.com/sch/i.html?_nkw={q}&LH_Complete=1&LH_Sold=1&_sop=13'),
        ('PriceCharting', 'https://www.pricecharting.com/search-products?q={q}'),
        ('DKOldies', 'https://www.dkoldies.com/search?q={q}'),
        ('Amazon', 'https://www.amazon.com/s?k={q}'),
        ('GameStop', 'https://www.gamestop.com/search/?q={q}&lang=default'),
        ('Google Shopping', 'https://www.google.com/search?tbm=shop&q={q}'),
    ],
    'Homelab': [
        ('eBay', 'https://www.ebay.com/sch/i.html?_nkw={q}&_sop=15&LH_BIN=1'),
        ('eBay Sold', 'https://www.ebay.com/sch/i.html?_nkw={q}&LH_Complete=1&LH_Sold=1&_sop=13'),
        ('ServerMonkey', 'https://www.servermonkey.com/catalogsearch/result/?q={q}'),
        ('TechMikeNY', 'https://www.techmikeny.com/search?q={q}'),
        ('Amazon', 'https://www.amazon.com/s?k={q}'),
        ('Google Shopping', 'https://www.google.com/search?tbm=shop&q={q}'),
    ],
    'Apple': [
        ('eBay', 'https://www.ebay.com/sch/i.html?_nkw={q}&_sop=15&LH_BIN=1'),
        ('eBay Sold', 'https://www.ebay.com/sch/i.html?_nkw={q}&LH_Complete=1&LH_Sold=1&_sop=13'),
        ('Swappa', 'https://swappa.com/search?q={q}'),
        ('BackMarket', 'https://www.backmarket.com/en-us/search?q={q}'),
        ('Apple Refurb', 'https://www.apple.com/shop/refurbished'),
        ('Amazon', 'https://www.amazon.com/s?k={q}'),
        ('Google Shopping', 'https://www.google.com/search?tbm=shop&q={q}'),
    ],
}


def get_sourcing_links(item_name, category):
    """Generate sourcing links for an item based on its category."""
    if not item_name or item_name == 'Unknown Item':
        return []

    # Clean item name for search
    search_term = re.sub(r'[^\w\s\-.]', ' ', item_name)
    search_term = re.sub(r'\s+', ' ', search_term).strip()[:80]
    encoded = urllib.parse.quote_plus(search_term)

    sources = CATEGORY_SOURCES.get(category, CATEGORY_SOURCES['PC Hardware'])
    links = []
    for name, url_template in sources:
        links.append({
            'name': name,
            'url': url_template.replace('{q}', encoded),
        })
    return links


def estimate_profit(budget_low, budget_high, source_price, category):
    """
    Calculate estimated profit.
    Returns dict with profit, margin %, and breakdown.
    """
    if not source_price:
        return None

    sell_price = budget_high or budget_low
    if not sell_price:
        return None

    ship_cost = SHIP_COST.get(category, 12)
    # Reddit has no platform fees (direct P2P via PayPal G&S = ~3%)
    payment_fee = round(sell_price * 0.03, 2)

    profit = sell_price - source_price - ship_cost - payment_fee
    margin = (profit / sell_price * 100) if sell_price > 0 else 0

    return {
        'sell_price': sell_price,
        'source_price': source_price,
        'ship_cost': ship_cost,
        'payment_fee': payment_fee,
        'profit': round(profit, 2),
        'margin': round(margin, 1),
    }


def try_get_ebay_prices(item_name):
    """
    Best-effort eBay sold price lookup via HTML scraping.
    Returns list of recent sold prices or empty list.
    """
    if not item_name or item_name == 'Unknown Item':
        return []

    search_term = re.sub(r'[^\w\s\-.]', ' ', item_name)
    search_term = re.sub(r'\s+', ' ', search_term).strip()[:60]
    encoded = urllib.parse.quote_plus(search_term)

    url = f'https://www.ebay.com/sch/i.html?_nkw={encoded}&LH_Complete=1&LH_Sold=1&_sop=13'
    headers = {
        'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
        'Accept-Language': 'en-US,en;q=0.9',
    }

    try:
        resp = requests.get(url, headers=headers, timeout=10)
        resp.raise_for_status()
        html = resp.text

        # Extract dollar amounts from the page
        all_prices = re.findall(r'\$(\d+(?:,\d{3})*\.\d{2})', html)
        prices = []
        seen = set()
        for p in all_prices:
            val = float(p.replace(',', ''))
            if 10 <= val <= 50000 and val not in seen:
                prices.append(val)
                seen.add(val)
                if len(prices) >= 10:
                    break

        return prices
    except Exception:
        return []
