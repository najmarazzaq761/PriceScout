import json
from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import StreamingResponse

from backend.config import settings
from backend.dependencies import brightdata_client, search_cache, serpapi_client
from backend.schemas import Product, SearchResponse, SortOption, StoreName
from backend.services.aggregator import (
    AggregatedSearchResult,
    search_multiple_stores,
    stream_multiple_stores,
)
from backend.services.analytics import sign_redirect_url
from backend.services.brightdata import BrightDataError
from backend.services.processor import (
    deduplicate_products,
    filter_products,
    paginate_products,
    sort_products,
)
from backend.services.serpapi_client import SerpApiError

router = APIRouter(prefix="/api/products", tags=["Products"])


def _resolve_target_datasets(stores: str | None) -> dict[StoreName, str]:
    """Validate configuration and resolve requested store -> dataset_id mapping."""
    if not settings.BRIGHT_DATA_API_KEY:
        raise HTTPException(
            status_code=503,
            detail="BRIGHT_DATA_API_KEY is not configured in backend/.env.",
        )

    dataset_map = settings.dataset_map
    if not dataset_map:
        raise HTTPException(
            status_code=503,
            detail="No store Dataset IDs are configured in backend/.env.",
        )

    requested_stores = (
        [s.strip() for s in stores.split(",") if s.strip()] if stores else []
    )
    if requested_stores:
        target_datasets: dict[StoreName, str] = {
            store: dataset_map[store]  # type: ignore[index]
            for store in requested_stores
            if store in dataset_map
        }
        if not target_datasets:
            raise HTTPException(
                status_code=400,
                detail="None of the requested stores are configured.",
            )
        return target_datasets

    return {
        store: dataset_id  # type: ignore[misc]
        for store, dataset_id in dataset_map.items()
    }


def _build_search_response(
    query: str,
    raw_products: list[Product],
    stores_queried: list[StoreName],
    page: int,
    page_size: int,
    sort: SortOption,
    min_rating: float | None,
    max_price: float | None,
) -> SearchResponse:
    unique_products = deduplicate_products(raw_products)
    filtered_products = filter_products(
        unique_products,
        min_rating=min_rating,
        max_price=max_price,
    )
    sorted_products = sort_products(filtered_products, sort_by=sort)
    lowest_price = min((p.price for p in sorted_products), default=None)

    page_items, safe_page, total_results, total_pages = paginate_products(
        sorted_products,
        page=page,
        page_size=page_size,
    )
    signed_items = [
        item.model_copy(update={"redirectSig": sign_redirect_url(item.productUrl)})
        for item in page_items
    ]

    return SearchResponse(
        query=query,
        page=safe_page,
        pageSize=page_size,
        totalResults=total_results,
        totalPages=total_pages,
        storesQueried=stores_queried,
        lowestPrice=lowest_price,
        products=signed_items,
        source="live",
    )


def _format_sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data)}\n\n"


@router.get("/search", response_model=SearchResponse)
async def search_products(
    q: str = Query(..., min_length=1, description="Product search query"),
    page: int = Query(1, ge=1),
    page_size: int = Query(100, ge=1, le=200),
    sort: SortOption = Query("relevance"),
    stores: str | None = Query(
        default=None, description="Comma-separated store names"
    ),
    min_rating: float | None = Query(default=None, ge=0, le=5),
    max_price: float | None = Query(default=None, ge=0),
) -> SearchResponse:
    """Search products concurrently across configured Bright Data store scrapers."""
    target_datasets = _resolve_target_datasets(stores)
    store_keys = list(target_datasets.keys())
    aggregated = search_cache.get(q, store_keys)
    if aggregated is None:
        try:
            aggregated = await search_multiple_stores(
                client=brightdata_client,
                keyword=q.strip(),
                store_datasets=target_datasets,
            )
        except BrightDataError as exc:
            raise HTTPException(status_code=502, detail=str(exc)) from exc
        search_cache.set(q, store_keys, aggregated)

    return _build_search_response(
        query=q.strip(),
        raw_products=aggregated.products,
        stores_queried=aggregated.stores_queried,
        page=page,
        page_size=page_size,
        sort=sort,
        min_rating=min_rating,
        max_price=max_price,
    )


@router.get("/search/stream")
async def stream_search_products(
    q: str = Query(..., min_length=1, description="Product search query"),
    page: int = Query(1, ge=1),
    page_size: int = Query(100, ge=1, le=200),
    sort: SortOption = Query("relevance"),
    stores: str | None = Query(
        default=None, description="Comma-separated store names"
    ),
    min_rating: float | None = Query(default=None, ge=0, le=5),
    max_price: float | None = Query(default=None, ge=0),
) -> StreamingResponse:
    """Stream merged results via SSE as soon as each store scraper finishes."""
    target_datasets = _resolve_target_datasets(stores)
    store_keys: list[StoreName] = list(target_datasets.keys())
    clean_query = q.strip()

    async def event_generator():
        cached = search_cache.get(clean_query, store_keys)
        if cached is not None:
            response_model = _build_search_response(
                query=clean_query,
                raw_products=cached.products,
                stores_queried=cached.stores_queried,
                page=page,
                page_size=page_size,
                sort=sort,
                min_rating=min_rating,
                max_price=max_price,
            )
            payload = response_model.model_dump()
            payload["completedStores"] = cached.stores_queried
            payload["pendingStores"] = []
            payload["storeErrors"] = cached.store_errors
            yield _format_sse("store_result", payload)
            yield _format_sse("done", {"totalResults": response_model.totalResults})
            return

        last_update = None
        async for update in stream_multiple_stores(
            client=brightdata_client,
            keyword=clean_query,
            store_datasets=target_datasets,
        ):
            last_update = update
            response_model = _build_search_response(
                query=clean_query,
                raw_products=update.products,
                stores_queried=store_keys,
                page=page,
                page_size=page_size,
                sort=sort,
                min_rating=min_rating,
                max_price=max_price,
            )
            payload = response_model.model_dump()
            payload["completedStores"] = update.completed_stores
            payload["pendingStores"] = update.pending_stores
            payload["storeErrors"] = update.store_errors
            yield _format_sse("store_result", payload)

        if last_update is not None and len(last_update.store_errors) < len(store_keys):
            search_cache.set(
                clean_query,
                store_keys,
                AggregatedSearchResult(
                    products=last_update.products,
                    stores_queried=store_keys,
                    store_errors=last_update.store_errors,
                ),
            )

        yield _format_sse(
            "done",
            {
                "completedStores": last_update.completed_stores if last_update else [],
                "storeErrors": last_update.store_errors if last_update else {},
            },
        )

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.get("/search/serp", response_model=SearchResponse)
async def search_products_serp(
    q: str = Query(..., min_length=1, description="Product search query"),
    page: int = Query(1, ge=1),
    page_size: int = Query(100, ge=1, le=200),
    sort: SortOption = Query("relevance"),
    stores: str | None = Query(
        default=None, description="Optional comma-separated store names"
    ),
    min_rating: float | None = Query(default=None, ge=0, le=5),
    max_price: float | None = Query(default=None, ge=0),
) -> SearchResponse:
    """Search Google Shopping results rapidly via SerpApi."""
    if not settings.SERPAPI_API_KEY:
        raise HTTPException(
            status_code=503,
            detail="SERPAPI_API_KEY is not configured in backend/.env.",
        )

    clean_query = q.strip()
    cache_key = f"serp:{clean_query}"
    cached = search_cache.get(cache_key, ["serp"])
    if cached is None:
        try:
            products = await serpapi_client.search_google_shopping(clean_query)
        except SerpApiError as exc:
            raise HTTPException(status_code=502, detail=str(exc)) from exc

        unique_stores = list(dict.fromkeys(p.store for p in products))
        cached = AggregatedSearchResult(
            products=products,
            stores_queried=unique_stores,
            store_errors={},
        )
        search_cache.set(cache_key, ["serp"], cached)

    all_products = cached.products
    if stores:
        requested = {s.strip().lower() for s in stores.split(",") if s.strip()}
        if requested:
            all_products = [p for p in all_products if p.store.lower() in requested]

    stores_queried = list(dict.fromkeys(p.store for p in all_products)) or cached.stores_queried

    return _build_search_response(
        query=clean_query,
        raw_products=all_products,
        stores_queried=stores_queried,
        page=page,
        page_size=page_size,
        sort=sort,
        min_rating=min_rating,
        max_price=max_price,
    )
