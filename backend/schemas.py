from typing import Literal, Optional
from pydantic import BaseModel, Field

StoreName = Literal["Amazon", "Walmart", "eBay", "TikTok Shop"]
SortOption = Literal["price_asc", "price_desc", "rating_desc", "relevance"]
ConditionType = Literal["New", "Refurbished", "Used"]


class Product(BaseModel):
    """Normalized product listing matching the Next.js frontend contract."""

    id: str
    title: str
    price: float = Field(ge=0)
    originalPrice: Optional[float] = Field(default=None, ge=0)
    currency: str = "USD"
    store: StoreName
    rating: Optional[float] = Field(default=None, ge=0, le=5)
    reviewCount: Optional[int] = Field(default=None, ge=0)
    imageUrl: str
    productUrl: str
    shipping: Optional[str] = None
    inStock: bool = True
    condition: Optional[ConditionType] = "New"


class SearchResponse(BaseModel):
    """Paginated search response returned by /api/products/search."""

    query: str
    page: int = Field(ge=1)
    pageSize: int = Field(ge=1)
    totalResults: int = Field(ge=0)
    totalPages: int = Field(ge=1)
    storesQueried: list[StoreName]
    lowestPrice: Optional[float] = Field(default=None, ge=0)
    products: list[Product]
    source: Literal["live", "mock"] = "live"
