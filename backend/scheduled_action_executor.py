"""
Scheduled Action Executor
Executes scheduled actions when trading resumes.
Works independently of strategy.py - can be called from anywhere.
"""

import logging
from typing import Optional
from backend.bot_bridge import get_controller
from backend.trading_actions import (
    close_sells, close_buys, close_all, close_position,
    execute_buy, execute_sell,
    hedge, quick_recovery, hedged_pause, ultimate_hedge,
    set_alert, stop_alert, modify_sl_tp
)

logger = logging.getLogger("manipulai")


def execute_scheduled_actions(account_id: str, broker) -> dict:
    """
    Execute all scheduled actions for an account.
    This is called when trading resumes (market opens).
    
    Args:
        account_id: Account ID
        broker: Broker adapter instance
        symbol: Trading symbol (default: 'XAUUSD')
        
    Returns:
        dict: {'executed': int, 'results': dict, 'errors': list}
    """
    controller = get_controller()
    if not controller:
        logger.error("BotController not available, cannot execute scheduled actions.")
        return {'executed': 0, 'results': {}, 'errors': ['BotController not available']}
    
    scheduled_actions_list = controller.get_scheduled_actions(account_id)
    if not scheduled_actions_list:
        return {'executed': 0, 'results': {}, 'errors': []}

    logger.info(f"Executing {len(scheduled_actions_list)} scheduled actions for account {account_id}")

    executed = 0
    results = {}
    errors = []

    # Iterate over a copy of the list because actions might be removed during iteration
    for action_data in list(scheduled_actions_list):
        action_id = action_data.get('id')
        action_type = action_data.get('type')

        if not action_id or not action_type:
            errors.append(f"Invalid scheduled action data: {action_data}")
            logger.error(f"Invalid scheduled action data found: {action_data}")
            continue

        try:
            params = action_data.get('params', {})
            result = None

            # Get symbol from params if available, otherwise use default
            symbol = params.get('symbol', 'XAUUSD')

            # Execute the appropriate action
            if action_type == 'close_sells':
                result = close_sells(account_id, broker)
            elif action_type == 'close_buys':
                result = close_buys(account_id, broker)
            elif action_type == 'close_all':
                result = close_all(account_id, broker)
            elif action_type == 'buy':
                volume = params.get('volume', 0.01)
                # For market orders, don't use stored price - use current market price
                # Only use stored price if it's explicitly set (for limit orders in future)
                price = None  # Always use current market price for scheduled market orders
                result = execute_buy(account_id, broker, symbol, volume, price)
            elif action_type == 'sell':
                volume = params.get('volume', 0.01)
                # For market orders, don't use stored price - use current market price
                # Only use stored price if it's explicitly set (for limit orders in future)
                price = None  # Always use current market price for scheduled market orders
                result = execute_sell(account_id, broker, symbol, volume, price)
            elif action_type == 'hedge':
                result = hedge(account_id, broker, symbol)
            elif action_type == 'quick_recovery':
                result = quick_recovery(account_id, broker, symbol)
            elif action_type == 'hedged_pause':
                result = hedged_pause(account_id, broker, symbol)
            elif action_type == 'ultimate_hedge':
                result = ultimate_hedge(account_id, broker, symbol)
            elif action_type == 'alert':
                alert_type = params.get('type', 'equity')
                result = set_alert(account_id, broker, symbol, alert_type)
            elif action_type == 'stop_alert':
                result = stop_alert(account_id, broker, symbol)
                    elif action_type == 'modify_sl_tp':
                        ticket = params.get('ticket')
                        sl = params.get('sl')
                        tp = params.get('tp')
                        if ticket is None:
                            errors.append("modify_sl_tp: ticket parameter is required")
                            logger.error("modify_sl_tp scheduled action missing ticket parameter")
                            continue
                        result = modify_sl_tp(account_id, broker, ticket, sl, tp)
                        
                        # Update database status when modification is applied
                        if result.get('success'):
                            from backend.db_pool import get_db_connection, USE_POOL
                            if USE_POOL:
                                try:
                                    with get_db_connection() as conn:
                                        with conn.cursor() as cur:
                                            cur.execute("""
                                                UPDATE trade_control.pending_sl_tp_modifications
                                                SET status = 'applied', applied_at = NOW(), updated_at = NOW()
                                                WHERE account_id = %s AND ticket = %s AND action_id = %s
                                            """, (account_id, ticket, action_id))
                                            conn.commit()
                                except Exception as e:
                                    logger.warning(f"Failed to update TP/SL status in database: {e}")

                    elif action_type == 'close_trade':
                        ticket = params.get('ticket')
                        if ticket is None:
                            errors.append("close_trade: ticket parameter is required")
                            logger.error("close_trade scheduled action missing ticket parameter")
                            continue

                        # Check if TP is specified in params and try to apply it before closing
                        close_tp = params.get('tp')
                        if close_tp is not None:
                            logger.info(f"Attempting to set TP {close_tp} for trade {ticket} before closing.")
                            tp_modify_result = modify_sl_tp(account_id, broker, ticket, sl=None, tp=close_tp)
                            if not tp_modify_result['success']:
                                logger.warning(f"Failed to set TP {close_tp} for trade {ticket} before closing: {tp_modify_result.get('error', 'Unknown error')}")
                                # Even if TP modification fails, proceed with closing unless it's a critical error

                        result = close_position(account_id, broker, ticket)

                        # If close successful, remove any pending sl/tp modifications for this ticket
                        if result.get('success'):
                            from backend.db_pool import get_db_connection, USE_POOL
                            if USE_POOL:
                                try:
                                    with get_db_connection() as conn:
                                        with conn.cursor() as cur:
                                            cur.execute("DELETE FROM trade_control.pending_sl_tp_modifications WHERE account_id = %s AND ticket = %s", (account_id, ticket))
                                            conn.commit()
                                except Exception as e:
                                    logger.warning(f"Failed to clear pending TP/SL from database for closed trade {ticket}: {e}")
            else:
                logger.warning(f"Unknown action type: {action_type}")
                errors.append(f"Unknown action type: {action_type}")
                continue
            
            if result and result.get('success'):
                executed += 1
                results[action_type] = result
                # Remove from scheduled actions after successful execution
                controller.remove_scheduled_action(account_id, action_id)

                # Mark as executed in database
                try:
                    from backend.scheduled_actions_db import mark_action_executed
                    from backend.db_pool import USE_POOL
                    if USE_POOL:
                        mark_action_executed(action_id, success=True)
                except Exception as e:
                    logger.warning(f"Failed to mark action as executed in database: {e}")

                logger.info(f"Successfully executed scheduled action '{action_type}' (ID: {action_id}) for account {account_id}")
            else:
                error_msg = result.get('error', 'Unknown error') if result else 'No result returned'
                errors.append(f"{action_type} (ID: {action_id}): {error_msg}")

                # Mark as failed in database
                try:
                    from backend.scheduled_actions_db import mark_action_executed
                    from backend.db_pool import USE_POOL
                    if USE_POOL:
                        mark_action_executed(action_id, success=False, error_message=error_msg)
                except Exception as e:
                    logger.warning(f"Failed to mark action as failed in database: {e}")

                logger.error(f"Failed to execute scheduled action '{action_type}' (ID: {action_id}) for account {account_id}: {error_msg}")
                
                # For market orders (buy/sell), if price-related error, keep scheduled for retry
                # The next execution cycle will use current market price (price=None)
                if action_type in ('buy', 'sell'):
                    price_error_keywords = ['price', 'slippage', 'off quotes', 'invalid price', 'no quotes', 'market closed']
                    if any(keyword in error_msg.lower() for keyword in price_error_keywords):
                        logger.info(f"Price-related error for {action_type} (ID: {action_id}), will retry on next execution cycle with current market price")
                        # Keep action scheduled for retry - don't remove it
                        continue
                
                # For other actions or non-price errors, keep scheduled for potential retry
                # Only remove if explicitly successful
                
        except Exception as e:
            error_msg = f"Error executing scheduled action '{action_type}' (ID: {action_id}): {str(e)}"
            errors.append(error_msg)
            logger.error(error_msg, exc_info=True)

            # Mark as failed in database
            try:
                from backend.scheduled_actions_db import mark_action_executed
                from backend.db_pool import USE_POOL
                if USE_POOL:
                    mark_action_executed(action_id, success=False, error_message=error_msg)
            except Exception as db_error:
                logger.warning(f"Failed to mark action as failed in database: {db_error}")

            # Keep scheduled for retry on exception
    
    logger.info(f"Executed {executed}/{len(scheduled_actions_list)} scheduled actions for account {account_id}")
    return {'executed': executed, 'results': results, 'errors': errors}

