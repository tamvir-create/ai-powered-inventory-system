"""Approval workflow: the Inventory Manager is the only final approver."""

from typing import Any

import psycopg
from fastapi import HTTPException, status

from app.core import permissions as perm
from app.schemas.transactions import ApprovalDecisionIn, CountReviewIn
from app.services import stock_service, transaction_service

EPSILON = 1e-9


def list_pending_transactions(db: psycopg.Connection) -> list[dict[str, Any]]:
    return db.execute(
        transaction_service.TX_SELECT
        + " WHERE t.status = 'PENDING' ORDER BY t.transaction_date ASC, t.transaction_id ASC"
    ).fetchall()


def list_decision_history(db: psycopg.Connection, limit: int = 100) -> list[dict[str, Any]]:
    return db.execute(
        transaction_service.TX_SELECT
        + " WHERE a.approval_id IS NOT NULL ORDER BY a.decided_at DESC, a.approval_id DESC LIMIT %s",
        (limit,),
    ).fetchall()


def decide_transaction(
    db: psycopg.Connection,
    transaction_id: int,
    payload: ApprovalDecisionIn,
    user: dict[str, Any],
) -> dict[str, Any]:
    if user["role"] != perm.INVENTORY_MANAGER:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the Inventory Manager can approve or reject stock transactions.",
        )

    with db.transaction():
        first = db.execute(
            "SELECT item_id FROM stock_transactions WHERE transaction_id = %s", (transaction_id,)
        ).fetchone()
        if not first:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Transaction not found.")

        # Lock the item first so two approvals for the same item run one after another.
        db.execute(
            "SELECT item_id FROM inventory_items WHERE item_id = %s FOR UPDATE",
            (first["item_id"],),
        )
        tx = db.execute(
            "SELECT * FROM stock_transactions WHERE transaction_id = %s FOR UPDATE",
            (transaction_id,),
        ).fetchone()
        if tx["status"] != "PENDING":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Transaction is already {tx['status']} and cannot be decided again.",
            )

        if (
            payload.decision == "APPROVED"
            and tx["stock_condition"] == "USABLE"
            and tx["transaction_type"] in ("ISSUE", "ADJUSTMENT_OUT")
        ):
            usable = stock_service.get_usable_stock(db, tx["item_id"])
            if float(tx["quantity"]) > usable + EPSILON:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail=(
                        "Approval would make usable stock negative. "
                        f"Current usable stock: {usable:g}, requested: {float(tx['quantity']):g}."
                    ),
                )

        db.execute(
            "UPDATE stock_transactions SET status = %s WHERE transaction_id = %s",
            (payload.decision, transaction_id),
        )
        try:
            db.execute(
                """
                INSERT INTO transaction_approvals (transaction_id, decision, decided_by, decision_note)
                VALUES (%s, %s, %s, %s)
                """,
                (transaction_id, payload.decision, user["user_id"], payload.decision_note),
            )
        except psycopg.errors.UniqueViolation:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="A decision already exists for this transaction.",
            )

    return transaction_service.fetch_transaction(db, transaction_id)


def review_count(
    db: psycopg.Connection,
    count_id: int,
    payload: CountReviewIn,
    user: dict[str, Any],
) -> dict[str, Any]:
    if user["role"] not in perm.COUNT_REVIEW_ROLES:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the Inventory Manager can review physical stock counts.",
        )

    with db.transaction():
        count = db.execute(
            "SELECT * FROM physical_stock_counts WHERE count_id = %s FOR UPDATE", (count_id,)
        ).fetchone()
        if not count:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Physical count not found."
            )
        if count["review_status"] != "PENDING":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"This count is already {count['review_status']}.",
            )

        db.execute(
            """
            UPDATE physical_stock_counts
            SET review_status = %s,
                reviewed_by = %s,
                reviewed_at = NOW(),
                notes = COALESCE(%s, notes)
            WHERE count_id = %s
            """,
            (payload.review_status, user["user_id"], payload.notes, count_id),
        )

        if payload.review_status == "REVIEWED" and payload.create_adjustment:
            system_qty = float(count["system_quantity"] or 0)
            counted = float(count["counted_quantity"])
            difference = round(counted - system_qty, 3)

            if abs(difference) > EPSILON:
                tx_type = "ADJUSTMENT_IN" if difference > 0 else "ADJUSTMENT_OUT"
                quantity = abs(difference)

                # Lock the item and make sure the system can cover a downward correction.
                db.execute(
                    "SELECT item_id FROM inventory_items WHERE item_id = %s FOR UPDATE",
                    (count["item_id"],),
                )
                if tx_type == "ADJUSTMENT_OUT" and count["counted_condition"] == "USABLE":
                    usable = stock_service.get_usable_stock(db, count["item_id"])
                    if quantity > usable + EPSILON:
                        raise HTTPException(
                            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                            detail=(
                                "The correction would make usable stock negative. "
                                f"Usable stock: {usable:g}, correction: {quantity:g}."
                            ),
                        )

                row = db.execute(
                    """
                    INSERT INTO stock_transactions
                        (transaction_ref, item_id, transaction_type, stock_condition, quantity,
                         reference_note, status, created_by)
                    VALUES (%s, %s, %s, %s, %s, %s, 'PENDING', %s)
                    RETURNING transaction_id
                    """,
                    (
                        transaction_service.generate_transaction_ref(),
                        count["item_id"],
                        tx_type,
                        count["counted_condition"],
                        quantity,
                        f"Correction from physical count #{count_id}",
                        user["user_id"],
                    ),
                ).fetchone()
                db.execute(
                    "UPDATE physical_stock_counts SET adjustment_transaction_id = %s WHERE count_id = %s",
                    (row["transaction_id"], count_id),
                )

    return transaction_service.fetch_count(db, count_id)
