"""
Position management module - handles all position operations.
Adapted to use BrokerAdapter instead of direct MT5 calls.
"""
import logging
from typing import Optional, List, Tuple
from core.broker_adapter import BrokerAdapter, OrderDirection, Position


class PositionManager:
    """Manages position operations."""
    
    def __init__(self, broker: BrokerAdapter, symbol: str, logger: logging.Logger):
        self.broker = broker
        self.symbol = symbol
        self.logger = logger
    
    def get_positions(self, symbol: Optional[str] = None, include_silent: bool = False, 
                     silent_trades: set = None) -> List[Position]:
        """Get open positions with optional filtering."""
        target_symbol = symbol or self.symbol
        positions = self.broker.get_positions(symbol=target_symbol)
        if not positions:
            return []
        
        positions_list = list(positions)
        
        if include_silent:
            return positions_list
        
        if silent_trades:
            filtered = [pos for pos in positions_list if pos.ticket not in silent_trades]
            return filtered
        
        return positions_list
    
    def get_positions_by_magic(self, magic_number: int, include_silent: bool = False,
                              silent_trades: set = None) -> List[Position]:
        """Get positions filtered by magic number."""
        positions = self.get_positions(include_silent=include_silent, silent_trades=silent_trades)
        if not positions:
            return []
        return [p for p in positions if p.magic == magic_number]
    
    def get_position_by_ticket(self, ticket: int) -> Optional[Position]:
        """Get a position by ticket ID."""
        return self.broker.get_position_by_ticket(ticket)
    
    def close_position(self, position: Position, reason: str, partial_volume: Optional[float] = None) -> bool:
        """Close a position."""
        # First verify the position still exists
        current_pos = self.get_position_by_ticket(position.ticket)
        if not current_pos:
            self.logger.warning(f"Position {position.ticket} no longer exists (already closed?)")
            return True  # Consider it a success since it's already closed
        
        volume_to_close = partial_volume if partial_volume is not None else position.volume
        
        success = self.broker.close_position(position.ticket, volume_to_close)
        
        if success:
            log_action = "partially closed" if partial_volume else "closed"
            self.logger.info(f"Successfully {log_action} position {position.ticket} for reason: {reason}")
        else:
            self.logger.error(f"Failed to close position {position.ticket}")
        
        return success
    
    def close_all_positions(self, reason: str, include_silent: bool = False, 
                           silent_trades: set = None):
        """Close all positions on the symbol."""
        positions = self.get_positions(include_silent=include_silent, silent_trades=silent_trades)
        for pos in positions:
            self.close_position(pos, reason)
    
    def close_positions_by_magic(self, magic_number: int, reason: str, 
                                include_silent: bool = False, silent_trades: set = None):
        """Close all positions with a specific magic number."""
        positions = self.get_positions_by_magic(magic_number, include_silent, silent_trades)
        for pos in positions:
            self.close_position(pos, reason)
    
    def modify_position_sltp(self, ticket: int, sl_price: Optional[float] = None,
                            tp_price: Optional[float] = None) -> Tuple[bool, str]:
        """Modify SL/TP for a position."""
        position = self.get_position_by_ticket(ticket)
        if not position:
            return False, f"Position {ticket} not found or already closed."
        
        symbol_info = self.broker.get_symbol_info(position.symbol)
        if not symbol_info:
            return False, f"Could not get symbol info for {position.symbol}"
        
        tick = self.broker.get_tick(position.symbol)
        if not tick:
            return False, f"Could not get current tick for {position.symbol}"
        
        # Convert position type to OrderDirection for validation
        direction = OrderDirection.BUY if position.type == 0 else OrderDirection.SELL
        current_price = tick.ask if direction == OrderDirection.BUY else tick.bid
        entry_price = position.price_open
        point = symbol_info.point
        stops_level = max(symbol_info.trade_stops_level * point, point) if symbol_info.trade_stops_level > 0 else point
        
        new_sl = sl_price if sl_price is not None else position.sl
        new_tp = tp_price if tp_price is not None else position.tp
        
        # Validate SL
        if new_sl > 0:
            if direction == OrderDirection.BUY:
                if new_sl >= entry_price:
                    return False, f"SL must be below entry price ({entry_price:.2f}) for BUY trades."
                if new_sl >= (current_price - stops_level):
                    min_sl = current_price - stops_level
                    return False, f"SL too close to current price. Minimum SL: {min_sl:.2f}"
            else:  # SELL
                if new_sl <= entry_price:
                    return False, f"SL must be above entry price ({entry_price:.2f}) for SELL trades."
                if new_sl <= (current_price + stops_level):
                    min_sl = current_price + stops_level
                    return False, f"SL too close to current price. Minimum SL: {min_sl:.2f}"
        
        # Validate TP
        if new_tp > 0:
            if direction == OrderDirection.BUY:
                if new_tp <= entry_price:
                    return False, f"TP must be above entry price ({entry_price:.2f}) for BUY trades."
                if new_tp <= (current_price + stops_level):
                    min_tp = current_price + stops_level
                    return False, f"TP too close to current price. Minimum TP: {min_tp:.2f}"
            else:  # SELL
                if new_tp >= entry_price:
                    return False, f"TP must be below entry price ({entry_price:.2f}) for SELL trades."
                if new_tp >= (current_price - stops_level):
                    min_tp = current_price - stops_level
                    return False, f"TP too close to current price. Minimum TP: {min_tp:.2f}"
        
        # Modify via broker adapter
        success = self.broker.modify_position(ticket, new_sl if new_sl > 0 else None, new_tp if new_tp > 0 else None)
        
        if success:
            return True, ""
        else:
            return False, "Broker error modifying position"

