-- User Selected Quotes/Markets
-- Stores which trading pairs each user has selected on the Quotes page

CREATE TABLE IF NOT EXISTS trade_control.user_quotes (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES trade_control.users(id) ON DELETE CASCADE,
    trading_pair TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(user_id, trading_pair)
);

-- Index for fast lookups
CREATE INDEX IF NOT EXISTS idx_user_quotes_user_id ON trade_control.user_quotes(user_id);
CREATE INDEX IF NOT EXISTS idx_user_quotes_pair ON trade_control.user_quotes(trading_pair);

