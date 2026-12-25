"""Agent 3 - Smart Store Operations & Audit Agent.

Checks physical counts against system stock, lists pending approvals, damaged
stock and FIFO lot suggestions. The officer still does the physical work.
"""

from datetime import datetime, timezone
from typing import Any

import psycopg

from app.agents import ollama_client
from app.services import stock_service, transaction_service

RECENT_COUNT_LIMIT = 10


def fifo_suggestions(db: psycopg.Connection, limit: int = 5) -> list[dict[str, Any]]:
    rows = db.execute(
        """
        SELECT
            t.item_id,
            i.item_name,
            i.unit,
            t.lot_number,
            t.transaction_type,
            t.quantity::float8 AS quantity,
            t.transaction_date
        FROM stock_transactions t
        JOIN inventory_items i ON i.item_id = t.item_id
        WHERE t.status = 'APPROVED'
          AND t.stock_condition = 'USABLE'
          AND t.transaction_type IN ('OPENING', 'RECEIPT', 'RETURN')
          AND t.lot_number IS NOT NULL
          AND t.lot_number <> ''
        ORDER BY t.transaction_date ASC, t.transaction_id ASC
        LIMIT %s
        """,
        (limit,),
    ).fetchall()
    return [
        {
            "item_id": r["item_id"],
            "item_name": r["item_name"],
            "unit": r["unit"],
            "lot_number": r["lot_number"],
            "received_on": r["transaction_date"],
            "received_quantity": r["quantity"],
            "suggestion": "Issued first (oldest lot first).",
        }
        for r in rows
    ]


def run(db: psycopg.Connection) -> dict[str, Any]:
    counts = transaction_service.list_counts(db, limit=RECENT_COUNT_LIMIT)
    discrepancies = [
        {
            "count_id": c["count_id"],
            "item_id": c["item_id"],
            "item_name": c["item_name"],
            "unit": c["unit"],
            "counted_quantity": c["counted_quantity"],
            "system_quantity": c["system_quantity"],
            "difference": c["difference"],
            "counted_condition": c["counted_condition"],
            "review_status": c["review_status"],
            "adjustment_transaction_id": c["adjustment_transaction_id"],
            "message": (
                f"{c['item_name']}: physical count {c['counted_quantity']:g} vs system "
                f"{c['system_quantity'] if c['system_quantity'] is not None else 0:g} "
                f"({c['difference']:g} {c['unit'] if c['unit'] else ''})."
            ),
        }
        for c in counts
        if c["difference"] is not None and abs(c["difference"]) > 1e-9
    ]

    pending = transaction_service.list_transactions(db, status_filter="PENDING", limit=20)

    damaged = [
        {
            "item_id": i["item_id"],
            "item_code": i["item_code"],
            "item_name": i["item_name"],
            "unit": i["unit"],
            "damaged_stock": float(i["damaged_stock"]),
        }
        for i in stock_service.list_stock_rows(db, include_inactive=False)
        if float(i["damaged_stock"]) > 0
    ]

    fifo = fifo_suggestions(db)

    summary = (
        f"Audit reviewed {len(counts)} recent physical count(s). "
        f"Discrepancies found: {len(discrepancies)}. "
        f"Pending approvals: {len(pending)}. "
        f"Items with damaged stock: {len(damaged)}. "
        f"FIFO lot suggestions: {len(fifo)}. "
        "The agent checks records only; it cannot change stock."
    )
    narrative = ollama_client.generate(
        "Summarize this store audit result in 2 short sentences for an inventory manager:\n" + summary
    )

    return {
        "agent": "Smart Store Operations & Audit Agent",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "recent_counts_reviewed": len(counts),
        "discrepancies": discrepancies,
        "pending_approvals": [
            {
                "transaction_id": t["transaction_id"],
                "transaction_ref": t["transaction_ref"],
                "item_name": t["item_name"],
                "transaction_type": t["transaction_type"],
                "quantity": t["quantity"],
                "unit": t["unit"],
                "stock_condition": t["stock_condition"],
            }
            for t in pending
        ],
        "damaged_stock": damaged,
        "fifo_suggestions": fifo,
        "summary": narrative or summary,
        "used_llm": narrative is not None,
    }
