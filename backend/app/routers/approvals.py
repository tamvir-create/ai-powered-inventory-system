from typing import Any

import psycopg
from fastapi import APIRouter, Depends, Query

from app.core.deps import get_current_user, require_roles
from app.core.permissions import ADMIN, INVENTORY_MANAGER
from app.database.connection import get_db
from app.schemas.transactions import (
    ApprovalDecisionIn,
    ApprovalOut,
    CountOut,
    CountReviewIn,
    TransactionOut,
)
from app.services import approval_service

router = APIRouter(prefix="/approvals", tags=["4. Approvals"])


@router.get(
    "/pending",
    response_model=list[TransactionOut],
    summary="Transactions waiting for approval",
)
def pending_approvals(
    _user: dict[str, Any] = Depends(require_roles(ADMIN, INVENTORY_MANAGER)),
    db: psycopg.Connection = Depends(get_db),
):
    return approval_service.list_pending_transactions(db)


@router.get(
    "/history",
    response_model=list[ApprovalOut],
    summary="Approval and rejection history",
)
def approval_history(
    limit: int = Query(default=100, ge=1, le=500),
    _user: dict[str, Any] = Depends(require_roles(ADMIN, INVENTORY_MANAGER)),
    db: psycopg.Connection = Depends(get_db),
):
    return approval_service.list_decision_history(db, limit)


@router.post(
    "/{transaction_id}/decision",
    response_model=ApprovalOut,
    summary="Approve or reject a transaction (Inventory Manager only)",
)
def decide(
    transaction_id: int,
    payload: ApprovalDecisionIn,
    user: dict[str, Any] = Depends(require_roles(INVENTORY_MANAGER)),
    db: psycopg.Connection = Depends(get_db),
):
    """Only an APPROVED transaction changes official stock.

    The backend locks the item row and blocks an approval that would make usable stock negative.
    """
    return approval_service.decide_transaction(db, transaction_id, payload, user)


@router.post(
    "/counts/{count_id}/review",
    response_model=CountOut,
    summary="Review a physical stock count (Inventory Manager only)",
)
def review_count(
    count_id: int,
    payload: CountReviewIn,
    user: dict[str, Any] = Depends(require_roles(INVENTORY_MANAGER)),
    db: psycopg.Connection = Depends(get_db),
):
    """Set the count to REVIEWED or REJECTED.

    With create_adjustment=true, a PENDING ADJUSTMENT_IN/ADJUSTMENT_OUT transaction is
    created for the difference and linked to the count. That adjustment still needs
    normal approval before stock changes.
    """
    return approval_service.review_count(db, count_id, payload, user)
