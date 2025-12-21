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
CREATE INDEX idx_alerts_account_id ON trade_control.alerts(account_id);
CREATE INDEX idx_alerts_active ON trade_control.alerts(account_id, is_active) WHERE is_active = true;
CREATE INDEX idx_alerts_triggered ON trade_control.alerts(account_id, is_triggered) WHERE is_triggered = true;
CREATE INDEX idx_alerts_type ON trade_control.alerts(account_id, alert_type);

CREATE INDEX idx_alert_notifications_account_id ON trade_control.alert_notifications(account_id);
CREATE INDEX idx_alert_notifications_unread ON trade_control.alert_notifications(account_id, is_read) WHERE is_read = false;
CREATE INDEX idx_alert_notifications_created ON trade_control.alert_notifications(created_at);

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