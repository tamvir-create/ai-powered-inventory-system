-- Smart Woven Pants Factory - Shared Knowledge Base
-- Requires pgvector extension. The master setup script creates it.
-- Embedding model and vector dimensions are intentionally not fixed yet.
-- `embedding vector` accepts vectors, but vector indexes should be created only
-- after choosing an embedding model and its exact output dimension.
-- Existing databases: run migrations/001_backend_fixes.sql instead.

CREATE TABLE IF NOT EXISTS knowledge_questions (
    question_id        BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    question_text      TEXT NOT NULL,
    language_code      VARCHAR(10) NOT NULL DEFAULT 'en',
    is_active          BOOLEAN NOT NULL DEFAULT TRUE,
    created_by         BIGINT REFERENCES app_users(user_id),
    created_at         TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at         TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS knowledge_sources (
    source_id          BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    source_title       VARCHAR(200) NOT NULL,
    source_type        VARCHAR(30) NOT NULL
                       CHECK (source_type IN ('SOP', 'POLICY', 'MANUAL', 'FAQ', 'OTHER')),
    file_name          VARCHAR(255),
    source_reference   TEXT,
    status             VARCHAR(15) NOT NULL DEFAULT 'DRAFT'
                       CHECK (status IN ('DRAFT', 'APPROVED', 'ARCHIVED')),
    uploaded_by        BIGINT REFERENCES app_users(user_id),
    approved_by        BIGINT REFERENCES app_users(user_id),
    approved_at        TIMESTAMPTZ,
    created_at         TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_kb_sources_approved_fields
        CHECK (status <> 'APPROVED' OR (approved_by IS NOT NULL AND approved_at IS NOT NULL))
);

CREATE TABLE IF NOT EXISTS knowledge_answers (
    answer_id          BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    answer_text        TEXT NOT NULL,
    answer_type        VARCHAR(20) NOT NULL DEFAULT 'SHORT_ANSWER'
                       CHECK (answer_type IN ('SHORT_ANSWER', 'PROCEDURE', 'POLICY', 'EXPLANATION')),
    source_id          BIGINT REFERENCES knowledge_sources(source_id),
    status             VARCHAR(15) NOT NULL DEFAULT 'DRAFT'
                       CHECK (status IN ('DRAFT', 'APPROVED', 'ARCHIVED')),
    approved_by        BIGINT REFERENCES app_users(user_id),
    approved_at        TIMESTAMPTZ,
    created_by         BIGINT REFERENCES app_users(user_id),
    created_at         TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at         TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_kb_answers_approved_fields
        CHECK (status <> 'APPROVED' OR (approved_by IS NOT NULL AND approved_at IS NOT NULL))
);

-- Many-to-many mapping:
-- One question may connect to many answers, and one answer may connect
-- to many questions.
CREATE TABLE IF NOT EXISTS question_answer_mapping (
    question_id        BIGINT NOT NULL REFERENCES knowledge_questions(question_id) ON DELETE CASCADE,
    answer_id          BIGINT NOT NULL REFERENCES knowledge_answers(answer_id) ON DELETE CASCADE,
    relevance_note     TEXT,
    priority           INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (question_id, answer_id)
);

CREATE TABLE IF NOT EXISTS knowledge_chunks (
    chunk_id           BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    source_id          BIGINT NOT NULL REFERENCES knowledge_sources(source_id) ON DELETE CASCADE,
    chunk_number       INTEGER NOT NULL CHECK (chunk_number >= 0),
    chunk_text         TEXT NOT NULL,
    page_number        INTEGER,
    embedding          vector,
    metadata           JSONB NOT NULL DEFAULT '{}'::jsonb,
    is_active          BOOLEAN NOT NULL DEFAULT TRUE,
    created_at         TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (source_id, chunk_number)
);

CREATE INDEX IF NOT EXISTS idx_kb_questions_active
    ON knowledge_questions(is_active);
CREATE UNIQUE INDEX IF NOT EXISTS uq_kb_questions_text_lang
    ON knowledge_questions(question_text, language_code);
CREATE INDEX IF NOT EXISTS idx_kb_answers_status
    ON knowledge_answers(status);
CREATE INDEX IF NOT EXISTS idx_kb_answers_source
    ON knowledge_answers(source_id);
CREATE INDEX IF NOT EXISTS idx_kb_sources_status
    ON knowledge_sources(status);
CREATE INDEX IF NOT EXISTS idx_kb_chunks_source
    ON knowledge_chunks(source_id);

DROP TRIGGER IF EXISTS trg_kb_questions_updated_at ON knowledge_questions;
CREATE TRIGGER trg_kb_questions_updated_at BEFORE UPDATE ON knowledge_questions
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();

DROP TRIGGER IF EXISTS trg_kb_answers_updated_at ON knowledge_answers;
CREATE TRIGGER trg_kb_answers_updated_at BEFORE UPDATE ON knowledge_answers
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();

-- Optional example query for approved FAQ answers:
-- SELECT q.question_text, a.answer_text
-- FROM knowledge_questions q
-- JOIN question_answer_mapping m ON m.question_id = q.question_id
-- JOIN knowledge_answers a ON a.answer_id = m.answer_id
-- WHERE q.is_active = TRUE AND a.status = 'APPROVED';

-- After selecting an embedding model, replace <DIMENSION> with its actual
-- output dimension, then create a matching index. Example only:
-- CREATE INDEX idx_knowledge_chunks_embedding
-- ON knowledge_chunks USING hnsw ((embedding::vector(<DIMENSION>)) vector_cosine_ops);

-- RAG retrieval should use only active chunks from APPROVED sources.
-- Answers used as factory policy must be APPROVED. If no reliable source is
-- retrieved, the AI should say that the approved knowledge base has no answer.
