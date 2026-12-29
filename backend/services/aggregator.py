import asyncio
import logging
from dataclasses import dataclass

from backend.schemas import Product, StoreName
from backend.services.brightdata import BrightDataClient, BrightDataError
from backend.services.normalizer import normalize_records

logger = logging.getLogger(__name__)


@dataclass
class AggregatedSearchResult:
    products: list[Product]
    stores_queried: list[StoreName]
    store_errors: dict[StoreName, str]


async def search_multiple_stores(
    client: BrightDataClient,
    keyword: str,
    store_datasets: dict[StoreName, str],
) -> AggregatedSearchResult:
    """Query multiple store scrapers concurrently and merge normalized results."""
    stores: list[StoreName] = list(store_datasets.keys())
    tasks = [
        client.search_by_keyword(dataset_id=store_datasets[store], keyword=keyword)
        for store in stores
    ]

    results = await asyncio.gather(*tasks, return_exceptions=True)

    merged_products: list[Product] = []
    store_errors: dict[StoreName, str] = {}

    for store, result in zip(stores, results):
        if isinstance(result, BaseException):
            logger.warning("Store scrape failed for %s: %s", store, result)
            store_errors[store] = str(result)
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
