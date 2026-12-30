from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
import sqlite3
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

DB_PATH = Path(__file__).resolve().parent.parent / "clicks.db"


def _get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS outbound_clicks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            clicked_at TEXT NOT NULL,
            store TEXT NOT NULL,
            product_id TEXT,
            title TEXT,
            query TEXT,
            target_url TEXT NOT NULL
        )
        """
    )
    return conn


def build_referral_url(target_url: str, referral_source: str = "pricescout") -> str:
    """Append UTM and referral query params to the outbound store URL."""
    parsed = urlparse(target_url.strip())
    query_params = dict(parse_qsl(parsed.query, keep_blank_values=True))
    query_params.setdefault("utm_source", referral_source)
    query_params.setdefault("utm_medium", "referral")
    query_params.setdefault("ref", referral_source)
    new_query = urlencode(query_params)
    return urlunparse(parsed._replace(query=new_query))


def record_click(
    store: str,
    target_url: str,
    product_id: str | None = None,
    title: str | None = None,
    query: str | None = None,
) -> None:
    """Persist an outbound product click to SQLite."""
    clicked_at = datetime.now(timezone.utc).isoformat()
    with closing(_get_conn()) as conn:
        conn.execute(
            """
            INSERT INTO outbound_clicks (clicked_at, store, product_id, title, query, target_url)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (clicked_at, store, product_id, title, query, target_url),
        )
        conn.commit()


def get_click_stats() -> dict:
    """Return total outbound clicks, per-store breakdown, and top clicked products."""
    with closing(_get_conn()) as conn:
        total_row = conn.execute("SELECT COUNT(*) FROM outbound_clicks").fetchone()
        total_clicks = int(total_row[0]) if total_row else 0

        store_rows = conn.execute(
            """
            SELECT store, COUNT(*) as cnt
            FROM outbound_clicks
            GROUP BY store
            ORDER BY cnt DESC
            """
        ).fetchall()
        clicks_by_store = {row[0]: int(row[1]) for row in store_rows}

        top_rows = conn.execute(
            """
            SELECT COALESCE(title, product_id, target_url) as label, store, COUNT(*) as cnt
            FROM outbound_clicks
            GROUP BY label, store
            ORDER BY cnt DESC
            LIMIT 10
            """
        ).fetchall()
        top_products = [
            {"title": row[0], "store": row[1], "clicks": int(row[2])}
            for row in top_rows
        ]

    return {
        "totalClicks": total_clicks,
        "clicksByStore": clicks_by_store,
        "topProducts": top_products,
    }
