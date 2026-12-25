from datetime import datetime, timezone
from typing import Any

import psycopg
from fastapi import APIRouter, Depends

from app.agents import intelligence, monitoring
from app.core.deps import get_current_user
from app.database.connection import get_db
from app.services import approval_service, stock_service, transaction_service

router = APIRouter(prefix="/dashboard", tags=["5. Dashboard"])


@router.get("/summary", summary="Dashboard cards, alerts, pending approvals and AI summary")
def dashboard_summary(
    _user: dict[str, Any] = Depends(get_current_user),
    db: psycopg.Connection = Depends(get_db),
):
    items = stock_service.list_stock_rows(db, include_inactive=False)
    cards = []
    for item in items:
        usable = float(item["usable_stock"])
        minimum = float(item["minimum_stock"])
        cards.append(
            {
                "item_id": item["item_id"],
                "item_code": item["item_code"],
                "item_name": item["item_name"],
                "category": item["category"],
                "unit": item["unit"],
                "usable_stock": usable,
                "damaged_stock": float(item["damaged_stock"]),
                "minimum_stock": minimum,
                "is_low_stock": usable < minimum,
            }
        )

    low_stock = [c for c in cards if c["is_low_stock"]]
    pending = approval_service.list_pending_transactions(db)
    recent = transaction_service.list_transactions(db, limit=10)

    # Rule-based summaries here keep the dashboard fast; the AI Agents endpoints
    # (and /knowledge/ask) use the local LLM when Ollama is enabled.
    monitor_result = monitoring.run(db, use_llm=False)
    intelligence_result = intelligence.run(db, use_llm=False)

    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "stock_cards": cards,
        "low_stock_alerts": low_stock,
        "pending_approval_count": len(pending),
        "pending_approvals": [
            {
                "transaction_id": p["transaction_id"],
                "transaction_ref": p["transaction_ref"],
                "item_name": p["item_name"],
                "transaction_type": p["transaction_type"],
                "quantity": p["quantity"],
                "unit": p["unit"],
                "status": p["status"],
            }
            for p in pending
        ],
        "recent_movements": [
            {
                "transaction_id": r["transaction_id"],
                "transaction_ref": r["transaction_ref"],
                "item_name": r["item_name"],
                "transaction_type": r["transaction_type"],
                "quantity": r["quantity"],
                "unit": r["unit"],
                "status": r["status"],
                "transaction_date": r["transaction_date"],
            }
            for r in recent
        ],
        "ai_summary": f"{monitor_result['summary']} {intelligence_result['summary']}".strip(),
        "used_llm": bool(monitor_result.get("used_llm") or intelligence_result.get("used_llm")),
    }
