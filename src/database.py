"""SQLite persistence for products, snapshots, run logs, and skip logs."""

from __future__ import annotations

import logging
import sqlite3
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Any, Iterator

from src.parser import ParsedItem
from src.utils import now_iso, parse_int

logger = logging.getLogger(__name__)

SCHEMA = """
CREATE TABLE IF NOT EXISTS products (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    product_url TEXT NOT NULL UNIQUE,
    title TEXT,
    seller_name TEXT,
    seller_url TEXT,
    category TEXT,
    sub_category TEXT,
    first_seen_at TEXT NOT NULL,
    last_seen_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS product_snapshots (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    product_id INTEGER NOT NULL,
    fetched_at TEXT NOT NULL,
    keyword TEXT,
    search_rank INTEGER,
    page_number INTEGER,
    price INTEGER,
    rating REAL,
    review_count INTEGER,
    favorite_count INTEGER,
    sales_count INTEGER,
    ranking_position INTEGER,
    description_excerpt TEXT,
    image_url TEXT,
    FOREIGN KEY (product_id) REFERENCES products(id)
);

CREATE TABLE IF NOT EXISTS run_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    started_at TEXT NOT NULL,
    finished_at TEXT,
    status TEXT,
    fetched_count INTEGER DEFAULT 0,
    new_product_count INTEGER DEFAULT 0,
    updated_product_count INTEGER DEFAULT 0,
    error_message TEXT
);

CREATE TABLE IF NOT EXISTS skip_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    fetched_at TEXT NOT NULL,
    url TEXT,
    reason TEXT
);

CREATE INDEX IF NOT EXISTS idx_snapshots_product_fetched
    ON product_snapshots(product_id, fetched_at);
CREATE INDEX IF NOT EXISTS idx_snapshots_keyword
    ON product_snapshots(keyword);
"""


class Database:
    def __init__(self, path: Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        return conn

    @contextmanager
    def session(self) -> Iterator[sqlite3.Connection]:
        conn = self._connect()
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def _init_schema(self) -> None:
        with self.session() as conn:
            conn.executescript(SCHEMA)

    def start_run(self, started_at: str | None = None) -> int:
        stamp = started_at or now_iso()
        with self.session() as conn:
            cursor = conn.execute(
                "INSERT INTO run_logs (started_at, status) VALUES (?, ?)",
                (stamp, "running"),
            )
            return int(cursor.lastrowid)

    def finish_run(
        self,
        run_id: int,
        *,
        status: str,
        fetched_count: int,
        new_product_count: int,
        updated_product_count: int,
        error_message: str | None = None,
        finished_at: str | None = None,
    ) -> None:
        with self.session() as conn:
            conn.execute(
                """
                UPDATE run_logs
                   SET finished_at = ?,
                       status = ?,
                       fetched_count = ?,
                       new_product_count = ?,
                       updated_product_count = ?,
                       error_message = ?
                 WHERE id = ?
                """,
                (
                    finished_at or now_iso(),
                    status,
                    fetched_count,
                    new_product_count,
                    updated_product_count,
                    error_message,
                    run_id,
                ),
            )

    def add_skip(self, url: str, reason: str, fetched_at: str | None = None) -> None:
        with self.session() as conn:
            conn.execute(
                "INSERT INTO skip_logs (fetched_at, url, reason) VALUES (?, ?, ?)",
                (fetched_at or now_iso(), url, reason),
            )

    def upsert_item(self, item: ParsedItem, fetched_at: str) -> tuple[int, bool]:
        """Insert or update a product and append a snapshot. Returns (product_id, is_new)."""
        with self.session() as conn:
            existing = conn.execute(
                "SELECT * FROM products WHERE product_url = ?",
                (item.product_url,),
            ).fetchone()
            is_new = existing is None
            if existing is None:
                cursor = conn.execute(
                    """
                    INSERT INTO products (
                        product_url, title, seller_name, seller_url, category,
                        sub_category, first_seen_at, last_seen_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        item.product_url,
                        item.title,
                        item.seller_name,
                        item.seller_url,
                        item.category,
                        item.sub_category,
                        fetched_at,
                        fetched_at,
                    ),
                )
                product_id = int(cursor.lastrowid)
            else:
                product_id = int(existing["id"])
                conn.execute(
                    """
                    UPDATE products
                       SET title = COALESCE(?, title),
                           seller_name = COALESCE(?, seller_name),
                           seller_url = COALESCE(?, seller_url),
                           category = COALESCE(?, category),
                           sub_category = COALESCE(?, sub_category),
                           last_seen_at = ?
                     WHERE id = ?
                    """,
                    (
                        item.title,
                        item.seller_name,
                        item.seller_url,
                        item.category,
                        item.sub_category,
                        fetched_at,
                        product_id,
                    ),
                )
            conn.execute(
                """
                INSERT INTO product_snapshots (
                    product_id, fetched_at, keyword, search_rank, page_number,
                    price, rating, review_count, favorite_count, sales_count,
                    ranking_position, description_excerpt, image_url
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    product_id,
                    fetched_at,
                    item.keyword,
                    parse_int(item.search_rank),
                    parse_int(item.page_number),
                    parse_int(item.price),
                    item.rating,
                    parse_int(item.review_count),
                    parse_int(item.favorite_count),
                    parse_int(item.sales_count),
                    parse_int(item.ranking_position),
                    item.description_excerpt,
                    item.image_url,
                ),
            )
            return product_id, is_new

    def latest_snapshots_before(self, fetched_at: str) -> dict[str, sqlite3.Row]:
        sql = """
        SELECT p.product_url, s.*
          FROM product_snapshots s
          JOIN products p ON p.id = s.product_id
          JOIN (
                SELECT product_id, MAX(fetched_at) AS max_fetched
                  FROM product_snapshots
                 WHERE fetched_at < ?
                 GROUP BY product_id
          ) latest ON latest.product_id = s.product_id AND latest.max_fetched = s.fetched_at
        """
        with self.session() as conn:
            rows = conn.execute(sql, (fetched_at,)).fetchall()
        return {row["product_url"]: dict(row) for row in rows}

    def snapshots_at(self, fetched_at: str) -> list[dict[str, Any]]:
        sql = """
        SELECT p.product_url, p.title, p.seller_name, p.seller_url, p.category,
               p.sub_category, p.first_seen_at, p.last_seen_at, s.*
          FROM product_snapshots s
          JOIN products p ON p.id = s.product_id
         WHERE s.fetched_at = ?
         ORDER BY s.id
        """
        with self.session() as conn:
            rows = conn.execute(sql, (fetched_at,)).fetchall()
        return [dict(row) for row in rows]

    def skip_logs_since(self, started_at: str) -> list[dict[str, Any]]:
        with self.session() as conn:
            rows = conn.execute(
                "SELECT * FROM skip_logs WHERE fetched_at >= ? ORDER BY id",
                (started_at,),
            ).fetchall()
        return [dict(row) for row in rows]

    def previous_run(self, current_run_id: int) -> sqlite3.Row | None:
        with self.session() as conn:
            return conn.execute(
                """
                SELECT * FROM run_logs
                 WHERE id < ? AND status IN ('success', 'partial')
                 ORDER BY id DESC
                 LIMIT 1
                """,
                (current_run_id,),
            ).fetchone()
