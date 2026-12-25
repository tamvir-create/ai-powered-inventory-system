# Smart Woven Pants Factory - AI Inventory Management System

Pilot inventory system for a small woven pants factory. It tracks four materials:

- Woven Fabric (Meter)
- Sewing Thread (Cone)
- Button (Piece)
- Zipper (Piece)

Roles:

- `ADMIN`: user management. Cannot approve stock changes.
- `INVENTORY_MANAGER`: the only stock approver and physical-count reviewer.
- `INVENTORY_OFFICER`: submits receipts, issues, returns, counts and correction requests.

AI only advises. Core inventory works when Ollama is offline.

## Folder structure

```text
AI powered inventory system/
├── README.md
├── backend/                  FastAPI backend + web app server
│   ├── app/
│   ├── .env.example
│   ├── requirements.txt
│   └── README.md
├── frontend/                 HTML, CSS, JavaScript, Bootstrap
├── Database_Package/         PostgreSQL schema and migration
├── Design/                   UI design images
└── Smart_Woven_Pants_AI_Inventory_Complete_Project_Specification_v2.md
```

## Prerequisites

- Windows with Git Bash (commands below use Windows paths).
- Python 3.11 or newer.
- PostgreSQL 16 or newer with `psql` on PATH.
- Ollama is optional. This project uses `qwen3:0.6b`.

## Setup from zero

Run these commands in Git Bash from the project root.

### 1. Create the database

```bash
cd "Database_Package"
psql -U postgres -f postgresql_setup.sql
cd ../backend
psql -U postgres -d smart_woven_pants_inventory -f ../Database_Package/migrations/001_backend_fixes.sql
cd ..
```

`postgresql_setup.sql` creates the database, enables pgvector and loads the schema.
Run the migration only once.

### 2. Create the Python virtual environment

```bash
cd backend
python -m venv .venv
.venv/Scripts/python.exe -m pip install -r requirements.txt
```

### 3. Configure environment variables

```bash
cp .env.example .env
```

Open `backend/.env` and set at least these values:

```text
POSTGRES_PASSWORD=your_postgres_password
JWT_SECRET_KEY=replace_with_a_long_random_secret
SEED_ADMIN_PASSWORD=Admin@12345
SEED_MANAGER_PASSWORD=Manager@12345
SEED_OFFICER_PASSWORD=Officer@12345
```

Generate a JWT secret with:

```bash
.venv/Scripts/python.exe -c "import secrets; print(secrets.token_hex(48))"
```

For Ollama (optional), set:

```text
OLLAMA_ENABLED=true
OLLAMA_BASE_URL=http://127.0.0.1:11434
OLLAMA_MODEL=qwen3:0.6b
OLLAMA_TIMEOUT_SECONDS=60
```

Set `OLLAMA_ENABLED=false` if Ollama is not installed. Core inventory still works.

### 4. Seed users and materials

```bash
.venv/Scripts/python.exe -m app.seed
```

This creates the three users and the four materials. Passwords come from `.env`.

### 5. Optional: load demo data

```bash
.venv/Scripts/python.exe -m app.seed_demo
```

Warning: this deletes existing transactions, physical counts and Knowledge Base
content, then recreates demo data through the normal service layer.

Final demo stock:

- Button: 1110 Piece, minimum 200, ok
- Sewing Thread: 4 Cone, minimum 5, LOW
- Woven Fabric: 395 Meter, minimum 100, ok
- Zipper: 600 Piece, minimum 100, ok

Pending demo items:

- one goods receipt waiting for approval
- one stock correction waiting for approval
- one physical count waiting for review

### 6. Run the application

From the `backend/` folder:

```bash
.venv/Scripts/python.exe -m uvicorn app.main:app --reload
```

Or open `backend/app/main.py` in PyCharm and click Run.

Open these URLs:

- Web app: `http://127.0.0.1:8000/` (redirects to `/ui/`)
- Swagger UI: `http://127.0.0.1:8000/docs`
- Health check: `http://127.0.0.1:8000/api/health`

Demo logins, if you use the passwords above:

- `admin` / `Admin@12345`
- `manager` / `Manager@12345`
- `officer` / `Officer@12345`

## Ollama setup

1. Install Ollama from `https://ollama.com`.
2. Pull the model:

```bash
ollama pull qwen3:0.6b
```

3. Start Ollama if it is not already running.
4. Set `OLLAMA_ENABLED=true` in `backend/.env`.
5. Restart the backend.

The first AI call on a CPU can take about 10 to 30 seconds. The UI shows a loading
state. If Ollama is offline, the Knowledge Base returns the approved stored answer
and agents return rule-based summaries.

## Main pages

- Login
- Dashboard
- Inventory (filters, add/edit material, lot detail)
- Store Transactions (receipt, issue, return, physical count, stock correction, history, count review)
- AI & Approval Center (four agents, pending approvals, Knowledge Base ask, decision history)
- Users (Admin only)

Menus and buttons follow the logged-in role. The backend still enforces every rule.

## Troubleshooting

- Run the backend from the `backend/` folder. `app.main` expects that working directory.
- `JWT_SECRET_KEY is missing`: copy `.env.example` to `.env` and set the key.
- Database connection errors: check `POSTGRES_*` values and that PostgreSQL is running.
- `relation does not exist`: run `postgresql_setup.sql`, then the migration.
- Users or items missing: run `python -m app.seed`.
- Slow AI calls: increase `OLLAMA_TIMEOUT_SECONDS` or use a smaller/faster model.
- Port 8000 in use: stop the old process or run uvicorn on another port.

## Notes

- `.env` is intentionally not included in the zip. It contains secrets.
- The virtual environment `.venv` is intentionally not included.
- AI agents never write to the database. They only read and advise.
- Only approved transactions change stock.
- Editing an approved Knowledge Base answer sends it back to draft.

## Demo

[![Watch the AI Inventory System demo](Design/YouTube_Thumbnail.jpg)](https://www.youtube.com/watch?v=J2t2w-1D2vs&list=PLZWJpJRnAeYk)
