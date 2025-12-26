-- Combined migration: all add_* features (idempotent)

-- Generated: 2025-12-26T11:37:11.674457


-- ===== File: add_users_table.sql =====

-- Migration: Add users table for database authentication
-- Run this if the users table doesn't exist

-- Create users table if it doesn't exist
CREATE TABLE IF NOT EXISTS trade_control.users (
    id BIGSERIAL PRIMARY KEY,
    username VARCHAR(50) UNIQUE NOT NULL,
    password_hash VARCHAR(255) NOT NULL,           -- bcrypt hash
    email VARCHAR(255),
    is_active BOOLEAN DEFAULT true,
    is_admin BOOLEAN DEFAULT false,
    created_at TIMESTAMPTZ DEFAULT now(),
    updated_at TIMESTAMPTZ DEFAULT now()
);

-- Create index
CREATE INDEX IF NOT EXISTS idx_users_username ON trade_control.users(username);
CREATE INDEX IF NOT EXISTS idx_users_is_active ON trade_control.users(is_active);

-- Update api_sessions to reference users table
-- First, drop the old column if it exists and add new one
DO $$
BEGIN
    -- Check if user_id column exists and is VARCHAR
    IF EXISTS (
        SELECT 1 FROM information_schema.columns 
        WHERE table_schema = 'trade_control' 
        AND table_name = 'api_sessions' 
        AND column_name = 'user_id'
        AND data_type = 'character varying'
    ) THEN
        -- Drop old column
        ALTER TABLE trade_control.api_sessions DROP COLUMN user_id;
    END IF;
    
    -- Add new column if it doesn't exist
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns 
        WHERE table_schema = 'trade_control' 
        AND table_name = 'api_sessions' 
        AND column_name = 'user_id'
    ) THEN
        ALTER TABLE trade_control.api_sessions ADD COLUMN user_id BIGINT REFERENCES trade_control.users(id) ON DELETE CASCADE;
    END IF;
END $$;




-- ===== File: add_user_features.sql =====

-- Migration: Add User Features (Email Verification, 2FA, User-Account Linking)
-- Run this migration to add multi-user support with email verification and 2FA

-- =================================================================
-- Step 1: Add columns to users table
-- =================================================================

-- Email verification
DO $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM information_schema.columns WHERE table_schema = 'trade_control' AND table_name = 'users' AND column_name = 'email_verified') THEN
    ALTER TABLE trade_control.users ADD COLUMN email_verified BOOLEAN DEFAULT false;
  END IF;
END $$;


DO $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM information_schema.columns WHERE table_schema = 'trade_control' AND table_name = 'users' AND column_name = 'email_verification_token') THEN
    ALTER TABLE trade_control.users ADD COLUMN email_verification_token VARCHAR(255);
  END IF;
END $$;


DO $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM information_schema.columns WHERE table_schema = 'trade_control' AND table_name = 'users' AND column_name = 'email_verification_expires_at') THEN
    ALTER TABLE trade_control.users ADD COLUMN email_verification_expires_at TIMESTAMPTZ;
  END IF;
END $$;


-- Two-Factor Authentication
DO $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM information_schema.columns WHERE table_schema = 'trade_control' AND table_name = 'users' AND column_name = 'two_factor_enabled') THEN
    ALTER TABLE trade_control.users ADD COLUMN two_factor_enabled BOOLEAN DEFAULT false;
  END IF;
END $$;


DO $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM information_schema.columns WHERE table_schema = 'trade_control' AND table_name = 'users' AND column_name = 'two_factor_secret') THEN
    ALTER TABLE trade_control.users ADD COLUMN two_factor_secret VARCHAR(255);
  END IF;
END $$;


-- Make email required for new users (but allow NULL for existing admin account)
ALTER TABLE trade_control.users 
ALTER COLUMN email DROP NOT NULL;

-- =================================================================
-- Step 2: Add user_id to accounts table
-- =================================================================

-- Add user_id column to link accounts to users
DO $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM information_schema.columns WHERE table_schema = 'trade_control' AND table_name = 'accounts' AND column_name = 'user_id') THEN
    ALTER TABLE trade_control.accounts ADD COLUMN user_id BIGINT;
  END IF;
END $$;


-- Create index for faster lookups
CREATE INDEX IF NOT EXISTS idx_accounts_user_id ON trade_control.accounts(user_id);

-- Add foreign key constraint
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint 
        WHERE conname = 'accounts_user_id_fkey'
    ) THEN
        ALTER TABLE trade_control.accounts 
        ADD CONSTRAINT accounts_user_id_fkey 
        FOREIGN KEY (user_id) 
        REFERENCES trade_control.users(id) 
        ON DELETE CASCADE;
    END IF;
END $$;

-- =================================================================
-- Step 3: Update existing admin account
-- =================================================================

-- Ensure admin account exists and is marked as verified (no email verification needed)
UPDATE trade_control.users 
SET email_verified = true, 
    two_factor_enabled = false,
    is_admin = true
WHERE username = 'admin';

-- =================================================================
-- Step 4: Create indexes for performance
-- =================================================================

CREATE INDEX IF NOT EXISTS idx_users_email ON trade_control.users(email);
CREATE INDEX IF NOT EXISTS idx_users_email_verification_token ON trade_control.users(email_verification_token);
CREATE INDEX IF NOT EXISTS idx_users_email_verified ON trade_control.users(email_verified);

-- =================================================================
-- Step 5: Add comments for documentation
-- =================================================================

COMMENT ON COLUMN trade_control.users.email_verified IS 'Whether the user has verified their email address';
COMMENT ON COLUMN trade_control.users.email_verification_token IS 'Token sent to user for email verification';
COMMENT ON COLUMN trade_control.users.email_verification_expires_at IS 'Expiration time for email verification token';
COMMENT ON COLUMN trade_control.users.two_factor_enabled IS 'Whether two-factor authentication is enabled for this user';
COMMENT ON COLUMN trade_control.users.two_factor_secret IS 'TOTP secret for two-factor authentication';
COMMENT ON COLUMN trade_control.accounts.user_id IS 'Foreign key linking account to user who owns it';




-- ===== File: add_user_messages_viewed_at.sql =====

-- Migration: Add viewed_at field to user_messages table
-- This allows tracking which user messages have been viewed by the user
-- Once viewed, messages will remain marked as viewed even after logout/login

-- Add viewed_at column to user_messages table
DO $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM information_schema.columns WHERE table_schema = 'trade_control' AND table_name = 'user_messages' AND column_name = 'viewed_at') THEN
    ALTER TABLE trade_control.user_messages ADD COLUMN viewed_at TIMESTAMPTZ;
  END IF;
END $$;


-- Create index for performance when querying unviewed messages
CREATE INDEX IF NOT EXISTS idx_user_messages_viewed_at ON trade_control.user_messages(account_id, viewed_at) 
WHERE viewed_at IS NULL;

-- Add comment to document the field
COMMENT ON COLUMN trade_control.user_messages.viewed_at IS 
'Timestamp when the user viewed this message. NULL means the message has not been viewed yet.';




-- ===== File: add_user_default_mt5_path.sql =====

-- Migration: Add default_mt5_path to users table
-- This allows each user to set their own default MT5 installation path

DO $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM information_schema.columns WHERE table_schema = 'trade_control' AND table_name = 'users' AND column_name = 'default_mt5_path') THEN
    ALTER TABLE trade_control.users ADD COLUMN default_mt5_path TEXT;
  END IF;
END $$;


COMMENT ON COLUMN trade_control.users.default_mt5_path IS 'Default MT5 installation path for this user. Used when connecting new MT5 accounts.';




-- ===== File: add_user_preferences.sql =====

-- Migration: Add user preferences storage
-- Stores user charts, indicators, and trade page settings

CREATE SCHEMA IF NOT EXISTS user_prefs;

-- User charts (ChartsView page)
CREATE TABLE IF NOT EXISTS user_prefs.user_charts (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES trade_control.users(id) ON DELETE CASCADE,
    symbol VARCHAR(20) NOT NULL,
    position_x INTEGER,
    position_y INTEGER,
    width INTEGER,
    height INTEGER,
    is_fullscreen BOOLEAN DEFAULT FALSE,
    is_locked BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(user_id, symbol)
);

-- Chart indicators (per chart)
CREATE TABLE IF NOT EXISTS user_prefs.chart_indicators (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES trade_control.users(id) ON DELETE CASCADE,
    chart_id VARCHAR(100) NOT NULL, -- Chart identifier (symbol or unique ID)
    indicator_id VARCHAR(50) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(user_id, chart_id, indicator_id)
);

-- Floating charts (stuck to all pages)
CREATE TABLE IF NOT EXISTS user_prefs.floating_charts (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES trade_control.users(id) ON DELETE CASCADE,
    symbol VARCHAR(20) NOT NULL,
    position_x INTEGER,
    position_y INTEGER,
    width INTEGER,
    height INTEGER,
    is_fullscreen BOOLEAN DEFAULT FALSE,
    is_stuck BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(user_id, symbol)
);

-- Trade page settings (Home page)
CREATE TABLE IF NOT EXISTS user_prefs.trade_page_settings (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES trade_control.users(id) ON DELETE CASCADE,
    symbol VARCHAR(20) NOT NULL DEFAULT 'XAUUSD',
    indicators JSONB DEFAULT '[]'::jsonb, -- Array of indicator IDs
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(user_id)
);

-- Create indexes for performance
CREATE INDEX IF NOT EXISTS idx_user_charts_user_id ON user_prefs.user_charts(user_id);
CREATE INDEX IF NOT EXISTS idx_chart_indicators_user_chart ON user_prefs.chart_indicators(user_id, chart_id);
CREATE INDEX IF NOT EXISTS idx_floating_charts_user_id ON user_prefs.floating_charts(user_id);
CREATE INDEX IF NOT EXISTS idx_trade_page_settings_user_id ON user_prefs.trade_page_settings(user_id);




-- ===== File: add_user_quotes.sql =====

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




-- ===== File: add_personal_articles.sql =====

-- Migration: Add personal articles support for users with API keys
-- Personal articles have priority over shared articles

-- Add user_id column to news_articles for personal articles
DO $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM information_schema.columns WHERE table_schema = 'trade_control' AND table_name = 'news_articles' AND column_name = 'user_id') THEN
    ALTER TABLE trade_control.news_articles ADD COLUMN user_id INTEGER REFERENCES trade_control.users(id) ON DELETE CASCADE;
  END IF;
END $$;


-- Create index for faster queries
CREATE INDEX IF NOT EXISTS idx_news_articles_user_id ON trade_control.news_articles(user_id) WHERE user_id IS NOT NULL;

-- Update get_user_news to prioritize personal articles
-- This is handled in Python code, not SQL




-- ===== File: add_news_storage.sql =====

-- News Storage for Multi-User Support
-- Stores personalized news articles per user/trading pair combination

-- News articles table (shared, can be cached per trading pair)
CREATE TABLE IF NOT EXISTS trade_control.news_articles (
    id SERIAL PRIMARY KEY,
    article_url TEXT NOT NULL,
    title TEXT NOT NULL,
    source TEXT,
    published_at TIMESTAMP,
    snippet TEXT,
    image_url TEXT,
    full_text TEXT,
    trading_pairs TEXT[], -- Array of trading pairs this article relates to
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(article_url)
);

-- User news cache (personalized AI summaries per user)
CREATE TABLE IF NOT EXISTS trade_control.user_news_cache (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES trade_control.users(id) ON DELETE CASCADE,
    article_id INTEGER NOT NULL REFERENCES trade_control.news_articles(id) ON DELETE CASCADE,
    ai_summary TEXT NOT NULL,
    trading_pairs TEXT[] NOT NULL, -- User's trading pairs when this was generated
    seen_at TIMESTAMP,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(user_id, article_id)
);

-- News fetch log (for rate limiting and analytics)
CREATE TABLE IF NOT EXISTS trade_control.news_fetch_log (
    id SERIAL PRIMARY KEY,
    user_id INTEGER REFERENCES trade_control.users(id) ON DELETE SET NULL,
    trading_pairs TEXT[] NOT NULL,
    articles_fetched INTEGER DEFAULT 0,
    ai_summaries_generated INTEGER DEFAULT 0,
    fetch_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    success BOOLEAN DEFAULT TRUE,
    error_message TEXT
);

-- Indexes for performance
CREATE INDEX IF NOT EXISTS idx_news_articles_trading_pairs ON trade_control.news_articles USING GIN(trading_pairs);
CREATE INDEX IF NOT EXISTS idx_news_articles_published_at ON trade_control.news_articles(published_at DESC);
CREATE INDEX IF NOT EXISTS idx_user_news_cache_user_id ON trade_control.user_news_cache(user_id);
CREATE INDEX IF NOT EXISTS idx_user_news_cache_created_at ON trade_control.user_news_cache(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_news_fetch_log_user_id ON trade_control.news_fetch_log(user_id);
CREATE INDEX IF NOT EXISTS idx_news_fetch_log_fetch_time ON trade_control.news_fetch_log(fetch_time DESC);

-- Function to clean old news articles (older than 7 days)
CREATE OR REPLACE FUNCTION trade_control.cleanup_old_news()
RETURNS void AS $$
BEGIN
    DELETE FROM trade_control.news_articles
    WHERE created_at < NOW() - INTERVAL '7 days'
    AND id NOT IN (SELECT DISTINCT article_id FROM trade_control.user_news_cache);
END;
$$ LANGUAGE plpgsql;




-- ===== File: add_alerts_system.sql =====

-- =================================================================
-- Add Alerts System Tables
-- =================================================================

-- Table: alerts
-- Stores user-defined alerts for equity, price, and other conditions
CREATE TABLE IF NOT EXISTS trade_control.alerts (
    id BIGSERIAL PRIMARY KEY,
    account_id VARCHAR(50) NOT NULL REFERENCES trade_control.accounts(id) ON DELETE CASCADE,
    user_id VARCHAR(50) DEFAULT 'default',
    
    -- Alert details
    alert_type VARCHAR(20) NOT NULL,                -- 'equity', 'price', 'profit', 'loss'
    symbol VARCHAR(20),                             -- Symbol for price alerts (NULL for equity alerts)
    condition_type VARCHAR(20) NOT NULL,            -- 'above', 'below', 'equal'
    threshold_value NUMERIC NOT NULL,               -- Alert threshold value
    
    -- Alert state
    is_active BOOLEAN DEFAULT true,
    is_triggered BOOLEAN DEFAULT false,
    triggered_at TIMESTAMPTZ,
    
    -- Alert message
    message TEXT,
    
    -- Metadata
    created_at TIMESTAMPTZ DEFAULT now(),
    updated_at TIMESTAMPTZ DEFAULT now(),
    
    UNIQUE (account_id, alert_type, symbol, condition_type, threshold_value)
);

-- Table: alert_notifications
-- Stores triggered alert notifications for user display
CREATE TABLE IF NOT EXISTS trade_control.alert_notifications (
    id BIGSERIAL PRIMARY KEY,
    account_id VARCHAR(50) NOT NULL REFERENCES trade_control.accounts(id) ON DELETE CASCADE,
    alert_id BIGINT REFERENCES trade_control.alerts(id) ON DELETE CASCADE,
    
    -- Notification details
    title VARCHAR(255) NOT NULL,
    message TEXT NOT NULL,
    notification_type VARCHAR(20) DEFAULT 'alert',  -- 'alert', 'warning', 'error'
    
    -- State
    is_read BOOLEAN DEFAULT false,
    is_dismissed BOOLEAN DEFAULT false,
    
    -- Timestamps
    created_at TIMESTAMPTZ DEFAULT now(),
    read_at TIMESTAMPTZ,
    
    -- Cleanup (auto-delete old notifications)
    expires_at TIMESTAMPTZ DEFAULT (now() + INTERVAL '30 days')
);

-- Create indexes for performance
CREATE INDEX IF NOT EXISTS idx_alerts_account_id ON trade_control.alerts(account_id);
CREATE INDEX IF NOT EXISTS idx_alerts_active ON trade_control.alerts(account_id, is_active) WHERE is_active = true;
CREATE INDEX IF NOT EXISTS idx_alerts_triggered ON trade_control.alerts(account_id, is_triggered) WHERE is_triggered = true;
CREATE INDEX IF NOT EXISTS idx_alerts_type ON trade_control.alerts(account_id, alert_type);

CREATE INDEX IF NOT EXISTS idx_alert_notifications_account_id ON trade_control.alert_notifications(account_id);
CREATE INDEX IF NOT EXISTS idx_alert_notifications_unread ON trade_control.alert_notifications(account_id, is_read) WHERE is_read = false;
CREATE INDEX IF NOT EXISTS idx_alert_notifications_created ON trade_control.alert_notifications(created_at);

-- Create trigger for updated_at
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = now();
    RETURN NEW;
END;
$$ language 'plpgsql';

CREATE TRIGGER update_alerts_updated_at 
    BEFORE UPDATE ON trade_control.alerts 
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

-- Comments
COMMENT ON TABLE trade_control.alerts IS 'User-defined alerts for monitoring trading conditions';
COMMENT ON TABLE trade_control.alert_notifications IS 'Triggered alert notifications for user display';
COMMENT ON COLUMN trade_control.alerts.alert_type IS 'Type of alert: equity, price, profit, loss';
COMMENT ON COLUMN trade_control.alerts.condition_type IS 'Comparison operator: above, below, equal';
COMMENT ON COLUMN trade_control.alerts.threshold_value IS 'Numeric threshold for alert condition';
COMMENT ON COLUMN trade_control.alert_notifications.notification_type IS 'Visual notification type: alert, warning, error';

-- Grant permissions
GRANT ALL ON ALL TABLES IN SCHEMA trade_control TO PUBLIC;
GRANT ALL ON ALL SEQUENCES IN SCHEMA trade_control TO PUBLIC;


-- ===== File: add_scheduled_actions_persistence.sql =====

-- Migration: Add Scheduled Actions and User Settings Persistence
-- Ensures scheduled actions and user settings persist across login sessions

-- =================================================================
-- Step 1: Add scheduled_actions table
-- =================================================================

CREATE TABLE IF NOT EXISTS trade_control.scheduled_actions (
    id VARCHAR(50) PRIMARY KEY,                    -- UUID for action
    account_id VARCHAR(50) NOT NULL REFERENCES trade_control.accounts(id) ON DELETE CASCADE,
    user_id BIGINT NOT NULL REFERENCES trade_control.users(id) ON DELETE CASCADE,
    action_type VARCHAR(50) NOT NULL,              -- 'buy', 'sell', 'close_all', 'hedge', etc.
    params JSONB DEFAULT '{}'::jsonb,              -- Action parameters (volume, sl, tp, etc.)
    status VARCHAR(20) DEFAULT 'pending',          -- 'pending', 'executed', 'failed', 'cancelled'
    created_at TIMESTAMPTZ DEFAULT now(),
    scheduled_for TIMESTAMPTZ,                     -- When to execute (NULL = execute on trading resume)
    executed_at TIMESTAMPTZ,                       -- When it was executed
    error_message TEXT,                            -- Error if execution failed
    UNIQUE(account_id, action_type, status)        -- Prevent duplicate pending actions of same type
);

CREATE INDEX IF NOT EXISTS idx_scheduled_actions_account ON trade_control.scheduled_actions(account_id);
CREATE INDEX IF NOT EXISTS idx_scheduled_actions_user ON trade_control.scheduled_actions(user_id);
CREATE INDEX IF NOT EXISTS idx_scheduled_actions_status ON trade_control.scheduled_actions(status);

COMMENT ON TABLE trade_control.scheduled_actions IS 
    'Stores scheduled actions that persist across sessions and execute when trading resumes or at scheduled time';

-- =================================================================
-- Step 2: Add user_settings table for strategy button states
-- =================================================================

CREATE TABLE IF NOT EXISTS trade_control.user_settings (
    id BIGSERIAL PRIMARY KEY,
    user_id BIGINT NOT NULL REFERENCES trade_control.users(id) ON DELETE CASCADE,
    account_id VARCHAR(50) REFERENCES trade_control.accounts(id) ON DELETE CASCADE,
    setting_key VARCHAR(100) NOT NULL,             -- 'silent_mode', 'opp_mode', 'hedge_active', etc.
    setting_value JSONB NOT NULL,                  -- Value (boolean, string, number, object)
    updated_at TIMESTAMPTZ DEFAULT now(),
    UNIQUE(user_id, account_id, setting_key)
);

CREATE INDEX IF NOT EXISTS idx_user_settings_user_account ON trade_control.user_settings(user_id, account_id);
CREATE INDEX IF NOT EXISTS idx_user_settings_key ON trade_control.user_settings(setting_key);

COMMENT ON TABLE trade_control.user_settings IS 
    'Stores user-specific settings per account (strategy states, preferences, etc.) that persist across sessions';

-- =================================================================
-- Step 3: Add strategy_states table for bot strategy states
-- =================================================================

CREATE TABLE IF NOT EXISTS trade_control.strategy_states (
    id BIGSERIAL PRIMARY KEY,
    account_id VARCHAR(50) NOT NULL REFERENCES trade_control.accounts(id) ON DELETE CASCADE,
    state_key VARCHAR(100) NOT NULL,               -- 'hedge_active', 'quick_recovery_mode', 'hedged_pause_active', etc.
    state_value JSONB NOT NULL,                    -- State value
    updated_at TIMESTAMPTZ DEFAULT now(),
    UNIQUE(account_id, state_key)
);

CREATE INDEX IF NOT EXISTS idx_strategy_states_account ON trade_control.strategy_states(account_id);

COMMENT ON TABLE trade_control.strategy_states IS 
    'Stores bot strategy states that persist across bot restarts (hedge status, recovery modes, etc.)';

-- =================================================================
-- Step 4: Migrate existing data (if any)
-- =================================================================

-- No existing data to migrate for new tables

-- =================================================================
-- Step 5: Add helper functions
-- =================================================================

-- Function to get user setting
CREATE OR REPLACE FUNCTION trade_control.get_user_setting(
    p_user_id BIGINT,
    p_account_id VARCHAR(50),
    p_setting_key VARCHAR(100),
    p_default_value JSONB DEFAULT 'null'::jsonb
) RETURNS JSONB AS $$
DECLARE
    v_value JSONB;
BEGIN
    SELECT setting_value INTO v_value
    FROM trade_control.user_settings
    WHERE user_id = p_user_id 
      AND account_id = p_account_id 
      AND setting_key = p_setting_key;
    
    RETURN COALESCE(v_value, p_default_value);
END;
$$ LANGUAGE plpgsql;

-- Function to set user setting
CREATE OR REPLACE FUNCTION trade_control.set_user_setting(
    p_user_id BIGINT,
    p_account_id VARCHAR(50),
    p_setting_key VARCHAR(100),
    p_setting_value JSONB
) RETURNS VOID AS $$
BEGIN
    INSERT INTO trade_control.user_settings (user_id, account_id, setting_key, setting_value, updated_at)
    VALUES (p_user_id, p_account_id, p_setting_key, p_setting_value, now())
    ON CONFLICT (user_id, account_id, setting_key)
    DO UPDATE SET 
        setting_value = EXCLUDED.setting_value,
        updated_at = now();
END;
$$ LANGUAGE plpgsql;

-- Function to get strategy state
CREATE OR REPLACE FUNCTION trade_control.get_strategy_state(
    p_account_id VARCHAR(50),
    p_state_key VARCHAR(100),
    p_default_value JSONB DEFAULT 'null'::jsonb
) RETURNS JSONB AS $$
DECLARE
    v_value JSONB;
BEGIN
    SELECT state_value INTO v_value
    FROM trade_control.strategy_states
    WHERE account_id = p_account_id 
      AND state_key = p_state_key;
    
    RETURN COALESCE(v_value, p_default_value);
END;
$$ LANGUAGE plpgsql;

-- Function to set strategy state
CREATE OR REPLACE FUNCTION trade_control.set_strategy_state(
    p_account_id VARCHAR(50),
    p_state_key VARCHAR(100),
    p_state_value JSONB
) RETURNS VOID AS $$
BEGIN
    INSERT INTO trade_control.strategy_states (account_id, state_key, state_value, updated_at)
    VALUES (p_account_id, p_state_key, p_state_value, now())
    ON CONFLICT (account_id, state_key)
    DO UPDATE SET 
        state_value = EXCLUDED.state_value,
        updated_at = now();
END;
$$ LANGUAGE plpgsql;




-- ===== File: fix_scheduled_actions_constraint.sql =====

-- Migration: Fix Scheduled Actions Constraint
-- Remove the UNIQUE constraint that prevents multiple actions of same type
-- This was causing cancelled actions to be overwritten and reappear

-- Drop the problematic constraint
ALTER TABLE trade_control.scheduled_actions 
DROP CONSTRAINT IF EXISTS scheduled_actions_account_id_action_type_status_key;

-- Add updated_at column if it doesn't exist
DO $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM information_schema.columns WHERE table_schema = 'trade_control' AND table_name = 'scheduled_actions' AND column_name = 'updated_at') THEN
    ALTER TABLE trade_control.scheduled_actions ADD COLUMN updated_at TIMESTAMPTZ DEFAULT now();
  END IF;
END $$;


-- Create index for faster queries on pending actions
CREATE INDEX IF NOT EXISTS idx_scheduled_actions_pending ON trade_control.scheduled_actions(account_id, status) 
WHERE status = 'pending';

COMMENT ON TABLE trade_control.scheduled_actions IS 
    'Stores scheduled actions. Each action has unique ID. Cancelled/executed actions are marked with status, not deleted.';



-- ===== File: add_pending_sl_tp_table.sql =====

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
CREATE INDEX IF NOT EXISTS idx_pending_sl_tp_account_ticket ON trade_control.pending_sl_tp_modifications(account_id, ticket);

CREATE INDEX IF NOT EXISTS idx_pending_sl_tp_status ON trade_control.pending_sl_tp_modifications(account_id, status) 
    WHERE status = 'pending';

-- Add comment
COMMENT ON TABLE trade_control.pending_sl_tp_modifications IS 
    'Stores pending TP/SL modifications that will be applied when market opens or trading resumes. Values persist across display mode changes and server restarts.';




-- ===== File: add_ctrader_oauth_fields.sql =====

-- =================================================================
-- Migration: Add cTrader OAuth Fields
-- =================================================================
-- This migration adds OAuth fields to support cTrader API OAuth flow
-- =================================================================

-- Add OAuth fields to accounts table
DO $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM information_schema.columns WHERE table_schema = 'trade_control' AND table_name = 'accounts' AND column_name = 'ctrader_token_expires_at') THEN
    ALTER TABLE trade_control.accounts ADD COLUMN ctrader_token_expires_at TIMESTAMPTZ,
ADD COLUMN ctrader_oauth_code TEXT,
ADD COLUMN ctrader_oauth_redirect_uri TEXT;
  END IF;
END $$;


-- Create indexes for OAuth fields
CREATE INDEX IF NOT EXISTS idx_accounts_ctrader_access_token ON trade_control.accounts(ctrader_access_token) WHERE ctrader_access_token IS NOT NULL;
CREATE INDEX IF NOT EXISTS idx_accounts_ctrader_refresh_token ON trade_control.accounts(ctrader_refresh_token) WHERE ctrader_refresh_token IS NOT NULL;
CREATE INDEX IF NOT EXISTS idx_accounts_ctrader_token_expires ON trade_control.accounts(ctrader_token_expires_at) WHERE ctrader_token_expires_at IS NOT NULL;

-- Add comments for the new fields
COMMENT ON COLUMN trade_control.accounts.ctrader_token_expires_at IS 'When the cTrader access token expires (for automatic refresh)';
COMMENT ON COLUMN trade_control.accounts.ctrader_oauth_code IS 'OAuth authorization code from cTrader (temporary)';
COMMENT ON COLUMN trade_control.accounts.ctrader_oauth_redirect_uri IS 'OAuth redirect URI used in the authorization request';

-- =================================================================
-- End of Migration
-- =================================================================


-- ===== File: add_cleared_trades.sql =====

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



