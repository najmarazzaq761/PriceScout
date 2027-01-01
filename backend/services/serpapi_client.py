import asyncio
import hashlib
import logging
import re
from typing import Any
import httpx

from backend.config import settings
from backend.schemas import Product
from backend.services.normalizer import (
    FALLBACK_IMAGE_URL,
    _parse_condition,
    _parse_int,
    _parse_price,
    _parse_rating,
)

logger = logging.getLogger(__name__)
SERPAPI_BASE_URL = "https://serpapi.com/search.json"


class SerpApiError(Exception):
    """Raised when a SerpApi request fails."""


def _normalize_store_name(source: str | None) -> str:
    if not source:
        return "Online Store"
    cleaned = source.strip()
    lower = cleaned.lower()
    if "amazon" in lower:
        return "Amazon"
    if "walmart" in lower:
        return "Walmart"
    if "ebay" in lower:
        return "eBay"
    if "tiktok" in lower:
        return "TikTok Shop"
    return cleaned


class SerpApiClient:
    """Async HTTPX client for SerpApi Google Shopping results."""

    def __init__(
        self,
        api_key: str | None = None,
        timeout_seconds: float = 20.0,
    ) -> None:
        self.api_key = api_key if api_key is not None else settings.SERPAPI_API_KEY
        self.timeout_seconds = timeout_seconds
        self._client: httpx.AsyncClient | None = None

    def _get_client(self) -> httpx.AsyncClient:
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(
                timeout=self.timeout_seconds,
                limits=httpx.Limits(max_connections=20, max_keepalive_connections=10),
            )
        return self._client

    async def aclose(self) -> None:
        if self._client is not None and not self._client.is_closed:
            await self._client.aclose()
            self._client = None

    def _parse_items(self, data: dict[str, Any]) -> list[Product]:
        raw_items = list(data.get("shopping_results") or []) + list(
            data.get("inline_shopping_results") or []
        )
        products: list[Product] = []

        for item in raw_items:
            if not isinstance(item, dict):
                continue

            title = item.get("title")
            price = _parse_price(item.get("extracted_price") or item.get("price"))
            product_url = item.get("product_link") or item.get("link")
            if not title or price is None or not product_url:
                continue

            store = _normalize_store_name(item.get("source"))
            original_price = _parse_price(
                item.get("extracted_old_price") or item.get("old_price")
            )
            if original_price is not None and original_price <= price:
                original_price = None

            image_url = item.get("thumbnail")
            if not isinstance(image_url, str) or not image_url.startswith("http"):
                image_url = FALLBACK_IMAGE_URL

            raw_id = item.get("product_id") or item.get("position")
            if raw_id is not None:
                product_id = f"serp-{store.lower().replace(' ', '-')}-{raw_id}"
            else:
                digest = hashlib.md5(f"{store}:{product_url}".encode("utf-8")).hexdigest()[:10]
                product_id = f"serp-{digest}"

            shipping = item.get("delivery")
            if isinstance(shipping, list):
                shipping = ", ".join(str(s) for s in shipping if s)[:80]
            elif shipping is not None:
                shipping = str(shipping)[:80]

            products.append(
                Product(
                    id=product_id,
                    title=str(title).strip(),
                    price=price,
                    originalPrice=original_price,
                    currency="USD",
                    store=store,
                    rating=_parse_rating(item.get("rating")),
                    reviewCount=_parse_int(item.get("reviews")),
                    imageUrl=image_url,
                    productUrl=str(product_url),
                    shipping=shipping,
                    inStock=True,
                    condition=_parse_condition(item.get("second_hand_condition")),
                )
            )

        return products

    async def _fetch_url(
        self, url: str, params: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        client = self._get_client()
        try:
            response = await client.get(url, params=params)
        except httpx.HTTPError as exc:
            detail = re.sub(
                r"api_key=[^&\s\"']+",
                "api_key=***",
                str(exc) or type(exc).__name__,
            )
            logger.warning("SerpApi network error (%s): %s", type(exc).__name__, detail)
            raise SerpApiError(
                f"Network error calling SerpApi ({type(exc).__name__})."
            ) from exc

        if response.status_code >= 400:
            sanitized_body = re.sub(r"api_key=[^&\s\"']+", "api_key=***", response.text[:300])
            logger.warning(
                "SerpApi upstream error (%s): %s",
                response.status_code,
                sanitized_body,
            )
            raise SerpApiError(f"SerpApi upstream error ({response.status_code}).")

        data = response.json()
        if isinstance(data, dict) and data.get("error"):
            raise SerpApiError(f"SerpApi error: {data['error']}")
        return data

    @staticmethod
    def _build_query_variants(keyword: str) -> list[str]:
        """Build 1 related shopping query to run concurrently with the main query."""
        lower = keyword.lower()
        if not lower.startswith("buy "):
            return [f"buy {keyword}"]
        return [f"{keyword} deal"]

    async def search_google_shopping(
        self, keyword: str, num: int = 40
    ) -> list[Product]:
        """Fetch and normalize Google Shopping results via SerpApi in a single parallel round-trip."""
        if not self.api_key:
            raise SerpApiError("SERPAPI_API_KEY is not configured in backend/.env.")

        queries = [keyword, *self._build_query_variants(keyword)]
        tasks = [
            self._fetch_url(
                SERPAPI_BASE_URL,
                params={
                    "engine": "google_shopping",
                    "q": q,
                    "api_key": self.api_key,
                    "gl": "us",
                    "hl": "en",
                    "num": num,
                },
            )
            for q in queries
        ]

        responses = await asyncio.gather(*tasks, return_exceptions=True)

        # Raise if the primary query failed with a SerpApiError and no fallback succeeded
        primary = responses[0]
        products: list[Product] = []
        for resp in responses:
            if isinstance(resp, dict):
                products.extend(self._parse_items(resp))

        if not products and isinstance(primary, SerpApiError):
            raise primary

        return products
