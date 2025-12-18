-- Migration: Add default_mt5_path to users table
-- This allows each user to set their own default MT5 installation path

ALTER TABLE trade_control.users 
ADD COLUMN IF NOT EXISTS default_mt5_path TEXT;

COMMENT ON COLUMN trade_control.users.default_mt5_path IS 'Default MT5 installation path for this user. Used when connecting new MT5 accounts.';

