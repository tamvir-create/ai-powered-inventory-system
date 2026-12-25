# Smart Woven Pants Factory
## AI Inventory Management System — Complete Project Specification

**Document type:** Software Project Specification  
**Purpose:** Academic pilot project and professional portfolio  
**Application:** Browser-based web application  
**Factory scenario:** Small garments factory manufacturing woven pants only  
**Version:** 2.0 — Consolidated Specification with Knowledge Base, Many-to-Many Q&A, pgvector and RAG

---

# 1. Project Overview

Smart Woven Pants Factory is a web-based AI-assisted inventory management system for a small factory that manufactures woven pants only.

The pilot manages four material categories:

1. Woven Fabric
2. Sewing Thread
3. Button
4. Zipper

The application records materials received into the store, materials issued to production, unused materials returned, physical stock counts, stock corrections, and current stock balances.

The system has three user roles—Admin, Inventory Manager, and Inventory Officer—and four AI agents. A shared Inventory Knowledge Base will support the AI features. The Knowledge Base will support multiple questions linked to multiple answers, semantic search through pgvector, and Retrieval-Augmented Generation (RAG).

The Inventory Manager remains the only final human approver for important stock-changing transactions. AI can analyze, retrieve, summarize, and recommend, but it cannot approve transactions or directly change official stock.

# 2. Project Goals

- Maintain accurate records for the four selected materials.
- Record GRN/receipts, material issues, returns, and physical counts.
- Show current usable stock and transaction history.
- Alert users when material stock is low.
- Identify differences between system stock and physical stock.
- Provide four AI agents for monitoring, forecasting, store audit, and inventory intelligence.
- Build a shared Knowledge Base that can answer different phrasings of a question and associate one answer with multiple questions.
- Use pgvector for semantic retrieval and RAG.
- Keep all stock-changing actions under backend validation and the Inventory Manager's final approval.

# 3. Project Scope

## 3.1 Materials Included

| Material | Example | Unit |
|---|---|---|
| Woven Fabric | Main trouser fabric | Meter or yard |
| Sewing Thread | Stitching thread | Cone |
| Button | Pants button | Piece |
| Zipper | Pants zipper | Piece |

The pilot starts with one store/warehouse. Fabric records may include colour and lot number where relevant.

## 3.2 Included Features

- Login and role-based access
- Dashboard with current stock cards
- Inventory records for the four materials
- Receive Material (GRN / stock-in)
- Issue Material to production (stock-out)
- Material Return
- Physical Stock Count
- Stock discrepancy and correction request
- Low-stock alerts
- Transaction history
- Four AI agents
- Shared Inventory Knowledge Base
- Many-to-Many Question–Answer mapping
- Embedding generation and pgvector semantic search
- RAG-based answers using retrieved knowledge
- Inventory Manager approval and decision history

## 3.3 Excluded from This Pilot

- Finished-goods inventory
- Production planning
- Full procurement or purchase-order automation
- Supplier payment and accounting
- HR and payroll
- Multiple factories or warehouses
- Barcode hardware integration
- Separate mobile application
- Complex enterprise analytics

These may be considered after the pilot is stable.

# 4. User Roles and Responsibilities

## Admin
- Creates and manages user accounts.
- Assigns roles and basic system settings.
- Views system activity.
- Does not act as a second stock approver.

## Inventory Manager
- Reviews stock and transaction activity.
- Reviews alerts and AI recommendations.
- Approves or rejects important stock-changing transactions.
- Reviews physical stock differences.
- Is the only final approval authority.

## Inventory Officer
- Records material receipts.
- Records material issues to production.
- Records unused material returns.
- Enters physical stock-count results.
- Submits transactions or correction requests for approval.

Permissions must be enforced by the FastAPI backend, not only by hiding frontend buttons.

# 5. Application Pages — Five Pages

1. **Login:** username/email, password, login/logout, role-based access.
2. **Dashboard:** stock cards for fabric/thread/button/zipper, low-stock alerts, recent movements, pending approvals, and a short AI summary.
3. **Inventory:** view/add/edit the four materials, search, quantity, unit, minimum stock level, and fabric lot/colour details.
4. **Store Transactions:** receive material, issue material, return material, physical count, and stock correction request.
5. **AI & Approval Center:** four agents' findings, Knowledge Base answers, alerts, forecasts, recommendations, pending approvals, and decision history.

A separate Reports page is not required for the pilot. Basic summaries can appear on the Dashboard and Inventory pages.

# 6. Four AI Agents

These are four specialized Python-based assistants within one web application, not four separate applications.

## Agent 1 — Inventory Monitoring Agent
- Monitors fabric, thread, button, and zipper balances.
- Identifies items below their minimum stock level.
- Flags unusually low or high stock.
- Produces alerts for the Inventory Manager and Inventory Officer.

## Agent 2 — Stock Forecasting Agent
- Reviews historical material issue records.
- Estimates future material requirements.
- Predicts possible shortages.
- Explains which historical data was used.
- Clearly reports uncertainty when there is insufficient history.

For the pilot, begin with understandable Python forecasting logic. Advanced machine learning is not required initially.

## Agent 3 — Smart Store Operations & Audit Agent
- Checks receiving, issue, and return records.
- Compares System Stock with Physical Stock.
- Flags quantity discrepancies.
- Helps identify damaged material when damage information is recorded.
- Suggests FIFO (older lot first) when fabric lot dates are available.

The Inventory Officer still physically receives, issues, and counts materials. The agent checks records and prepares recommendations.

## Agent 4 — Inventory Intelligence Agent
- Prepares short inventory summaries.
- Highlights frequently used or slow-moving materials.
- Summarizes received and issued quantities.
- Provides simple management insights based on available inventory data.

# 7. Software Engineering Technologies and Tools

These technologies build the web application, enforce business rules, store official records, and support testing.

| Area | Technology / Tool | Purpose |
|---|---|---|
| Programming language | Python | Backend logic, validation, stock calculations, and agent orchestration |
| Backend framework | FastAPI | API endpoints, request validation, and backend role enforcement |
| Frontend structure | HTML | Defines the five browser pages |
| Frontend styling | CSS | Page layout and visual design |
| Frontend interaction | JavaScript | Browser interactions and calls to FastAPI |
| Relational database | PostgreSQL | Official users, materials, transactions, approvals, and Knowledge Base records |
| Vector extension | pgvector | Stores embeddings and performs similarity search inside PostgreSQL |
| Database administration | pgAdmin | Creates and manages PostgreSQL databases and inspects records |
| IDE | PyCharm | Code editing, running, and debugging |
| Automated testing | pytest | Tests stock calculations, validations, permissions, and approvals |
| API documentation/testing | FastAPI Swagger UI / OpenAPI | Inspects and tests API endpoints |
| Python environment | venv and pip | Isolates and installs Python dependencies |
| Configuration | Environment variables / `.env` | Keeps credentials and secret settings outside source code |
| Version control | Git (recommended) | Tracks source-code changes |

## Software Engineering Workflow

Browser (HTML/CSS/JavaScript) sends requests to FastAPI. FastAPI validates input and permissions, calls Python service functions, and reads/writes PostgreSQL. Python business logic calculates stock and applies transaction rules. pytest checks that the important rules work correctly.

**Source-of-truth rule:** Python business logic and PostgreSQL relational records are authoritative for inventory. AI-generated text and vector search results are not authoritative stock records.

# 8. AI Technologies and Tools

| AI Area | Technology / Tool | Purpose |
|---|---|---|
| Local AI runtime | Ollama | Runs the language model locally and exposes an API |
| Language Model | `qwen3:0.6b` | Generates explanations, summaries, recommendations, and contextual answers |
| Embedding model | To be selected and tested | Converts questions and knowledge text into numerical vectors |
| Vector search | pgvector | Stores/searches embeddings using vector similarity |
| Retrieval pattern | RAG (Retrieval-Augmented Generation) | Retrieves relevant approved knowledge and provides it as context to the LLM |
| Agent implementation | Four Python agent modules | Runs monitoring, forecasting, audit, and intelligence tasks |
| Prompt design | Task-specific prompts | Gives each agent instructions, context, output format, and limits |
| Forecasting | Python baseline forecasting logic | Estimates material usage from historical issue records |

## 8.1 Responsibilities of the AI Components

- **Ollama:** local runtime that serves the selected language model.
- **Qwen3:0.6B:** language model used for explanations, summaries, and answers from supplied context. It is a small model and may make mistakes.
- **Embedding Model:** a separate model selected for converting text into vectors. Its vector dimension must match the pgvector column. The embedding model has not yet been selected.
- **pgvector:** PostgreSQL extension for storing and searching vectors. It is not a separate database server.
- **RAG:** retrieves relevant Knowledge Base entries and supplies them to the language model so answers can be grounded in approved information.
- **Four AI Agents:** Python modules gather application data and apply task-specific rules. The language model may explain or summarize their findings.

## 8.2 PostgreSQL and pgvector — Different Responsibilities

**PostgreSQL relational tables** store users, materials, stock transactions, approvals, questions, answers, and Knowledge Base source records.

**pgvector** stores vector embeddings and searches semantically similar text.

pgvector does not replace relational tables and does not calculate stock. A separate vector database server is not required for this pilot.

# 9. Shared Inventory Knowledge Base

## 9.1 Purpose

The Inventory Knowledge Base is a shared source of approved inventory-related knowledge that the four AI agents and the user-facing AI assistant can retrieve.

It may contain:
- Factory inventory procedures
- GRN and material receiving instructions
- Material issue and return rules
- Stock correction and approval rules
- FIFO guidance
- Material handling and damaged-material procedures
- Frequently asked inventory questions and approved answers
- Project-specific operating instructions

Only relevant, reviewed, and approved information should be treated as trusted Knowledge Base content. The system should store the source and approval status of each knowledge entry.

## 9.2 Many-to-Many Question–Answer Relationship

The Knowledge Base must support both of these requirements:

1. **One question can have multiple answers.**
2. **One answer can be linked to multiple questions.**

This is a Many-to-Many database relationship.

### Example

| Question | Linked answer(s) |
|---|---|
| How much fabric is available? | The current usable fabric balance is shown on the Inventory Dashboard. |
| Where can I check fabric quantity? | The current usable fabric balance is shown on the Inventory Dashboard. |
| How do I check available stock? | The current usable fabric balance is shown on the Inventory Dashboard. |
| What should I do if physical stock differs? | Record a physical count and submit a stock correction request for Inventory Manager approval. |
| How do I correct a stock mismatch? | Record a physical count and submit a stock correction request for Inventory Manager approval. |

In this example, several differently worded questions can point to the same approved answer. A question can also link to more than one answer—for example, a short answer and a detailed procedure.

The mapping table makes these relationships possible without duplicating the same answer for every question.

## 9.3 Recommended Knowledge Base Database Tables

### Table 1 — `knowledge_questions`

Stores canonical questions and alternative phrasings.

| Field | Purpose |
|---|---|
| `question_id` | Primary key |
| `question_text` | Main/canonical question |
| `language` | Language, such as Bengali or English |
| `created_at` | Creation timestamp |
| `is_active` | Whether the question is active |

Alternative phrasings may be stored as separate question records or in a related aliases table in a later iteration.

### Table 2 — `knowledge_answers`

Stores reusable approved answers.

| Field | Purpose |
|---|---|
| `answer_id` | Primary key |
| `answer_text` | Answer content |
| `answer_type` | Short answer, procedure, policy, or explanation |
| `source_id` | Reference to the source document or policy, where applicable |
| `approval_status` | Draft, pending, approved, or rejected |
| `created_at` | Creation timestamp |
| `updated_at` | Last update timestamp |

### Table 3 — `question_answer_mapping`

Connects questions and answers and implements the Many-to-Many relationship.

| Field | Purpose |
|---|---|
| `question_id` | Foreign key to `knowledge_questions` |
| `answer_id` | Foreign key to `knowledge_answers` |
| `relationship_note` | Optional note about the relationship |
| `priority` | Optional ranking for answer selection |

Use a composite primary key on (`question_id`, `answer_id`) to prevent duplicate mappings.

### Additional Tables for RAG

#### Table 4 — `knowledge_sources`
Stores source-document metadata, such as document name, type, version, owner, and approval status.

#### Table 5 — `knowledge_chunks`
Stores smaller searchable sections extracted from approved source documents.

| Field | Purpose |
|---|---|
| `chunk_id` | Primary key |
| `source_id` | Foreign key to `knowledge_sources` |
| `chunk_text` | Text section used for retrieval |
| `embedding` | pgvector vector column |
| `metadata` | Optional JSON metadata, such as page or section |
| `created_at` | Creation timestamp |

The vector column dimension must match the selected embedding model. Do not choose an arbitrary dimension before selecting and testing the model.

The Q&A mapping and document-chunk retrieval complement each other: direct question/answer relationships support known FAQs, while semantic retrieval can find relevant sections in longer procedures and documents.

## 9.4 Knowledge Base Content Governance

- New or edited answers should be reviewed before being marked approved.
- RAG should prioritize approved and active content.
- Store source references so users can see where an answer came from.
- Keep version information for policies and procedures.
- When a source is updated, reprocess its affected chunks and embeddings.
- Do not treat a model-generated answer as an approved Knowledge Base entry automatically.
- If no reliable answer is retrieved, the assistant should say that it cannot find a sufficiently supported answer rather than inventing a policy.

# 10. RAG and Knowledge Retrieval Workflow

The RAG workflow will operate as follows:

1. User asks a question in Bengali or English.
2. The application normalizes the question and creates an embedding using the selected embedding model.
3. pgvector searches for semantically similar approved question/answer records and relevant document chunks.
4. The application retrieves the matching answer(s), source references, and relevant context.
5. The retrieval layer ranks and filters results, including approval status and relevance.
6. The application sends the user's question and retrieved context to Qwen3:0.6B through Ollama.
7. The LLM generates a concise answer grounded in the retrieved context.
8. The application displays the answer and, where available, its source/reference.
9. If retrieval confidence or relevance is insufficient, the assistant indicates that it does not have a reliable answer.

The direct Many-to-Many Q&A mapping is useful for known FAQs. pgvector semantic retrieval helps match different phrasings and find relevant document passages. RAG combines retrieved context with the language model to generate a readable answer.

**Important:** A vector similarity result is a candidate match, not proof that the answer is correct. Approval status, source, relevance thresholds, and answer validation must be checked by application logic.

# 11. How the Four Agents Use the Knowledge Base

All four agents can access the shared Knowledge Base through a common retrieval service, but each agent should retrieve only information relevant to its task.

| Agent | Example Knowledge Base use |
|---|---|
| Inventory Monitoring Agent | Retrieves approved minimum-stock and alert-handling rules |
| Stock Forecasting Agent | Retrieves material usage guidance and forecasting assumptions |
| Smart Store Operations & Audit Agent | Retrieves GRN, issue, return, physical-count, FIFO, and correction procedures |
| Inventory Intelligence Agent | Retrieves definitions and approved interpretation rules for inventory summaries |

The agents also use live application data from PostgreSQL. The Knowledge Base provides procedures and explanatory context; it does not replace live stock records.

# 12. System Architecture

```text
Users
  |
  v
Browser: HTML + CSS + JavaScript
  |
  v
FastAPI Backend (Python)
  |
  +---- Authentication and role permissions
  |
  +---- Inventory Services
  |       validation, stock calculations, transaction rules
  |
  +---- PostgreSQL
  |       users, items, transactions, approvals,
  |       Knowledge Base questions, answers, mappings, sources
  |
  +---- Four AI Agents
  |       |
  |       +---- Live inventory data from PostgreSQL
  |       |
  |       +---- Shared Knowledge Retrieval Service
  |                 |
  |                 +---- Embedding Model
  |                 |
  |                 +---- pgvector semantic search
  |                 |
  |                 +---- Approved Q&A and document chunks
  |       |
  |       +---- Ollama / Qwen3:0.6B
  |                 summaries, explanations, grounded answers
  |
  v
AI & Approval Center
  |
  v
Inventory Manager: Approve / Reject
  |
  v
FastAPI validates and posts approved transaction
  |
  v
PostgreSQL official stock records update
  |
  v
Dashboard refreshes
```

The AI and Knowledge Base path is supplementary. Core inventory transactions must continue working if Ollama, the embedding model, or vector retrieval is unavailable.

# 13. Stock Calculation and Approval Rules

**Closing Stock = Opening Stock + Approved Receipts + Approved Usable Returns − Approved Issues ± Approved Corrections**

- Damaged materials are tracked separately and are not counted as usable stock.
- Inventory Officer enters a transaction.
- FastAPI validates item, quantity, unit, available stock, and user permission.
- Important stock-changing transactions are submitted for approval.
- Inventory Manager approves or rejects.
- Only approved transactions update official stock.
- The system records creator, approver, decision, comments, and timestamps.
- Posted transactions should not be silently deleted; use a correction or reversal process.

AI agents may recommend an action but cannot approve transactions or post stock changes.

# 14. Recommended Project Folder Structure

```text
smart_woven_pants_inventory/
├── app/
│   ├── main.py
│   ├── database/
│   │   ├── connection.py
│   │   └── models.py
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
│   │   ├── monitoring.py
│   │   ├── forecasting.py
│   │   ├── store_audit.py
│   │   ├── intelligence.py
│   │   └── ollama_client.py
│   ├── templates/
│   │   ├── login.html
│   │   ├── dashboard.html
│   │   ├── inventory.html
│   │   ├── transactions.html
│   │   └── ai_approval.html
│   └── static/
│       ├── css/
│       │   └── style.css
│       └── js/
│           └── app.js
├── tests/
│   ├── test_stock.py
│   ├── test_approvals.py
│   ├── test_knowledge.py
│   └── test_retrieval.py
├── requirements.txt
├── .env.example
└── README.md
```

Build the project gradually. The Knowledge Base and RAG modules can be implemented after the core inventory workflow is working.

# 15. Main Database Design Summary

| Table | Purpose |
|---|---|
| `users` | User accounts and roles |
| `items` | Four material definitions |
| `stock_transactions` | Receipts, issues, returns, and corrections |
| `approvals` | Approval status, approver, date, and comments |
| `stock_balances` | Optional derived/current balance table |
| `knowledge_questions` | Canonical questions |
| `knowledge_answers` | Reusable approved answers |
| `question_answer_mapping` | Many-to-Many question/answer relationship |
| `knowledge_sources` | Source document metadata and approval |
| `knowledge_chunks` | Searchable text chunks and pgvector embeddings |

For fabric, transaction records may include lot number and colour. Use consistent units and add unit conversion only if needed.

# 16. Security, Accuracy, and Reliability

- Enforce roles and permissions in FastAPI.
- Hash passwords securely.
- Keep secrets outside source code.
- Validate quantities and prevent issuing more usable stock than available.
- Keep damaged material separate.
- Preserve transaction history and audit information.
- Use HTTPS in deployment and back up the database.
- Filter Knowledge Base retrieval to approved, active content.
- Keep source references for retrieved knowledge.
- Treat retrieved documents and AI text as untrusted input.
- All stock-changing actions must pass backend validation and the required human approval.
- AI cannot approve transactions or bypass permissions.
- Core inventory functions must work when AI services are offline.
- Forecasts and generated answers must communicate uncertainty or missing information.

# 17. Development Roadmap

1. **Environment setup:** Python, PyCharm, virtual environment, FastAPI, PostgreSQL, and pgAdmin.
2. **Core database:** create users, items, transactions, approvals, and insert the four sample materials.
3. **Inventory logic:** implement receive, issue, return, physical count, and stock calculations.
4. **Web application:** build the five pages and connect them to FastAPI.
5. **Roles and approval:** implement permissions and the sole Inventory Manager approval flow.
6. **Basic AI:** install Ollama, test `qwen3:0.6b`, and add the four agents one by one.
7. **Knowledge Base:** create question, answer, and mapping tables; add a small set of reviewed inventory FAQs.
8. **Embedding and pgvector:** choose and test an embedding model; enable pgvector; create vector columns with the correct dimension.
9. **RAG:** implement semantic retrieval, approved-source filtering, answer generation, and source display.
10. **Testing and demo:** test stock calculations, approvals, Many-to-Many Q&A, retrieval quality, AI-offline behaviour, and agent outputs.

Build and verify the core inventory application first. Do not make stock transactions dependent on AI.

# 18. Pilot Demonstration Scenario

Opening stock:

- Fabric: 500 meters
- Thread: 20 cones
- Buttons: 1,000 pieces
- Zippers: 500 pieces

Approved issue to production:

- Fabric: 100 meters
- Thread: 3 cones
- Buttons: 200 pieces
- Zippers: 100 pieces

| Material | Opening Stock | Issued | Remaining Stock |
|---|---:|---:|---:|
| Fabric | 500 m | 100 m | 400 m |
| Thread | 20 cones | 3 cones | 17 cones |
| Buttons | 1,000 pcs | 200 pcs | 800 pcs |
| Zippers | 500 pcs | 100 pcs | 400 pcs |

Demonstrate the four agents using the sample data. Then demonstrate the Knowledge Base:

- Ask the same question in different ways.
- Show that different phrasings can retrieve the same approved answer.
- Show that one question can return more than one relevant answer.
- Show the question-to-answer mapping.
- Show pgvector retrieving relevant knowledge passages.
- Show Qwen3:0.6B generating an answer from retrieved context and displaying its source.

# 19. Success Criteria

The pilot will be considered successful when:

1. Admin, Inventory Manager, and Inventory Officer can log in with correct permissions.
2. The application manages only fabric, thread, buttons, and zippers.
3. Receipt, issue, return, and physical-count workflows work.
4. Only the Inventory Manager is the final approver.
5. Stock balances match approved transaction history.
6. Low-stock alerts and all four agents work as intended.
7. The Knowledge Base stores approved inventory questions and answers.
8. One question can map to multiple answers and one answer can map to multiple questions.
9. pgvector retrieves relevant approved Knowledge Base content.
10. RAG answers are grounded in retrieved content and show source references where available.
11. AI cannot independently approve or change official stock.
12. Core inventory workflows work when Ollama or vector retrieval is offline.
13. The pilot can be clearly explained and demonstrated academically.

# 20. Future Improvements

After the pilot is stable, possible improvements include barcode/QR scanning, more material categories, multiple warehouses, supplier/procurement integration, finished-goods inventory, production-planning integration, a mobile application, more advanced forecasting, and multilingual Knowledge Base management.

# 21. Final Project Technology Summary

## Software Engineering
- Python
- FastAPI
- HTML
- CSS
- JavaScript
- PostgreSQL
- pgvector extension
- pgAdmin
- PyCharm
- pytest
- FastAPI Swagger UI / OpenAPI
- Git (recommended)

## AI and Knowledge Retrieval
- Ollama
- Qwen3:0.6B
- A separately selected embedding model
- pgvector semantic similarity search
- RAG (Retrieval-Augmented Generation)
- Shared Inventory Knowledge Base
- Many-to-Many Question–Answer mapping
- Four Python-based AI agents
- Task-specific prompt design
- Python-based baseline forecasting logic

**Final architecture principle:** PostgreSQL and Python business logic remain responsible for official inventory records and stock calculations. The Knowledge Base stores approved procedures and reusable Q&A. pgvector supports semantic retrieval. RAG supplies relevant context to Qwen3:0.6B through Ollama. The four AI agents provide inventory assistance, while the Inventory Manager remains the only final human approver.
