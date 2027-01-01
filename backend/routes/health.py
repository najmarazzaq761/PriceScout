from fastapi import APIRouter

from backend.config import settings

router = APIRouter(tags=["Health"])


@router.get("/")
def root() -> dict:
    """Root endpoint for platform health checks."""
    return {"status": "ok", "service": "PriceScout API"}


@router.get("/health")
def health_check() -> dict:
    """Report backend readiness and which store scrapers are configured."""
    return {
        "status": "ok",
        "brightDataConfigured": bool(settings.BRIGHT_DATA_API_KEY),
        "serpApiConfigured": bool(settings.SERPAPI_API_KEY),
        "paddleConfigured": bool(settings.PADDLE_API_KEY and settings.PADDLE_PRICE_ID),
        "configuredStores": list(settings.dataset_map.keys()),
    }
