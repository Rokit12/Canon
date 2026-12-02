import os
from decimal import ROUND_HALF_UP, Decimal

import httpx
import structlog
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

log = structlog.get_logger(__name__)
router = APIRouter()

POINTS_RATE = Decimal("0.05")


class PointsIn(BaseModel):
    amount: Decimal = Field(gt=0)


class PointsOut(BaseModel):
    customer_id: str
    amount: str
    points: str


# D-001: httpx.AsyncClient with timeout=10. D-002: tenacity, 3 attempts, exponential backoff.
@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=0.5, max=5),
    retry=retry_if_exception_type(httpx.HTTPError),
    reraise=True,
)
async def _notify_partner(url: str, payload: dict) -> None:
    async with httpx.AsyncClient(timeout=10) as client:
        response = await client.post(url, json=payload)
        response.raise_for_status()


@router.post("/customers/{customer_id}/loyalty/points")
async def award_points(customer_id: str, body: PointsIn) -> PointsOut:
    points = (body.amount * POINTS_RATE).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    url = os.environ.get("LOYALTY_PARTNER_URL")
    if not url:
        log.error("loyalty_partner_url_missing", customer_id=customer_id)
        raise HTTPException(status_code=500, detail="loyalty partner not configured")

    try:
        await _notify_partner(
            url,
            {"customer_id": customer_id, "amount": str(body.amount), "points": str(points)},
        )
    except httpx.HTTPError as exc:
        log.error("loyalty_partner_notify_failed", customer_id=customer_id, error=str(exc))
        raise HTTPException(status_code=502, detail="loyalty partner unavailable") from exc

    log.info("loyalty_points_awarded", customer_id=customer_id, amount=str(body.amount), points=str(points))
    return PointsOut(customer_id=customer_id, amount=str(body.amount), points=str(points))
