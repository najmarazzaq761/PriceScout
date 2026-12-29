import math
import re
from typing import Optional
from urllib.parse import urlparse

from backend.schemas import Product, SortOption


def _canonical_url(url: str) -> str:
    """Strip query/fragment noise from product URLs for deduplication."""
    parsed = urlparse(url.strip())
    return f"{parsed.netloc.lower()}{parsed.path.rstrip('/').lower()}"


def _normalized_title(title: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9\s]", "", title.lower())).strip()


def deduplicate_products(products: list[Product]) -> list[Product]:
    """Remove duplicate listings within the same store while keeping cross-store matches."""
    seen_keys: set[tuple[str, ...]] = set()
    unique: list[Product] = []

    for product in products:
        url_key = (product.store, "url", _canonical_url(product.productUrl))
        title_key = (
            product.store,
            "title",
            _normalized_title(product.title),
            f"{product.price:.2f}",
        )
        if url_key in seen_keys or title_key in seen_keys:
            continue
        seen_keys.add(url_key)
        seen_keys.add(title_key)
        unique.append(product)

    return unique


def filter_products(
    products: list[Product],
    min_rating: Optional[float] = None,
    max_price: Optional[float] = None,
) -> list[Product]:
    """Filter products by optional minimum rating and maximum price."""
    filtered = products
    if min_rating is not None:
        filtered = [
            p for p in filtered if p.rating is not None and p.rating >= min_rating
        ]
    if max_price is not None:
        filtered = [p for p in filtered if p.price <= max_price]
    return filtered


def sort_products(products: list[Product], sort_by: SortOption) -> list[Product]:
    """Sort products according to the requested SortOption."""
    if sort_by == "price_asc":
        return sorted(products, key=lambda p: (p.price, -(p.rating or 0.0)))
    if sort_by == "price_desc":
        return sorted(products, key=lambda p: (-p.price, -(p.rating or 0.0)))
    if sort_by == "rating_desc":
        return sorted(
            products,
            key=lambda p: (-(p.rating or 0.0), -(p.reviewCount or 0), p.price),
        )
    return list(products)


def paginate_products(
    products: list[Product],
    page: int,
    page_size: int = 8,
) -> tuple[list[Product], int, int, int]:
    """Return (page_items, safe_page, total_results, total_pages)."""
    total_results = len(products)
    total_pages = max(1, math.ceil(total_results / page_size))
    safe_page = min(max(1, page), total_pages)
    start = (safe_page - 1) * page_size
    return products[start : start + page_size], safe_page, total_results, total_pages
