"""Creating and reading stock transactions and physical stock counts."""

import secrets
from datetime import datetime
from typing import Any

import psycopg
from fastapi import HTTPException, status

from app.core import permissions as perm
from app.schemas.transactions import CountCreate, TransactionCreate
from app.services import stock_service

EPSILON = 1e-9

TX_SELECT = """
SELECT
    t.transaction_id,
    t.transaction_ref,
    t.item_id,
    i.item_code,
    i.item_name,
    i.unit,
    t.transaction_type,
    t.stock_condition,
    t.quantity::float8 AS quantity,
    t.lot_number,
    t.reference_note,
    t.transaction_date,
    t.status,
    t.created_by,
    cu.full_name AS created_by_name,
    t.created_at,
    t.updated_at,
    a.approval_id,
    a.decision,
    a.decision_note,
    a.decided_by,
    au.full_name AS decided_by_name,
    a.decided_at
FROM stock_transactions t
JOIN inventory_items i ON i.item_id = t.item_id
JOIN app_users cu ON cu.user_id = t.created_by
LEFT JOIN transaction_approvals a ON a.transaction_id = t.transaction_id
LEFT JOIN app_users au ON au.user_id = a.decided_by
"""

COUNT_SELECT = """
SELECT
    c.count_id,
    c.item_id,
    i.item_code,
    i.item_name,
    i.unit,
    c.counted_quantity::float8 AS counted_quantity,
    c.system_quantity::float8 AS system_quantity,
    (c.counted_quantity - COALESCE(c.system_quantity, 0))::float8 AS difference,
    c.counted_condition,
    c.count_date,
    c.counted_by,
    u.full_name AS counted_by_name,
    c.notes,
    c.review_status,
    c.reviewed_by,
    c.reviewed_at,
    c.adjustment_transaction_id
FROM physical_stock_counts c
JOIN inventory_items i ON i.item_id = c.item_id
JOIN app_users u ON u.user_id = c.counted_by
"""


def generate_transaction_ref() -> str:
    return f"TXN-{datetime.now().strftime('%Y%m%d')}-{secrets.token_hex(3).upper()}"


def fetch_transaction(db: psycopg.Connection, transaction_id: int) -> dict[str, Any] | None:
    return db.execute(TX_SELECT + " WHERE t.transaction_id = %s", (transaction_id,)).fetchone()


def list_transactions(
    db: psycopg.Connection,
    status_filter: str | None = None,
    transaction_type: str | None = None,
    item_id: int | None = None,
    limit: int = 50,
    offset: int = 0,
) -> list[dict[str, Any]]:
    query = TX_SELECT + " WHERE TRUE"
    params: list[Any] = []
    if status_filter:
        query += " AND t.status = %s"
        params.append(status_filter)
    if transaction_type:
        query += " AND t.transaction_type = %s"
        params.append(transaction_type)
    if item_id:
        query += " AND t.item_id = %s"
        params.append(item_id)
    query += " ORDER BY t.transaction_date DESC, t.transaction_id DESC LIMIT %s OFFSET %s"
    params.extend([limit, offset])
    return db.execute(query, params).fetchall()


def create_transaction(
    db: psycopg.Connection, payload: TransactionCreate, user: dict[str, Any]
) -> dict[str, Any]:
    role = user["role"]
    if role not in (perm.INVENTORY_OFFICER, perm.INVENTORY_MANAGER):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only an Inventory Officer or Inventory Manager can submit stock transactions.",
        )

    allowed = (
        perm.MANAGER_TRANSACTION_TYPES
        if role == perm.INVENTORY_MANAGER
        else perm.OFFICER_TRANSACTION_TYPES
    )
    if payload.transaction_type not in allowed:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Role {role} cannot submit a {payload.transaction_type} transaction.",
        )

    item = db.execute(
        "SELECT item_id, item_code, item_name, unit, is_active FROM inventory_items WHERE item_id = %s",
        (payload.item_id,),
    ).fetchone()
    if not item:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Item not found.")
    if not item["is_active"]:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="This item is inactive. Activate it before recording stock movements.",
        )

    quantity = float(payload.quantity)
    is_outgoing = payload.transaction_type in ("ISSUE", "ADJUSTMENT_OUT")

    if payload.transaction_type == "OPENING":
        existing = db.execute(
            """
            SELECT transaction_id, status FROM stock_transactions
            WHERE item_id = %s AND transaction_type = 'OPENING'
              AND status IN ('PENDING', 'APPROVED')
            LIMIT 1
            """,
            (payload.item_id,),
        ).fetchone()
        if existing:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="An opening stock entry already exists for this item. Use RECEIPT for new stock.",
            )

    if is_outgoing and payload.stock_condition == "USABLE":
        usable = stock_service.get_usable_stock(db, payload.item_id)
        pending_out = stock_service.pending_outgoing_quantity(db, payload.item_id)
        available = usable - pending_out
        if quantity > available + EPSILON:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=(
                    f"Not enough usable stock for {item['item_code']}. "
                    f"Usable stock: {usable:g} {item['unit']}, "
                    f"pending outgoing requests: {pending_out:g}, "
                    f"requested: {quantity:g}."
                ),
            )

    ref = (payload.transaction_ref or "").strip() or generate_transaction_ref()
    try:
        row = db.execute(
            """
            INSERT INTO stock_transactions
                (transaction_ref, item_id, transaction_type, stock_condition, quantity,
                 lot_number, reference_note, status, created_by)
            VALUES (%s, %s, %s, %s, %s, %s, %s, 'PENDING', %s)
            RETURNING transaction_id
            """,
            (
                ref,
                payload.item_id,
                payload.transaction_type,
                payload.stock_condition,
                quantity,
                payload.lot_number,
                payload.reference_note,
                user["user_id"],
            ),
        ).fetchone()
    except psycopg.errors.UniqueViolation:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Transaction reference '{ref}' is already in use.",
        )

    return fetch_transaction(db, row["transaction_id"])


def cancel_transaction(
    db: psycopg.Connection, transaction_id: int, user: dict[str, Any]
) -> dict[str, Any]:
    with db.transaction():
        tx = db.execute(
            "SELECT transaction_id, status, created_by FROM stock_transactions WHERE transaction_id = %s FOR UPDATE",
            (transaction_id,),
        ).fetchone()
        if not tx:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Transaction not found.")
        if tx["status"] != "PENDING":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Only a PENDING transaction can be cancelled. Use a correction entry instead.",
            )
        if user["role"] != perm.INVENTORY_MANAGER and tx["created_by"] != user["user_id"]:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only the creator or an Inventory Manager can cancel this transaction.",
            )
        db.execute(
            "UPDATE stock_transactions SET status = 'CANCELLED' WHERE transaction_id = %s",
            (transaction_id,),
        )
    return fetch_transaction(db, transaction_id)


# ---------- Physical stock counts ----------


def fetch_count(db: psycopg.Connection, count_id: int) -> dict[str, Any] | None:
    return db.execute(COUNT_SELECT + " WHERE c.count_id = %s", (count_id,)).fetchone()


def list_counts(
    db: psycopg.Connection,
    review_status: str | None = None,
    item_id: int | None = None,
    limit: int = 50,
    offset: int = 0,
) -> list[dict[str, Any]]:
    query = COUNT_SELECT + " WHERE TRUE"
    params: list[Any] = []
    if review_status:
        query += " AND c.review_status = %s"
        params.append(review_status)
    if item_id:
        query += " AND c.item_id = %s"
        params.append(item_id)
    query += " ORDER BY c.count_date DESC, c.count_id DESC LIMIT %s OFFSET %s"
    params.extend([limit, offset])
    return db.execute(query, params).fetchall()


def create_count(
    db: psycopg.Connection, payload: CountCreate, user: dict[str, Any]
) -> dict[str, Any]:
    if user["role"] not in perm.COUNT_CREATE_ROLES:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only an Inventory Officer or Inventory Manager can record a physical count.",
        )

    item = db.execute(
        "SELECT item_id, is_active FROM inventory_items WHERE item_id = %s", (payload.item_id,)
    ).fetchone()
    if not item:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Item not found.")
    if not item["is_active"]:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="This item is inactive."
        )

    # Snapshot the system quantity so the difference stays visible later.
    if payload.counted_condition == "USABLE":
        system_quantity = stock_service.get_usable_stock(db, payload.item_id)
    else:
        system_quantity = stock_service.get_damaged_stock(db, payload.item_id)

    row = db.execute(
        """
        INSERT INTO physical_stock_counts
            (item_id, counted_quantity, system_quantity, counted_condition, counted_by, notes)
        VALUES (%s, %s, %s, %s, %s, %s)
        RETURNING count_id
        """,
        (
            payload.item_id,
            float(payload.counted_quantity),
            system_quantity,
            payload.counted_condition,
            user["user_id"],
            payload.notes,
        ),
    ).fetchone()
    return fetch_count(db, row["count_id"])
