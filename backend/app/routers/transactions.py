from typing import Any

import psycopg
from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.core.deps import get_current_user
from app.database.connection import get_db
from app.schemas.transactions import (
    CountCreate,
    CountOut,
    TransactionCreate,
    TransactionOut,
    TransactionStatus,
    TransactionType,
)
from app.services import transaction_service

router = APIRouter(prefix="/transactions", tags=["3. Store Transactions"])


@router.post(
    "",
    response_model=TransactionOut,
    status_code=201,
    summary="Submit a stock transaction for approval (Officer or Manager)",
)
def submit_transaction(
    payload: TransactionCreate,
    user: dict[str, Any] = Depends(get_current_user),
    db: psycopg.Connection = Depends(get_db),
):
    """Creates a PENDING transaction. Stock changes only after the Inventory Manager approves it.

    - RECEIPT / ISSUE / RETURN: normal store movements
    - ADJUSTMENT_IN / ADJUSTMENT_OUT: stock correction requests
    - OPENING: initial stock (Inventory Manager only, one per item)
    """
    return transaction_service.create_transaction(db, payload, user)


@router.get("", response_model=list[TransactionOut], summary="List transactions")
def list_transactions(
    status_filter: TransactionStatus | None = Query(default=None, alias="status"),
    transaction_type: TransactionType | None = Query(default=None),
    item_id: int | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    _user: dict[str, Any] = Depends(get_current_user),
    db: psycopg.Connection = Depends(get_db),
):
    return transaction_service.list_transactions(
        db, status_filter, transaction_type, item_id, limit, offset
    )


@router.get("/physical-counts", response_model=list[CountOut], summary="List physical stock counts")
def list_counts(
    review_status: str | None = Query(default=None, pattern="^(PENDING|REVIEWED|REJECTED)$"),
    item_id: int | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    _user: dict[str, Any] = Depends(get_current_user),
    db: psycopg.Connection = Depends(get_db),
):
    return transaction_service.list_counts(db, review_status, item_id, limit, offset)


@router.post(
    "/physical-counts",
    response_model=CountOut,
    status_code=201,
    summary="Record a physical stock count (Officer or Manager)",
)
def create_count(
    payload: CountCreate,
    user: dict[str, Any] = Depends(get_current_user),
    db: psycopg.Connection = Depends(get_db),
):
    """The backend snapshots the system quantity so the difference stays visible for review."""
    return transaction_service.create_count(db, payload, user)


@router.get("/physical-counts/{count_id}", response_model=CountOut, summary="Get one physical count")
def get_count(
    count_id: int,
    _user: dict[str, Any] = Depends(get_current_user),
    db: psycopg.Connection = Depends(get_db),
):
    row = transaction_service.fetch_count(db, count_id)
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Physical count not found.")
    return row


@router.get("/{transaction_id}", response_model=TransactionOut, summary="Get one transaction")
def get_transaction(
    transaction_id: int,
    _user: dict[str, Any] = Depends(get_current_user),
    db: psycopg.Connection = Depends(get_db),
):
    row = transaction_service.fetch_transaction(db, transaction_id)
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Transaction not found.")
    return row


@router.post(
    "/{transaction_id}/cancel",
    response_model=TransactionOut,
    summary="Cancel a PENDING transaction (creator or Manager)",
)
def cancel_transaction(
    transaction_id: int,
    user: dict[str, Any] = Depends(get_current_user),
    db: psycopg.Connection = Depends(get_db),
):
    return transaction_service.cancel_transaction(db, transaction_id, user)
