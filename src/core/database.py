"""
Database — SQLite deduplication and storage
"""
import sqlite3
import json
import logging
from datetime import datetime
from src.config import Config

log = logging.getLogger("Database")


class Database:
    def __init__(self):
        import os
        os.makedirs(os.path.dirname(Config.DATABASE_PATH), exist_ok=True)
        self.conn = sqlite3.connect(Config.DATABASE_PATH, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self._migrate()
        log.info(f"Database ready: {Config.DATABASE_PATH}")

    def _migrate(self):
        self.conn.executescript("""
            CREATE TABLE IF NOT EXISTS listings (
                id           TEXT PRIMARY KEY,
                source       TEXT NOT NULL,
                title        TEXT,
                price        INTEGER,
                year         INTEGER,
                mileage      INTEGER,
                location     TEXT,
                seller_type  TEXT,
                description  TEXT,
                url          TEXT,
                images       TEXT DEFAULT '[]',
                ai_score     REAL DEFAULT 0,
                ai_summary   TEXT DEFAULT '',
                suspicious   INTEGER DEFAULT 0,
                needs_repair INTEGER DEFAULT 0,
                is_dealer    INTEGER DEFAULT 0,
                found_at     TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_found_at  ON listings(found_at);
            CREATE INDEX IF NOT EXISTS idx_source    ON listings(source);
            CREATE INDEX IF NOT EXISTS idx_ai_score  ON listings(ai_score DESC);
        """)
        self.conn.commit()

    def exists(self, listing_id: str) -> bool:
        cur = self.conn.execute("SELECT 1 FROM listings WHERE id=?", (listing_id,))
        return cur.fetchone() is not None

    def save(self, listing: dict):
        try:
            self.conn.execute("""
                INSERT OR IGNORE INTO listings
                (id,source,title,price,year,mileage,location,seller_type,
                 description,url,images,ai_score,ai_summary,
                 suspicious,needs_repair,is_dealer,found_at)
                VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
            """, (
                listing.get("id"),
                listing.get("source", ""),
                listing.get("title", ""),
                listing.get("price"),
                listing.get("year"),
                listing.get("mileage"),
                listing.get("location", ""),
                listing.get("seller_type", ""),
                listing.get("description", "")[:3000],
                listing.get("url", ""),
                json.dumps(listing.get("images", [])),
                listing.get("ai_score", 0),
                listing.get("ai_summary", ""),
                int(listing.get("is_suspicious", False)),
                int(listing.get("needs_repair", False)),
                int(listing.get("is_dealer", False)),
                datetime.now().isoformat(),
            ))
            self.conn.commit()
        except Exception as e:
            log.error(f"Save error: {e}")

    def get_recent(self, limit=20):
        cur = self.conn.execute("""
            SELECT * FROM listings
            WHERE needs_repair=0 AND suspicious=0
            ORDER BY found_at DESC LIMIT ?
        """, (limit,))
        return [dict(r) for r in cur.fetchall()]

    def stats(self):
        cur = self.conn.execute("""
            SELECT
                COUNT(*) total,
                SUM(CASE WHEN needs_repair=0 AND suspicious=0 THEN 1 ELSE 0 END) good,
                SUM(CASE WHEN found_at > datetime('now','-1 hour') THEN 1 ELSE 0 END) last_hour
            FROM listings
        """)
        return dict(cur.fetchone())
