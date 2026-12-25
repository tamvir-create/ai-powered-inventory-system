# Smart Woven Pants Factory - AI Inventory Management System (Backend)

FastAPI backend for the woven pants factory inventory pilot.

- Web app (HTML/CSS/JS + Bootstrap, lives in `../frontend/`): `http://127.0.0.1:8000/` → `/ui/`
- Swagger UI: `http://127.0.0.1:8000/docs`
- Health check: `http://127.0.0.1:8000/api/health`

## Web app (frontend)

The backend serves the frontend folder `../frontend/` at `/ui/`. No separate server is needed.

Pages: Login, Dashboard, Inventory (filters, add/edit material, lot detail),
Store Transactions (receipt, issue, return, physical count, stock correction, history,
count review), AI & Approval Center (4 agents, pending approvals, Knowledge Base ask,
decision history) and Users (Admin only). Menus and buttons follow the logged-in role;
the backend still enforces every rule.

Demo data (60 transactions, 4 counts, Knowledge Base content). **This deletes existing
transactions, counts and Knowledge Base content first**, then recreates them through the
normal services:

```bash
.venv/Scripts/python.exe -m app.seed_demo
```

## Setup (PyCharm / terminal)

Run all commands from the `backend/` folder. The virtual environment `backend/.venv`
and the database already exist on this machine. If you set up from zero:

```bash
python -m venv .venv
.venv/Scripts/python.exe -m pip install -r requirements.txt
```

1. Copy `.env.example` to `.env` and fill in the values.
2. Apply the SQL migration (once):
   `psql -U postgres -d smart_woven_pants_inventory -f ../Database_Package/migrations/001_backend_fixes.sql`
3. Seed users and the four materials:
   `.venv/Scripts/python.exe -m app.seed`
4. Run the API (working folder = `backend/`):
   - PyCharm: open `backend/app/main.py` and click Run, or
   - terminal: `.venv/Scripts/python.exe -m uvicorn app.main:app --reload`
5. Open `http://127.0.0.1:8000/docs`.

## Seeded users

Usernames and passwords are in `.env` (`SEED_*` variables). Roles:

- `admin` (ADMIN): user management. Cannot approve stock changes.
- `manager` (INVENTORY_MANAGER): the only stock approver and count reviewer.
- `officer` (INVENTORY_OFFICER): submits receipts, issues, returns, counts and correction requests.

## Swagger test flow

1. `POST /auth/login` with a username and password. Copy `access_token`.
   Or click **Authorize** and enter username/password.
2. Manager: `POST /transactions` with `transaction_type = OPENING` for each item.
3. Manager: `POST /approvals/{transaction_id}/decision` with `APPROVED`.
4. Officer: `POST /transactions` with `ISSUE`, then manager approves it.
5. Check stock: `GET /items`, `GET /items/low-stock`, `GET /dashboard/summary`.
6. Officer: `POST /transactions/physical-counts`; manager:
   `POST /approvals/counts/{count_id}/review` with `create_adjustment = true`;
   then approve the new adjustment transaction.
7. Agents: `GET /agents/monitoring`, `/agents/forecast`, `/agents/audit`, `/agents/intelligence`.
8. Knowledge Base: create questions, answers and mappings; approve the answer
   (`POST /knowledge/answers/{id}/approve`); ask with `POST /knowledge/ask`.

## Rules enforced by the backend

- Roles are checked in FastAPI, not only in the UI.
- Only the Inventory Manager can approve or reject stock transactions.
- Only APPROVED transactions change stock (`v_current_stock` view).
- Issue/adjustment-out is blocked if usable stock would go negative. The item row
  is locked during approval, so two approvals cannot oversell the same stock.
- A decided transaction cannot be decided again. Pending ones can be cancelled,
  never deleted.
- Physical counts store a snapshot of system stock and link to the adjustment
  transaction created from them.
- The Knowledge Base serves only APPROVED answers and approved source chunks.
  Editing an approved answer sends it back to DRAFT.
- Ollama is optional (`OLLAMA_ENABLED`). Core inventory works without it.
  pgvector semantic search is prepared in the schema but inactive until an
  embedding model is chosen; `/knowledge/ask` uses keyword matching for now.
- AI agents never write to the database.

## Database files

- `../Database_Package/database_schema.sql`, `knowledge_base.sql`: full schema for a fresh database.
- `../Database_Package/migrations/001_backend_fixes.sql`: idempotent fixes for an existing database
  (columns, constraints, views, indexes, `updated_at` triggers).
