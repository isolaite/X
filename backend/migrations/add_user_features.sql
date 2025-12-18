-- Migration: Add User Features (Email Verification, 2FA, User-Account Linking)
-- Run this migration to add multi-user support with email verification and 2FA

-- =================================================================
-- Step 1: Add columns to users table
-- =================================================================

-- Email verification
ALTER TABLE trade_control.users 
ADD COLUMN IF NOT EXISTS email_verified BOOLEAN DEFAULT false;

ALTER TABLE trade_control.users 
ADD COLUMN IF NOT EXISTS email_verification_token VARCHAR(255);

ALTER TABLE trade_control.users 
ADD COLUMN IF NOT EXISTS email_verification_expires_at TIMESTAMPTZ;

-- Two-Factor Authentication
ALTER TABLE trade_control.users 
ADD COLUMN IF NOT EXISTS two_factor_enabled BOOLEAN DEFAULT false;

ALTER TABLE trade_control.users 
ADD COLUMN IF NOT EXISTS two_factor_secret VARCHAR(255);

-- Make email required for new users (but allow NULL for existing admin account)
ALTER TABLE trade_control.users 
ALTER COLUMN email DROP NOT NULL;

-- =================================================================
-- Step 2: Add user_id to accounts table
-- =================================================================

-- Add user_id column to link accounts to users
ALTER TABLE trade_control.accounts 
ADD COLUMN IF NOT EXISTS user_id BIGINT;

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

