-- Migration: Add table to store pending TP/SL modifications
-- This ensures TP/SL values persist across display mode changes, page refreshes, and server restarts

CREATE TABLE IF NOT EXISTS trade_control.pending_sl_tp_modifications (
    id BIGSERIAL PRIMARY KEY,
    account_id VARCHAR(50) NOT NULL REFERENCES trade_control.accounts(id) ON DELETE CASCADE,
    ticket BIGINT NOT NULL,                            -- Position ticket number
    sl NUMERIC,                                        -- Pending Stop Loss price (NULL to remove)
    tp NUMERIC,                                        -- Pending Take Profit price (NULL to remove)
    status VARCHAR(20) DEFAULT 'pending',              -- 'pending', 'applied', 'failed'
    scheduled_at TIMESTAMPTZ DEFAULT now(),           -- When the modification was scheduled
    applied_at TIMESTAMPTZ,                           -- When the modification was successfully applied
    error_message TEXT,                                -- Error message if application failed
    created_at TIMESTAMPTZ DEFAULT now(),
    updated_at TIMESTAMPTZ DEFAULT now(),
    
    -- Ensure one pending modification per ticket
    UNIQUE (account_id, ticket)
);

-- Index for quick lookups
CREATE INDEX IF NOT EXISTS idx_pending_sl_tp_account_ticket 
    ON trade_control.pending_sl_tp_modifications(account_id, ticket);

CREATE INDEX IF NOT EXISTS idx_pending_sl_tp_status 
    ON trade_control.pending_sl_tp_modifications(account_id, status) 
    WHERE status = 'pending';

-- Add comment
COMMENT ON TABLE trade_control.pending_sl_tp_modifications IS 
    'Stores pending TP/SL modifications that will be applied when market opens or trading resumes. Values persist across display mode changes and server restarts.';

