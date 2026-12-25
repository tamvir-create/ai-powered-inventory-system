"""Smart Woven Pants Factory - AI Inventory Management System (FastAPI backend).

Run in PyCharm: open app/main.py and run it, or run from the terminal:
    .venv\\Scripts\\python.exe -m uvicorn app.main:app --reload
Swagger UI: http://127.0.0.1:8000/docs
"""

import logging
from pathlib import Path

import psycopg
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles

from app.agents import ollama_client
from app.core.config import settings
from app.routers import agents, approvals, auth, dashboard, inventory, knowledge, transactions

logger = logging.getLogger("inventory")

app = FastAPI(
    title="Smart Woven Pants Factory - AI Inventory Management API",
    description=(
        "Backend for the woven pants factory inventory pilot.\n\n"
        "**Roles:** ADMIN, INVENTORY_MANAGER, INVENTORY_OFFICER. "
        "The Inventory Manager is the only final approver for stock changes.\n\n"
        "**How to test in Swagger:**\n"
        "1. Call `POST /auth/login` (or Authorize) with a username and password.\n"
        "2. Use the `access_token` as a Bearer token.\n"
        "3. Only APPROVED transactions change official stock.\n"
        "4. AI agents and the Knowledge Base are read-only helpers.\n\n"
        "Pilot materials: Woven Fabric, Sewing Thread, Button, Zipper."
    ),
    version="2.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # local pilot; restrict in production
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(inventory.router)
app.include_router(transactions.router)
app.include_router(approvals.router)
app.include_router(dashboard.router)
app.include_router(knowledge.router)
app.include_router(agents.router)


@app.exception_handler(psycopg.OperationalError)
async def database_unavailable(_request: Request, exc: psycopg.OperationalError):
    logger.exception("Database connection error: %s", exc)
    return JSONResponse(
        status_code=503,
        content={"detail": "Database is unavailable. Check PostgreSQL and the .env settings."},
    )


@app.get("/api/health", tags=["0. Health"], summary="API health and configuration summary")
def health():
    return {
        "status": "ok",
        "service": "Smart Woven Pants Factory - AI Inventory Management API",
        "docs": "/docs",
        "ui": "/ui/",
        "ollama_enabled": ollama_client.is_enabled(),
        "environment": settings.env,
    }


# Frontend (HTML/CSS/JS) lives in the project root folder: frontend/
FRONTEND_DIR = Path(__file__).resolve().parents[2] / "frontend"

if FRONTEND_DIR.is_dir():
    app.mount("/ui", StaticFiles(directory=FRONTEND_DIR, html=True), name="frontend")


@app.get("/", include_in_schema=False)
def root():
    return RedirectResponse(url="/ui/")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app.main:app", host="127.0.0.1", port=8000, reload=True)
