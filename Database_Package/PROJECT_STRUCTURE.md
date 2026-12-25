# Smart Woven Pants Factory – Project Structure

This is the recommended starter structure for the pilot. It is a design guide;
the folders and source-code files can be created gradually.

```text
smart_woven_pants_inventory/
│
├── app/
│   ├── main.py
│   ├── core/
│   │   ├── config.py
│   │   ├── security.py
│   │   └── permissions.py
│   ├── database/
│   │   ├── connection.py
│   │   ├── base.py
│   │   └── models/
│   ├── schemas/
│   ├── routers/
│   │   ├── auth.py
│   │   ├── inventory.py
│   │   ├── transactions.py
│   │   ├── approvals.py
│   │   ├── dashboard.py
│   │   └── knowledge.py
│   ├── services/
│   │   ├── stock_service.py
│   │   ├── approval_service.py
│   │   ├── knowledge_service.py
│   │   ├── embedding_service.py
│   │   └── retrieval_service.py
│   ├── agents/
│   │   ├── monitoring_agent.py
│   │   ├── forecasting_agent.py
│   │   ├── store_audit_agent.py
│   │   ├── intelligence_agent.py
│   │   └── ollama_client.py
│   ├── templates/
│   └── static/
│
├── sql/
│   ├── postgresql_setup.sql
│   ├── database_schema.sql
│   └── knowledge_base.sql
├── migrations/
├── tests/
├── docs/
│   ├── DATABASE_DESIGN.md
│   ├── AI_PGVECTOR_DESIGN.md
│   └── PROJECT_STRUCTURE.md
├── .env.example
├── .gitignore
├── requirements.txt
└── README.md
```

## Folder responsibilities

- `app/core/`: application settings, password/security utilities, and role permissions.
- `app/database/`: PostgreSQL connection, ORM base, and database models.
- `app/schemas/`: request/response validation models used by FastAPI.
- `app/routers/`: API endpoints grouped by feature.
- `app/services/`: core business rules such as stock calculation and approval.
- `app/agents/`: the four inventory AI agents and Ollama connection.
- `app/templates/`: HTML pages.
- `app/static/`: CSS, JavaScript, and static assets.
- `sql/`: SQL setup and schema scripts.
- `migrations/`: future database schema change history.
- `tests/`: automated tests, especially stock and approval rules.
- `docs/`: project design and technical documentation.

## Build order

1. Create the project folder and Python virtual environment.
2. Install PostgreSQL and pgvector, then run the SQL setup script.
3. Build database connection and user authentication.
4. Build item master and stock transaction APIs.
5. Implement approval workflow and stock calculation.
6. Build the five web pages.
7. Add the shared Knowledge Base and retrieval (RAG).
8. Add the four AI agents and connect Ollama.
9. Test permissions, stock calculations, approval, and AI fallback behaviour.

## Important scope reminders

- One factory and one store only.
- Track woven fabric, sewing thread, button, and zipper only.
- Roles: Admin, Inventory Manager, Inventory Officer.
- The Inventory Manager is the only final approval authority.
- AI recommends and explains; PostgreSQL/Python remain the source of truth.
- The core inventory functions must keep working if Ollama or vector retrieval is offline.
