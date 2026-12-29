from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware

from backend.config import settings
from backend.schemas import SearchResponse, SortOption, StoreName
from backend.services.brightdata import BrightDataClient, BrightDataError
from backend.services.normalizer import normalize_records

app = FastAPI(
    title="PriceScout API",
    description="Real-time product aggregator and price comparison backend.",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

brightdata_client = BrightDataClient()


@app.get("/health")
def health_check() -> dict:
    """Report backend readiness and which store scrapers are configured."""
    return {
        "status": "ok",
        "brightDataConfigured": bool(settings.BRIGHT_DATA_API_KEY),
        "configuredStores": list(settings.dataset_map.keys()),
    }


@app.get("/api/products/search", response_model=SearchResponse)
async def search_products(
    q: str = Query(..., min_length=1, description="Product search query"),
    page: int = Query(1, ge=1),
    sort: SortOption = Query("price_asc"),
    stores: str | None = Query(
        default=None, description="Comma-separated store names"
    ),
) -> SearchResponse:
    """Search products via Bright Data (Phase 2: single configured store)."""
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

    # Phase 2: query the first requested/configured store to verify end-to-end flow.
    requested_stores = (
        [s.strip() for s in stores.split(",") if s.strip()] if stores else []
    )
    target_store: StoreName | None = None
    for candidate in requested_stores:
        if candidate in dataset_map:
            target_store = candidate  # type: ignore[assignment]
            break
    if target_store is None:
        target_store = next(iter(dataset_map.keys()))  # type: ignore[assignment]

    dataset_id = dataset_map[target_store]

    try:
        raw_records = await brightdata_client.search_by_keyword(
            dataset_id=dataset_id,
            keyword=q.strip(),
        )
    except BrightDataError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    products = normalize_records(raw_records, store=target_store)
    lowest_price = min((p.price for p in products), default=None)

    return SearchResponse(
        query=q.strip(),
        page=page,
        pageSize=max(len(products), 1),
        totalResults=len(products),
        totalPages=1,
        storesQueried=[target_store],
        lowestPrice=lowest_price,
        products=products,
        source="live",
    )
