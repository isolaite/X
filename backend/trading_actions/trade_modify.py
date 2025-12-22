"""
Trade Modify Actions Module
Independent trade modification operations (S/L, T/P) that work with or without bot running.
"""

import logging
from typing import Optional

logger = logging.getLogger("manipulai")


def modify_sl_tp(account_id: str, broker, ticket: int, sl: Optional[float] = None, tp: Optional[float] = None) -> dict:
    """
    Modify Stop Loss and/or Take Profit for a position.
    Works independently of bot/strategy.
    
    Args:
        account_id: Account ID
        broker: Broker adapter instance
        ticket: Position ticket number
        sl: New Stop Loss price (absolute price level)
        tp: New Take Profit price (absolute price level)
        
    Returns:
        dict: {'success': bool, 'ticket': int, 'error': Optional[str]}
    """
    try:
        # Get current position to verify it exists
        positions = broker.get_positions()
        position = next((p for p in positions if p.ticket == ticket), None)
        
        if not position:
            return {'success': False, 'ticket': ticket, 'error': f'Position {ticket} not found'}
        
        # Log the values being sent to MT5
        position_type = 'BUY' if position.type == 0 else 'SELL'
        logger.info(f"Modifying position {ticket}: SL={sl}, TP={tp}, Position type={position_type}, Entry={position.price_open}, Current profit={position.profit}")
        
        # Modify the position
        result = broker.modify_position(
            ticket=ticket,
            sl=sl,
            tp=tp
        )
        
        # Handle different return types: bool or OrderResult object
        if isinstance(result, bool):
            # MT5Adapter returns bool directly
            if result:
                logger.info(f"Modified S/L and/or T/P for position {ticket} for account {account_id}: SL={sl}, TP={tp}")
                return {'success': True, 'ticket': ticket, 'error': None}
            else:
                error_msg = f'MT5 broker returned False when modifying position {ticket}. Check MT5 terminal for details.'
                logger.error(f"Failed to modify S/L/T/P for position {ticket}: {error_msg}")
                return {'success': False, 'ticket': ticket, 'error': error_msg}
        elif result and hasattr(result, 'success') and result.success:
            # OrderResult object with success attribute
            logger.info(f"Modified S/L and/or T/P for position {ticket} for account {account_id}: SL={sl}, TP={tp}")
            return {'success': True, 'ticket': ticket, 'error': None}
        else:
            # Get more detailed error information
            if result:
                error_msg = getattr(result, 'error', None) or getattr(result, 'message', None) or str(result)
            else:
                error_msg = 'Broker returned no result (None)'
            
            if not error_msg or error_msg == 'Unknown error':
                # Try to get more context about why it failed
                error_msg = f'Failed to modify position {ticket}. Result: {result}'
            
            logger.error(f"Failed to modify S/L/T/P for position {ticket}: {error_msg}. Result object: {result}")
            return {'success': False, 'ticket': ticket, 'error': error_msg}
    except Exception as e:
        error_msg = f"Error modifying S/L/T/P for position {ticket}: {str(e)}"
        logger.error(error_msg, exc_info=True)
        return {'success': False, 'ticket': ticket, 'error': error_msg}

