-- Migration: Add viewed_at field to user_messages table
-- This allows tracking which user messages have been viewed by the user
-- Once viewed, messages will remain marked as viewed even after logout/login

-- Add viewed_at column to user_messages table
ALTER TABLE trade_control.user_messages
ADD COLUMN IF NOT EXISTS viewed_at TIMESTAMPTZ;

-- Create index for performance when querying unviewed messages
CREATE INDEX IF NOT EXISTS idx_user_messages_viewed_at 
ON trade_control.user_messages(account_id, viewed_at) 
WHERE viewed_at IS NULL;

-- Add comment to document the field
COMMENT ON COLUMN trade_control.user_messages.viewed_at IS 
'Timestamp when the user viewed this message. NULL means the message has not been viewed yet.';

