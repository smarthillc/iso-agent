#!/usr/bin/env python3
"""ISO Agent - demand-driven deal finder."""

import os
import json
import threading
from datetime import datetime
from flask import Flask, render_template, jsonify, request, Response, stream_with_context
from apscheduler.schedulers.background import BackgroundScheduler
from database import (init_db, save_opportunity, get_opportunities, update_status,
                      get_stats, log_scan, update_source, update_ebay_avg, get_opportunity,
                      get_passed_reddit_ids, purge_old_passed,
                      save_chat_message, get_chat_history)
from scraper import scrape_all
from scorer import score_opportunities
from sourcing import get_sourcing_links, estimate_profit, try_get_ebay_prices, SHIP_COST
from agent import chat_sync, get_client
from landing import generate_landing_page

app = Flask(__name__)

# Lock to prevent concurrent scans
scan_lock = threading.Lock()
scan_running = False


def run_scan():
    """Execute a full scan of all subreddits."""
    global scan_running
    if not scan_lock.acquire(blocking=False):
        return {'error': 'Scan already in progress'}

    scan_running = True
    try:
        started = datetime.now().isoformat()
        print(f"\n{'='*50}")
        print(f"SCAN STARTED at {started}")
        print(f"{'='*50}")

        # Purge passed items older than 5 days
        purged = purge_old_passed(days=5)
        if purged:
            print(f"  Purged {purged} passed items older than 5 days")

        # Get passed IDs so we skip them
        passed_ids = get_passed_reddit_ids()

        posts = scrape_all()
        # Filter out anything already passed
        posts = [p for p in posts if p['reddit_id'] not in passed_ids]
        scored = score_opportunities(posts)

        new_count = 0
        for post in scored:
            if save_opportunity(post):
                new_count += 1

        completed = datetime.now().isoformat()
        log_scan(started, completed, len(posts), new_count)

        print(f"\nSCAN COMPLETE: {len(posts)} WTB posts found, {new_count} new")
        print(f"{'='*50}\n")

        return {'posts_found': len(posts), 'new_posts': new_count}
    finally:
        scan_running = False
        scan_lock.release()


# --- Routes ---

@app.route('/')
def dashboard():
    return render_template('dashboard.html')


@app.route('/api/opportunities')
def api_opportunities():
    status = request.args.get('status', 'all')
    category = request.args.get('category', 'all')
    min_score = int(request.args.get('min_score', 0))
    return jsonify(get_opportunities(status=status, category=category, min_score=min_score))


@app.route('/api/opportunities/<int:opp_id>/status', methods=['POST'])
def api_update_status(opp_id):
    data = request.get_json()
    new_status = data.get('status', 'new')
    update_status(opp_id, new_status)
    return jsonify({'ok': True})


@app.route('/api/opportunities/<int:opp_id>/source', methods=['POST'])
def api_update_source(opp_id):
    data = request.get_json()
    source_price = float(data.get('source_price', 0))
    source_url = data.get('source_url', '')
    source_platform = data.get('source_platform', '')
    update_source(opp_id, source_price, source_url, source_platform)
    return jsonify({'ok': True})


@app.route('/api/opportunities/<int:opp_id>/sourcing')
def api_sourcing(opp_id):
    """Get sourcing links and profit estimate for an opportunity."""
    opp = get_opportunity(opp_id)
    if not opp:
        return jsonify({'error': 'Not found'}), 404

    links = get_sourcing_links(opp['item_name'], opp['category'])
    ship_cost = SHIP_COST.get(opp['category'], 12)

    result = {
        'links': links,
        'ship_cost': ship_cost,
        'ebay_avg_price': opp.get('ebay_avg_price'),
        'source_price': opp.get('source_price'),
        'source_url': opp.get('source_url', ''),
        'source_platform': opp.get('source_platform', ''),
    }

    # Calculate profit if we have source price
    if opp.get('source_price'):
        result['profit'] = estimate_profit(
            opp['budget_low'], opp['budget_high'],
            opp['source_price'], opp['category']
        )

    return jsonify(result)


@app.route('/api/opportunities/<int:opp_id>/ebay-lookup', methods=['POST'])
def api_ebay_lookup(opp_id):
    """Look up eBay sold prices for an opportunity."""
    opp = get_opportunity(opp_id)
    if not opp:
        return jsonify({'error': 'Not found'}), 404

    raw_prices = try_get_ebay_prices(opp['item_name'])
    # Filter outliers: remove prices below 20% of median
    prices = raw_prices
    if len(prices) >= 3:
        sorted_p = sorted(prices)
        median = sorted_p[len(sorted_p) // 2]
        prices = [p for p in prices if p >= median * 0.2]
    avg_price = round(sum(prices) / len(prices), 2) if prices else None

    if avg_price:
        update_ebay_avg(opp_id, avg_price)

    profit = None
    if avg_price and (opp['budget_low'] or opp['budget_high']):
        profit = estimate_profit(
            opp['budget_low'], opp['budget_high'],
            avg_price, opp['category']
        )

    return jsonify({
        'prices': prices,
        'avg_price': avg_price,
        'count': len(prices),
        'profit': profit,
    })


@app.route('/api/chat', methods=['POST'])
def api_chat():
    """Chat with the sourcing agent about an opportunity."""
    data = request.get_json()
    opp_id = data.get('opp_id')
    messages = data.get('messages', [])

    opp = get_opportunity(opp_id)
    if not opp:
        return jsonify({'error': 'Opportunity not found'}), 404

    try:
        get_client()
    except ValueError:
        return jsonify({'error': 'ANTHROPIC_API_KEY not set. Export it and restart the server.'}), 400

    # Save the user message (last one in the list)
    if messages:
        last = messages[-1]
        if last.get('role') == 'user':
            save_chat_message(opp_id, 'user', last['content'])

    try:
        response_text = chat_sync(opp, messages)
        # Save agent response
        save_chat_message(opp_id, 'assistant', response_text)
        return jsonify({'response': response_text})
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/opportunities/<int:opp_id>/chat-history')
def api_chat_history(opp_id):
    """Get cached chat history for an opportunity."""
    return jsonify(get_chat_history(opp_id))


@app.route('/api/opportunities/<int:opp_id>/landing-page', methods=['POST'])
def api_create_landing_page(opp_id):
    """Generate a landing page for an opportunity."""
    opp = get_opportunity(opp_id)
    if not opp:
        return jsonify({'error': 'Not found'}), 404

    data = request.get_json() or {}
    chat_history = data.get('chat_history', [])

    try:
        filename, error = generate_landing_page(opp, chat_history)
        if error:
            return jsonify({'error': error}), 500
        return jsonify({'url': f'/pages/{filename}', 'filename': filename})
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/pages/<path:filename>')
def serve_page(filename):
    """Serve generated landing pages."""
    import os
    pages_dir = os.path.join(os.path.dirname(__file__), 'pages')
    filepath = os.path.join(pages_dir, filename)
    if not os.path.exists(filepath):
        return 'Page not found', 404
    with open(filepath, 'r') as f:
        return f.read()


@app.route('/api/scan', methods=['POST'])
def api_scan():
    result = run_scan()
    return jsonify(result)


@app.route('/api/stats')
def api_stats():
    stats = get_stats()
    stats['scan_running'] = scan_running
    return jsonify(stats)


if __name__ == '__main__':
    init_db()

    # Run initial scan on startup
    print("Running initial scan...")
    run_scan()

    # Schedule scans every 30 minutes
    scheduler = BackgroundScheduler()
    scheduler.add_job(run_scan, 'interval', minutes=60, id='auto_scan')
    scheduler.start()
    print("Scheduler started: scanning every 60 minutes")

    app.run(host='127.0.0.1', port=3456, debug=False)
