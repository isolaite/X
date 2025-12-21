"""
Alert Actions Module
Independent alert operations that work with or without bot running.
"""

import logging
from typing import Dict, Any

logger = logging.getLogger("manipulai")


def set_alert(account_id: str, broker, symbol: str, alert_type: str = 'equity', 
              condition_type: str = 'above', threshold_value: float = 0.0, 
              message: str = None) -> Dict[str, Any]:
    """
    Set an alert.
    Works independently of bot/strategy.
    
    Args:
        account_id: Account ID
        broker: Broker adapter instance
        symbol: Trading symbol (required for price alerts)
        alert_type: Type of alert ('equity', 'price', 'profit', 'loss')
        condition_type: Condition ('above', 'below', 'equal')
        threshold_value: Threshold value for the alert
        message: Custom message for the alert
        
    Returns:
        dict: {'success': bool, 'message': str, 'alert_id': Optional[int], 'error': Optional[str]}
    """
    try:
        from backend.alerts_db import AlertsDB
        
        # Validate alert parameters
        if alert_type not in ['equity', 'price', 'profit', 'loss']:
            return {'success': False, 'message': None, 'alert_id': None, 'error': 'Invalid alert type'}
        
        if condition_type not in ['above', 'below', 'equal']:
            return {'success': False, 'message': None, 'alert_id': None, 'error': 'Invalid condition type'}
        
        # For price alerts, symbol is required
        if alert_type == 'price' and not symbol:
            return {'success': False, 'message': None, 'alert_id': None, 'error': 'Symbol required for price alerts'}
        
        # Create the alert in database
        result = AlertsDB.create_alert(
            account_id=account_id,
            alert_type=alert_type,
            symbol=symbol if alert_type == 'price' else None,
            condition_type=condition_type,
            threshold_value=threshold_value,
            message=message
        )
        
        if result['success']:
            logger.info(f"Alert created: ID {result['alert_id']} for account {account_id}, type: {alert_type}")
            return {
                'success': True, 
                'message': f'Alert set: {alert_type} {condition_type} {threshold_value}', 
                'alert_id': result['alert_id'],
                'error': None
            }
        else:
            return {
                'success': False, 
                'message': None, 
                'alert_id': None, 
                'error': result['error']
            }
            
    except Exception as e:
        error_msg = f"Error setting alert: {str(e)}"
        logger.error(error_msg, exc_info=True)
        return {'success': False, 'message': None, 'alert_id': None, 'error': error_msg}


def stop_alert(account_id: str, broker, symbol: str = None) -> Dict[str, Any]:
    """
    Stop/disable alerts and optionally close all trades and stop bot.
    This is the emergency stop function.
    
    Args:
        account_id: Account ID
        broker: Broker adapter instance
        symbol: Trading symbol (optional, if provided only stops alerts for this symbol)
        
    Returns:
        dict: {'success': bool, 'message': str, 'error': Optional[str]}
    """
    try:
        from backend.db_pool import get_db_connection
        import psycopg2
        
        # Check if this is an emergency stop alert (close all + stop bot)
        is_emergency_stop = symbol == 'EMERGENCY_STOP'
        
        if is_emergency_stop:
            logger.warning(f"EMERGENCY STOP triggered for account {account_id}")
            
            # Step 1: Close all positions
            try:
                from backend.trading_actions.close_actions import close_all
                close_result = close_all(account_id, broker)
                
                if close_result['success']:
                    logger.info(f"Emergency stop: Closed {close_result['closed']} positions for account {account_id}")
                    trades_message = f"Closed {close_result['closed']} open positions"
                else:
                    logger.error(f"Emergency stop: Failed to close positions: {close_result.get('errors', [])}")
                    trades_message = f"Failed to close some positions: {', '.join(close_result.get('errors', []))}"
            except Exception as e:
                logger.error(f"Emergency stop: Error closing positions: {e}")
                trades_message = f"Error closing positions: {str(e)}"
            
            # Step 2: Stop the bot
            try:
                from backend.app import controller
                stop_result = controller.stop(account_id)
                logger.info(f"Emergency stop: Bot stopped for account {account_id}")
                bot_message = "Bot stopped successfully"
            except Exception as e:
                logger.error(f"Emergency stop: Error stopping bot: {e}")
                bot_message = f"Error stopping bot: {str(e)}"
            
            # Step 3: Create notification for user
            try:
                from backend.db_pool import get_db_connection
                import psycopg2
                
                notification_message = f"EMERGENCY STOP ACTIVATED\n\n{trades_message}\n{bot_message}\n\nAll trading halted for account {account_id}."
                
                # Create notification directly in database
                conn = get_db_connection()
                cursor = conn.cursor()
                
                cursor.execute("""
                    INSERT INTO trade_control.alert_notifications 
                    (account_id, title, message, notification_type)
                    VALUES (%s, %s, %s, %s)
                """, (account_id, 'EMERGENCY STOP', notification_message, 'error'))
                
                conn.commit()
                cursor.close()
                conn.close()
                
                # Mark all existing alerts as inactive
                from backend.alerts_db import AlertsDB
                AlertsDB.disable_all_alerts(account_id)
                
            except Exception as e:
                logger.error(f"Emergency stop: Error creating notification: {e}")
            
            message = f"EMERGENCY STOP: {trades_message}. {bot_message}. All trading halted."
            logger.warning(f"Emergency stop completed for account {account_id}: {message}")
            
        else:
            # Regular alert disable (not emergency stop)
            conn = get_db_connection()
            cursor = conn.cursor()
            
            # Disable alerts (mark as inactive)
            if symbol:
                cursor.execute("""
                    UPDATE trade_control.alerts 
                    SET is_active = false
                    WHERE account_id = %s AND symbol = %s AND is_active = true
                """, (account_id, symbol))
                message = f'Alerts stopped for symbol {symbol}'
            else:
                cursor.execute("""
                    UPDATE trade_control.alerts 
                    SET is_active = false
                    WHERE account_id = %s AND is_active = true
                """, (account_id,))
                message = 'All alerts stopped'
            
            # Also trigger immediate alert check to handle any pending conditions
            AlertsDB.check_and_trigger_alerts(account_id, broker)
            
            conn.commit()
            cursor.close()
            conn.close()
            
            logger.info(f"Alerts disabled for account {account_id}")
        
        return {'success': True, 'message': message, 'error': None}
        
    except Exception as e:
        error_msg = f"Error in stop alert: {str(e)}"
        logger.error(error_msg, exc_info=True)
        return {'success': False, 'message': None, 'error': error_msg}


def check_alerts(account_id: str, broker) -> Dict[str, Any]:
    """
    Check all active alerts and trigger any that meet their conditions.
    
    Args:
        account_id: Account ID
        broker: Broker adapter instance
        
    Returns:
        dict: {'success': bool, 'triggered_alerts': List[Dict], 'error': Optional[str]}
    """
    try:
        from backend.alerts_db import AlertsDB
        
        triggered_alerts = AlertsDB.check_and_trigger_alerts(account_id, broker)
        
        return {
            'success': True,
            'triggered_alerts': triggered_alerts,
            'error': None
        }
        
    except Exception as e:
        error_msg = f"Error checking alerts: {str(e)}"
        logger.error(error_msg, exc_info=True)
        return {
            'success': False,
            'triggered_alerts': [],
            'error': error_msg
        }

