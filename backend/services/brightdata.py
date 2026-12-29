import asyncio
import json
from typing import Any
import httpx

from backend.config import settings

BRIGHT_DATA_BASE_URL = "https://api.brightdata.com/datasets/v3"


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
        timeout_seconds: float = 45.0,
        poll_interval_seconds: float = 2.0,
        max_poll_attempts: int = 20,
    ) -> None:
        self.api_key = api_key if api_key is not None else settings.BRIGHT_DATA_API_KEY
        self.timeout_seconds = timeout_seconds
        self.poll_interval_seconds = poll_interval_seconds
        self.max_poll_attempts = max_poll_attempts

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
            progress_res = await client.get(progress_url, headers=self._headers())
            if progress_res.status_code >= 400:
                raise BrightDataError(
                    f"Snapshot progress check failed ({progress_res.status_code})"
                )

            status = progress_res.json().get("status")
            if status == "ready":
                data_res = await client.get(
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
        self, dataset_id: str, keyword: str
    ) -> list[dict[str, Any]]:
        """Trigger a Bright Data keyword scrape and return raw product records."""
        if not self.api_key:
            raise BrightDataError("BRIGHT_DATA_API_KEY is not configured.")
        if not dataset_id:
            raise BrightDataError("Dataset ID is missing.")

        scrape_url = f"{BRIGHT_DATA_BASE_URL}/scrape"
        params = {
            "dataset_id": dataset_id,
            "notify": "false",
            "include_errors": "true",
        }
        payload = {"input": [{"keyword": keyword}]}

        async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
            try:
                response = await client.post(
                    scrape_url,
                    params=params,
                    headers=self._headers(),
                    json=payload,
                )
            except httpx.HTTPError as exc:
                raise BrightDataError(f"Network error calling Bright Data: {exc}") from exc

            if response.status_code == 200:
                return _parse_response_records(response)

            if response.status_code == 202:
                snapshot_id = response.json().get("snapshot_id")
                if not snapshot_id:
                    raise BrightDataError("Bright Data returned 202 without snapshot_id.")
                return await self._poll_snapshot(client, snapshot_id)

            raise BrightDataError(
                f"Bright Data API error ({response.status_code}): {response.text[:300]}"
            )
