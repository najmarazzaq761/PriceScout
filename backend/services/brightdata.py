import asyncio
import json
import logging
from typing import Any
import httpx

from backend.config import settings

logger = logging.getLogger(__name__)
BRIGHT_DATA_BASE_URL = "https://api.brightdata.com/datasets/v3"

# Per-store Bright Data discover_by query param, input key, and extra fields.
STORE_SCRAPE_CONFIG: dict[str, dict[str, Any]] = {
    "Amazon": {
        "discover_by": "keyword",
        "keyword_field": "keyword",
        "extra_input": {},
    },
    "Walmart": {
        "discover_by": "keyword",
        "keyword_field": "keyword",
        "extra_input": {"domain": "https://www.walmart.com/"},
    },
    "eBay": {
        "discover_by": "keywords",
        "keyword_field": "keywords",
        "extra_input": {},
    },
    "TikTok Shop": {
        "discover_by": "keyword",
        "keyword_field": "keyword",
        "extra_input": {"domain": "https://www.tiktok.com/shop"},
    },
}


class BrightDataError(Exception):
    """Raised when a Bright Data API call fails or times out."""


def _parse_response_records(response: httpx.Response) -> list[dict[str, Any]]:
    """Parse JSON array, single object, or NDJSON text into a list of dicts."""
    text = response.text.strip()
    if not text:
        return []

    try:
        data = response.json()
        if isinstance(data, list):
            return [item for item in data if isinstance(item, dict)]
        if isinstance(data, dict):
            return [data]
        return []
    except ValueError:
        # Bright Data sometimes returns newline-delimited JSON (NDJSON)
        records: list[dict[str, Any]] = []
        for line in text.splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                parsed = json.loads(line)
                if isinstance(parsed, dict):
                    records.append(parsed)
            except json.JSONDecodeError:
                continue
        return records


class BrightDataClient:
    """Async HTTPX client for Bright Data Web Scraper v3 APIs."""

    def __init__(
        self,
        api_key: str | None = None,
        timeout_seconds: float = 30.0,
        poll_interval_seconds: float = 2.0,
        max_poll_attempts: int = 55,
        max_retries: int = 2,
    ) -> None:
        self.api_key = api_key if api_key is not None else settings.BRIGHT_DATA_API_KEY
        self.timeout_seconds = timeout_seconds
        self.poll_interval_seconds = poll_interval_seconds
        self.max_poll_attempts = max_poll_attempts
        self.max_retries = max_retries
        self._client: httpx.AsyncClient | None = None

    def _get_client(self) -> httpx.AsyncClient:
        """Lazily create and reuse a pooled HTTPX AsyncClient."""
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(
                timeout=self.timeout_seconds,
                limits=httpx.Limits(
                    max_connections=20,
                    max_keepalive_connections=10,
                ),
            )
        return self._client

    async def aclose(self) -> None:
        """Close the shared HTTPX connection pool."""
        if self._client is not None and not self._client.is_closed:
            await self._client.aclose()
            self._client = None

    async def _request_with_retry(
        self,
        client: httpx.AsyncClient,
        method: str,
        url: str,
        **kwargs: Any,
    ) -> httpx.Response:
        """Execute an HTTP request with exponential backoff on transient failures."""
        retryable_statuses = {429, 500, 502, 503, 504}
        last_exc: Exception | None = None

        for attempt in range(self.max_retries + 1):
            try:
                response = await client.request(method, url, **kwargs)
                if response.status_code not in retryable_statuses or attempt == self.max_retries:
                    return response
            except httpx.HTTPError as exc:
                last_exc = exc
                if attempt == self.max_retries:
                    detail = str(exc) or type(exc).__name__
                    raise BrightDataError(
                        f"Network error calling Bright Data ({type(exc).__name__}): {detail}"
                    ) from exc

            await asyncio.sleep(1.0 * (2**attempt))

        if last_exc is not None:
            raise BrightDataError(str(last_exc)) from last_exc
        raise BrightDataError("Unexpected retry loop exit.")

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

    async def _poll_snapshot(
        self, client: httpx.AsyncClient, snapshot_id: str
    ) -> list[dict[str, Any]]:
        """Poll Bright Data snapshot progress until ready, then download records."""
        progress_url = f"{BRIGHT_DATA_BASE_URL}/progress/{snapshot_id}"
        snapshot_url = f"{BRIGHT_DATA_BASE_URL}/snapshot/{snapshot_id}"

        for _ in range(self.max_poll_attempts):
            progress_res = await self._request_with_retry(
                client, "GET", progress_url, headers=self._headers()
            )
            if progress_res.status_code >= 400:
                raise BrightDataError(
                    f"Snapshot progress check failed ({progress_res.status_code})"
                )

            status = progress_res.json().get("status")
            if status == "ready":
                data_res = await self._request_with_retry(
                    client,
                    "GET",
                    snapshot_url,
                    params={"format": "json"},
                    headers=self._headers(),
                )
                if data_res.status_code >= 400:
                    raise BrightDataError(
                        f"Snapshot download failed ({data_res.status_code})"
                    )
                return _parse_response_records(data_res)

            if status == "failed":
                raise BrightDataError(f"Bright Data snapshot {snapshot_id} failed.")

            await asyncio.sleep(self.poll_interval_seconds)

        raise BrightDataError(
            f"Timed out waiting for Bright Data snapshot {snapshot_id}."
        )

    async def search_by_keyword(
        self,
        dataset_id: str,
        keyword: str,
        store: str = "Amazon",
        limit_per_input: int = 15,
    ) -> list[dict[str, Any]]:
        """Trigger a Bright Data keyword scrape and return raw product records."""
        if not self.api_key:
            raise BrightDataError("BRIGHT_DATA_API_KEY is not configured.")
        if not dataset_id:
            raise BrightDataError("Dataset ID is missing.")

        store_cfg = STORE_SCRAPE_CONFIG.get(
            store,
            {"discover_by": "keyword", "keyword_field": "keyword", "extra_input": {}},
        )
        trigger_url = f"{BRIGHT_DATA_BASE_URL}/trigger"
        params = {
            "dataset_id": dataset_id,
            "notify": "false",
            "include_errors": "true",
            "type": "discover_new",
            "discover_by": store_cfg["discover_by"],
        }
        keyword_field = store_cfg["keyword_field"]
        input_item = {keyword_field: keyword, **store_cfg["extra_input"]}
        payload = {
            "input": [input_item],
            "limit_per_input": limit_per_input,
        }

        client = self._get_client()
        response = await self._request_with_retry(
            client,
            "POST",
            trigger_url,
            params=params,
            headers=self._headers(),
            json=payload,
        )

        if response.status_code in (200, 202):
            body = response.json()
            if isinstance(body, dict) and body.get("snapshot_id"):
                return await self._poll_snapshot(client, body["snapshot_id"])
            return _parse_response_records(response)

        logger.warning(
            "Bright Data API error (%s) for store=%s: %s",
            response.status_code,
            store,
            response.text[:300],
        )
        raise BrightDataError(
            f"Bright Data upstream error ({response.status_code})."
        )
