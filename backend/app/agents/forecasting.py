"""Agent 2 - Stock Forecasting Agent.

Simple, explainable Python baseline: average daily approved issues over a
recent look-back window. Reports uncertainty when history is thin.
"""

from datetime import datetime, timezone
from typing import Any

import psycopg

from app.agents import ollama_client
from app.services import stock_service

LOOKBACK_DAYS = 30
HORIZON_DAYS = 7
MIN_ISSUE_RECORDS = 2


def run(db: psycopg.Connection, lookback_days: int = LOOKBACK_DAYS, horizon_days: int = HORIZON_DAYS) -> dict[str, Any]:
    items = stock_service.list_stock_rows(db, include_inactive=False)
    history = db.execute(
        """
        SELECT item_id,
               COUNT(*) AS issue_records,
               COALESCE(SUM(quantity), 0)::float8 AS total_issued
        FROM stock_transactions
        WHERE status = 'APPROVED'
          AND stock_condition = 'USABLE'
          AND transaction_type = 'ISSUE'
          AND transaction_date >= NOW() - make_interval(days => %s)
        GROUP BY item_id
        """,
        (lookback_days,),
    ).fetchall()
    history_by_item = {row["item_id"]: row for row in history}

    forecasts: list[dict[str, Any]] = []
    for item in items:
        usable = float(item["usable_stock"])
        row = history_by_item.get(item["item_id"])
        records = int(row["issue_records"]) if row else 0
        total_issued = float(row["total_issued"]) if row else 0.0

        entry: dict[str, Any] = {
            "item_id": item["item_id"],
            "item_code": item["item_code"],
            "item_name": item["item_name"],
            "unit": item["unit"],
            "usable_stock": usable,
            "minimum_stock": float(item["minimum_stock"]),
        }

        if records < MIN_ISSUE_RECORDS or total_issued <= 0:
            entry.update(
                {
                    "insufficient_history": True,
                    "issue_records": records,
                    "total_issued": total_issued,
                    "average_daily_usage": None,
                    "estimated_need": None,
                    "estimated_days_remaining": None,
                    "possible_shortage": None,
                    "message": (
                        f"Not enough issue history to forecast ({records} approved issue "
                        f"record(s) in the last {lookback_days} days). Needs at least {MIN_ISSUE_RECORDS}."
                    ),
                }
            )
        else:
            average_daily = total_issued / lookback_days
            estimated_need = average_daily * horizon_days
            days_remaining = (usable / average_daily) if average_daily > 0 else None
            entry.update(
                {
                    "insufficient_history": False,
                    "issue_records": records,
                    "total_issued": total_issued,
                    "average_daily_usage": round(average_daily, 3),
                    "estimated_need": round(estimated_need, 3),
                    "estimated_days_remaining": round(days_remaining, 1) if days_remaining is not None else None,
                    "possible_shortage": estimated_need > usable,
                    "message": (
                        f"Based on {total_issued:g} {item['unit']} issued in {records} approved "
                        f"record(s) over the last {lookback_days} days, estimated need for the "
                        f"next {horizon_days} days is {estimated_need:.3g} {item['unit']}."
                        + (
                            " Estimated stock can run out within the horizon."
                            if estimated_need > usable
                            else " Current usable stock covers the estimate."
                        )
                    ),
                }
            )
        forecasts.append(entry)

    shortages = [f["item_name"] for f in forecasts if f.get("possible_shortage") is True]
    unknown = [f["item_name"] for f in forecasts if f["insufficient_history"]]
    summary = (
        f"Forecast uses a simple average of approved usable issues from the last {lookback_days} days. "
        + (f"Possible shortage within {horizon_days} days: {', '.join(shortages)}. " if shortages else "")
        + (f"Insufficient history for: {', '.join(unknown)}. " if unknown else "")
        + "This is an estimate, not a guarantee."
    ).strip()

    narrative = ollama_client.generate(
        "Rewrite this stock forecast summary in 2 short sentences for a non-technical manager:\n" + summary
    )

    return {
        "agent": "Stock Forecasting Agent",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "method": "Average daily approved ISSUE quantity over the look-back window, multiplied by the horizon.",
        "lookback_days": lookback_days,
        "horizon_days": horizon_days,
        "forecasts": forecasts,
        "summary": narrative or summary,
        "uncertainty": "Forecasts are estimates based on limited history. They may be wrong.",
        "used_llm": narrative is not None,
    }
