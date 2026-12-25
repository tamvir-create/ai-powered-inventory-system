"""Agent 1 - Inventory Monitoring Agent.

Watches usable stock of the four material categories and produces alerts.
Read-only: it never changes stock.
"""

from datetime import datetime, timezone
from typing import Any

import psycopg

from app.agents import ollama_client
from app.services import stock_service

HIGH_STOCK_MULTIPLIER = 3.0
CATEGORY_LABELS = {
    "WOVEN_FABRIC": "Woven Fabric",
    "SEWING_THREAD": "Sewing Thread",
    "BUTTON": "Button",
    "ZIPPER": "Zipper",
}


def _rule_summary(alerts: list[dict[str, Any]]) -> str:
    if not alerts:
        return "All active materials are at or above their minimum stock level."
    parts = []
    for alert in alerts:
        parts.append(
            f"{CATEGORY_LABELS.get(alert['category'], alert['category'])} '{alert['item_name']}' "
            f"({alert['alert_type'].replace('_', ' ')})"
        )
    return "Monitoring found " + str(len(alerts)) + " alert(s): " + "; ".join(parts) + "."


def run(db: psycopg.Connection, use_llm: bool = True) -> dict[str, Any]:
    items = stock_service.list_stock_rows(db, include_inactive=False)
    alerts: list[dict[str, Any]] = []

    for item in items:
        usable = float(item["usable_stock"])
        minimum = float(item["minimum_stock"])

        if usable <= 0:
            alerts.append(
                {
                    "item_id": item["item_id"],
                    "item_code": item["item_code"],
                    "item_name": item["item_name"],
                    "category": item["category"],
                    "unit": item["unit"],
                    "usable_stock": usable,
                    "minimum_stock": minimum,
                    "alert_type": "out_of_stock",
                    "severity": "critical",
                    "message": f"{item['item_name']} has no usable stock.",
                }
            )
        elif usable < minimum:
            alerts.append(
                {
                    "item_id": item["item_id"],
                    "item_code": item["item_code"],
                    "item_name": item["item_name"],
                    "category": item["category"],
                    "unit": item["unit"],
                    "usable_stock": usable,
                    "minimum_stock": minimum,
                    "alert_type": "low_stock",
                    "severity": "high",
                    "message": (
                        f"{item['item_name']} is below its minimum level. "
                        f"Usable: {usable:g} {item['unit']}, minimum: {minimum:g} {item['unit']}."
                    ),
                }
            )
        elif minimum > 0 and usable > minimum * HIGH_STOCK_MULTIPLIER:
            alerts.append(
                {
                    "item_id": item["item_id"],
                    "item_code": item["item_code"],
                    "item_name": item["item_name"],
                    "category": item["category"],
                    "unit": item["unit"],
                    "usable_stock": usable,
                    "minimum_stock": minimum,
                    "alert_type": "unusually_high",
                    "severity": "info",
                    "message": (
                        f"{item['item_name']} stock is unusually high. "
                        f"Usable: {usable:g} {item['unit']}, more than "
                        f"{HIGH_STOCK_MULTIPLIER:g} times the minimum level."
                    ),
                }
            )

    severity_order = {"critical": 0, "high": 1, "warning": 2, "info": 3}
    alerts.sort(key=lambda a: (severity_order.get(a["severity"], 9), a["item_code"]))

    summary = _rule_summary(alerts)
    narrative = ollama_client.generate(
        "Write a short plain-language alert for the Inventory Manager based on this data:\n"
        + summary
    ) if use_llm else None

    return {
        "agent": "Inventory Monitoring Agent",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "items_monitored": [
            {
                "item_id": i["item_id"],
                "item_code": i["item_code"],
                "item_name": i["item_name"],
                "unit": i["unit"],
                "usable_stock": float(i["usable_stock"]),
                "minimum_stock": float(i["minimum_stock"]),
            }
            for i in items
        ],
        "alerts": alerts,
        "alert_count": len(alerts),
        "summary": narrative or summary,
        "used_llm": narrative is not None,
        "note": "Alerts are recommendations for the Inventory Manager. The agent cannot approve or change stock.",
    }
