from contextlib import asynccontextmanager
import importlib.util
import json
import os
from pathlib import Path
import sys
import types

# Allow running from project root (`uvicorn backend.main:app`), from `backend/`,
# or in containers where `backend/` itself is copied to `/app` (`python main.py`).
_HERE = Path(__file__).resolve().parent
_ROOT_DIR = str(_HERE.parent)
if _ROOT_DIR not in sys.path:
    sys.path.insert(0, _ROOT_DIR)

if importlib.util.find_spec("backend") is None:
    _pkg = types.ModuleType("backend")
    _pkg.__path__ = [str(_HERE)]
    sys.modules["backend"] = _pkg

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import RedirectResponse, StreamingResponse
from pydantic import BaseModel

from backend.config import settings
from backend.schemas import Product, SearchResponse, SortOption, StoreName
from backend.services.aggregator import (
    AggregatedSearchResult,
    search_multiple_stores,
    stream_multiple_stores,
)
from backend.services.analytics import build_referral_url, get_click_stats, record_click
from backend.services.brightdata import BrightDataClient, BrightDataError
from backend.services.cache import SearchCache
from backend.services.paddle import PaddleClient, PaddleError
from backend.services.processor import (
    deduplicate_products,
    filter_products,
    paginate_products,
    sort_products,
)
from backend.services.serpapi_client import SerpApiClient, SerpApiError

brightdata_client = BrightDataClient()
serpapi_client = SerpApiClient()
paddle_client = PaddleClient()
search_cache = SearchCache(ttl_seconds=300)


@asynccontextmanager
async def lifespan(_: FastAPI):
    yield
    await brightdata_client.aclose()
    await serpapi_client.aclose()
    await paddle_client.aclose()


app = FastAPI(
    title="PriceScout API",
    description="Real-time product aggregator and price comparison backend.",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(GZipMiddleware, minimum_size=500)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_origin_regex=settings.CORS_ORIGIN_REGEX,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
def root() -> dict:
    """Root endpoint for platform health checks."""
    return {"status": "ok", "service": "PriceScout API"}


@app.get("/health")
def health_check() -> dict:
    """Report backend readiness and which store scrapers are configured."""
    return {
        "status": "ok",
        "brightDataConfigured": bool(settings.BRIGHT_DATA_API_KEY),
        "serpApiConfigured": bool(settings.SERPAPI_API_KEY),
        "paddleConfigured": bool(settings.PADDLE_API_KEY and settings.PADDLE_PRICE_ID),
        "configuredStores": list(settings.dataset_map.keys()),
    }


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

    return SearchResponse(
        query=query,
        page=safe_page,
        pageSize=page_size,
        totalResults=total_results,
        totalPages=total_pages,
        storesQueried=stores_queried,
        lowestPrice=lowest_price,
        products=page_items,
        source="live",
    )


@app.get("/api/products/search", response_model=SearchResponse)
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


def _format_sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data)}\n\n"


@app.get("/api/products/search/stream")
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


@app.get("/api/products/search/serp", response_model=SearchResponse)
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


@app.get("/api/go")
def track_and_redirect(
    url: str = Query(..., min_length=1, description="Target product URL"),
    store: str = Query("Unknown", description="Store name"),
    product_id: str | None = Query(default=None),
    title: str | None = Query(default=None),
    q: str | None = Query(default=None),
) -> RedirectResponse:
    """Record an outbound click, append referral params, and redirect to the store."""
    if not url.startswith(("http://", "https://")):
        raise HTTPException(status_code=400, detail="Invalid target URL.")

    record_click(
        store=store,
        target_url=url,
        product_id=product_id,
        title=title,
        query=q,
    )
    referral_url = build_referral_url(url, referral_source=settings.REFERRAL_SOURCE)
    return RedirectResponse(url=referral_url, status_code=307)


@app.get("/api/analytics/clicks")
def analytics_clicks() -> dict:
    """Return outbound referral click statistics."""
    return get_click_stats()


class CreateTransactionRequest(BaseModel):
    customerEmail: str | None = None


@app.post("/api/payments/create-transaction")
async def create_paddle_transaction(
    body: CreateTransactionRequest | None = None,
) -> dict:
    """Create a $1 Paddle Sandbox transaction and return transactionId."""
    try:
        return await paddle_client.create_transaction(
            customer_email=body.customerEmail if body else None
        )
    except PaddleError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@app.get("/api/payments/status/{transaction_id}")
async def get_paddle_transaction_status(transaction_id: str) -> dict:
    """Check Paddle Sandbox transaction status and return paid flag."""
    try:
        return await paddle_client.get_transaction_status(transaction_id)
    except PaddleError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


if __name__ == "__main__":
    import uvicorn

    port = int(os.getenv("PORT", "8000"))
    uvicorn.run(app, host="0.0.0.0", port=port)
