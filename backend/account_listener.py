"""
Account Listener - Maintains broker connection without running strategy logic.

This class provides a lightweight wrapper around broker connections that:
- Keeps the broker connection alive
- Provides access to account data, trades, history, charts
- Allows manual trading through the UI
- Does NOT run any automated strategy logic

When user clicks START, this is replaced by BotRunner which loads and executes strategy.py
"""
import logging
import threading
import time
from typing import Optional

logger = logging.getLogger("AccountListener")


class AccountListener:
    """
    Lightweight listener that maintains broker connection without strategy logic.
    Used when account is connected but bot is not started.
    """
    
    def __init__(self, account_id: str, broker_adapter):
        """
        Initialize account listener.
        
        Args:
            account_id: Unique identifier for the account
            broker_adapter: MT5Adapter or CTraderAdapter instance
        """
        self.account_id = account_id
        self.broker_adapter = broker_adapter
        self.name = account_id
        
        # Bot-compatible attributes (for compatibility with existing endpoints)
        self.trading_is_globally_enabled = False  # Always False - no strategy running
        self.manual_pause_active = False
        self.silent_trades = set()
        self.strategy = None  # No strategy loaded
        
        # Thread management
        self.thread = None
        self.running = False
        
        logger.info(f"AccountListener created for {account_id} (no strategy logic)")
    
    def set_trading_enabled(self, enabled: bool):
        """
        Set trading enabled flag.
        Note: AccountListener never runs strategy, so this just updates the flag.
        To actually start automated trading, user must click START which creates BotRunner.
        """
        self.trading_is_globally_enabled = enabled
        logger.info(f"AccountListener {self.account_id}: trading_enabled set to {enabled} (no strategy will run)")
    
    def set_manual_pause(self, paused: bool):
        """Set manual pause state (for compatibility)."""
        self.manual_pause_active = paused
        logger.info(f"AccountListener {self.account_id}: manual_pause set to {paused}")
    
    def _run_loop(self):
        """
        Lightweight loop that just keeps the connection alive.
        Does NOT run any strategy logic.
        """
        logger.info(f"AccountListener {self.account_id} loop started (no strategy)")
        self.running = True
        
        loop_count = 0
        last_heartbeat = time.time()
        heartbeat_interval = 60  # Log heartbeat every 60 seconds
        
        while self.running:
            try:
                loop_count += 1
                current_time = time.time()
                
                # Periodic heartbeat
                if current_time - last_heartbeat >= heartbeat_interval:
                    try:
                        if self.broker_adapter and hasattr(self.broker_adapter, 'get_account_info'):
                            account_info = self.broker_adapter.get_account_info()
                            if account_info:
                                logger.info(
                                    f"💓 AccountListener {self.account_id} - "
                                    f"Balance: ${account_info.balance:.2f}, "
                                    f"Equity: ${account_info.equity:.2f} "
                                    f"(No strategy running)"
                                )
                            else:
                                logger.info(f"💓 AccountListener {self.account_id} - Connection alive (No strategy)")
                        else:
                            logger.info(f"💓 AccountListener {self.account_id} - Loop: {loop_count} (No strategy)")
                    except Exception as e:
                        logger.debug(f"Heartbeat error: {e}")
                    last_heartbeat = current_time
                
                # Check connection health (but don't break - MT5 is_connected() can be unreliable)
                # The connection might still work even if is_connected() returns False
                if self.broker_adapter and hasattr(self.broker_adapter, 'is_connected'):
                    if not self.broker_adapter.is_connected():
                        logger.debug(f"Broker is_connected() returned False for {self.account_id}, but continuing (connection may still work)")
                
                # Sleep for 5 seconds (less frequent than bot since no strategy to run)
                time.sleep(5)
                
            except KeyboardInterrupt:
                break
            except Exception as e:
                logger.error(f"Error in AccountListener loop for {self.account_id}: {e}", exc_info=True)
                time.sleep(10)
        
        logger.info(f"AccountListener {self.account_id} loop stopped")
        self.running = False
    
    def start(self):
        """Start the listener in a background thread."""
        if self.thread and self.thread.is_alive():
            logger.warning(f"AccountListener {self.account_id} already running")
            return
        
        self.thread = threading.Thread(target=self._run_loop, daemon=True)
        self.thread.start()
        logger.info(f"AccountListener {self.account_id} started (connection alive, no strategy)")
    
    def stop(self):
        """Stop the listener."""
        self.running = False
        if self.thread:
            self.thread.join(timeout=5)
        logger.info(f"AccountListener {self.account_id} stopped")
    
    def is_running(self) -> bool:
        """Check if listener is running."""
        return self.running and self.thread and self.thread.is_alive()

