from contextlib import asynccontextmanager
from fastapi import FastAPI

from backend.services.brightdata import BrightDataClient
from backend.services.cache import SearchCache
from backend.services.paddle import PaddleClient
from backend.services.serpapi_client import SerpApiClient

brightdata_client = BrightDataClient()
serpapi_client = SerpApiClient()
paddle_client = PaddleClient()
search_cache = SearchCache(ttl_seconds=300)


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Close shared HTTPX connection pools on shutdown."""
    yield
    await brightdata_client.aclose()
    await serpapi_client.aclose()
    await paddle_client.aclose()
