"""
Close Actions Module
Independent close operations that work with or without bot running.
"""

import logging
from typing import Optional

logger = logging.getLogger("manipulai")


def close_sells(account_id: str, broker) -> dict:
    """
    Close all SELL positions for an account.
    Works independently of bot/strategy.
    
    Args:
        account_id: Account ID
        broker: Broker adapter instance
        
    Returns:
        dict: {'success': bool, 'closed': int, 'errors': list}
    """
    try:
        positions = broker.get_positions()
        sell_positions = [p for p in positions if p.type == 1]  # type 1 = SELL
        
        closed = 0
        errors = []
        
        for pos in sell_positions:
            try:
                if broker.close_position(pos.ticket):
                    closed += 1
                    logger.info(f"Closed SELL position {pos.ticket} for account {account_id}")
                else:
                    errors.append(f"Failed to close position {pos.ticket}")
            except Exception as e:
                error_msg = f"Error closing position {pos.ticket}: {str(e)}"
                errors.append(error_msg)
                logger.error(error_msg)
        
        return {
            'success': closed > 0,
            'closed': closed,
            'total': len(sell_positions),
            'errors': errors
        }
    except Exception as e:
        logger.error(f"Error in close_sells for account {account_id}: {e}", exc_info=True)
        return {'success': False, 'closed': 0, 'total': 0, 'errors': [str(e)]}


def close_buys(account_id: str, broker) -> dict:
    """
    Close all BUY positions for an account.
    Works independently of bot/strategy.
    
    Args:
        account_id: Account ID
        broker: Broker adapter instance
        
    Returns:
        dict: {'success': bool, 'closed': int, 'errors': list}
    """
    try:
        positions = broker.get_positions()
        buy_positions = [p for p in positions if p.type == 0]  # type 0 = BUY
        
        closed = 0
        errors = []
        
        for pos in buy_positions:
            try:
                if broker.close_position(pos.ticket):
                    closed += 1
                    logger.info(f"Closed BUY position {pos.ticket} for account {account_id}")
                else:
                    errors.append(f"Failed to close position {pos.ticket}")
            except Exception as e:
                error_msg = f"Error closing position {pos.ticket}: {str(e)}"
                errors.append(error_msg)
                logger.error(error_msg)
        
        return {
            'success': closed > 0,
            'closed': closed,
            'total': len(buy_positions),
            'errors': errors
        }
    except Exception as e:
        logger.error(f"Error in close_buys for account {account_id}: {e}", exc_info=True)
        return {'success': False, 'closed': 0, 'total': 0, 'errors': [str(e)]}


def close_all(account_id: str, broker, debug: bool = False) -> dict:
    """
    Close all positions for an account.
    Works independently of bot/strategy.

    Args:
        account_id: Account ID
        broker: Broker adapter instance
        debug: If True, include per-ticket 'details' list with status for each position

    Returns:
        dict: {'success': bool, 'closed': int, 'total': int, 'errors': list, 'details': list}
    """
    try:
        positions = broker.get_positions()

        closed = 0
        errors = []
        details = []

        for pos in positions:
            try:
                ticket = getattr(pos, 'ticket', None)
                symbol = getattr(pos, 'symbol', None)
                logger.info(f"Attempting to close position {ticket} (symbol={symbol}) for account {account_id}")
                result = broker.close_position(ticket)

                details.append({
                    'ticket': ticket,
                    'symbol': symbol,
                    'closed': bool(result)
                })

                if result:
                    closed += 1
                    logger.info(f"Closed position {ticket} for account {account_id}")
                else:
                    err = f"Failed to close position {ticket}"
                    errors.append(err)
                    logger.warning(err)
            except Exception as e:
                error_msg = f"Error closing position {ticket}: {str(e)}"
                errors.append(error_msg)
                details.append({'ticket': ticket, 'symbol': symbol, 'closed': False, 'error': str(e)})
                logger.error(error_msg, exc_info=True)

        result = {
            'success': closed > 0,
            'closed': closed,
            'total': len(positions),
            'errors': errors,
            'details': details
        }

        return result
    except Exception as e:
        logger.error(f"Error in close_all for account {account_id}: {e}", exc_info=True)
        return {'success': False, 'closed': 0, 'total': 0, 'errors': [str(e)], 'details': []}


def close_position(account_id: str, broker, ticket: int) -> dict:
    """
    Close a specific position by ticket.
    Works independently of bot/strategy.
    
    Args:
        account_id: Account ID
        broker: Broker adapter instance
        ticket: Position ticket number
        
    Returns:
        dict: {'success': bool, 'ticket': int, 'error': Optional[str]}
    """
    try:
        if broker.close_position(ticket):
            logger.info(f"Closed position {ticket} for account {account_id}")
            return {'success': True, 'ticket': ticket, 'error': None}
        else:
            error_msg = f"Failed to close position {ticket}"
            logger.error(error_msg)
            return {'success': False, 'ticket': ticket, 'error': error_msg}
    except Exception as e:
        error_msg = f"Error closing position {ticket}: {str(e)}"
        logger.error(error_msg, exc_info=True)
        return {'success': False, 'ticket': ticket, 'error': error_msg}

