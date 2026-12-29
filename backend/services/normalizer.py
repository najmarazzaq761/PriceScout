import hashlib
import re
from typing import Any, Optional

from backend.schemas import ConditionType, Product, StoreName

FALLBACK_IMAGE_URL = (
    "https://images.unsplash.com/photo-1523275335684-37898b6baf30"
    "?auto=format&fit=crop&w=500&q=80"
)


def _first_present(record: dict[str, Any], keys: tuple[str, ...]) -> Any:
    """Return the first non-empty value for any key in keys."""
    for key in keys:
        val = record.get(key)
        if val is not None and val != "":
            return val
    return None


def _parse_price(value: Any) -> Optional[float]:
    """Extract a numeric float price from numbers or strings like '$1,299.99'."""
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return round(float(value), 2) if value >= 0 else None
    if isinstance(value, str):
        cleaned = value.replace(",", "")
        match = re.search(r"\d+(?:\.\d{1,2})?", cleaned)
        if match:
            return round(float(match.group()), 2)
    return None


def _parse_int(value: Any) -> Optional[int]:
    if value is None:
        return None
    if isinstance(value, int):
        return max(0, value)
    if isinstance(value, float):
        return max(0, int(value))
    if isinstance(value, str):
        digits = re.sub(r"[^\d]", "", value)
        if digits:
            return int(digits)
    return None


def _parse_rating(value: Any) -> Optional[float]:
    if value is None:
        return None
    if isinstance(value, (int, float)):
        val = float(value)
        return round(min(5.0, max(0.0, val)), 1)
    if isinstance(value, str):
        match = re.search(r"\d+(?:\.\d+)?", value)
        if match:
            val = float(match.group())
            return round(min(5.0, max(0.0, val)), 1)
    return None


def _parse_condition(value: Any) -> ConditionType:
    if isinstance(value, str):
        lower = value.lower()
        if "refurb" in lower or "renew" in lower or "open box" in lower:
            return "Refurbished"
        if "used" in lower or "pre-owned" in lower:
            return "Used"
    return "New"


def _parse_in_stock(record: dict[str, Any]) -> bool:
    raw_stock = _first_present(
        record, ("in_stock", "is_available", "available", "availability")
    )
    if isinstance(raw_stock, bool):
        return raw_stock
    if isinstance(raw_stock, str):
        lower = raw_stock.lower()
        if "out of stock" in lower or "unavailable" in lower:
            return False
    return True


def normalize_record(raw: dict[str, Any], store: StoreName) -> Optional[Product]:
    """Convert a raw Bright Data record into a unified Product, or None if invalid."""
    if raw.get("error") and not _first_present(raw, ("title", "name", "product_title")):
        return None

    title = _first_present(raw, ("title", "name", "product_title", "product_name"))
    price = _parse_price(
        _first_present(
            raw,
            ("final_price", "price", "current_price", "sale_price", "price_value"),
        )
    )
    product_url = _first_present(raw, ("url", "product_url", "link", "canonical_url"))

    if not title or price is None or not product_url:
        return None

    original_price = _parse_price(
        _first_present(raw, ("initial_price", "original_price", "list_price"))
    )
    if original_price is not None and original_price <= price:
        original_price = None

    image_url = _first_present(
        raw, ("image_url", "image", "main_image", "thumbnail", "img_url")
    )
    if isinstance(image_url, list) and image_url:
        image_url = image_url[0]
    if not isinstance(image_url, str) or not image_url.startswith("http"):
        image_url = FALLBACK_IMAGE_URL

    raw_id = _first_present(raw, ("asin", "product_id", "item_id", "sku", "id"))
    if raw_id:
        product_id = f"{store.lower().replace(' ', '-')}-{raw_id}"
    else:
        digest = hashlib.md5(f"{store}:{product_url}".encode("utf-8")).hexdigest()[:10]
        product_id = f"{store.lower().replace(' ', '-')}-{digest}"

    shipping = _first_present(raw, ("delivery", "shipping", "shipping_info"))
    if isinstance(shipping, list):
        shipping = ", ".join(str(s) for s in shipping if s)[:80]
    elif shipping is not None:
        shipping = str(shipping)[:80]

    currency = str(_first_present(raw, ("currency",)) or "USD").upper()[:3]

    return Product(
        id=product_id,
        title=str(title).strip(),
        price=price,
        originalPrice=original_price,
        currency=currency,
        store=store,
        rating=_parse_rating(_first_present(raw, ("rating", "stars", "average_rating"))),
        reviewCount=_parse_int(
            _first_present(
                raw, ("reviews_count", "review_count", "ratings_total", "reviews")
            )
        ),
        imageUrl=image_url,
        productUrl=str(product_url),
        shipping=shipping,
        inStock=_parse_in_stock(raw),
        condition=_parse_condition(_first_present(raw, ("condition", "item_condition"))),
    )


def normalize_records(
    raw_records: list[dict[str, Any]], store: StoreName
) -> list[Product]:
    """Normalize a batch of raw records from a single store."""
    products: list[Product] = []
    for raw in raw_records:
        product = normalize_record(raw, store)
        if product is not None:
            products.append(product)
    return products
