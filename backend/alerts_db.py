"""
Alert System Database Module
Handles all database operations for alerts and notifications.
"""

import logging
from typing import List, Dict, Optional, Any
from datetime import datetime, timedelta

logger = logging.getLogger("manipulai")


class AlertsDB:
    """Database operations for alerts and notifications."""
    
    @staticmethod
    def create_alert(
        account_id: str,
        alert_type: str,
        symbol: Optional[str],
        condition_type: str,
        threshold_value: float,
        message: Optional[str] = None,
        user_id: str = 'default'
    ) -> Dict[str, Any]:
        """Create a new alert."""
        try:
            from backend.db_pool import get_db_connection
            import psycopg2
            
            conn = get_db_connection()
            cursor = conn.cursor()
            
            cursor.execute("""
                INSERT INTO trade_control.alerts 
                (account_id, user_id, alert_type, symbol, condition_type, threshold_value, message)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                RETURNING id
            """, (account_id, user_id, alert_type, symbol, condition_type, threshold_value, message))
            
            alert_id = cursor.fetchone()[0]
            conn.commit()
            
            cursor.close()
            conn.close()
            
            logger.info(f"Alert created: ID {alert_id} for account {account_id}")
            return {
                'success': True,
                'alert_id': alert_id,
                'message': f'Alert created successfully'
            }
            
        except Exception as e:
            error_msg = f"Error creating alert: {str(e)}"
            logger.error(error_msg, exc_info=True)
            return {
                'success': False,
                'error': error_msg
            }
    
    @staticmethod
    def get_active_alerts(account_id: str) -> List[Dict[str, Any]]:
        """Get all active alerts for an account."""
        try:
            from backend.db_pool import get_db_connection
            import psycopg2
            
            conn = get_db_connection()
            cursor = conn.cursor()
            
            cursor.execute("""
                SELECT id, alert_type, symbol, condition_type, threshold_value, 
                       message, is_active, is_triggered, triggered_at, created_at
                FROM trade_control.alerts 
                WHERE account_id = %s AND is_active = true
                ORDER BY created_at DESC
            """, (account_id,))
            
            alerts = []
            for row in cursor.fetchall():
                alerts.append({
                    'id': row[0],
                    'alert_type': row[1],
                    'symbol': row[2],
                    'condition_type': row[3],
                    'threshold_value': float(row[4]),
                    'message': row[5],
                    'is_active': row[6],
                    'is_triggered': row[7],
                    'triggered_at': row[8],
                    'created_at': row[9]
                })
            
            cursor.close()
            conn.close()
            
            return alerts
            
        except Exception as e:
            error_msg = f"Error getting alerts: {str(e)}"
            logger.error(error_msg, exc_info=True)
            return []
    
    @staticmethod
    def check_and_trigger_alerts(account_id: str, broker) -> List[Dict[str, Any]]:
        """Check alerts against current conditions and trigger if needed."""
        try:
            from backend.db_pool import get_db_connection
            import psycopg2
            
            conn = get_db_connection()
            cursor = conn.cursor()
            
            # Get all active, non-triggered alerts
            cursor.execute("""
                SELECT id, alert_type, symbol, condition_type, threshold_value, message
                FROM trade_control.alerts 
                WHERE account_id = %s AND is_active = true AND is_triggered = false
            """, (account_id,))
            
            alerts = cursor.fetchall()
            triggered_alerts = []
            
            for alert_row in alerts:
                alert_id, alert_type, symbol, condition_type, threshold_value, message = alert_row
                
                # Get current value based on alert type
                current_value = None
                should_trigger = False
                
                if alert_type == 'equity':
                    # Check equity
                    account_info = broker.get_account_info()
                    if account_info:
                        current_value = account_info.equity
                        
                        if condition_type == 'above' and current_value > threshold_value:
                            should_trigger = True
                        elif condition_type == 'below' and current_value < threshold_value:
                            should_trigger = True
                        elif condition_type == 'equal' and abs(current_value - threshold_value) < 0.01:
                            should_trigger = True
                
                elif alert_type == 'price' and symbol:
                    # Check price for specific symbol
                    tick = broker.get_tick(symbol)
                    if tick:
                        current_value = tick.bid if tick.bid > 0 else tick.ask
                        
                        if condition_type == 'above' and current_value > threshold_value:
                            should_trigger = True
                        elif condition_type == 'below' and current_value < threshold_value:
                            should_trigger = True
                        elif condition_type == 'equal' and abs(current_value - threshold_value) < 0.00001:
                            should_trigger = True
                
                # If alert should trigger, mark it and create notification
                if should_trigger:
                    # Update alert as triggered
                    cursor.execute("""
                        UPDATE trade_control.alerts 
                        SET is_triggered = true, triggered_at = now()
                        WHERE id = %s
                    """, (alert_id,))
                    
                    # Create notification
                    title = f"{alert_type.title()} Alert"
                    if not message:
                        if alert_type == 'equity':
                            message = f"Equity {condition_type} {threshold_value:.2f} (Current: {current_value:.2f})"
                        elif alert_type == 'price':
                            message = f"{symbol} price {condition_type} {threshold_value} (Current: {current_value})"
                        else:
                            message = f"{alert_type} condition met"
                    
                    cursor.execute("""
                        INSERT INTO trade_control.alert_notifications 
                        (account_id, alert_id, title, message, notification_type)
                        VALUES (%s, %s, %s, %s, %s)
                    """, (account_id, alert_id, title, message, 'alert'))
                    
                    triggered_alerts.append({
                        'alert_id': alert_id,
                        'alert_type': alert_type,
                        'symbol': symbol,
                        'current_value': current_value,
                        'threshold_value': threshold_value,
                        'message': message
                    })
            
            conn.commit()
            cursor.close()
            conn.close()
            
            if triggered_alerts:
                logger.info(f"Triggered {len(triggered_alerts)} alerts for account {account_id}")
            
            return triggered_alerts
            
        except Exception as e:
            error_msg = f"Error checking alerts: {str(e)}"
            logger.error(error_msg, exc_info=True)
            return []
    
    @staticmethod
    def get_unread_notifications(account_id: str, limit: int = 50) -> List[Dict[str, Any]]:
        """Get unread notifications for an account."""
        try:
            from backend.db_pool import get_db_connection
            import psycopg2
            
            conn = get_db_connection()
            cursor = conn.cursor()
            
            cursor.execute("""
                SELECT n.id, n.title, n.message, n.notification_type, n.created_at,
                       a.alert_type, a.symbol
                FROM trade_control.alert_notifications n
                LEFT JOIN trade_control.alerts a ON n.alert_id = a.id
                WHERE n.account_id = %s AND n.is_read = false AND n.is_dismissed = false
                ORDER BY n.created_at DESC
                LIMIT %s
            """, (account_id, limit))
            
            notifications = []
            for row in cursor.fetchall():
                notifications.append({
                    'id': row[0],
                    'title': row[1],
                    'message': row[2],
                    'notification_type': row[3],
                    'created_at': row[4],
                    'alert_type': row[5],
                    'symbol': row[6]
                })
            
            cursor.close()
            conn.close()
            
            return notifications
            
        except Exception as e:
            error_msg = f"Error getting notifications: {str(e)}"
            logger.error(error_msg, exc_info=True)
            return []
    
    @staticmethod
    def mark_notification_read(notification_id: int) -> bool:
        """Mark a notification as read."""
        try:
            from backend.db_pool import get_db_connection
            import psycopg2
            
            conn = get_db_connection()
            cursor = conn.cursor()
            
            cursor.execute("""
                UPDATE trade_control.alert_notifications 
                SET is_read = true, read_at = now()
                WHERE id = %s
            """, (notification_id,))
            
            success = cursor.rowcount > 0
            conn.commit()
            
            cursor.close()
            conn.close()
            
            return success
            
        except Exception as e:
            error_msg = f"Error marking notification read: {str(e)}"
            logger.error(error_msg, exc_info=True)
            return False
    
    @staticmethod
    def dismiss_notification(notification_id: int) -> bool:
        """Dismiss a notification."""
        try:
            from backend.db_pool import get_db_connection
            import psycopg2
            
            conn = get_db_connection()
            cursor = conn.cursor()
            
            cursor.execute("""
                UPDATE trade_control.alert_notifications 
                SET is_dismissed = true
                WHERE id = %s
            """, (notification_id,))
            
            success = cursor.rowcount > 0
            conn.commit()
            
            cursor.close()
            conn.close()
            
            return success
            
        except Exception as e:
            error_msg = f"Error dismissing notification: {str(e)}"
            logger.error(error_msg, exc_info=True)
            return False
    
    @staticmethod
    def delete_alert(alert_id: int, account_id: str) -> bool:
        """Delete an alert."""
        try:
            from backend.db_pool import get_db_connection
            import psycopg2
            
            conn = get_db_connection()
            cursor = conn.cursor()
            
            cursor.execute("""
                DELETE FROM trade_control.alerts 
                WHERE id = %s AND account_id = %s
            """, (alert_id, account_id))
            
            success = cursor.rowcount > 0
            conn.commit()
            
            cursor.close()
            conn.close()
            
            return success
            
        except Exception as e:
            error_msg = f"Error deleting alert: {str(e)}"
            logger.error(error_msg, exc_info=True)
            return False
    
    @staticmethod
    def cleanup_old_notifications(account_id: str, days: int = 30) -> int:
        """Clean up old notifications."""
        try:
            from backend.db_pool import get_db_connection
            import psycopg2
            
            conn = get_db_connection()
            cursor = conn.cursor()
            
            cutoff_date = datetime.now() - timedelta(days=days)
            
            cursor.execute("""
                DELETE FROM trade_control.alert_notifications 
                WHERE account_id = %s AND created_at < %s
            """, (account_id, cutoff_date))
            
            deleted_count = cursor.rowcount
            conn.commit()
            
            cursor.close()
            conn.close()
            
            if deleted_count > 0:
                logger.info(f"Cleaned up {deleted_count} old notifications for account {account_id}")
            
            return deleted_count
            
        except Exception as e:
            error_msg = f"Error cleaning up notifications: {str(e)}"
            logger.error(error_msg, exc_info=True)
            return 0
    
    @staticmethod
    def disable_all_alerts(account_id: str) -> bool:
        """Disable all active alerts for an account."""
        try:
            from backend.db_pool import get_db_connection
            import psycopg2
            
            conn = get_db_connection()
            cursor = conn.cursor()
            
            cursor.execute("""
                UPDATE trade_control.alerts 
                SET is_active = false
                WHERE account_id = %s AND is_active = true
            """, (account_id,))
            
            updated_count = cursor.rowcount
            conn.commit()
            
            cursor.close()
            conn.close()
            
            if updated_count > 0:
                logger.info(f"Disabled {updated_count} alerts for account {account_id}")
            
            return True
            
        except Exception as e:
            error_msg = f"Error disabling alerts: {str(e)}"
            logger.error(error_msg, exc_info=True)
            return False