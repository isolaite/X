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

