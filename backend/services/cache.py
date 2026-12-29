import time
from typing import Optional

from backend.services.aggregator import AggregatedSearchResult


class SearchCache:
    """Simple in-memory TTL cache for aggregated store search results."""

    def __init__(self, ttl_seconds: int = 300, max_entries: int = 100) -> None:
        self.ttl_seconds = ttl_seconds
        self.max_entries = max_entries
        self._store: dict[tuple[str, tuple[str, ...]], tuple[float, AggregatedSearchResult]] = {}

    @staticmethod
    def _make_key(query: str, stores: list[str]) -> tuple[str, tuple[str, ...]]:
        return (query.strip().lower(), tuple(sorted(stores)))

    def get(self, query: str, stores: list[str]) -> Optional[AggregatedSearchResult]:
        key = self._make_key(query, stores)
        entry = self._store.get(key)
        if entry is None:
            return None
        expires_at, value = entry
        if time.monotonic() > expires_at:
            self._store.pop(key, None)
            return None
        return value

    def set(self, query: str, stores: list[str], value: AggregatedSearchResult) -> None:
        if len(self._store) >= self.max_entries:
            oldest_key = min(self._store.items(), key=lambda item: item[1][0])[0]
            self._store.pop(oldest_key, None)
        key = self._make_key(query, stores)
        self._store[key] = (time.monotonic() + self.ttl_seconds, value)
