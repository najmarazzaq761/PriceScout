from contextlib import closing
from datetime import datetime, timezone
import logging
from pathlib import Path
import sqlite3
from typing import Any
import httpx

from backend.config import settings

logger = logging.getLogger(__name__)
DB_PATH = Path(__file__).resolve().parent.parent / "clicks.db"


class PaddleError(Exception):
    """Raised when a Paddle Sandbox API request fails."""


def _get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS paddle_transactions (
            transaction_id TEXT PRIMARY KEY,
            price_id TEXT NOT NULL,
            customer_email TEXT,
            status TEXT NOT NULL,
            checkout_url TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )
        """
    )
    return conn


def save_transaction(
    transaction_id: str,
    price_id: str,
    status: str,
    checkout_url: str | None = None,
    customer_email: str | None = None,
) -> None:
    now = datetime.now(timezone.utc).isoformat()
    with closing(_get_conn()) as conn:
        conn.execute(
            """
            INSERT INTO paddle_transactions (
                transaction_id, price_id, customer_email, status, checkout_url, created_at, updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(transaction_id) DO UPDATE SET
                status = excluded.status,
                checkout_url = COALESCE(excluded.checkout_url, paddle_transactions.checkout_url),
                updated_at = excluded.updated_at
            """,
            (transaction_id, price_id, customer_email, status, checkout_url, now, now),
        )
        conn.commit()


class PaddleClient:
    """Async HTTPX client for Paddle Billing Sandbox API."""

    def __init__(
        self,
        api_key: str | None = None,
        base_url: str | None = None,
        timeout_seconds: float = 20.0,
    ) -> None:
        self.api_key = api_key if api_key is not None else settings.PADDLE_API_KEY
        self.base_url = (base_url or settings.PADDLE_API_BASE_URL).rstrip("/")
        self.timeout_seconds = timeout_seconds
        self._client: httpx.AsyncClient | None = None

    def _get_client(self) -> httpx.AsyncClient:
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(
                timeout=self.timeout_seconds,
                limits=httpx.Limits(max_connections=10, max_keepalive_connections=5),
            )
        return self._client

    async def aclose(self) -> None:
        if self._client is not None and not self._client.is_closed:
            await self._client.aclose()
            self._client = None

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

    async def create_transaction(
        self,
        price_id: str | None = None,
        customer_email: str | None = None,
    ) -> dict[str, Any]:
        """Create a Paddle Sandbox transaction and return transactionId + checkoutUrl."""
        resolved_price_id = price_id or settings.PADDLE_PRICE_ID
        if not self.api_key:
            raise PaddleError("PADDLE_API_KEY is not configured in backend/.env.")
        if not resolved_price_id:
            raise PaddleError("PADDLE_PRICE_ID is not configured in backend/.env.")

        payload: dict[str, Any] = {
            "items": [{"price_id": resolved_price_id, "quantity": 1}],
            "collection_mode": "automatic",
        }
        if customer_email:
            payload["custom_data"] = {"customer_email": customer_email}

        client = self._get_client()
        try:
            response = await client.post(
                f"{self.base_url}/transactions",
                headers=self._headers(),
                json=payload,
            )
        except httpx.HTTPError as exc:
            detail = str(exc) or type(exc).__name__
            raise PaddleError(f"Network error calling Paddle: {detail}") from exc

        if response.status_code >= 400:
            logger.warning(
                "Paddle create_transaction error (%s): %s",
                response.status_code,
                response.text[:300],
            )
            raise PaddleError(f"Paddle payment service error ({response.status_code}).")

        data = response.json().get("data") or {}
        txn_id = data.get("id")
        status = data.get("status", "draft")
        checkout_url = (data.get("checkout") or {}).get("url")

        if not txn_id:
            raise PaddleError("Paddle API did not return a transaction id.")

        save_transaction(
            transaction_id=txn_id,
            price_id=resolved_price_id,
            status=status,
            checkout_url=checkout_url,
            customer_email=customer_email,
        )

        return {
            "transactionId": txn_id,
            "status": status,
            "checkoutUrl": checkout_url,
        }

    async def get_transaction_status(self, transaction_id: str) -> dict[str, Any]:
        """Fetch latest transaction status from Paddle Sandbox and sync SQLite."""
        if not self.api_key:
            raise PaddleError("PADDLE_API_KEY is not configured in backend/.env.")

        client = self._get_client()
        try:
            response = await client.get(
                f"{self.base_url}/transactions/{transaction_id}",
                headers=self._headers(),
            )
        except httpx.HTTPError as exc:
            detail = str(exc) or type(exc).__name__
            raise PaddleError(f"Network error calling Paddle: {detail}") from exc

        if response.status_code >= 400:
            logger.warning(
                "Paddle create_transaction error (%s): %s",
                response.status_code,
                response.text[:300],
            )
            raise PaddleError(f"Paddle payment service error ({response.status_code}).")

        data = response.json().get("data") or {}
        status = data.get("status", "unknown")
        checkout_url = (data.get("checkout") or {}).get("url")
        save_transaction(
            transaction_id=transaction_id,
            price_id=settings.PADDLE_PRICE_ID or "unknown",
            status=status,
            checkout_url=checkout_url,
        )

        is_paid = status in {"completed", "paid"}
        return {
            "transactionId": transaction_id,
            "status": status,
            "paid": is_paid,
            "checkoutUrl": checkout_url,
        }
