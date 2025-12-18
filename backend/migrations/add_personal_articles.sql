-- Migration: Add personal articles support for users with API keys
-- Personal articles have priority over shared articles

-- Add user_id column to news_articles for personal articles
ALTER TABLE trade_control.news_articles 
ADD COLUMN IF NOT EXISTS user_id INTEGER REFERENCES trade_control.users(id) ON DELETE CASCADE;

-- Create index for faster queries
CREATE INDEX IF NOT EXISTS idx_news_articles_user_id ON trade_control.news_articles(user_id) WHERE user_id IS NOT NULL;

-- Update get_user_news to prioritize personal articles
-- This is handled in Python code, not SQL

