from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import RedirectResponse

from backend.config import settings
from backend.services.analytics import (
    build_referral_url,
    get_click_stats,
    record_click,
    verify_redirect_signature,
)

router = APIRouter(prefix="/api", tags=["Analytics"])


@router.get("/go")
def track_and_redirect(
    url: str = Query(..., min_length=1, description="Target product URL"),
    sig: str | None = Query(default=None, description="HMAC signature from search API"),
    store: str = Query("Unknown", description="Store name"),
    product_id: str | None = Query(default=None),
    title: str | None = Query(default=None),
    q: str | None = Query(default=None),
) -> RedirectResponse:
    """Record an outbound click, append referral params, and redirect to the store."""
    if not url.startswith(("http://", "https://")) or not verify_redirect_signature(
        url, sig
    ):
        raise HTTPException(
            status_code=400, detail="Invalid or untrusted redirect URL."
        )

    record_click(
        store=store,
        target_url=url,
        product_id=product_id,
        title=title,
        query=q,
    )
    referral_url = build_referral_url(url, referral_source=settings.REFERRAL_SOURCE)
    return RedirectResponse(url=referral_url, status_code=307)


@router.get("/analytics/clicks")
def analytics_clicks() -> dict:
    """Return outbound referral click statistics."""
    return get_click_stats()
