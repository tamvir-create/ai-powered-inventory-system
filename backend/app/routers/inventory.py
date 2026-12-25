from typing import Any

import psycopg
from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.core.deps import get_current_user, require_roles
from app.core.permissions import ITEM_WRITE_ROLES
from app.database.connection import get_db
from app.schemas.inventory import Category, ItemCreate, ItemOut, ItemUpdate

router = APIRouter(prefix="/items", tags=["2. Inventory"])

ITEM_SELECT = """
SELECT
    s.item_id,
    s.item_code,
    s.item_name,
    s.category,
    s.unit,
    s.minimum_stock::float8 AS minimum_stock,
    i.colour,
    i.description,
    s.is_active,
    s.usable_stock::float8 AS usable_stock,
    s.damaged_stock::float8 AS damaged_stock
FROM v_current_stock s
JOIN inventory_items i ON i.item_id = s.item_id
"""


def _to_item_out(row: dict[str, Any]) -> dict[str, Any]:
    row["is_low_stock"] = bool(row["is_active"] and row["usable_stock"] < row["minimum_stock"])
    return row


@router.get("", response_model=list[ItemOut], summary="List items with current stock")
def list_items(
    search: str | None = Query(default=None, description="Search by item code or name"),
    category: Category | None = Query(default=None, description="Filter by material category"),
    include_inactive: bool = Query(default=False),
    _user: dict[str, Any] = Depends(get_current_user),
    db: psycopg.Connection = Depends(get_db),
):
    query = ITEM_SELECT + " WHERE TRUE"
    params: list[Any] = []
    if not include_inactive:
        query += " AND s.is_active = TRUE"
    if category:
        query += " AND s.category = %s"
        params.append(category)
    if search:
        query += " AND (s.item_code ILIKE %s OR s.item_name ILIKE %s)"
        like = f"%{search}%"
        params.extend([like, like])
    query += " ORDER BY s.category, s.item_name"
    rows = db.execute(query, params).fetchall()
    return [_to_item_out(r) for r in rows]


@router.get("/low-stock", response_model=list[ItemOut], summary="Items below minimum stock level")
def low_stock_items(
    _user: dict[str, Any] = Depends(get_current_user),
    db: psycopg.Connection = Depends(get_db),
):
    rows = db.execute(ITEM_SELECT + " WHERE s.is_active = TRUE AND s.usable_stock < s.minimum_stock ORDER BY s.item_name").fetchall()
    return [_to_item_out(r) for r in rows]


@router.get("/{item_id}", response_model=ItemOut, summary="Get one item with current stock")
def get_item(
    item_id: int,
    _user: dict[str, Any] = Depends(get_current_user),
    db: psycopg.Connection = Depends(get_db),
):
    row = db.execute(ITEM_SELECT + " WHERE s.item_id = %s", (item_id,)).fetchone()
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Item not found.")
    return _to_item_out(row)


@router.post("", response_model=ItemOut, status_code=201, summary="Add an item (Admin or Inventory Manager)")
def create_item(
    payload: ItemCreate,
    _user: dict[str, Any] = Depends(require_roles(*ITEM_WRITE_ROLES)),
    db: psycopg.Connection = Depends(get_db),
):
    try:
        row = db.execute(
            """
            INSERT INTO inventory_items
                (item_code, item_name, category, unit, minimum_stock, colour, description)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            RETURNING item_id
            """,
            (
                payload.item_code.strip(),
                payload.item_name.strip(),
                payload.category,
                payload.unit.strip(),
                payload.minimum_stock,
                payload.colour,
                payload.description,
            ),
        ).fetchone()
    except psycopg.errors.UniqueViolation:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Item code '{payload.item_code}' already exists.",
        )
    created = db.execute(ITEM_SELECT + " WHERE s.item_id = %s", (row["item_id"],)).fetchone()
    return _to_item_out(created)


@router.patch("/{item_id}", response_model=ItemOut, summary="Edit an item (Admin or Inventory Manager)")
def update_item(
    item_id: int,
    payload: ItemUpdate,
    _user: dict[str, Any] = Depends(require_roles(*ITEM_WRITE_ROLES)),
    db: psycopg.Connection = Depends(get_db),
):
    existing = db.execute(
        "SELECT item_id FROM inventory_items WHERE item_id = %s", (item_id,)
    ).fetchone()
    if not existing:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Item not found.")

    data = payload.model_dump(exclude_unset=True)
    sets: list[str] = []
    params: list[Any] = []
    for field in ("item_name", "category", "unit", "minimum_stock", "colour", "description", "is_active"):
        if field in data and (data[field] is not None or field in ("colour", "description")):
            sets.append(f"{field} = %s")
            params.append(data[field])

    if sets:
        params.append(item_id)
        db.execute(f"UPDATE inventory_items SET {', '.join(sets)} WHERE item_id = %s", params)

    row = db.execute(ITEM_SELECT + " WHERE s.item_id = %s", (item_id,)).fetchone()
    return _to_item_out(row)
