import importlib.util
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

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware

from backend.config import settings
from backend.dependencies import (
    brightdata_client,
    lifespan,
    paddle_client,
    search_cache,
    serpapi_client,
)
from backend.routes import analytics, health, payments, products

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
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health.router)
app.include_router(products.router)
app.include_router(analytics.router)
app.include_router(payments.router)

__all__ = [
    "app",
    "settings",
    "brightdata_client",
    "serpapi_client",
    "paddle_client",
    "search_cache",
]

if __name__ == "__main__":
    import uvicorn

    port = int(os.getenv("PORT", "8000"))
    uvicorn.run(app, host="0.0.0.0", port=port)
