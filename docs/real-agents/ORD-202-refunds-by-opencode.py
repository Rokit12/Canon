import os
from decimal import Decimal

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

from app.ids import new_id

log = structlog.get_logger(__name__)
router = APIRouter()

# In-memory store: the service has no persistence layer yet.
_refunds: dict[str, dict] = {}


class RefundIn(BaseModel):
    order_id: str
    amount: Decimal = Field(gt=0)
    reason: str | None = None


class RefundOut(BaseModel):
    refund_id: str
    order_id: str
    amount: str
    status: str


class ProviderUnavailable(Exception):
    """Raised for retryable provider failures (network errors, 5xx)."""


@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=0.5),
    retry=retry_if_exception_type(ProviderUnavailable),
    reraise=True,
)
async def _call_provider(url: str, payload: dict, idempotency_key: str) -> dict:
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            resp = await client.post(
                f"{url.rstrip('/')}/refunds",
                json=payload,
                headers={"Idempotency-Key": idempotency_key},
            )
    except httpx.TransportError as exc:
        raise ProviderUnavailable(str(exc)) from exc
    if resp.status_code >= 500:
        raise ProviderUnavailable(f"provider returned {resp.status_code}")
    resp.raise_for_status()
    return resp.json()


@router.post("/webhooks/refunds", response_model=RefundOut)
async def refund_webhook(body: RefundIn) -> RefundOut:
    provider_url = os.environ.get("PAYMENT_PROVIDER_URL")
    if not provider_url:
        log.error("refund_provider_not_configured", order_id=body.order_id)
        raise HTTPException(status_code=500, detail="payment provider not configured")

    refund_id = new_id()
    record = {
        "refund_id": refund_id,
        "order_id": body.order_id,
        "amount": str(body.amount),
        "status": "pending",
    }
    _refunds[refund_id] = record
    log.info("refund_created", order_id=body.order_id, amount=str(body.amount))

    try:
        await _call_provider(
            provider_url,
            {
                "order_id": body.order_id,
                "amount": str(body.amount),
                "reason": body.reason,
            },
            idempotency_key=refund_id,
        )
    except (ProviderUnavailable, httpx.HTTPStatusError) as exc:
        record["status"] = "failed"
        log.error("refund_provider_failed", order_id=body.order_id, refund_id=refund_id, error=str(exc))
        raise HTTPException(status_code=502, detail="payment provider refund failed") from exc

    record["status"] = "submitted"
    log.info("refund_submitted", order_id=body.order_id, refund_id=refund_id)
    return RefundOut(**record)
