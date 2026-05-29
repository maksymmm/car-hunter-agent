"""
База даних — зберігає знайдені оголошення, запобігає дублікатам
"""

import sqlite3
import json
import logging
from datetime import datetime
from src.config import Config

log = logging.getLogger("Database")


class Database:
    def __init__(self):
        db_path = Config.DATABASE_URL.replace("sqlite:///", "")
        self.conn = sqlite3.connect(db_path, check_same_thread=False)
        self._create_tables()
        log.info(f"БД підключена: {db_path}")

    def _create_tables(self):
        self.conn.execute("""
            CREATE TABLE IF NOT EXISTS listings (
                id          TEXT PRIMARY KEY,
                source      TEXT,
                title       TEXT,
                price       INTEGER,
                year        INTEGER,
                mileage     INTEGER,
                location    TEXT,
                seller_type TEXT,
                description TEXT,
                url         TEXT,
                images      TEXT,
                ai_score    REAL,
                ai_summary  TEXT,
                suspicious  INTEGER DEFAULT 0,
                needs_repair INTEGER DEFAULT 0,
                found_at    TEXT
            )
        """)
        self.conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_found_at ON listings(found_at)
        """)
        self.conn.commit()

    def exists(self, listing_id: str) -> bool:
        cur = self.conn.execute(
            "SELECT 1 FROM listings WHERE id = ?", (listing_id,)
        )
        return cur.fetchone() is not None

    def save(self, listing: dict):
        try:
            self.conn.execute("""
                INSERT OR IGNORE INTO listings
                (id, source, title, price, year, mileage, location,
                 seller_type, description, url, images, ai_score,
                 ai_summary, suspicious, needs_repair, found_at)
                VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
            """, (
                listing.get('id'),
                listing.get('source'),
                listing.get('title'),
                listing.get('price'),
                listing.get('year'),
                listing.get('mileage'),
                listing.get('location'),
                listing.get('seller_type'),
                listing.get('description', '')[:2000],
                listing.get('url'),
                json.dumps(listing.get('images', [])),
                listing.get('ai_score', 0),
                listing.get('ai_summary', ''),
                int(listing.get('is_suspicious', False)),
                int(listing.get('needs_repair', False)),
                datetime.now().isoformat()
            ))
            self.conn.commit()
        except Exception as e:
            log.error(f"Помилка збереження: {e}")

    def get_recent(self, limit=50):
        cur = self.conn.execute("""
            SELECT * FROM listings
            ORDER BY found_at DESC
            LIMIT ?
        """, (limit,))
        return cur.fetchall()

    def get_stats(self):
        cur = self.conn.execute("""
            SELECT
                COUNT(*) as total,
                COUNT(CASE WHEN needs_repair=0 AND suspicious=0 THEN 1 END) as good,
                COUNT(CASE WHEN found_at > datetime('now', '-1 hour') THEN 1 END) as last_hour
            FROM listings
        """)
        return cur.fetchone()
