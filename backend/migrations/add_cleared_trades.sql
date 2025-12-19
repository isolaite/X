-- Migration: Add cleared trades storage
-- Stores trades that users have cleared/hidden from their view

CREATE SCHEMA IF NOT EXISTS user_prefs;

-- Cleared trades (persistent hide for open/closed trades)
CREATE TABLE IF NOT EXISTS user_prefs.cleared_trades (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES trade_control.users(id) ON DELETE CASCADE,
    account_id VARCHAR(50) NOT NULL,
    trade_ticket BIGINT NOT NULL, -- Ticket ID of the cleared trade
    trade_type VARCHAR(20) NOT NULL, -- 'open' or 'closed'
    cleared_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(user_id, account_id, trade_ticket, trade_type)
);

-- Create indexes for performance
CREATE INDEX IF NOT EXISTS idx_cleared_trades_user_account ON user_prefs.cleared_trades(user_id, account_id);
CREATE INDEX IF NOT EXISTS idx_cleared_trades_ticket ON user_prefs.cleared_trades(trade_ticket);
CREATE INDEX IF NOT EXISTS idx_cleared_trades_type ON user_prefs.cleared_trades(trade_type);

