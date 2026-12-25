"""Stock balance queries. All balances come from approved transactions only."""

from typing import Any

import psycopg

STOCK_COLUMNS = """
    item_id,
    item_code,
    item_name,
    category,
    unit,
    minimum_stock::float8 AS minimum_stock,
    usable_stock::float8 AS usable_stock,
    damaged_stock::float8 AS damaged_stock,
    is_active
"""


def get_stock_row(db: psycopg.Connection, item_id: int) -> dict[str, Any] | None:
    return db.execute(
        f"SELECT {STOCK_COLUMNS} FROM v_current_stock WHERE item_id = %s", (item_id,)
    ).fetchone()


def list_stock_rows(
    db: psycopg.Connection,
    search: str | None = None,
    category: str | None = None,
    include_inactive: bool = True,
) -> list[dict[str, Any]]:
    query = f"SELECT {STOCK_COLUMNS} FROM v_current_stock WHERE TRUE"
    params: list[Any] = []
    if category:
        query += " AND category = %s"
        params.append(category)
    if not include_inactive:
        query += " AND is_active = TRUE"
    if search:
        query += " AND (item_code ILIKE %s OR item_name ILIKE %s)"
        like = f"%{search}%"
        params.extend([like, like])
    query += " ORDER BY category, item_name"
    return db.execute(query, params).fetchall()


def list_low_stock(db: psycopg.Connection) -> list[dict[str, Any]]:
    rows = db.execute(
        f"SELECT {STOCK_COLUMNS} FROM v_low_stock_items ORDER BY item_name"
    ).fetchall()
    return rows


def get_usable_stock(db: psycopg.Connection, item_id: int) -> float:
    row = db.execute(
        "SELECT usable_stock::float8 AS usable_stock FROM v_current_stock WHERE item_id = %s",
        (item_id,),
    ).fetchone()
    return float(row["usable_stock"]) if row else 0.0


def get_damaged_stock(db: psycopg.Connection, item_id: int) -> float:
    row = db.execute(
        "SELECT damaged_stock::float8 AS damaged_stock FROM v_current_stock WHERE item_id = %s",
        (item_id,),
    ).fetchone()
    return float(row["damaged_stock"]) if row else 0.0


def pending_outgoing_quantity(db: psycopg.Connection, item_id: int) -> float:
    """Usable quantity already requested by PENDING issues/adjustments for an item."""
    row = db.execute(
        """
        SELECT COALESCE(SUM(quantity), 0)::float8 AS total
        FROM stock_transactions
        WHERE item_id = %s
          AND status = 'PENDING'
          AND stock_condition = 'USABLE'
          AND transaction_type IN ('ISSUE', 'ADJUSTMENT_OUT')
        """,
        (item_id,),
    ).fetchone()
    return float(row["total"]) if row else 0.0
