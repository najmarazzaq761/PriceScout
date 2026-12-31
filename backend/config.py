from pathlib import Path
import os
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


class Settings:
    """Application configuration loaded from backend/.env."""

    BRIGHT_DATA_API_KEY: str = os.getenv("BRIGHT_DATA_API_KEY", "").strip()
    AMAZON_DATASET_ID: str = os.getenv("AMAZON_DATASET_ID", "").strip()
    WALMART_DATASET_ID: str = os.getenv("WALMART_DATASET_ID", "").strip()
    EBAY_DATASET_ID: str = os.getenv("EBAY_DATASET_ID", "").strip()
    TIKTOK_DATASET_ID: str = os.getenv("TIKTOK_DATASET_ID", "").strip()

    SERPAPI_API_KEY: str = os.getenv("SERPAPI_API_KEY", "").strip()
    REFERRAL_SOURCE: str = os.getenv("REFERRAL_SOURCE", "pricescout").strip() or "pricescout"

    PADDLE_API_KEY: str = os.getenv("PADDLE_API_KEY", "").strip()
    PADDLE_PRICE_ID: str = os.getenv("PADDLE_PRICE_ID", "").strip()
    PADDLE_API_BASE_URL: str = os.getenv(
        "PADDLE_API_BASE_URL", "https://sandbox-api.paddle.com"
    ).strip()

    CORS_ORIGINS: list[str] = [
        origin.strip()
        for origin in os.getenv("CORS_ORIGINS", "http://localhost:3000").split(",")
        if origin.strip()
    ]

    @property
    def dataset_map(self) -> dict[str, str]:
        """Return configured store -> dataset_id mapping."""
        mapping = {
            "Amazon": self.AMAZON_DATASET_ID,
            "Walmart": self.WALMART_DATASET_ID,
            "eBay": self.EBAY_DATASET_ID,
            "TikTok Shop": self.TIKTOK_DATASET_ID,
        }
        return {store: dataset_id for store, dataset_id in mapping.items() if dataset_id}


settings = Settings()
