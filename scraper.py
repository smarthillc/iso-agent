import requests
import re
import time
import urllib.parse

SUBREDDITS = {
    'hardwareswap':  {'category': 'PC Hardware'},
    'mechmarket':    {'category': 'Keyboards'},
    'Watchexchange': {'category': 'Watches'},
    'photomarket':   {'category': 'Cameras'},
    'AVexchange':    {'category': 'Audio'},
    'Knife_Swap':    {'category': 'Knives'},
    'sneakermarket': {'category': 'Sneakers'},
    'GameSale':      {'category': 'Games'},
    'homelabsales':  {'category': 'Homelab'},
    'Appleswap':     {'category': 'Apple'},
}

HEADERS = {
    'User-Agent': 'ISOAgent/1.0 (personal market research tool by u/iso_agent_bot)'
}

# Payment keywords that appear in [H] for buying posts
PAYMENT_KEYWORDS = [
    'paypal', 'cash', 'venmo', 'zelle', 'money', 'payment',
    'crypto', 'btc', 'apple pay', 'google pay', 'cashapp',
]


def scrape_all():
    """Scrape all configured subreddits for WTB/ISO posts."""
    all_posts = []
    for sub_name, config in SUBREDDITS.items():
        try:
            posts = scrape_subreddit(sub_name, config)
            all_posts.extend(posts)
            print(f"  r/{sub_name}: {len(posts)} WTB posts found")
            time.sleep(2)  # respect rate limits
        except Exception as e:
            print(f"  r/{sub_name}: ERROR - {e}")
    return all_posts


def is_buying_post(title, flair):
    """
    Detect if a post is a buying/WTB post. Handles multiple conventions:
    - [WTB] or [ISO] in title
    - Flair is "BUYING" or "Buying"
    - [H] PayPal/Cash [W] <item> pattern (buyer has payment, wants item)
    """
    title_upper = title.upper()
    flair_upper = (flair or '').upper()

    # Direct WTB/ISO tags
    if '[WTB]' in title_upper or '[ISO]' in title_upper:
        return True

    # [W] at start of title (homelabsales style: [W][USA-MN] item)
    # But NOT [WTS] or [WTT]
    if re.match(r'\[W\](?!\s*\w)', title, re.IGNORECASE):
        return True
    # [W] preceded only by location tags: [USA-MO] [W] item
    if re.search(r'^\[[A-Z]{2,3}(?:-[A-Z]{2})?\]\s*\[W\]', title, re.IGNORECASE):
        return True

    # Flair-based detection
    if flair_upper in ('BUYING', 'WANT TO BUY', 'WTB'):
        return True

    # [H] payment [W] item pattern
    # If [H] section contains payment keywords, it's a buying post
    h_match = re.search(r'\[H\]\s*(.*?)\s*\[W\]', title, re.IGNORECASE)
    if h_match:
        h_content = h_match.group(1).lower()
        if any(kw in h_content for kw in PAYMENT_KEYWORDS):
            return True
        # Also check for dollar amounts in [H] (e.g., [H] $300 [W] GPU)
        if re.search(r'\$\d+', h_content):
            return True

    return False


def extract_wanted_item(title):
    """
    Extract the wanted item from different post formats:
    - [WTB] <item>
    - [H] PayPal [W] <item>
    """
    title_clean = title

    # For [H] ... [W] ... format, the wanted item is after [W]
    w_match = re.search(r'\[W\]\s*(.*)', title, re.IGNORECASE)
    h_match = re.search(r'\[H\]\s*(.*?)\s*\[W\]', title, re.IGNORECASE)

    if w_match and h_match:
        h_content = h_match.group(1).lower()
        # If [H] has payment keywords, the [W] part is the item they want
        if any(kw in h_content for kw in PAYMENT_KEYWORDS) or re.search(r'\$\d+', h_content):
            item = w_match.group(1).strip()
        else:
            # [H] has items, [W] has payment = selling post (shouldn't reach here)
            item = re.sub(r'\[.*?\]', '', title).strip()
    elif w_match:
        item = w_match.group(1).strip()
    else:
        # Strip all bracket tags
        item = re.sub(r'\[.*?\]', '', title).strip()

    # Clean up
    item = re.sub(r'^\s*[-–—:,]\s*', '', item)
    item = re.sub(r'\s*[-–—:,]\s*$', '', item)
    item = re.sub(r'\s+', ' ', item).strip()

    return item if item else 'Unknown Item'


def scrape_subreddit(name, config):
    """Scrape a single subreddit for WTB/ISO posts."""
    url = f'https://www.reddit.com/r/{name}/new.json'
    resp = requests.get(url, headers=HEADERS, params={'limit': 100}, timeout=15)
    resp.raise_for_status()

    data = resp.json()
    children = data.get('data', {}).get('children', [])

    wtb_posts = []
    for child in children:
        d = child.get('data', {})
        title = d.get('title', '')
        flair = d.get('link_flair_text', '')

        if not is_buying_post(title, flair):
            continue

        body = d.get('selftext', '') or ''
        item_name = extract_wanted_item(title)
        classified = classify_post(title, body, item_name)

        wtb_posts.append({
            'reddit_id': d['id'],
            'subreddit': name,
            'category': config['category'],
            'title': title,
            'body': body[:2000],
            'author': d.get('author', '[deleted]'),
            'url': f"https://reddit.com{d.get('permalink', '')}",
            'created_utc': d.get('created_utc', 0),
            'num_comments': d.get('num_comments', 0),
            'ebay_search_url': make_ebay_url(item_name),
            **classified,
        })

    return wtb_posts


def classify_post(title, body, item_name):
    """Extract budget, location, urgency from a WTB post."""
    full_text = f"{title}\n{body}"

    # Extract location from tags like [USA-MO], [US-CA], [CAN-ON]
    loc_match = re.search(r'\[(US[A]?-[A-Z]{2}|CAN-[A-Z]{2}|EU-[A-Z]{2})\]', title)
    location = loc_match.group(1) if loc_match else None

    # Extract budget
    budget_low, budget_high = extract_budget(full_text)

    # Detect urgency
    urgency = 'normal'
    urgency_patterns = ['asap', 'urgent', 'desperately', 'need today',
                        'need asap', 'local only', 'willing to overpay']
    if any(p in full_text.lower() for p in urgency_patterns):
        urgency = 'high'

    return {
        'item_name': item_name,
        'budget_low': budget_low,
        'budget_high': budget_high,
        'location': location,
        'urgency': urgency,
    }


def extract_budget(text):
    """Pull price/budget from text. Returns (low, high) or (price, None)."""
    # Range: $100-150, $100-$150, $100 - $150, $100 to $150
    range_match = re.search(
        r'\$\s*(\d+(?:,\d{3})*(?:\.\d{2})?)\s*[-–—to]+\s*\$?\s*(\d+(?:,\d{3})*(?:\.\d{2})?)',
        text, re.IGNORECASE
    )
    if range_match:
        low = float(range_match.group(1).replace(',', ''))
        high = float(range_match.group(2).replace(',', ''))
        if 5 <= low <= 50000 and 5 <= high <= 50000:
            return (min(low, high), max(low, high))

    # Single prices: $100, $1,000.00
    prices = re.findall(r'\$\s*(\d+(?:,\d{3})*(?:\.\d{2})?)', text)
    if prices:
        amounts = [float(p.replace(',', '')) for p in prices]
        amounts = [a for a in amounts if 5 <= a <= 50000]
        if len(amounts) >= 2:
            return (min(amounts), max(amounts))
        elif len(amounts) == 1:
            return (amounts[0], None)

    return (None, None)


def make_ebay_url(item_name):
    """Generate an eBay sold listings search URL for an item."""
    if not item_name or item_name == 'Unknown Item':
        return ''
    search_term = re.sub(r'[^\w\s]', ' ', item_name)
    search_term = re.sub(r'\s+', ' ', search_term).strip()[:80]
    encoded = urllib.parse.quote_plus(search_term)
    return f'https://www.ebay.com/sch/i.html?_nkw={encoded}&LH_Complete=1&LH_Sold=1&_sop=13'
