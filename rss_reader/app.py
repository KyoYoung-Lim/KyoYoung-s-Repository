import sqlite3
import feedparser
from flask import Flask, render_template, request, redirect, url_for, flash
from datetime import datetime

app = Flask(__name__)
app.secret_key = 'rss-reader-secret-key'
DB_PATH = 'rss_reader.db'


def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_db()
    conn.executescript('''
        CREATE TABLE IF NOT EXISTS feeds (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            url TEXT NOT NULL UNIQUE,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS articles (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            feed_id INTEGER NOT NULL,
            title TEXT NOT NULL,
            link TEXT NOT NULL UNIQUE,
            summary TEXT,
            published TEXT,
            saved_at TEXT NOT NULL,
            FOREIGN KEY (feed_id) REFERENCES feeds(id) ON DELETE CASCADE
        );
    ''')
    conn.commit()
    conn.close()


@app.route('/')
def index():
    conn = get_db()
    feeds = conn.execute('SELECT * FROM feeds ORDER BY created_at DESC').fetchall()
    articles = conn.execute('''
        SELECT articles.*, feeds.title AS feed_title
        FROM articles
        JOIN feeds ON articles.feed_id = feeds.id
        ORDER BY articles.saved_at DESC
        LIMIT 50
    ''').fetchall()
    conn.close()
    return render_template('index.html', feeds=feeds, articles=articles)


@app.route('/add_feed', methods=['GET', 'POST'])
def add_feed():
    if request.method == 'POST':
        url = request.form.get('url', '').strip()
        if not url:
            flash('URL을 입력해주세요.', 'error')
            return render_template('add_feed.html')

        # RSS 피드 파싱해서 제목 가져오기
        parsed = feedparser.parse(url)
        if parsed.bozo and not parsed.entries:
            flash('유효한 RSS URL이 아닙니다.', 'error')
            return render_template('add_feed.html')

        title = parsed.feed.get('title', url)

        try:
            conn = get_db()
            conn.execute(
                'INSERT INTO feeds (title, url, created_at) VALUES (?, ?, ?)',
                (title, url, datetime.now().isoformat())
            )
            feed_id = conn.execute('SELECT id FROM feeds WHERE url = ?', (url,)).fetchone()['id']
            conn.commit()

            # 피드 추가 후 바로 기사 수집
            _fetch_articles(conn, feed_id, parsed)
            conn.commit()
            conn.close()

            flash(f'"{title}" 피드가 추가되었습니다.', 'success')
        except sqlite3.IntegrityError:
            flash('이미 등록된 피드 URL입니다.', 'error')

        return redirect(url_for('index'))

    return render_template('add_feed.html')


@app.route('/fetch/<int:feed_id>')
def fetch_feed(feed_id):
    conn = get_db()
    feed = conn.execute('SELECT * FROM feeds WHERE id = ?', (feed_id,)).fetchone()
    if not feed:
        flash('피드를 찾을 수 없습니다.', 'error')
        return redirect(url_for('index'))

    parsed = feedparser.parse(feed['url'])
    count = _fetch_articles(conn, feed_id, parsed)
    conn.commit()
    conn.close()

    flash(f'{count}개의 새 기사를 가져왔습니다.', 'success')
    return redirect(url_for('index'))


@app.route('/fetch_all')
def fetch_all():
    conn = get_db()
    feeds = conn.execute('SELECT * FROM feeds').fetchall()
    total = 0
    for feed in feeds:
        parsed = feedparser.parse(feed['url'])
        total += _fetch_articles(conn, feed['id'], parsed)
    conn.commit()
    conn.close()

    flash(f'전체 피드에서 {total}개의 새 기사를 가져왔습니다.', 'success')
    return redirect(url_for('index'))


@app.route('/delete_feed/<int:feed_id>', methods=['POST'])
def delete_feed(feed_id):
    conn = get_db()
    feed = conn.execute('SELECT title FROM feeds WHERE id = ?', (feed_id,)).fetchone()
    if feed:
        conn.execute('DELETE FROM articles WHERE feed_id = ?', (feed_id,))
        conn.execute('DELETE FROM feeds WHERE id = ?', (feed_id,))
        conn.commit()
        flash(f'"{feed["title"]}" 피드가 삭제되었습니다.', 'success')
    conn.close()
    return redirect(url_for('index'))


@app.route('/feed/<int:feed_id>')
def feed_articles(feed_id):
    conn = get_db()
    feed = conn.execute('SELECT * FROM feeds WHERE id = ?', (feed_id,)).fetchone()
    if not feed:
        flash('피드를 찾을 수 없습니다.', 'error')
        return redirect(url_for('index'))
    articles = conn.execute(
        'SELECT * FROM articles WHERE feed_id = ? ORDER BY saved_at DESC',
        (feed_id,)
    ).fetchall()
    conn.close()
    return render_template('feed_articles.html', feed=feed, articles=articles)


def _fetch_articles(conn, feed_id, parsed):
    """파싱된 피드에서 새 기사를 DB에 저장하고 추가된 수를 반환합니다."""
    count = 0
    for entry in parsed.entries:
        link = entry.get('link', '')
        title = entry.get('title', '제목 없음')
        summary = entry.get('summary', '')
        published = entry.get('published', '')

        if not link:
            continue

        try:
            conn.execute(
                'INSERT INTO articles (feed_id, title, link, summary, published, saved_at) VALUES (?, ?, ?, ?, ?, ?)',
                (feed_id, title, link, summary, published, datetime.now().isoformat())
            )
            count += 1
        except sqlite3.IntegrityError:
            pass  # 이미 저장된 기사

    return count


if __name__ == '__main__':
    init_db()
    app.run(debug=True)
