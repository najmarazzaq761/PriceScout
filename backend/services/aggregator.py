import asyncio
import logging
from dataclasses import dataclass
from typing import AsyncIterator

from backend.schemas import Product, StoreName
from backend.services.brightdata import BrightDataClient, BrightDataError
from backend.services.normalizer import normalize_records

logger = logging.getLogger(__name__)


@dataclass
class AggregatedSearchResult:
    products: list[Product]
    stores_queried: list[StoreName]
    store_errors: dict[StoreName, str]


@dataclass
class StoreStreamUpdate:
    store: StoreName
    products: list[Product]
    completed_stores: list[StoreName]
    pending_stores: list[StoreName]
    store_errors: dict[StoreName, str]


async def search_multiple_stores(
    client: BrightDataClient,
    keyword: str,
    store_datasets: dict[StoreName, str],
    per_store_timeout: float = 120.0,
    max_concurrency: int = 4,
) -> AggregatedSearchResult:
    """Query multiple store scrapers concurrently and merge normalized results."""
    stores: list[StoreName] = list(store_datasets.keys())
    semaphore = asyncio.Semaphore(max_concurrency)

    async def _run_store(store: StoreName):
        async with semaphore:
            return await asyncio.wait_for(
                client.search_by_keyword(
                    dataset_id=store_datasets[store], keyword=keyword, store=store
                ),
                timeout=per_store_timeout,
            )

    tasks = [_run_store(store) for store in stores]

    results = await asyncio.gather(*tasks, return_exceptions=True)

    merged_products: list[Product] = []
    store_errors: dict[StoreName, str] = {}

    for store, result in zip(stores, results):
        if isinstance(result, BaseException):
            reason = (
                f"Timed out after {per_store_timeout}s"
                if isinstance(result, asyncio.TimeoutError)
                else str(result)
            )
            logger.warning("Store scrape failed for %s: %s", store, reason)
            store_errors[store] = reason
            continue

        normalized = normalize_records(result, store=store)
        merged_products.extend(normalized)

    if len(store_errors) == len(stores) and stores:
        combined = "; ".join(f"{s}: {msg}" for s, msg in store_errors.items())
        raise BrightDataError(f"All store scrapers failed ({combined})")

    return AggregatedSearchResult(
        products=merged_products,
        stores_queried=stores,
        store_errors=store_errors,
    )


async def stream_multiple_stores(
    client: BrightDataClient,
    keyword: str,
    store_datasets: dict[StoreName, str],
    per_store_timeout: float = 120.0,
    max_concurrency: int = 4,
) -> AsyncIterator[StoreStreamUpdate]:
    """Yield merged products incrementally as each store finishes via asyncio.as_completed."""
    stores: list[StoreName] = list(store_datasets.keys())
    semaphore = asyncio.Semaphore(max_concurrency)

    async def _fetch_one(store: StoreName) -> tuple[StoreName, list[Product] | None, str | None]:
        try:
            async with semaphore:
                raw = await asyncio.wait_for(
                    client.search_by_keyword(
                        dataset_id=store_datasets[store], keyword=keyword, store=store
                    ),
                    timeout=per_store_timeout,
                )
            return store, normalize_records(raw, store=store), None
        except asyncio.TimeoutError:
            reason = f"Timed out after {per_store_timeout}s"
            logger.warning("Store scrape failed for %s: %s", store, reason)
            return store, None, reason
        except Exception as exc:
            reason = str(exc) or type(exc).__name__
            logger.warning("Store scrape failed for %s: %s", store, reason)
            return store, None, reason

    tasks = [asyncio.create_task(_fetch_one(store)) for store in stores]
    merged_products: list[Product] = []
    completed_stores: list[StoreName] = []
    pending_stores: list[StoreName] = list(stores)
    store_errors: dict[StoreName, str] = {}

    for completed_task in asyncio.as_completed(tasks):
        store, normalized, error = await completed_task
        completed_stores.append(store)
        if store in pending_stores:
            pending_stores.remove(store)

        if error is not None:
            store_errors[store] = error
        elif normalized:
            merged_products.extend(normalized)

        yield StoreStreamUpdate(
            store=store,
            products=list(merged_products),
            completed_stores=list(completed_stores),
            pending_stores=list(pending_stores),
            store_errors=dict(store_errors),
        )
