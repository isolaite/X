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
        ALTER TABLE trade_control.api_sessions 
        ADD COLUMN user_id BIGINT REFERENCES trade_control.users(id) ON DELETE CASCADE;
    END IF;
END $$;

