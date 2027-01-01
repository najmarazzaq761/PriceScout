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
    REDIRECT_SIGNING_SECRET: str = os.getenv("REDIRECT_SIGNING_SECRET", "").strip()

    PADDLE_API_KEY: str = os.getenv("PADDLE_API_KEY", "").strip()
    PADDLE_PRICE_ID: str = os.getenv("PADDLE_PRICE_ID", "").strip()
    PADDLE_API_BASE_URL: str = os.getenv(
        "PADDLE_API_BASE_URL", "https://sandbox-api.paddle.com"
    ).strip()

    CORS_ORIGINS: list[str] = [
        origin.strip()
        for origin in os.getenv(
            "CORS_ORIGINS",
            "https://price-scout-delta.vercel.app,http://localhost:3000,http://127.0.0.1:3000",
        ).split(",")
        if origin.strip()
    ]
    CORS_ORIGIN_REGEX: str = os.getenv(
        "CORS_ORIGIN_REGEX", r"https://price-scout.*\.vercel\.app"
    ).strip()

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
