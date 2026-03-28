import sqlite3
import os
from datetime import datetime

DB_PATH = os.path.join(os.path.dirname(__file__), 'data', 'iso_agent.db')


def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = get_conn()
    conn.executescript('''
        CREATE TABLE IF NOT EXISTS opportunities (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            reddit_id TEXT UNIQUE,
            subreddit TEXT,
            category TEXT,
            title TEXT,
            body TEXT,
            author TEXT,
            url TEXT,
            created_utc REAL,
            num_comments INTEGER DEFAULT 0,
            item_name TEXT,
            budget_low REAL,
            budget_high REAL,
            location TEXT,
            urgency TEXT DEFAULT 'normal',
            ebay_search_url TEXT,
            source_price REAL,
            source_url TEXT DEFAULT '',
            source_platform TEXT DEFAULT '',
            ebay_avg_price REAL,
            score INTEGER DEFAULT 0,
            status TEXT DEFAULT 'new',
            scraped_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS chat_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            opp_id INTEGER NOT NULL,
            role TEXT NOT NULL,
            content TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (opp_id) REFERENCES opportunities(id)
        );

        CREATE TABLE IF NOT EXISTS scan_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            started_at TIMESTAMP,
            completed_at TIMESTAMP,
            posts_found INTEGER DEFAULT 0,
            new_posts INTEGER DEFAULT 0
        );
    ''')
    conn.commit()
    conn.close()


def save_opportunity(data):
    """Insert a new opportunity, skip if already exists. Returns True if new."""
    conn = get_conn()
    cursor = conn.cursor()
    cursor.execute('''
        INSERT OR IGNORE INTO opportunities
        (reddit_id, subreddit, category, title, body, author, url,
         created_utc, num_comments, item_name, budget_low, budget_high,
         location, urgency, ebay_search_url, score)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    ''', (
        data['reddit_id'], data['subreddit'], data['category'],
        data['title'], data['body'], data['author'], data['url'],
        data['created_utc'], data['num_comments'], data['item_name'],
        data.get('budget_low'), data.get('budget_high'),
        data.get('location'), data.get('urgency', 'normal'),
        data.get('ebay_search_url', ''), data.get('score', 0)
    ))
    is_new = cursor.rowcount > 0
    conn.commit()
    conn.close()
    return is_new


def get_opportunities(status=None, category=None, min_score=0, limit=200):
    conn = get_conn()
    query = 'SELECT * FROM opportunities WHERE score >= ?'
    params = [min_score]

    if status and status == 'passed':
        # Explicitly requesting passed items
        query += " AND status = 'passed'"
    elif status and status != 'all':
        query += ' AND status = ?'
        params.append(status)
    else:
        # Default: hide passed items
        query += " AND status != 'passed'"
    if category and category != 'all':
        query += ' AND category = ?'
        params.append(category)

    query += ' ORDER BY score DESC, created_utc DESC LIMIT ?'
    params.append(limit)

    rows = conn.execute(query, params).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def update_status(opp_id, status):
    conn = get_conn()
    conn.execute('UPDATE opportunities SET status = ? WHERE id = ?', (status, opp_id))
    conn.commit()
    conn.close()


def update_source(opp_id, source_price, source_url='', source_platform=''):
    conn = get_conn()
    conn.execute(
        'UPDATE opportunities SET source_price = ?, source_url = ?, source_platform = ? WHERE id = ?',
        (source_price, source_url, source_platform, opp_id)
    )
    conn.commit()
    conn.close()


def update_ebay_avg(opp_id, avg_price):
    conn = get_conn()
    conn.execute('UPDATE opportunities SET ebay_avg_price = ? WHERE id = ?', (avg_price, opp_id))
    conn.commit()
    conn.close()


def get_opportunity(opp_id):
    conn = get_conn()
    row = conn.execute('SELECT * FROM opportunities WHERE id = ?', (opp_id,)).fetchone()
    conn.close()
    return dict(row) if row else None


def get_stats():
    conn = get_conn()
    stats = {}
    stats['total'] = conn.execute('SELECT COUNT(*) FROM opportunities').fetchone()[0]
    stats['new'] = conn.execute("SELECT COUNT(*) FROM opportunities WHERE status = 'new'").fetchone()[0]
    stats['today'] = conn.execute(
        "SELECT COUNT(*) FROM opportunities WHERE date(scraped_at) = date('now')"
    ).fetchone()[0]

    row = conn.execute(
        'SELECT AVG(budget_low) FROM opportunities WHERE budget_low IS NOT NULL'
    ).fetchone()
    stats['avg_budget'] = round(row[0], 2) if row[0] else 0

    stats['by_category'] = {}
    for r in conn.execute('SELECT category, COUNT(*) as cnt FROM opportunities GROUP BY category ORDER BY cnt DESC'):
        stats['by_category'][r['category']] = r['cnt']

    stats['top_score'] = conn.execute('SELECT MAX(score) FROM opportunities').fetchone()[0] or 0

    last_scan = conn.execute('SELECT * FROM scan_log ORDER BY id DESC LIMIT 1').fetchone()
    stats['last_scan'] = dict(last_scan) if last_scan else None

    conn.close()
    return stats


def save_chat_message(opp_id, role, content):
    conn = get_conn()
    conn.execute(
        'INSERT INTO chat_history (opp_id, role, content) VALUES (?, ?, ?)',
        (opp_id, role, content)
    )
    conn.commit()
    conn.close()


def get_chat_history(opp_id):
    conn = get_conn()
    rows = conn.execute(
        'SELECT role, content FROM chat_history WHERE opp_id = ? ORDER BY id',
        (opp_id,)
    ).fetchall()
    conn.close()
    return [{'role': r['role'], 'content': r['content']} for r in rows]


def get_passed_reddit_ids():
    """Get all reddit_ids marked as passed - these should be skipped during scraping."""
    conn = get_conn()
    rows = conn.execute("SELECT reddit_id FROM opportunities WHERE status = 'passed'").fetchall()
    conn.close()
    return {r['reddit_id'] for r in rows}


def purge_old_passed(days=5):
    """Delete passed opportunities older than N days."""
    conn = get_conn()
    deleted = conn.execute(
        "DELETE FROM opportunities WHERE status = 'passed' AND scraped_at < datetime('now', ?)",
        (f'-{days} days',)
    ).rowcount
    conn.commit()
    conn.close()
    return deleted


def log_scan(started_at, completed_at, posts_found, new_posts):
    conn = get_conn()
    conn.execute(
        'INSERT INTO scan_log (started_at, completed_at, posts_found, new_posts) VALUES (?, ?, ?, ?)',
        (started_at, completed_at, posts_found, new_posts)
    )
    conn.commit()
    conn.close()
