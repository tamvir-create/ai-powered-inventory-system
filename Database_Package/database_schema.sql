-- Smart Woven Pants Factory - Core Inventory Database
-- PostgreSQL 15+ recommended (tested on PostgreSQL 19)
-- Run after connecting to database: smart_woven_pants_inventory
-- This file creates core inventory tables and a current-stock view.
-- Existing databases: run migrations/001_backend_fixes.sql instead.

CREATE TABLE IF NOT EXISTS app_users (
    user_id          BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    full_name        VARCHAR(120) NOT NULL,
    username         VARCHAR(60) NOT NULL UNIQUE,
    email            VARCHAR(160) UNIQUE,
    password_hash    TEXT NOT NULL,
    role             VARCHAR(30) NOT NULL
                     CHECK (role IN ('ADMIN', 'INVENTORY_MANAGER', 'INVENTORY_OFFICER')),
    is_active        BOOLEAN NOT NULL DEFAULT TRUE,
    created_at       TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at       TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS inventory_items (
    item_id              BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    item_code            VARCHAR(40) NOT NULL UNIQUE,
    item_name            VARCHAR(120) NOT NULL,
    category             VARCHAR(30) NOT NULL
                         CHECK (category IN ('WOVEN_FABRIC', 'SEWING_THREAD', 'BUTTON', 'ZIPPER')),
    unit                 VARCHAR(20) NOT NULL,
    minimum_stock        NUMERIC(14,3) NOT NULL DEFAULT 0 CHECK (minimum_stock >= 0),
    colour               VARCHAR(60),
    description          TEXT,
    is_active            BOOLEAN NOT NULL DEFAULT TRUE,
    created_at           TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at           TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Each transaction row represents one item movement.
-- Quantity is always positive. Movement type determines whether it adds to or
-- subtracts from usable/damaged stock. Only APPROVED rows affect stock totals.
CREATE TABLE IF NOT EXISTS stock_transactions (
    transaction_id      BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    transaction_ref     VARCHAR(50) NOT NULL UNIQUE,
    item_id             BIGINT NOT NULL REFERENCES inventory_items(item_id),
    transaction_type   VARCHAR(20) NOT NULL
                        CHECK (transaction_type IN (
                            'OPENING', 'RECEIPT', 'ISSUE', 'RETURN', 'ADJUSTMENT_IN', 'ADJUSTMENT_OUT'
                        )),
    stock_condition     VARCHAR(15) NOT NULL DEFAULT 'USABLE'
                        CHECK (stock_condition IN ('USABLE', 'DAMAGED')),
    quantity            NUMERIC(14,3) NOT NULL CHECK (quantity > 0),
    lot_number          VARCHAR(80),
    reference_note      VARCHAR(160),
    transaction_date    TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    status              VARCHAR(15) NOT NULL DEFAULT 'PENDING'
                        CHECK (status IN ('PENDING', 'APPROVED', 'REJECTED', 'CANCELLED')),
    created_by          BIGINT NOT NULL REFERENCES app_users(user_id),
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS transaction_approvals (
    approval_id         BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    transaction_id      BIGINT NOT NULL UNIQUE
                        REFERENCES stock_transactions(transaction_id),
    decision            VARCHAR(10) NOT NULL
                        CHECK (decision IN ('APPROVED', 'REJECTED')),
    decided_by          BIGINT NOT NULL REFERENCES app_users(user_id),
    decision_note       TEXT,
    decided_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS physical_stock_counts (
    count_id             BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    item_id              BIGINT NOT NULL REFERENCES inventory_items(item_id),
    counted_quantity     NUMERIC(14,3) NOT NULL CHECK (counted_quantity >= 0),
    system_quantity      NUMERIC(14,3) CHECK (system_quantity >= 0),
    counted_condition    VARCHAR(15) NOT NULL DEFAULT 'USABLE'
                         CHECK (counted_condition IN ('USABLE', 'DAMAGED')),
    count_date           TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    counted_by           BIGINT NOT NULL REFERENCES app_users(user_id),
    notes                TEXT,
    review_status        VARCHAR(15) NOT NULL DEFAULT 'PENDING'
                         CHECK (review_status IN ('PENDING', 'REVIEWED', 'REJECTED')),
    reviewed_by          BIGINT REFERENCES app_users(user_id),
    reviewed_at          TIMESTAMPTZ,
    adjustment_transaction_id BIGINT REFERENCES stock_transactions(transaction_id)
);

-- Automatically touch updated_at on row update.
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

CREATE INDEX IF NOT EXISTS idx_items_category ON inventory_items(category);
CREATE INDEX IF NOT EXISTS idx_transactions_item_date
    ON stock_transactions(item_id, transaction_date DESC);
CREATE INDEX IF NOT EXISTS idx_transactions_status
    ON stock_transactions(status);
CREATE INDEX IF NOT EXISTS idx_transactions_type_date
    ON stock_transactions(transaction_type, transaction_date DESC);
CREATE INDEX IF NOT EXISTS idx_transactions_approved_item
    ON stock_transactions(item_id) WHERE status = 'APPROVED';
CREATE INDEX IF NOT EXISTS idx_approvals_decided_by
    ON transaction_approvals(decided_by);
CREATE INDEX IF NOT EXISTS idx_counts_item_date
    ON physical_stock_counts(item_id, count_date DESC);
CREATE INDEX IF NOT EXISTS idx_counts_review_status
    ON physical_stock_counts(review_status);

-- Stock movement sign convention:
-- OPENING, RECEIPT, RETURN, ADJUSTMENT_IN add stock.
-- ISSUE, ADJUSTMENT_OUT subtract stock.
-- Damaged quantities are tracked separately from usable quantities.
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

-- Helpful low-stock view. Damaged stock is not included in usable stock.
-- Only active items, and "low" means strictly below the minimum level.
CREATE OR REPLACE VIEW v_low_stock_items AS
SELECT *
FROM v_current_stock
WHERE is_active = TRUE
  AND usable_stock < minimum_stock;

-- IMPORTANT APPLICATION RULES:
-- 1. Store officers create PENDING transactions.
-- 2. Only an INVENTORY_MANAGER can approve/reject them.
-- 3. The backend updates stock_transactions.status and inserts the
--    matching transaction_approvals row in one database transaction,
--    with the item row locked to prevent negative stock.
-- 4. Do not allow an ISSUE to make usable_stock negative.
-- 5. Never hard-delete approved transactions; use a reversal/adjustment entry.
-- 6. Enforce role permissions in the FastAPI backend, not only in the UI.
