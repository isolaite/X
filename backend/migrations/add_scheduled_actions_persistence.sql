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

