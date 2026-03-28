"""Generate Shopify-quality landing pages, themed by product category."""

import os
import json
import re
import anthropic

PAGES_DIR = os.path.join(os.path.dirname(__file__), 'pages')

# Category-specific color themes and vibes
THEMES = {
    'PC Hardware': {
        'accent': '#00ff88', 'accent2': '#00ccff', 'glow': 'rgba(0,255,136,0.15)',
        'bg': '#0a0a12', 'card': '#0f0f1a', 'border': '#1a1a2e',
        'font': "'Inter', system-ui, sans-serif", 'vibe': 'tech',
    },
    'Keyboards': {
        'accent': '#ff6b9d', 'accent2': '#c084fc', 'glow': 'rgba(255,107,157,0.15)',
        'bg': '#0d0b14', 'card': '#13111c', 'border': '#1e1a2e',
        'font': "'Inter', system-ui, sans-serif", 'vibe': 'tech',
    },
    'Watches': {
        'accent': '#d4a853', 'accent2': '#c9956b', 'glow': 'rgba(212,168,83,0.1)',
        'bg': '#0a0908', 'card': '#12110e', 'border': '#2a2520',
        'font': "'Georgia', 'Times New Roman', serif", 'vibe': 'luxury',
    },
    'Cameras': {
        'accent': '#f97316', 'accent2': '#fb923c', 'glow': 'rgba(249,115,22,0.1)',
        'bg': '#0a0a0a', 'card': '#141414', 'border': '#222222',
        'font': "'Inter', system-ui, sans-serif", 'vibe': 'minimal',
    },
    'Audio': {
        'accent': '#8b5cf6', 'accent2': '#a78bfa', 'glow': 'rgba(139,92,246,0.12)',
        'bg': '#08070f', 'card': '#0f0e18', 'border': '#1c1a2e',
        'font': "'Inter', system-ui, sans-serif", 'vibe': 'tech',
    },
    'Knives': {
        'accent': '#b45309', 'accent2': '#d97706', 'glow': 'rgba(180,83,9,0.1)',
        'bg': '#0c0a08', 'card': '#141210', 'border': '#2a2418',
        'font': "'Inter', system-ui, sans-serif", 'vibe': 'tactical',
    },
    'Sneakers': {
        'accent': '#ef4444', 'accent2': '#f97316', 'glow': 'rgba(239,68,68,0.12)',
        'bg': '#0a0a0a', 'card': '#141414', 'border': '#222222',
        'font': "'Inter', system-ui, sans-serif", 'vibe': 'streetwear',
    },
    'Games': {
        'accent': '#22c55e', 'accent2': '#06b6d4', 'glow': 'rgba(34,197,94,0.12)',
        'bg': '#050a0f', 'card': '#0a1018', 'border': '#142030',
        'font': "'Inter', system-ui, sans-serif", 'vibe': 'tech',
    },
    'Homelab': {
        'accent': '#06b6d4', 'accent2': '#0ea5e9', 'glow': 'rgba(6,182,212,0.1)',
        'bg': '#0a0c10', 'card': '#0e1118', 'border': '#1a2030',
        'font': "'JetBrains Mono', monospace", 'vibe': 'tech',
    },
    'Apple': {
        'accent': '#e2e8f0', 'accent2': '#94a3b8', 'glow': 'rgba(226,232,240,0.06)',
        'bg': '#000000', 'card': '#111111', 'border': '#1c1c1c',
        'font': "-apple-system, 'SF Pro Display', 'Helvetica Neue', sans-serif", 'vibe': 'minimal',
    },
}


def generate_landing_page(opp, chat_history):
    """Use the agent to generate product details, then build a landing page."""
    client = anthropic.Anthropic(api_key=os.environ.get('ANTHROPIC_API_KEY', ''))

    category = opp.get('category', 'PC Hardware')
    theme = THEMES.get(category, THEMES['PC Hardware'])

    messages = list(chat_history) if chat_history else []
    messages.append({
        "role": "user",
        "content": f"""Based on your sourcing research, generate content for a premium product landing page.

The buyer is into {category} - make the copy match what appeals to that audience.

Return ONLY a JSON block with these fields:
{{
  "product_name": "full product name",
  "tagline": "one punchy line that sells it",
  "hero_description": "2-3 sentences - the hook. Make the buyer WANT this.",
  "features": [
    {{"icon": "emoji", "title": "feature name", "desc": "one line description"}},
    {{"icon": "emoji", "title": "feature name", "desc": "one line description"}},
    {{"icon": "emoji", "title": "feature name", "desc": "one line description"}},
    {{"icon": "emoji", "title": "feature name", "desc": "one line description"}},
    {{"icon": "emoji", "title": "feature name", "desc": "one line description"}},
    {{"icon": "emoji", "title": "feature name", "desc": "one line description"}}
  ],
  "specs": [
    {{"label": "spec name", "value": "spec value"}},
    {{"label": "spec name", "value": "spec value"}},
    {{"label": "spec name", "value": "spec value"}},
    {{"label": "spec name", "value": "spec value"}},
    {{"label": "spec name", "value": "spec value"}},
    {{"label": "spec name", "value": "spec value"}}
  ],
  "condition": "New / Like New / Excellent / Good",
  "price": "$XXX",
  "original_price": "$XXX (retail/MSRP for comparison, or null)",
  "shipping": "Free shipping / $XX flat rate",
  "delivery_time": "Ships within 1-3 business days",
  "trust_points": ["point 1", "point 2", "point 3"],
  "faq": [
    {{"q": "question", "a": "answer"}},
    {{"q": "question", "a": "answer"}},
    {{"q": "question", "a": "answer"}}
  ],
  "image_query": "precise google image search query for product photo"
}}"""
    })

    response = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=1500,
        system="You are a premium e-commerce copywriter. Return only valid JSON. No markdown, no explanation.",
        messages=messages,
    )

    text = ""
    for block in response.content:
        if block.type == "text":
            text += block.text

    json_match = re.search(r'\{.*\}', text, re.DOTALL)
    if not json_match:
        return None, "Could not generate page content"

    try:
        data = json.loads(json_match.group())
    except json.JSONDecodeError:
        return None, "Invalid JSON from agent"

    page_id = opp['id']
    html = build_page_html(data, opp, theme, category)

    filename = f"deal-{page_id}.html"
    filepath = os.path.join(PAGES_DIR, filename)
    with open(filepath, 'w') as f:
        f.write(html)

    return filename, None


def build_page_html(data, opp, theme, category):
    """Build a Shopify-grade landing page."""
    p = data  # shorthand
    t = theme

    product_name = p.get('product_name', opp.get('item_name', 'Product'))
    tagline = p.get('tagline', '')
    hero_desc = p.get('hero_description', '')
    condition = p.get('condition', 'New')
    price = p.get('price', '')
    original_price = p.get('original_price')
    shipping = p.get('shipping', 'Free shipping')
    delivery = p.get('delivery_time', 'Ships in 1-3 days')
    image_query = p.get('image_query', product_name)
    features = p.get('features', [])
    specs = p.get('specs', [])
    trust_points = p.get('trust_points', [])
    faq = p.get('faq', [])

    image_search = f"https://www.google.com/search?tbm=isch&q={image_query.replace(' ', '+')}"
    reddit_url = opp.get('url', '#')

    # Build features grid
    features_html = ''
    for f in features[:6]:
        features_html += f'''
            <div class="feature-card">
                <div class="feature-icon">{f.get("icon", "")}</div>
                <div class="feature-title">{f.get("title", "")}</div>
                <div class="feature-desc">{f.get("desc", "")}</div>
            </div>'''

    # Build specs table
    specs_html = ''
    for s in specs[:8]:
        specs_html += f'''
            <div class="spec-row">
                <span class="spec-label">{s.get("label", "")}</span>
                <span class="spec-value">{s.get("value", "")}</span>
            </div>'''

    # Build trust badges
    trust_html = ''
    trust_icons = ['shield', 'check-circle', 'truck']
    for i, tp in enumerate(trust_points[:3]):
        icon = trust_icons[i % 3]
        trust_html += f'<div class="trust-item"><div class="trust-icon-wrap"><svg class="trust-icon" viewBox="0 0 24 24" fill="none" stroke="{t["accent"]}" stroke-width="2"><path d="{_get_svg_path(icon)}"/></svg></div><span>{tp}</span></div>'

    # Build FAQ
    faq_html = ''
    for i, f in enumerate(faq[:4]):
        faq_html += f'''
            <div class="faq-item" onclick="this.classList.toggle('open')">
                <div class="faq-q">
                    <span>{f.get("q", "")}</span>
                    <span class="faq-arrow">+</span>
                </div>
                <div class="faq-a">{f.get("a", "")}</div>
            </div>'''

    # Original price strikethrough
    price_compare = ''
    if original_price:
        price_compare = f'<span class="price-original">{original_price}</span>'

    # Condition badge
    cond_colors = {'new': t['accent'], 'like new': '#06b6d4', 'excellent': '#22c55e',
                   'good': '#eab308', 'refurbished': '#8b5cf6'}
    cond_color = cond_colors.get(condition.lower(), t['accent'])

    return f'''<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{product_name}</title>
    <link rel="preconnect" href="https://fonts.googleapis.com">
    <link href="https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700;800;900&family=JetBrains+Mono:wght@400;500;600&display=swap" rel="stylesheet">
    <style>
        * {{ margin: 0; padding: 0; box-sizing: border-box; }}
        html {{ scroll-behavior: smooth; }}
        body {{
            font-family: {t["font"]};
            background: {t["bg"]};
            color: #c8cdd3;
            min-height: 100vh;
            -webkit-font-smoothing: antialiased;
        }}

        /* ---- NAV ---- */
        .nav {{
            position: sticky; top: 0; z-index: 50;
            background: {t["bg"]}ee;
            backdrop-filter: blur(20px);
            border-bottom: 1px solid {t["border"]};
            padding: 14px 0;
        }}
        .nav-inner {{
            max-width: 1100px; margin: 0 auto; padding: 0 24px;
            display: flex; justify-content: space-between; align-items: center;
        }}
        .nav-brand {{ font-weight: 800; font-size: 18px; color: white; letter-spacing: -0.5px; }}
        .nav-cta {{
            background: {t["accent"]}; color: {t["bg"]};
            padding: 10px 24px; border-radius: 8px; text-decoration: none;
            font-weight: 700; font-size: 14px; transition: all 0.2s;
        }}
        .nav-cta:hover {{ transform: translateY(-1px); box-shadow: 0 4px 20px {t["glow"]}; }}

        /* ---- HERO ---- */
        .hero {{
            max-width: 1100px; margin: 0 auto; padding: 60px 24px 40px;
            display: grid; grid-template-columns: 1fr 1fr; gap: 60px; align-items: center;
        }}
        @media (max-width: 768px) {{ .hero {{ grid-template-columns: 1fr; gap: 30px; padding: 30px 20px; }} }}
        .hero-text {{ }}
        .hero-badge {{
            display: inline-block; padding: 5px 14px; border-radius: 20px;
            font-size: 11px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.08em;
            border: 1px solid {cond_color}44; color: {cond_color};
            background: {cond_color}15; margin-bottom: 20px;
        }}
        .hero h1 {{
            font-size: 42px; font-weight: 900; color: #ffffff;
            line-height: 1.1; letter-spacing: -1.5px; margin-bottom: 16px;
        }}
        @media (max-width: 768px) {{ .hero h1 {{ font-size: 30px; }} }}
        .hero-tagline {{
            font-size: 18px; color: #8892a0; line-height: 1.5; margin-bottom: 32px;
        }}
        .hero-price-row {{ display: flex; align-items: baseline; gap: 14px; margin-bottom: 8px; }}
        .hero-price {{ font-size: 44px; font-weight: 900; color: {t["accent"]}; letter-spacing: -1px; }}
        .price-original {{
            font-size: 20px; color: #4a5060; text-decoration: line-through;
        }}
        .hero-shipping {{ font-size: 14px; color: #5a6070; margin-bottom: 28px; }}
        .hero-desc {{
            font-size: 15px; line-height: 1.8; color: #8892a0; margin-bottom: 32px;
            border-left: 2px solid {t["accent"]}33; padding-left: 16px;
        }}
        .hero-cta {{
            display: inline-block; background: {t["accent"]}; color: {t["bg"]};
            padding: 16px 40px; border-radius: 10px; text-decoration: none;
            font-weight: 800; font-size: 16px; transition: all 0.2s; border: none; cursor: pointer;
        }}
        .hero-cta:hover {{ transform: translateY(-2px); box-shadow: 0 8px 30px {t["glow"]}; }}
        .hero-cta-sub {{ display: block; text-align: center; margin-top: 10px; font-size: 12px; color: #4a5060; }}

        /* ---- IMAGE ---- */
        .hero-image {{
            background: {t["card"]};
            border: 1px solid {t["border"]};
            border-radius: 16px;
            aspect-ratio: 1;
            display: flex; flex-direction: column; align-items: center; justify-content: center;
            position: relative; overflow: hidden;
        }}
        .hero-image::before {{
            content: ''; position: absolute; top: -50%; left: -50%;
            width: 200%; height: 200%;
            background: radial-gradient(circle at 30% 70%, {t["glow"]} 0%, transparent 50%);
        }}
        .image-placeholder-text {{ color: #3a4050; font-size: 14px; z-index: 1; }}
        .image-placeholder-text a {{ color: {t["accent"]}; }}
        .image-placeholder-icon {{ font-size: 48px; margin-bottom: 12px; z-index: 1; opacity: 0.3; }}

        /* ---- TRUST BAR ---- */
        .trust-bar {{
            max-width: 1100px; margin: 0 auto; padding: 30px 24px;
            border-top: 1px solid {t["border"]}; border-bottom: 1px solid {t["border"]};
        }}
        .trust-inner {{ display: flex; justify-content: center; gap: 48px; flex-wrap: wrap; }}
        .trust-item {{ display: flex; align-items: center; gap: 10px; font-size: 13px; color: #6a7080; font-weight: 500; }}
        .trust-icon-wrap {{ width: 32px; height: 32px; display: flex; align-items: center; justify-content: center; border-radius: 8px; background: {t["accent"]}10; }}
        .trust-icon {{ width: 18px; height: 18px; }}

        /* ---- FEATURES ---- */
        .features {{
            max-width: 1100px; margin: 0 auto; padding: 70px 24px;
        }}
        .section-label {{
            text-align: center; font-size: 11px; font-weight: 700; text-transform: uppercase;
            letter-spacing: 0.15em; color: {t["accent"]}; margin-bottom: 10px;
        }}
        .section-title {{
            text-align: center; font-size: 32px; font-weight: 800; color: white;
            letter-spacing: -1px; margin-bottom: 50px;
        }}
        .features-grid {{
            display: grid; grid-template-columns: repeat(3, 1fr); gap: 20px;
        }}
        @media (max-width: 768px) {{ .features-grid {{ grid-template-columns: 1fr; }} }}
        .feature-card {{
            background: {t["card"]}; border: 1px solid {t["border"]}; border-radius: 12px;
            padding: 28px; transition: all 0.3s;
        }}
        .feature-card:hover {{ border-color: {t["accent"]}44; transform: translateY(-2px); }}
        .feature-icon {{ font-size: 28px; margin-bottom: 14px; }}
        .feature-title {{ font-size: 15px; font-weight: 700; color: white; margin-bottom: 6px; }}
        .feature-desc {{ font-size: 13px; color: #6a7080; line-height: 1.5; }}

        /* ---- SPECS ---- */
        .specs-section {{
            max-width: 1100px; margin: 0 auto; padding: 0 24px 70px;
        }}
        .specs-card {{
            background: {t["card"]}; border: 1px solid {t["border"]};
            border-radius: 16px; overflow: hidden; max-width: 700px; margin: 0 auto;
        }}
        .spec-row {{
            display: flex; justify-content: space-between; padding: 16px 28px;
            border-bottom: 1px solid {t["border"]}; font-size: 14px;
        }}
        .spec-row:last-child {{ border-bottom: none; }}
        .spec-label {{ color: #6a7080; font-weight: 500; }}
        .spec-value {{ color: #e0e4ea; font-weight: 600; text-align: right; }}

        /* ---- FAQ ---- */
        .faq-section {{
            max-width: 700px; margin: 0 auto; padding: 0 24px 70px;
        }}
        .faq-item {{
            border-bottom: 1px solid {t["border"]}; cursor: pointer;
        }}
        .faq-q {{
            display: flex; justify-content: space-between; align-items: center;
            padding: 20px 0; font-size: 15px; font-weight: 600; color: #d0d4da;
        }}
        .faq-arrow {{ font-size: 20px; color: #4a5060; transition: transform 0.2s; }}
        .faq-item.open .faq-arrow {{ transform: rotate(45deg); }}
        .faq-a {{
            max-height: 0; overflow: hidden; transition: max-height 0.3s, padding 0.3s;
            font-size: 14px; color: #6a7080; line-height: 1.7;
        }}
        .faq-item.open .faq-a {{ max-height: 200px; padding-bottom: 20px; }}

        /* ---- BOTTOM CTA ---- */
        .bottom-cta {{
            text-align: center; padding: 60px 24px 80px;
            background: linear-gradient(180deg, transparent, {t["accent"]}08);
        }}
        .bottom-cta h2 {{ font-size: 28px; font-weight: 800; color: white; margin-bottom: 8px; letter-spacing: -0.5px; }}
        .bottom-cta p {{ color: #5a6070; margin-bottom: 28px; font-size: 15px; }}

        /* ---- FOOTER ---- */
        .footer {{
            text-align: center; padding: 24px;
            border-top: 1px solid {t["border"]};
            font-size: 11px; color: #2a3040;
        }}
    </style>
</head>
<body>

    <!-- Nav -->
    <nav class="nav">
        <div class="nav-inner">
            <div class="nav-brand">ISO Deals</div>
            <a href="{reddit_url}" target="_blank" class="nav-cta">Get This Deal</a>
        </div>
    </nav>

    <!-- Hero -->
    <section class="hero">
        <div class="hero-text">
            <div class="hero-badge">{condition}</div>
            <h1>{product_name}</h1>
            <p class="hero-tagline">{tagline}</p>
            <div class="hero-price-row">
                <span class="hero-price">{price}</span>
                {price_compare}
            </div>
            <p class="hero-shipping">{shipping} &mdash; {delivery}</p>
            <p class="hero-desc">{hero_desc}</p>
            <a href="{reddit_url}" target="_blank" class="hero-cta">I Have This &mdash; Message Me</a>
            <span class="hero-cta-sub">Secure payment via PayPal Goods &amp; Services</span>
        </div>
        <div class="hero-image">
            <div class="image-placeholder-icon">&#128247;</div>
            <div class="image-placeholder-text">
                Product Photo<br>
                <a href="{image_search}" target="_blank">Find image &rarr;</a>
            </div>
        </div>
    </section>

    <!-- Trust Bar -->
    <section class="trust-bar">
        <div class="trust-inner">
            {trust_html}
        </div>
    </section>

    <!-- Features -->
    <section class="features">
        <div class="section-label">Why This Deal</div>
        <div class="section-title">Everything you need to know</div>
        <div class="features-grid">
            {features_html}
        </div>
    </section>

    <!-- Specs -->
    <section class="specs-section">
        <div class="section-label">Technical</div>
        <div class="section-title">Specifications</div>
        <div class="specs-card">
            {specs_html}
        </div>
    </section>

    <!-- FAQ -->
    <section class="faq-section">
        <div class="section-label">Questions</div>
        <div class="section-title">FAQ</div>
        {faq_html}
    </section>

    <!-- Bottom CTA -->
    <section class="bottom-cta">
        <h2>Ready to grab this deal?</h2>
        <p>Protected by PayPal Goods &amp; Services buyer protection.</p>
        <a href="{reddit_url}" target="_blank" class="hero-cta">Message Me Now</a>
    </section>

    <footer class="footer">
        Generated by ISO Agent &mdash; Demand-driven deals
    </footer>

</body>
</html>'''


def _get_svg_path(icon):
    """Simple SVG paths for trust icons."""
    paths = {
        'shield': 'M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z',
        'check-circle': 'M22 11.08V12a10 10 0 1 1-5.93-9.14M22 4L12 14.01l-3-3',
        'truck': 'M1 3h15v13H1zM16 8h4l3 3v5h-7V8zM5.5 21a2.5 2.5 0 1 0 0-5 2.5 2.5 0 0 0 0 5zM18.5 21a2.5 2.5 0 1 0 0-5 2.5 2.5 0 0 0 0 5z',
    }
    return paths.get(icon, paths['check-circle'])
