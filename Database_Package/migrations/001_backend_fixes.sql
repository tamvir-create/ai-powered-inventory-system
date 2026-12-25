-- Migration 001 - Backend review fixes for an already-created database.
-- Safe to run more than once. Run against database: smart_woven_pants_inventory
--   psql -U postgres -d smart_woven_pants_inventory -f migrations/001_backend_fixes.sql

-- ---------- Core inventory fixes ----------

-- Snapshot of system stock when the physical count is recorded, and a link to
-- the adjustment transaction created from the count (traceability).
ALTER TABLE physical_stock_counts
    ADD COLUMN IF NOT EXISTS system_quantity NUMERIC(14,3) CHECK (system_quantity >= 0);
ALTER TABLE physical_stock_counts
    ADD COLUMN IF NOT EXISTS adjustment_transaction_id BIGINT
        REFERENCES stock_transactions(transaction_id);

-- Auto-update updated_at.
CREATE OR REPLACE FUNCTION set_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_app_users_updated_at ON app_users;
CREATE TRIGGER trg_app_users_updated_at BEFORE UPDATE ON app_users
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();

DROP TRIGGER IF EXISTS trg_inventory_items_updated_at ON inventory_items;
CREATE TRIGGER trg_inventory_items_updated_at BEFORE UPDATE ON inventory_items
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();

DROP TRIGGER IF EXISTS trg_stock_transactions_updated_at ON stock_transactions;
CREATE TRIGGER trg_stock_transactions_updated_at BEFORE UPDATE ON stock_transactions
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();

-- Extra indexes.
CREATE INDEX IF NOT EXISTS idx_transactions_approved_item
    ON stock_transactions(item_id) WHERE status = 'APPROVED';
CREATE INDEX IF NOT EXISTS idx_approvals_decided_by
    ON transaction_approvals(decided_by);
CREATE INDEX IF NOT EXISTS idx_counts_review_status
    ON physical_stock_counts(review_status);

-- Current-stock view: append is_active (new column goes at the end).
CREATE OR REPLACE VIEW v_current_stock AS
SELECT
    i.item_id,
    i.item_code,
    i.item_name,
    i.category,
    i.unit,
    i.minimum_stock,
    COALESCE(SUM(
        CASE WHEN t.status = 'APPROVED' AND t.stock_condition = 'USABLE' THEN
            CASE
                WHEN t.transaction_type IN ('OPENING', 'RECEIPT', 'RETURN', 'ADJUSTMENT_IN')
                    THEN t.quantity
                WHEN t.transaction_type IN ('ISSUE', 'ADJUSTMENT_OUT')
                    THEN -t.quantity
                ELSE 0
            END
        ELSE 0 END
    ), 0) AS usable_stock,
    COALESCE(SUM(
        CASE WHEN t.status = 'APPROVED' AND t.stock_condition = 'DAMAGED' THEN
            CASE
                WHEN t.transaction_type IN ('OPENING', 'RECEIPT', 'RETURN', 'ADJUSTMENT_IN')
                    THEN t.quantity
                WHEN t.transaction_type IN ('ISSUE', 'ADJUSTMENT_OUT')
                    THEN -t.quantity
                ELSE 0
            END
        ELSE 0 END
    ), 0) AS damaged_stock,
    i.is_active
FROM inventory_items i
LEFT JOIN stock_transactions t ON t.item_id = i.item_id
GROUP BY i.item_id, i.item_code, i.item_name, i.category, i.unit,
         i.minimum_stock, i.is_active;

-- Low stock: active items only, strictly below minimum.
CREATE OR REPLACE VIEW v_low_stock_items AS
SELECT *
FROM v_current_stock
WHERE is_active = TRUE
  AND usable_stock < minimum_stock;

-- ---------- Knowledge Base fixes ----------

-- Answers: answer_type and source reference (spec section 9.3).
ALTER TABLE knowledge_answers
    ADD COLUMN IF NOT EXISTS answer_type VARCHAR(20) NOT NULL DEFAULT 'SHORT_ANSWER';
ALTER TABLE knowledge_answers
    DROP CONSTRAINT IF EXISTS chk_kb_answers_answer_type;
ALTER TABLE knowledge_answers
    ADD CONSTRAINT chk_kb_answers_answer_type
        CHECK (answer_type IN ('SHORT_ANSWER', 'PROCEDURE', 'POLICY', 'EXPLANATION'));
ALTER TABLE knowledge_answers
    ADD COLUMN IF NOT EXISTS source_id BIGINT REFERENCES knowledge_sources(source_id);

-- Approved rows must carry approver and approval time.
ALTER TABLE knowledge_answers
    DROP CONSTRAINT IF EXISTS chk_kb_answers_approved_fields;
ALTER TABLE knowledge_answers
    ADD CONSTRAINT chk_kb_answers_approved_fields
        CHECK (status <> 'APPROVED' OR (approved_by IS NOT NULL AND approved_at IS NOT NULL));

ALTER TABLE knowledge_sources
    DROP CONSTRAINT IF EXISTS chk_kb_sources_approved_fields;
ALTER TABLE knowledge_sources
    ADD CONSTRAINT chk_kb_sources_approved_fields
        CHECK (status <> 'APPROVED' OR (approved_by IS NOT NULL AND approved_at IS NOT NULL));

-- Mapping priority.
ALTER TABLE question_answer_mapping
    ADD COLUMN IF NOT EXISTS priority INTEGER NOT NULL DEFAULT 0;

ALTER TABLE question_answer_mapping
    DROP CONSTRAINT IF EXISTS chk_kb_mapping_priority;
ALTER TABLE question_answer_mapping
    ADD CONSTRAINT chk_kb_mapping_priority CHECK (priority >= 0);

-- One canonical question per text+language.
CREATE UNIQUE INDEX IF NOT EXISTS uq_kb_questions_text_lang
    ON knowledge_questions(question_text, language_code);
CREATE INDEX IF NOT EXISTS idx_kb_answers_source
    ON knowledge_answers(source_id);

-- Triggers for knowledge updated_at.
DROP TRIGGER IF EXISTS trg_kb_questions_updated_at ON knowledge_questions;
CREATE TRIGGER trg_kb_questions_updated_at BEFORE UPDATE ON knowledge_questions
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();

DROP TRIGGER IF EXISTS trg_kb_answers_updated_at ON knowledge_answers;
CREATE TRIGGER trg_kb_answers_updated_at BEFORE UPDATE ON knowledge_answers
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();
