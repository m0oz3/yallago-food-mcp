import sqlite3
import os
from datetime import datetime, timezone
from typing import Optional

DB_PATH = os.path.join(os.path.dirname(__file__), "data", "yallago.db")


def get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    return conn


def init_db():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    with get_conn() as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS restaurants (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                category TEXT,
                rating REAL,
                delivery_time TEXT,
                min_order TEXT,
                is_open INTEGER DEFAULT 1,
                url TEXT,
                last_updated TEXT
            );

            CREATE TABLE IF NOT EXISTS menu_items (
                id TEXT PRIMARY KEY,
                restaurant_id TEXT NOT NULL,
                name TEXT NOT NULL,
                description TEXT,
                price REAL,
                section TEXT,
                FOREIGN KEY (restaurant_id) REFERENCES restaurants(id)
            );

            CREATE VIRTUAL TABLE IF NOT EXISTS menu_items_fts USING fts5(
                name, description, section, restaurant_id UNINDEXED,
                content=menu_items, content_rowid=rowid
            );

            CREATE TRIGGER IF NOT EXISTS menu_items_ai AFTER INSERT ON menu_items BEGIN
                INSERT INTO menu_items_fts(rowid, name, description, section)
                VALUES (new.rowid, new.name, new.description, new.section);
            END;

            CREATE TRIGGER IF NOT EXISTS menu_items_ad AFTER DELETE ON menu_items BEGIN
                INSERT INTO menu_items_fts(menu_items_fts, rowid, name, description, section)
                VALUES ('delete', old.rowid, old.name, old.description, old.section);
            END;

            CREATE TRIGGER IF NOT EXISTS menu_items_au AFTER UPDATE ON menu_items BEGIN
                INSERT INTO menu_items_fts(menu_items_fts, rowid, name, description, section)
                VALUES ('delete', old.rowid, old.name, old.description, old.section);
                INSERT INTO menu_items_fts(rowid, name, description, section)
                VALUES (new.rowid, new.name, new.description, new.section);
            END;
        """)


def upsert_restaurant(r: dict):
    r["last_updated"] = datetime.now(timezone.utc).isoformat()
    with get_conn() as conn:
        conn.execute("""
            INSERT INTO restaurants (id, name, category, rating, delivery_time, min_order, is_open, url, last_updated)
            VALUES (:id, :name, :category, :rating, :delivery_time, :min_order, :is_open, :url, :last_updated)
            ON CONFLICT(id) DO UPDATE SET
                name=excluded.name, category=excluded.category, rating=excluded.rating,
                delivery_time=excluded.delivery_time, min_order=excluded.min_order,
                is_open=excluded.is_open, url=excluded.url, last_updated=excluded.last_updated
        """, r)


def upsert_menu_items(items: list[dict]):
    if not items:
        return
    with get_conn() as conn:
        conn.executemany("""
            INSERT INTO menu_items (id, restaurant_id, name, description, price, section)
            VALUES (:id, :restaurant_id, :name, :description, :price, :section)
            ON CONFLICT(id) DO UPDATE SET
                name=excluded.name, description=excluded.description,
                price=excluded.price, section=excluded.section
        """, items)


def clear_restaurant_menu(restaurant_id: str):
    with get_conn() as conn:
        conn.execute("DELETE FROM menu_items WHERE restaurant_id = ?", (restaurant_id,))


def list_restaurants(category: Optional[str] = None, open_only: bool = True) -> list[dict]:
    with get_conn() as conn:
        query = "SELECT * FROM restaurants WHERE 1=1"
        params: list = []
        if open_only:
            query += " AND is_open = 1"
        if category:
            query += " AND LOWER(category) LIKE LOWER(?)"
            params.append(f"%{category}%")
        query += " ORDER BY rating DESC NULLS LAST"
        rows = conn.execute(query, params).fetchall()
        return [dict(r) for r in rows]


def get_menu(restaurant_id: str) -> dict:
    with get_conn() as conn:
        rest = conn.execute("SELECT * FROM restaurants WHERE id = ?", (restaurant_id,)).fetchone()
        if not rest:
            return {}
        items = conn.execute(
            "SELECT * FROM menu_items WHERE restaurant_id = ? ORDER BY section, name",
            (restaurant_id,)
        ).fetchall()
        sections: dict[str, list] = {}
        for item in items:
            d = dict(item)
            sec = d.get("section") or "Other"
            sections.setdefault(sec, []).append(d)
        return {"restaurant": dict(rest), "menu": sections}


def search_dishes(query: str) -> list[dict]:
    with get_conn() as conn:
        rows = conn.execute("""
            SELECT mi.*, r.name AS restaurant_name, r.is_open, r.delivery_time, r.rating
            FROM menu_items_fts fts
            JOIN menu_items mi ON mi.rowid = fts.rowid
            JOIN restaurants r ON r.id = mi.restaurant_id
            WHERE menu_items_fts MATCH ?
            ORDER BY rank
            LIMIT 50
        """, (query,)).fetchall()
        return [dict(r) for r in rows]


def get_categories() -> list[str]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT DISTINCT category FROM restaurants WHERE category IS NOT NULL ORDER BY category"
        ).fetchall()
        return [r["category"] for r in rows]


def get_status() -> dict:
    with get_conn() as conn:
        rest_count = conn.execute("SELECT COUNT(*) FROM restaurants").fetchone()[0]
        item_count = conn.execute("SELECT COUNT(*) FROM menu_items").fetchone()[0]
        last_updated = conn.execute(
            "SELECT MAX(last_updated) FROM restaurants"
        ).fetchone()[0]
        return {
            "restaurants": rest_count,
            "menu_items": item_count,
            "last_updated": last_updated,
        }
