-- =================================================================
-- Manipulai Database Schema
-- =================================================================
-- This schema creates two separate schemas within the manipulai database:
-- 1. trade_control: UI state, user preferences, account management
-- 2. bot: Trading logic, decisions, performance metrics
-- =================================================================

-- =================================================================
-- Step 1: Create Schemas
-- =================================================================
CREATE SCHEMA IF NOT EXISTS trade_control;
CREATE SCHEMA IF NOT EXISTS bot;

-- =================================================================
-- Step 2: Trade Control Schema (UI & Account Management)
-- =================================================================

-- Table: accounts
-- Stores broker account information and connection details
CREATE TABLE trade_control.accounts (
    id VARCHAR(50) PRIMARY KEY,                    -- Account identifier (e.g., "PRINCESS_52635956")
    name VARCHAR(255),                             -- Display name
    broker_type VARCHAR(20) NOT NULL,              -- 'ctrader' or 'mt5'
    
    -- cTrader credentials
    ctrader_account_id VARCHAR(50),
    ctrader_password VARCHAR(255),
    ctrader_server VARCHAR(255),
    ctrader_client_id VARCHAR(255),
    ctrader_client_secret VARCHAR(255),
    ctrader_access_token TEXT,
    ctrader_refresh_token TEXT,
    ctrader_token_expires_at TIMESTAMPTZ,
    ctrader_oauth_code TEXT,
    ctrader_oauth_redirect_uri TEXT,
    
    -- MT5 credentials (for migration/backup)
    mt5_login VARCHAR(50),
    mt5_password VARCHAR(255),
    mt5_server VARCHAR(255),
    mt5_path TEXT,
    
    -- Account status
    trading_enabled BOOLEAN DEFAULT false,
    manual_pause BOOLEAN DEFAULT false,
    last_connected_at TIMESTAMPTZ,
    last_balance NUMERIC,
    last_equity NUMERIC,
    
    -- Metadata
    created_at TIMESTAMPTZ DEFAULT now(),
    updated_at TIMESTAMPTZ DEFAULT now()
);

-- Table: ui_state
-- Stores UI preferences and state per user/session
CREATE TABLE trade_control.ui_state (
    id BIGSERIAL PRIMARY KEY,
    account_id VARCHAR(50) REFERENCES trade_control.accounts(id) ON DELETE CASCADE,
    user_id VARCHAR(50) DEFAULT 'default',         -- For multi-user support in future
    
    -- UI preferences
    theme VARCHAR(20) DEFAULT 'dark',
    layout_config JSONB,                           -- Saved panel layouts, window positions
    chart_settings JSONB,                          -- Chart preferences, indicators
    
    -- View state
    active_tab VARCHAR(20) DEFAULT 'Trade',
    selected_symbol VARCHAR(20) DEFAULT 'XAUUSD',
    selected_timeframe VARCHAR(10) DEFAULT 'M5',
    
    -- Last updated
    updated_at TIMESTAMPTZ DEFAULT now(),
    
    UNIQUE (account_id, user_id)
);

-- Table: user_messages
-- Stores user-created messages/notes
CREATE TABLE trade_control.user_messages (
    id BIGSERIAL PRIMARY KEY,
    account_id VARCHAR(50) REFERENCES trade_control.accounts(id) ON DELETE CASCADE,
    message TEXT NOT NULL,
    message_type VARCHAR(20) DEFAULT 'note',       -- 'note', 'alert', 'warning'
    created_at TIMESTAMPTZ DEFAULT now(),
    viewed_at TIMESTAMPTZ                          -- Timestamp when user viewed this message (NULL = not viewed)
);

-- Table: bot_messages
-- Stores bot-generated messages for UI display
CREATE TABLE trade_control.bot_messages (
    id BIGSERIAL PRIMARY KEY,
    account_id VARCHAR(50) REFERENCES trade_control.accounts(id) ON DELETE CASCADE,
    message TEXT NOT NULL,
    message_type VARCHAR(20) DEFAULT 'info',       -- 'info', 'warning', 'error', 'success'
    level VARCHAR(10) DEFAULT 'INFO',              -- 'DEBUG', 'INFO', 'WARNING', 'ERROR'
    created_at TIMESTAMPTZ DEFAULT now()
);

-- Table: pending_sl_tp_modifications
-- Stores pending TP/SL modifications that persist across display mode changes and server restarts
CREATE TABLE trade_control.pending_sl_tp_modifications (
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

CREATE INDEX idx_pending_sl_tp_account_ticket 
    ON trade_control.pending_sl_tp_modifications(account_id, ticket);

CREATE INDEX idx_pending_sl_tp_status 
    ON trade_control.pending_sl_tp_modifications(account_id, status) 
    WHERE status = 'pending';

COMMENT ON TABLE trade_control.pending_sl_tp_modifications IS 
    'Stores pending TP/SL modifications that will be applied when market opens or trading resumes. Values persist across display mode changes and server restarts.';

-- Table: users
-- Stores user accounts for API authentication
CREATE TABLE trade_control.users (
    id BIGSERIAL PRIMARY KEY,
    username VARCHAR(50) UNIQUE NOT NULL,
    password_hash VARCHAR(255) NOT NULL,           -- bcrypt hash
    email VARCHAR(255),
    is_active BOOLEAN DEFAULT true,
    is_admin BOOLEAN DEFAULT false,
    created_at TIMESTAMPTZ DEFAULT now(),
    updated_at TIMESTAMPTZ DEFAULT now()
);

-- Table: api_sessions
-- Stores API authentication sessions
CREATE TABLE trade_control.api_sessions (
    id BIGSERIAL PRIMARY KEY,
    session_token VARCHAR(255) UNIQUE NOT NULL,
    user_id BIGINT REFERENCES trade_control.users(id) ON DELETE CASCADE,
    expires_at TIMESTAMPTZ NOT NULL,
    created_at TIMESTAMPTZ DEFAULT now()
);

-- =================================================================
-- Step 3: Bot Schema (Trading Logic & Performance)
-- =================================================================

-- Table: trades
-- Logs every trade from open to close (similar to PRINCESS_LIVE)
CREATE TABLE bot.trades (
    id BIGSERIAL PRIMARY KEY,
    account_id VARCHAR(50) NOT NULL,                -- Links to trade_control.accounts
    strategy_id VARCHAR(50) NOT NULL,               -- Bot strategy identifier
    deal_ticket BIGINT NOT NULL,                   -- Broker ticket ID
    magic_number INTEGER,
    symbol VARCHAR(20) NOT NULL,
    trade_type VARCHAR(10) NOT NULL,                -- 'BUY' or 'SELL'
    
    -- Open conditions
    open_time TIMESTAMPTZ NOT NULL,
    open_price NUMERIC NOT NULL,
    volume NUMERIC NOT NULL,
    initial_sl NUMERIC,
    initial_tp NUMERIC,
    initial_sl_pips NUMERIC,
    account_balance_at_open NUMERIC,
    risk_currency NUMERIC,
    
    -- Close conditions
    close_time TIMESTAMPTZ,
    close_price NUMERIC,
    profit NUMERIC,
    commission NUMERIC,
    swap NUMERIC,
    close_reason TEXT,                              -- 'SL', 'TP', 'Manual', 'Trend Flip'
    
    -- Performance metrics
    max_profit NUMERIC,
    max_loss NUMERIC,
    
    -- Market context
    market_regime VARCHAR(20),                     -- 'BULLISH', 'BEARISH', 'RANGING'
    rsi_value NUMERIC,
    adx_value NUMERIC,
    momentum_10m NUMERIC,
    
    -- Metadata
    created_at TIMESTAMPTZ DEFAULT now(),
    updated_at TIMESTAMPTZ DEFAULT now(),
    
    UNIQUE (account_id, deal_ticket)
);

-- Table: bot_config
-- Bot configuration and control panel (similar to PRINCESS_LIVE)
CREATE TABLE bot.bot_config (
    id BIGSERIAL PRIMARY KEY,
    account_id VARCHAR(50) NOT NULL,                -- Links to trade_control.accounts
    strategy_id VARCHAR(50) NOT NULL DEFAULT 'GLOBAL',
    strategy_name TEXT NOT NULL,
    symbol VARCHAR(20) NOT NULL,
    
    -- Trading parameters
    current_tp_percent NUMERIC,
    current_tp_pips NUMERIC,
    current_sl_pips NUMERIC,
    rr_ratio NUMERIC DEFAULT 2.0,
    
    -- Volume settings
    manual_ti_volume_enabled BOOLEAN DEFAULT false,
    manual_ti_volume NUMERIC DEFAULT 0.01,
    ts_volume_multiplier NUMERIC DEFAULT 2.0,
    
    -- SL/TP settings
    ti_sl_step_percent NUMERIC DEFAULT 25.0,
    ts_entry_offset_percent NUMERIC DEFAULT 25.0,
    ti_virtual_sl_pips NUMERIC DEFAULT 200.0,
    
    -- Defense settings
    defense_ping_pong_trigger_percent NUMERIC DEFAULT 2.5,
    defense_ts_trigger_percent NUMERIC DEFAULT 4.0,
    defense_hedge_trigger_percent NUMERIC DEFAULT 5.0,
    defense_hedge_wait_minutes INTEGER DEFAULT 60,
    
    -- Trading state
    trading_enabled BOOLEAN DEFAULT true,
    risk_multiplier NUMERIC DEFAULT 1.0,
    min_win_probability NUMERIC DEFAULT 0.60,
    macro_bias INTEGER NOT NULL DEFAULT 0,
    
    -- Manual overrides
    manual_override_enabled BOOLEAN DEFAULT false,
    manual_override_direction TEXT,                 -- 'BUY', 'SELL', NULL
    manual_override_active BOOLEAN DEFAULT false,
    aggressive_mode BOOLEAN DEFAULT false,
    
    -- Step size
    manual_step_size_enabled BOOLEAN DEFAULT false,
    manual_step_size NUMERIC DEFAULT 0.02,
    
    -- AI/ML
    last_analysis TEXT,
    model_last_updated_at TIMESTAMPTZ,
    
    -- Metadata
    updated_at TIMESTAMPTZ DEFAULT now(),
    
    UNIQUE (account_id, strategy_id, strategy_name, symbol)
);

-- Table: bot_decision_log
-- Logs all trading decisions made by the bot
CREATE TABLE bot.bot_decision_log (
    id BIGSERIAL PRIMARY KEY,
    account_id VARCHAR(50) NOT NULL,
    strategy_id VARCHAR(50) NOT NULL,
    created_at TIMESTAMPTZ DEFAULT now(),
    
    -- Decision
    symbol VARCHAR(20),
    decision TEXT NOT NULL,                         -- 'BUY', 'SELL', 'HOLD', 'CLOSE'
    reason TEXT,                                    -- Decision explanation
    
    -- Context (JSONB for flexibility)
    context JSONB,
    
    -- Related trade
    related_trade_ticket BIGINT
);

-- Table: bot_performance_log
-- Periodic performance summaries
CREATE TABLE bot.bot_performance_log (
    id BIGSERIAL PRIMARY KEY,
    account_id VARCHAR(50) NOT NULL,
    strategy_id VARCHAR(50) NOT NULL,
    created_at TIMESTAMPTZ DEFAULT now(),
    
    symbol VARCHAR(20),
    strategy_name TEXT,
    timeframe TEXT,                                 -- '1D', '1H', etc.
    
    -- Performance metrics
    net_profit NUMERIC,
    gross_profit NUMERIC,
    gross_loss NUMERIC,
    profit_factor NUMERIC,
    
    -- Trade statistics
    total_trades INTEGER,
    winning_trades INTEGER,
    losing_trades INTEGER,
    win_rate NUMERIC
);

-- Table: signals
-- Trading signals generated by bot modules
CREATE TABLE bot.signals (
    id BIGSERIAL PRIMARY KEY,
    account_id VARCHAR(50) NOT NULL,
    strategy_id VARCHAR(50) NOT NULL,
    symbol VARCHAR(20),
    signal_type VARCHAR(50),                       -- 'STRONG_BUY', 'NEUTRAL', etc.
    strength NUMERIC,                             -- 0-100
    direction VARCHAR(10),                        -- 'BUY', 'SELL', 'HOLD'
    source_module VARCHAR(50),                     -- Module name
    context JSONB,
    created_at TIMESTAMPTZ DEFAULT now()
);

-- Table: logs
-- System logs from bot
CREATE TABLE bot.logs (
    id BIGSERIAL PRIMARY KEY,
    account_id VARCHAR(50) NOT NULL,
    strategy_id VARCHAR(50) NOT NULL,
    level VARCHAR(10),                            -- 'INFO', 'ERROR', 'WARNING', 'DEBUG'
    module VARCHAR(50),
    message TEXT,
    context JSONB,
    created_at TIMESTAMPTZ DEFAULT now()
);

-- =================================================================
-- Step 4: Create Indexes
-- =================================================================

-- Trade Control indexes
CREATE INDEX idx_accounts_broker_type ON trade_control.accounts(broker_type);
CREATE INDEX idx_accounts_trading_enabled ON trade_control.accounts(trading_enabled);
CREATE INDEX idx_accounts_ctrader_access_token ON trade_control.accounts(ctrader_access_token) WHERE ctrader_access_token IS NOT NULL;
CREATE INDEX idx_accounts_ctrader_refresh_token ON trade_control.accounts(ctrader_refresh_token) WHERE ctrader_refresh_token IS NOT NULL;
CREATE INDEX idx_ui_state_account_id ON trade_control.ui_state(account_id);
CREATE INDEX idx_user_messages_account_id ON trade_control.user_messages(account_id);
CREATE INDEX idx_user_messages_created_at ON trade_control.user_messages(created_at);
CREATE INDEX idx_user_messages_viewed_at ON trade_control.user_messages(account_id, viewed_at) WHERE viewed_at IS NULL;
CREATE INDEX idx_bot_messages_account_id ON trade_control.bot_messages(account_id);
CREATE INDEX idx_bot_messages_created_at ON trade_control.bot_messages(created_at);
CREATE INDEX idx_api_sessions_token ON trade_control.api_sessions(session_token);
CREATE INDEX idx_api_sessions_expires_at ON trade_control.api_sessions(expires_at);

-- Bot indexes
CREATE INDEX idx_trades_account_id ON bot.trades(account_id);
CREATE INDEX idx_trades_strategy_id ON bot.trades(strategy_id);
CREATE INDEX idx_trades_symbol ON bot.trades(symbol);
CREATE INDEX idx_trades_open_time ON bot.trades(open_time);
CREATE INDEX idx_trades_account_symbol ON bot.trades(account_id, symbol);

CREATE INDEX idx_bot_config_account_id ON bot.bot_config(account_id);
CREATE INDEX idx_bot_config_strategy_id ON bot.bot_config(strategy_id);
CREATE INDEX idx_bot_config_account_strategy ON bot.bot_config(account_id, strategy_id);

CREATE INDEX idx_bot_decision_log_account_id ON bot.bot_decision_log(account_id);
CREATE INDEX idx_bot_decision_log_strategy_id ON bot.bot_decision_log(strategy_id);
CREATE INDEX idx_bot_decision_log_created_at ON bot.bot_decision_log(created_at);

CREATE INDEX idx_bot_performance_log_account_id ON bot.bot_performance_log(account_id);
CREATE INDEX idx_bot_performance_log_strategy_id ON bot.bot_performance_log(strategy_id);

CREATE INDEX idx_signals_account_id ON bot.signals(account_id);
CREATE INDEX idx_signals_strategy_id ON bot.signals(strategy_id);
CREATE INDEX idx_signals_created_at ON bot.signals(created_at);

CREATE INDEX idx_logs_account_id ON bot.logs(account_id);
CREATE INDEX idx_logs_strategy_id ON bot.logs(strategy_id);
CREATE INDEX idx_logs_level ON bot.logs(level);
CREATE INDEX idx_logs_created_at ON bot.logs(created_at);

-- =================================================================
-- Step 5: Grant Permissions
-- =================================================================
GRANT ALL ON ALL TABLES IN SCHEMA trade_control TO PUBLIC;
GRANT ALL ON ALL TABLES IN SCHEMA bot TO PUBLIC;
GRANT ALL ON ALL SEQUENCES IN SCHEMA trade_control TO PUBLIC;
GRANT ALL ON ALL SEQUENCES IN SCHEMA bot TO PUBLIC;
GRANT USAGE ON SCHEMA trade_control TO PUBLIC;
GRANT USAGE ON SCHEMA bot TO PUBLIC;

-- =================================================================
-- Step 6: Insert Initial Data
-- =================================================================

-- Insert default account (can be updated via UI)
INSERT INTO trade_control.accounts (
    id, name, broker_type, 
    ctrader_account_id, ctrader_server,
    trading_enabled
) VALUES (
    'manipulai-demo',
    'Manipulai Demo Account',
    'ctrader',
    '9726908',
    'cTrader demo',
    false
) ON CONFLICT (id) DO NOTHING;

-- Insert default admin user
-- Password: 'changeme' (bcrypt hash)
-- You can change this password after first login
INSERT INTO trade_control.users (
    username, password_hash, is_admin, is_active
) VALUES (
    'admin',
    '$2b$12$LQv3c1yqBWVHxkd0LHAkCOYz6TtxMQJqhN8/LewY5GyYqJN5qZ5qO',  -- 'changeme'
    true,
    true
) ON CONFLICT (username) DO NOTHING;

-- =================================================================
-- End of Schema
-- =================================================================

