-- Migration: Fix Scheduled Actions Constraint
-- Remove the UNIQUE constraint that prevents multiple actions of same type
-- This was causing cancelled actions to be overwritten and reappear

-- Drop the problematic constraint
ALTER TABLE trade_control.scheduled_actions 
DROP CONSTRAINT IF EXISTS scheduled_actions_account_id_action_type_status_key;

-- Add updated_at column if it doesn't exist
ALTER TABLE trade_control.scheduled_actions 
ADD COLUMN IF NOT EXISTS updated_at TIMESTAMPTZ DEFAULT now();

-- Create index for faster queries on pending actions
CREATE INDEX IF NOT EXISTS idx_scheduled_actions_pending 
ON trade_control.scheduled_actions(account_id, status) 
WHERE status = 'pending';

COMMENT ON TABLE trade_control.scheduled_actions IS 
    'Stores scheduled actions. Each action has unique ID. Cancelled/executed actions are marked with status, not deleted.';
