from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from backend.dependencies import paddle_client
from backend.services.paddle import PaddleError

router = APIRouter(prefix="/api/payments", tags=["Payments"])


class CreateTransactionRequest(BaseModel):
    customerEmail: str | None = None


@router.post("/create-transaction")
async def create_paddle_transaction(
    body: CreateTransactionRequest | None = None,
) -> dict:
    """Create a $1 Paddle Sandbox transaction and return transactionId."""
    try:
        return await paddle_client.create_transaction(
            customer_email=body.customerEmail if body else None
        )
    except PaddleError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@router.get("/status/{transaction_id}")
async def get_paddle_transaction_status(transaction_id: str) -> dict:
    """Check Paddle Sandbox transaction status and return paid flag."""
    try:
        return await paddle_client.get_transaction_status(transaction_id)
    except PaddleError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
