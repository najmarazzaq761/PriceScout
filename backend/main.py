from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware

from backend.config import settings
from backend.schemas import SearchResponse, SortOption, StoreName
from backend.services.aggregator import search_multiple_stores
from backend.services.brightdata import BrightDataClient, BrightDataError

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
    """Search products concurrently across configured Bright Data store scrapers."""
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
    else:
        target_datasets = {
            store: dataset_id  # type: ignore[misc]
            for store, dataset_id in dataset_map.items()
        }

    try:
        aggregated = await search_multiple_stores(
            client=brightdata_client,
            keyword=q.strip(),
            store_datasets=target_datasets,
        )
    except BrightDataError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    products = aggregated.products
    lowest_price = min((p.price for p in products), default=None)

    return SearchResponse(
        query=q.strip(),
        page=page,
        pageSize=max(len(products), 1),
        totalResults=len(products),
        totalPages=1,
        storesQueried=aggregated.stores_queried,
        lowestPrice=lowest_price,
        products=products,
        source="live",
    )
