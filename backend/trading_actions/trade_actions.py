"""
Trade Actions Module
Independent buy/sell operations that work with or without bot running.
"""

import logging
from typing import Optional

logger = logging.getLogger("manipulai")


def execute_buy(account_id: str, broker, symbol: str, volume: float, price: Optional[float] = None) -> dict:
    """
    Execute a BUY trade.
    Works independently of bot/strategy.
    
    Args:
        account_id: Account ID
        broker: Broker adapter instance
        symbol: Trading symbol (e.g., 'XAUUSD')
        volume: Trade volume
        price: Optional price (if None, uses market price)
        
    Returns:
        dict: {'success': bool, 'ticket': Optional[int], 'error': Optional[str]}
    """
    try:
        # Get current price if not provided
        if price is None:
            tick = broker.get_tick(symbol)
            if not tick:
                return {'success': False, 'ticket': None, 'error': 'Could not get current price'}
            price = tick.ask
        
        # Execute buy order
        result = broker.open_position(
            symbol=symbol,
            order_type=0,  # 0 = BUY
            volume=volume,
            price=price
        )
        
        if result and result.success:
            logger.info(f"Executed BUY trade for account {account_id}: {symbol} {volume} @ {price}, ticket: {result.ticket}")
            return {'success': True, 'ticket': result.ticket, 'error': None}
        else:
            error_msg = result.error if result else 'Unknown error'
            logger.error(f"Failed to execute BUY trade for account {account_id}: {error_msg}")
            return {'success': False, 'ticket': None, 'error': error_msg}
    except Exception as e:
        error_msg = f"Error executing BUY trade: {str(e)}"
        logger.error(error_msg, exc_info=True)
        return {'success': False, 'ticket': None, 'error': error_msg}


def execute_sell(account_id: str, broker, symbol: str, volume: float, price: Optional[float] = None) -> dict:
    """
    Execute a SELL trade.
    Works independently of bot/strategy.
    
    Args:
        account_id: Account ID
        broker: Broker adapter instance
        symbol: Trading symbol (e.g., 'XAUUSD')
        volume: Trade volume
        price: Optional price (if None, uses market price)
        
    Returns:
        dict: {'success': bool, 'ticket': Optional[int], 'error': Optional[str]}
    """
    try:
        # Get current price if not provided
        if price is None:
            tick = broker.get_tick(symbol)
            if not tick:
                return {'success': False, 'ticket': None, 'error': 'Could not get current price'}
            price = tick.bid
        
        # Execute sell order
        result = broker.open_position(
            symbol=symbol,
            order_type=1,  # 1 = SELL
            volume=volume,
            price=price
        )
        
        if result and result.success:
            logger.info(f"Executed SELL trade for account {account_id}: {symbol} {volume} @ {price}, ticket: {result.ticket}")
            return {'success': True, 'ticket': result.ticket, 'error': None}
        else:
            error_msg = result.error if result else 'Unknown error'
            logger.error(f"Failed to execute SELL trade for account {account_id}: {error_msg}")
            return {'success': False, 'ticket': None, 'error': error_msg}
    except Exception as e:
        error_msg = f"Error executing SELL trade: {str(e)}"
        logger.error(error_msg, exc_info=True)
        return {'success': False, 'ticket': None, 'error': error_msg}

