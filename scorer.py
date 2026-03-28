import time

# How easy is each category to source and ship (1-10)
CATEGORY_EASE = {
    'PC Hardware': 6,
    'Keyboards':   8,
    'Watches':     5,
    'Cameras':     5,
    'Audio':       4,
    'Knives':      7,
    'Sneakers':    6,
    'Games':       9,
    'Homelab':     3,
    'Apple':       7,
}

# Typical margin potential by category (1-10)
CATEGORY_MARGIN = {
    'PC Hardware': 4,
    'Keyboards':   9,
    'Watches':     7,
    'Cameras':     6,
    'Audio':       8,
    'Knives':      6,
    'Sneakers':    5,
    'Games':       7,
    'Homelab':     5,
    'Apple':       5,
}

# Approx shipping cost for scoring penalty
SHIP_COST = {
    'PC Hardware': 15,
    'Keyboards':   8,
    'Watches':     12,
    'Cameras':     12,
    'Audio':       20,
    'Knives':      8,
    'Sneakers':    15,
    'Games':       5,
    'Homelab':     25,
    'Apple':       12,
}


def score_opportunities(posts):
    """Score a list of opportunities and return them with scores attached."""
    for post in posts:
        post['score'] = compute_score(post, posts)
    return posts


def compute_score(opp, all_opps):
    """
    Score 0-100 based on:
      - Budget signal (0-25): does the buyer have money and state it?
      - Demand frequency (0-25): how many people want similar items?
      - Category potential (0-25): margin * ease
      - Freshness (0-25): newer posts = more actionable
    """
    score = 0

    # --- Budget signal (0-25) ---
    budget = opp.get('budget_high') or opp.get('budget_low')
    if budget:
        if budget >= 500:
            score += 25
        elif budget >= 200:
            score += 20
        elif budget >= 100:
            score += 15
        elif budget >= 50:
            score += 10
        else:
            score += 5
    # No budget stated = weak signal but not zero (they still want it)
    else:
        score += 3

    # --- Demand frequency (0-25) ---
    item_lower = (opp.get('item_name') or '').lower()
    keywords = set(item_lower.split()) - {'and', 'or', 'the', 'a', 'an', 'for', 'with', 'in', 'on'}
    if keywords:
        similar = 0
        for other in all_opps:
            if other['reddit_id'] == opp['reddit_id']:
                continue
            other_words = set((other.get('item_name') or '').lower().split())
            overlap = keywords & other_words
            if len(overlap) >= max(1, len(keywords) // 2):
                similar += 1
        demand_pts = min(similar * 4, 25)
        score += demand_pts
    else:
        score += 0

    # --- Category potential (0-25) ---
    cat = opp.get('category', '')
    ease = CATEGORY_EASE.get(cat, 5)
    margin = CATEGORY_MARGIN.get(cat, 5)
    cat_score = ((ease + margin) / 20) * 25  # normalize to 0-25
    score += round(cat_score)

    # --- Freshness (0-25) ---
    created = opp.get('created_utc', 0)
    if created:
        age_hours = (time.time() - created) / 3600
        if age_hours < 1:
            score += 25
        elif age_hours < 3:
            score += 22
        elif age_hours < 6:
            score += 18
        elif age_hours < 12:
            score += 14
        elif age_hours < 24:
            score += 10
        elif age_hours < 48:
            score += 5
        else:
            score += 2

    # --- Urgency bonus ---
    if opp.get('urgency') == 'high':
        score += 5

    return min(score, 100)
