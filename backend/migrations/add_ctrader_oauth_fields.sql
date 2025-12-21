-- =================================================================
-- Migration: Add cTrader OAuth Fields
-- =================================================================
-- This migration adds OAuth fields to support cTrader API OAuth flow
-- =================================================================

-- Add OAuth fields to accounts table
ALTER TABLE trade_control.accounts 
ADD COLUMN ctrader_token_expires_at TIMESTAMPTZ,
ADD COLUMN ctrader_oauth_code TEXT,
ADD COLUMN ctrader_oauth_redirect_uri TEXT;

-- Create indexes for OAuth fields
CREATE INDEX idx_accounts_ctrader_access_token ON trade_control.accounts(ctrader_access_token) WHERE ctrader_access_token IS NOT NULL;
CREATE INDEX idx_accounts_ctrader_refresh_token ON trade_control.accounts(ctrader_refresh_token) WHERE ctrader_refresh_token IS NOT NULL;
CREATE INDEX idx_accounts_ctrader_token_expires ON trade_control.accounts(ctrader_token_expires_at) WHERE ctrader_token_expires_at IS NOT NULL;

-- Add comments for the new fields
COMMENT ON COLUMN trade_control.accounts.ctrader_token_expires_at IS 'When the cTrader access token expires (for automatic refresh)';
COMMENT ON COLUMN trade_control.accounts.ctrader_oauth_code IS 'OAuth authorization code from cTrader (temporary)';
COMMENT ON COLUMN trade_control.accounts.ctrader_oauth_redirect_uri IS 'OAuth redirect URI used in the authorization request';

-- =================================================================
-- End of Migration
-- =================================================================