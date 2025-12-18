"""
Bot Runner - Creates and runs bot instances with strategy logic.
"""
import os
import sys
import threading
import time
import logging
from pathlib import Path
from typing import Optional
from dotenv import load_dotenv

# Add PRINCESS_LIVE to path if available
PRINCESS_LIVE_PATH = Path(__file__).resolve().parents[1] / "PRINCESS_LIVE"
if PRINCESS_LIVE_PATH.exists() and str(PRINCESS_LIVE_PATH) not in sys.path:
    sys.path.insert(0, str(PRINCESS_LIVE_PATH))

# Add root directory to path for imports
ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

logger = logging.getLogger("BotRunner")


class BotRunner:
    """Runs a bot instance with strategy logic in a background thread."""
    
    def __init__(self, account_id: str, broker_adapter, strategy_path: Optional[str] = None):
        self.account_id = account_id
        self.broker_adapter = broker_adapter
        self.strategy_path = strategy_path
        self.strategy = None
        self.thread = None
        self.running = False
        self.trading_is_globally_enabled = False
        self.manual_pause_active = False
        self.silent_trades = set()
        self.name = account_id
        
    def set_trading_enabled(self, enabled: bool):
        """Enable or disable trading."""
        self.trading_is_globally_enabled = enabled
        if self.strategy and hasattr(self.strategy, 'trading_is_globally_enabled'):
            self.strategy.trading_is_globally_enabled = enabled
        logger.info(f"Bot {self.account_id} trading {'enabled' if enabled else 'disabled'}")
    
    def set_manual_pause(self, paused: bool):
        """Set manual pause state."""
        self.manual_pause_active = paused
        if self.strategy and hasattr(self.strategy, 'manual_pause_active'):
            self.strategy.manual_pause_active = paused
        logger.info(f"Bot {self.account_id} manual pause {'active' if paused else 'inactive'}")
    
    def _load_strategy(self):
        """Load strategy logic from various sources."""
        import importlib.util
        
        # Helper function to load and instantiate strategy from a file
        def try_load_strategy_from_file(logic_file: Path, source_name: str = "file"):
            """Try to load strategy from a file path."""
            if not logic_file.exists():
                return False
            
            try:
                spec = importlib.util.spec_from_file_location("strategy_logic", str(logic_file))
                logic_module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(logic_module)
                
                # Get the strategy class (usually named after the account or LogicV9AdvancedRegime)
                strategy_class = None
                
                # First, try to find LogicV9AdvancedRegime specifically
                if hasattr(logic_module, 'LogicV9AdvancedRegime'):
                    strategy_class = logic_module.LogicV9AdvancedRegime
                else:
                    # Otherwise, look for any class with on_loop and on_tick methods
                    for attr_name in dir(logic_module):
                        attr = getattr(logic_module, attr_name)
                        if (isinstance(attr, type) and 
                            hasattr(attr, 'on_loop') and 
                            hasattr(attr, 'on_tick')):
                            strategy_class = attr
                            break
                
                if strategy_class:
                    # Get MT5 connection from broker adapter if it's MT5
                    mt5_conn = None
                    if hasattr(self.broker_adapter, '_mt5'):
                        mt5_conn = self.broker_adapter._mt5
                    
                    # Load environment variables for database and telegram
                    backend_env = Path(__file__).resolve().parent / ".env"
                    root_env = ROOT_DIR / ".env"
                    if backend_env.exists():
                        load_dotenv(backend_env)
                    if root_env.exists():
                        load_dotenv(root_env, override=False)
                    
                    # Initialize required dependencies
                    try:
                        from core.postgres_manager import PostgresManager
                        from core.decision_logger import DecisionLogger
                        
                        # Create PostgresManager with account_id as strategy_id
                        # This ensures all database operations are scoped to this account
                        db_manager = PostgresManager(strategy_id=self.account_id, logger=logger)
                        logger.info(f"PostgresManager initialized for account_id: {self.account_id}")
                        
                        # Create DecisionLogger with account_id for bot messages
                        decision_logger = DecisionLogger(db_manager, logger, account_id=self.account_id)
                        
                        # Get Telegram credentials from environment
                        telegram_token = os.getenv("TELEGRAM_TOKEN", "")
                        telegram_chat_id = os.getenv("TELEGRAM_CHAT_ID", "")
                        
                        # Try to create strategy with all required parameters
                        # Check if constructor expects broker_adapter or mt5_connection
                        import inspect
                        sig = inspect.signature(strategy_class.__init__)
                        params = list(sig.parameters.keys())
                        
                        # Determine which parameter name to use
                        if 'broker_adapter' in params:
                            # Strategy expects broker_adapter
                            strategy_kwargs = {
                                'broker_adapter': self.broker_adapter,
                                'symbol': 'XAUUSD',
                                'config': {},
                                'logger': logger,
                                'db_manager': db_manager,
                                'decision_logger': decision_logger,
                                'telegram_token': telegram_token,
                                'telegram_chat_id': telegram_chat_id
                            }
                        elif 'mt5_connection' in params:
                            # Strategy expects mt5_connection
                            strategy_kwargs = {
                                'mt5_connection': mt5_conn,
                                'symbol': 'XAUUSD',
                                'config': {},
                                'logger': logger,
                                'db_manager': db_manager,
                                'decision_logger': decision_logger,
                                'telegram_token': telegram_token,
                                'telegram_chat_id': telegram_chat_id
                            }
                        else:
                            # Try with minimal parameters
                            strategy_kwargs = {
                                'symbol': 'XAUUSD',
                                'config': {},
                                'logger': logger
                            }
                        
                        self.strategy = strategy_class(**strategy_kwargs)
                        logger.info(f"Loaded strategy from {source_name}: {logic_file}")
                        return True
                    except Exception as e:
                        logger.error(f"Failed to create strategy with full parameters: {e}", exc_info=True)
                        # Try with minimal parameters as fallback
                        try:
                            self.strategy = strategy_class(
                                symbol='XAUUSD',
                                config={},
                                logger=logger
                            )
                            logger.info(f"Loaded strategy with minimal parameters from {source_name}")
                            return True
                        except Exception as e2:
                            logger.error(f"Failed to create strategy even with minimal parameters: {e2}")
            except Exception as e:
                logger.warning(f"Could not load strategy from {source_name} {logic_file}: {e}")
            
            return False
        
        try:
            # 1. Try to load from strategy_path if provided
            if self.strategy_path:
                strategy_file = Path(self.strategy_path)
                if strategy_file.is_absolute() or (Path(__file__).resolve().parents[1] / strategy_file).exists():
                    if not strategy_file.is_absolute():
                        strategy_file = Path(__file__).resolve().parents[1] / strategy_file
                    if try_load_strategy_from_file(strategy_file, "strategy_path"):
                        return True
            
            # 2. Try to load from root-level strategy.py
            root_strategy = Path(__file__).resolve().parents[1] / "strategy.py"
            if try_load_strategy_from_file(root_strategy, "root strategy.py"):
                return True
            
            # 3. Try to load from PRINCESS_LIVE accounts directory
            accounts_dir = PRINCESS_LIVE_PATH / "accounts"
            if accounts_dir.exists():
                account_dir = accounts_dir / self.account_id
                if account_dir.exists():
                    logic_file = account_dir / f"{self.account_id}.py"
                    if try_load_strategy_from_file(logic_file, f"PRINCESS_LIVE/{self.account_id}"):
                        return True
        except Exception as e:
            logger.warning(f"Could not load strategy logic: {e}", exc_info=True)
        
        logger.warning(f"Could not load strat for {self.account_id} - bot will run without strategy logic")
        return False
    
    def _run_loop(self):
        """Main bot loop running in background thread."""
        logger.info(f"Bot {self.account_id} loop started")
        self.running = True
        
        # Try to load strategy
        strategy_loaded = self._load_strategy()
        
        if strategy_loaded and self.strategy:
            logger.info(f"Bot {self.account_id} strategy loaded successfully")
        else:
            logger.warning(f"Bot {self.account_id} running without strategy logic")
        
        # Track loop iterations for periodic logging
        loop_count = 0
        last_heartbeat = time.time()
        heartbeat_interval = 30  # Log heartbeat every 30 seconds
        
        while self.running:
            try:
                loop_count += 1
                current_time = time.time()
                
                # Periodic heartbeat log to show bot is alive
                if current_time - last_heartbeat >= heartbeat_interval:
                    if self.strategy and strategy_loaded:
                        # Get account info for heartbeat
                        try:
                            if self.broker_adapter and self.broker_adapter.is_connected():
                                account_info = self.broker_adapter.get_account_info()
                                if account_info:
                                    logger.info(
                                        f"💓 Bot {self.account_id} heartbeat - "
                                        f"Balance: {account_info.balance:.2f}, "
                                        f"Equity: {account_info.equity:.2f}, "
                                        f"Loop: {loop_count}, "
                                        f"Trading: {'ON' if self.trading_is_globally_enabled else 'OFF'}"
                                    )
                        except Exception as e:
                            logger.debug(f"Heartbeat account info error: {e}")
                    else:
                        logger.info(f"💓 Bot {self.account_id} heartbeat - Loop: {loop_count}, Strategy: {'loaded' if strategy_loaded else 'not loaded'}")
                    last_heartbeat = current_time
                
                if self.strategy and strategy_loaded:
                    # Run strategy logic if loaded
                    if hasattr(self.strategy, 'on_loop'):
                        self.strategy.on_loop()
                    if hasattr(self.strategy, 'on_tick'):
                        self.strategy.on_tick()
                else:
                    # Simple loop without strategy - just keep connection alive
                    if self.broker_adapter and hasattr(self.broker_adapter, 'is_connected'):
                        if not self.broker_adapter.is_connected():
                            logger.warning(f"Broker connection lost for {self.account_id}")
                            break
                
                time.sleep(1)
            except KeyboardInterrupt:
                break
            except Exception as e:
                logger.error(f"Error in bot loop for {self.account_id}: {e}", exc_info=True)
                time.sleep(5)
        
        logger.info(f"Bot {self.account_id} loop stopped")
        self.running = False
    
    def start(self):
        """Start the bot in a background thread."""
        if self.thread and self.thread.is_alive():
            logger.warning(f"Bot {self.account_id} already running")
            return
        
        self.thread = threading.Thread(target=self._run_loop, daemon=True)
        self.thread.start()
        self.trading_is_globally_enabled = True
        logger.info(f"Bot {self.account_id} started")
    
    def stop(self):
        """Stop the bot."""
        self.running = False
        self.trading_is_globally_enabled = False
        if self.thread:
            self.thread.join(timeout=5)
        logger.info(f"Bot {self.account_id} stopped")
    
    @property
    def broker(self):
        """Alias for broker_adapter for compatibility."""
        return self.broker_adapter

