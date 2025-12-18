"""
Silent mode module - handles silent trade management.
Separated from logic for reusability.
"""
import logging
from typing import Set, Callable


class SilentMode:
    """Manages silent mode and silent trade tracking."""
    
    def __init__(self, logger: logging.Logger, save_state_callback: Callable):
        self.logger = logger
        self.save_state_callback = save_state_callback
        self.silent_mode_enabled = False
        self.silent_trades: Set[int] = set()
    
    def is_enabled(self) -> bool:
        """Check if silent mode is enabled."""
        return self.silent_mode_enabled
    
    def set_enabled(self, enabled: bool):
        """Enable or disable silent mode."""
        if self.silent_mode_enabled == enabled:
            return
        
        self.silent_mode_enabled = enabled
        
        if enabled:
            self.logger.info("🔇 Silent Mode ENABLED. User trades will be ignored by the bot.")
        else:
            self.logger.info("🔔 Silent Mode DISABLED. All trades will be monitored again.")
            self.silent_trades.clear()
        
        self.save_state()
    
    def add_silent_trade(self, ticket: int):
        """Add a trade to the silent list."""
        self.silent_trades.add(ticket)
        self.save_state()
    
    def remove_silent_trade(self, ticket: int):
        """Remove a trade from the silent list."""
        self.silent_trades.discard(ticket)
        self.save_state()
    
    def is_silent_trade(self, ticket: int) -> bool:
        """Check if a trade is silent."""
        return ticket in self.silent_trades
    
    def get_silent_trades(self) -> Set[int]:
        """Get all silent trade tickets."""
        return self.silent_trades.copy()
    
    def clear_silent_trades(self):
        """Clear all silent trades."""
        self.silent_trades.clear()
        self.save_state()
    
    def load_state(self, enabled: bool, tickets: Set[int]):
        """Load silent mode state."""
        self.silent_mode_enabled = enabled
        self.silent_trades = tickets.copy()
    
    def save_state(self):
        """Save silent mode state."""
        self.save_state_callback(self.silent_mode_enabled, list(self.silent_trades))
    
    def auto_tag_manual_trades(self, positions: list, is_bot_managed: Callable):
        """Automatically tag user-managed trades as silent."""
        if not self.silent_mode_enabled:
            return
        
        for pos in positions:
            if pos.ticket in self.silent_trades:
                continue
            if is_bot_managed(pos):
                continue
            self.add_silent_trade(pos.ticket)
            self.logger.info(f"🔇 Silent Mode: Ticket {pos.ticket} marked as user-managed.")

