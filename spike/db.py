"""SQLite storage: seen listings, observed prices, alerts, API call counter."""
from __future__ import annotations

import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS listings (
    source TEXT NOT NULL, item_id TEXT NOT NULL,
    title TEXT, model TEXT, condition TEXT, price REAL, postage REAL,
    is_auction INTEGER, seen_at TEXT NOT NULL,
    PRIMARY KEY (source, item_id)
);
CREATE TABLE IF NOT EXISTS price_obs (
    source TEXT NOT NULL, item_id TEXT NOT NULL,
    model TEXT NOT NULL, condition TEXT NOT NULL,
    total REAL NOT NULL, observed_at TEXT NOT NULL,
    PRIMARY KEY (source, item_id)
);
CREATE TABLE IF NOT EXISTS alerts (
    source TEXT NOT NULL, item_id TEXT NOT NULL,
    model TEXT, condition TEXT, total REAL, median REAL,
    discount_pct REAL, scam_level TEXT, message TEXT,
    created_at TEXT NOT NULL, sent_at TEXT, channel TEXT,
    PRIMARY KEY (source, item_id)
);
CREATE TABLE IF NOT EXISTS api_calls (day TEXT PRIMARY KEY, n INTEGER NOT NULL);
CREATE INDEX IF NOT EXISTS idx_obs ON price_obs(model, condition, observed_at);
"""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class DB:
    def __init__(self, path: str | Path = "spike.db"):
        self.conn = sqlite3.connect(str(path))
        self.conn.executescript(SCHEMA)

    # ---- listings ----
    def is_seen(self, source: str, item_id: str) -> bool:
        return self.conn.execute(
            "SELECT 1 FROM listings WHERE source=? AND item_id=?", (source, item_id)
        ).fetchone() is not None

    def mark_seen(self, l, model: str | None, condition: str | None) -> None:
        self.conn.execute(
            "INSERT OR IGNORE INTO listings VALUES (?,?,?,?,?,?,?,?,?)",
            (l.source, l.item_id, l.title, model, condition, l.price, l.postage, int(l.is_auction), _now()),
        )
        self.conn.commit()

    # ---- prices ----
    def add_price(self, source: str, item_id: str, model: str, condition: str, total: float) -> None:
        self.conn.execute(
            "INSERT OR IGNORE INTO price_obs VALUES (?,?,?,?,?,?)",
            (source, item_id, model, condition, total, _now()),
        )
        self.conn.commit()

    def recent_prices(self, model: str, condition: str, days: int) -> list[float]:
        since = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
        rows = self.conn.execute(
            "SELECT total FROM price_obs WHERE model=? AND condition=? AND observed_at>=?",
            (model, condition, since),
        ).fetchall()
        return [r[0] for r in rows]

    # ---- alerts (primary key = never alert twice) ----
    def create_alert(self, source, item_id, model, condition, total, median, disc, level, message) -> bool:
        cur = self.conn.execute(
            "INSERT OR IGNORE INTO alerts (source,item_id,model,condition,total,median,discount_pct,"
            "scam_level,message,created_at) VALUES (?,?,?,?,?,?,?,?,?,?)",
            (source, item_id, model, condition, total, median, disc, level, message, _now()),
        )
        self.conn.commit()
        return cur.rowcount == 1

    def mark_sent(self, source: str, item_id: str, channel: str) -> None:
        self.conn.execute(
            "UPDATE alerts SET sent_at=?, channel=? WHERE source=? AND item_id=?",
            (_now(), channel, source, item_id),
        )
        self.conn.commit()

    def unsent_alerts(self, max_age_minutes: int = 30) -> list[tuple[str, str, str]]:
        since = (datetime.now(timezone.utc) - timedelta(minutes=max_age_minutes)).isoformat()
        return self.conn.execute(
            "SELECT source, item_id, message FROM alerts WHERE sent_at IS NULL AND created_at>=?", (since,)
        ).fetchall()

    # ---- API budget ----
    def count_call(self) -> None:
        day = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        self.conn.execute(
            "INSERT INTO api_calls VALUES (?,1) ON CONFLICT(day) DO UPDATE SET n=n+1", (day,)
        )
        self.conn.commit()

    def calls_today(self) -> int:
        day = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        row = self.conn.execute("SELECT n FROM api_calls WHERE day=?", (day,)).fetchone()
        return row[0] if row else 0
