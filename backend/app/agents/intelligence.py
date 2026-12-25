"""Agent 4 - Inventory Intelligence Agent.

Short management insights: received vs issued, fast-moving and slow-moving
materials. Read-only and based on available inventory records.
"""

from datetime import datetime, timezone
from typing import Any

import psycopg

from app.agents import ollama_client

PERIOD_DAYS = 30


def run(db: psycopg.Connection, period_days: int = PERIOD_DAYS, use_llm: bool = True) -> dict[str, Any]:
    totals = db.execute(
        """
        SELECT
            COALESCE(SUM(CASE WHEN transaction_type IN ('OPENING', 'RECEIPT', 'RETURN')
                              THEN quantity END), 0)::float8 AS received_and_returned,
            COALESCE(SUM(CASE WHEN transaction_type = 'ISSUE' THEN quantity END), 0)::float8 AS issued
        FROM stock_transactions
        WHERE status = 'APPROVED'
          AND stock_condition = 'USABLE'
          AND transaction_date >= NOW() - make_interval(days => %s)
        """,
        (period_days,),
    ).fetchone()

    usage = db.execute(
        """
        SELECT
            i.item_id,
            i.item_code,
            i.item_name,
            i.unit,
            COALESCE(SUM(CASE WHEN t.transaction_type = 'ISSUE' AND t.stock_condition = 'USABLE'
                              AND t.status = 'APPROVED'
                              AND t.transaction_date >= NOW() - make_interval(days => %s)
                              THEN t.quantity END), 0)::float8 AS issued_in_period,
            COALESCE(SUM(CASE WHEN t.transaction_type = 'ISSUE' AND t.stock_condition = 'USABLE'
                              AND t.status = 'APPROVED'
                              THEN t.quantity END), 0)::float8 AS issued_total
        FROM inventory_items i
        LEFT JOIN stock_transactions t ON t.item_id = i.item_id
        WHERE i.is_active = TRUE
        GROUP BY i.item_id, i.item_code, i.item_name, i.unit
        ORDER BY issued_in_period DESC, i.item_name
        """,
        (period_days,),
    ).fetchall()

    fast_moving = [
        {
            "item_id": u["item_id"],
            "item_code": u["item_code"],
            "item_name": u["item_name"],
            "unit": u["unit"],
            "issued_in_period": u["issued_in_period"],
        }
        for u in usage[:3]
        if u["issued_in_period"] > 0
    ]
    slow_moving = [
        {
            "item_id": u["item_id"],
            "item_code": u["item_code"],
            "item_name": u["item_name"],
            "unit": u["unit"],
            "issued_total": u["issued_total"],
        }
        for u in usage
        if u["issued_in_period"] == 0
    ]

    summary = (
        f"In the last {period_days} days, {totals['received_and_returned']:g} usable units were received/returned "
        f"and {totals['issued']:g} usable units were issued to production. "
    )
    if fast_moving:
        summary += "Most used: " + ", ".join(f"{f['item_name']} ({f['issued_in_period']:g})" for f in fast_moving) + ". "
    if slow_moving:
        summary += "No issues in this period: " + ", ".join(s["item_name"] for s in slow_moving) + ". "
    if not fast_moving and not slow_moving:
        summary += "There is not enough transaction data for usage insights yet."

    narrative = ollama_client.generate(
        "Rewrite this inventory insight in 2 short sentences for factory management:\n" + summary
    ) if use_llm else None

    return {
        "agent": "Inventory Intelligence Agent",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "period_days": period_days,
        "received_and_returned_usable": totals["received_and_returned"],
        "issued_usable": totals["issued"],
        "fast_moving": fast_moving,
        "slow_moving": slow_moving,
        "summary": narrative or summary,
        "used_llm": narrative is not None,
        "note": "Insights use available inventory records only and do not replace official stock records.",
    }
