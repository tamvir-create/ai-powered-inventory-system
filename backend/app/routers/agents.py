from typing import Any

import psycopg
from fastapi import APIRouter, Depends, Query

from app.agents import forecasting, intelligence, monitoring, store_audit
from app.core.deps import get_current_user
from app.database.connection import get_db

router = APIRouter(prefix="/agents", tags=["7. AI Agents"])

_AI_NOTE = "Agents analyze data and give recommendations only. They cannot approve transactions or change stock."


@router.get("/monitoring", summary="Agent 1 - Inventory Monitoring Agent")
def run_monitoring(
    _user: dict[str, Any] = Depends(get_current_user),
    db: psycopg.Connection = Depends(get_db),
):
    """Low-stock, out-of-stock and unusually high-stock alerts."""
    return monitoring.run(db)


@router.get("/forecast", summary="Agent 2 - Stock Forecasting Agent")
def run_forecast(
    lookback_days: int = Query(default=30, ge=1, le=365),
    horizon_days: int = Query(default=7, ge=1, le=90),
    _user: dict[str, Any] = Depends(get_current_user),
    db: psycopg.Connection = Depends(get_db),
):
    """Simple baseline forecast from approved issue history. Reports uncertainty."""
    result = forecasting.run(db, lookback_days, horizon_days)
    result["note"] = _AI_NOTE
    return result


@router.get("/audit", summary="Agent 3 - Smart Store Operations & Audit Agent")
def run_audit(
    _user: dict[str, Any] = Depends(get_current_user),
    db: psycopg.Connection = Depends(get_db),
):
    """Checks counts vs system stock, pending approvals, damaged stock and FIFO lots."""
    return store_audit.run(db)


@router.get("/intelligence", summary="Agent 4 - Inventory Intelligence Agent")
def run_intelligence(
    period_days: int = Query(default=30, ge=1, le=365),
    _user: dict[str, Any] = Depends(get_current_user),
    db: psycopg.Connection = Depends(get_db),
):
    """Short management insights: fast-moving, slow-moving and received vs issued."""
    return intelligence.run(db, period_days)
