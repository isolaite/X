"""
Manipulai Strategy Runner - Main entry point for running trading accounts.
Supports both MT5 and cTrader via broker adapter pattern.
"""
import argparse
import os
import time
import logging
import threading
import socket
from pathlib import Path
from dotenv import load_dotenv

# Import core modules
from core.postgres_manager import PostgresManager
from core.decision_logger import DecisionLogger
from core.telegram_manager import start_telegram_listener

# Import broker adapters
from core.mt5_adapter import MT5Adapter
from core.ctrader_adapter import CTraderAdapter
from core.broker_adapter import BrokerAdapter

# Import bot bridge
try:
    from backend.bot_bridge import register_bot as register_strategy
except Exception:
    register_strategy = None

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("StrategyRunner")


def start_backend_api():
    """Launch FastAPI backend in a background thread if not already running."""
    enabled = os.getenv("MANIPULAI_API_ENABLE", "1") == "1"
    if not enabled:
        logger.info("Manipulai API backend disabled via MANIPULAI_API_ENABLE=0.")
        return

    host = os.getenv("MANIPULAI_API_HOST", "0.0.0.0")
    port = int(os.getenv("MANIPULAI_API_PORT", "8080"))

    # Check if already running
    try:
        check_host = "127.0.0.1" if host == "0.0.0.0" else host
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(0.5)
        result = sock.connect_ex((check_host, port))
        sock.close()
        if result == 0:
            logger.info(f"Manipulai API already running on {host}:{port}, skipping start.")
            return
    except Exception as exc:
        logger.debug(f"Port check failed, will attempt start anyway: {exc}")

    try:
        import uvicorn
        from backend.app import app
    except Exception as exc:
        logger.warning(f"Manipulai API backend not started (missing deps?): {exc}")
        return

    config = uvicorn.Config(app, host=host, port=port, log_level="info")
    server = uvicorn.Server(config)

    def _run():
        try:
            server.run()
        except Exception as exc:
            logger.warning(f"Manipulai API server stopped: {exc}")

    threading.Thread(target=_run, daemon=True).start()
    logger.info(f"Manipulai API backend starting on {host}:{port} (background thread).")


def create_broker_adapter() -> BrokerAdapter:
    """Create broker adapter based on environment configuration."""
    broker_type = os.getenv("BROKER_TYPE", "mt5").lower()
    
    if broker_type == "ctrader":
        account_id = os.getenv("CTRADER_ACCOUNT_ID")
        password = os.getenv("CTRADER_PASSWORD")
        server = os.getenv("CTRADER_SERVER", "cTrader demo")
        
        if not account_id or not password:
            raise ValueError("CTRADER_ACCOUNT_ID and CTRADER_PASSWORD must be set for cTrader")
        
        adapter = CTraderAdapter(
            account_id=account_id,
            password=password,
            server=server,
            logger=logger
        )
        logger.info(f"Created CTrader adapter for account {account_id}")
        return adapter
    
    else:  # Default to MT5
        path = os.getenv("MT5_PATH")
        login = int(os.getenv("MT5_LOGIN", "0"))
        password = os.getenv("MT5_PASSWORD", "")
        server = os.getenv("MT5_SERVER", "")
        
        if not login or not password or not server:
            raise ValueError("MT5_LOGIN, MT5_PASSWORD, and MT5_SERVER must be set for MT5")
        
        adapter = MT5Adapter(
            path=path,
            login=login,
            password=password,
            server=server,
            logger=logger
        )
        logger.info(f"Created MT5 adapter for account {login}")
        return adapter


def run_strategy():
    """Main strategy runner function."""
    # 1. READ ARGUMENTS
    parser = argparse.ArgumentParser()
    parser.add_argument("--logic", required=True, help="Logic file name (without .py) or path")
    parser.add_argument("--env", required=True, help="Path to .env profile file")
    parser.add_argument("--symbol", default="XAUUSD", help="Trading symbol (default: XAUUSD)")
    args = parser.parse_args()

    # 2. LOAD PROFILE (Environment Variables)
    print(f"--- LOADING PROFILE: {args.env} ---")
    load_dotenv(args.env)

    strategy_id = os.getenv("STRATEGY_ID", "UNKNOWN")
    telegram_mode = os.getenv("TELEGRAM_MODE", "silent")

    # 3. INITIALIZE COMPONENTS
    print(f"--- IDENTITY: {strategy_id} | MODE: {telegram_mode} ---")

    # Initialize Broker Adapter
    try:
        broker_adapter = create_broker_adapter()
        if not broker_adapter.connect():
            print("CRITICAL: Broker connection failed.")
            return
    except Exception as e:
        print(f"CRITICAL: Failed to create broker adapter: {e}")
        return

    # Initialize DB
    db = PostgresManager(strategy_id=strategy_id)

    # Initialize Decision Logger
    decision_logger = DecisionLogger(db, logger)

    # Get Telegram credentials
    telegram_token = os.getenv("TELEGRAM_TOKEN", "")
    telegram_chat_id = os.getenv("TELEGRAM_CHAT_ID", "")

    # 4. DYNAMICALLY LOAD THE LOGIC FILE
    try:
        import importlib.util
        import importlib

        # Check if it's a path (contains / or \) or just a module name
        if '/' in args.logic or '\\' in args.logic:
            # It's a path like "accounts/52635956/52635956" or full path
            logic_path = args.logic.replace('\\', '/')

            # Convert path to file path
            if not logic_path.endswith('.py'):
                logic_path_file = logic_path + '.py'
            else:
                logic_path_file = logic_path

            # Make absolute if relative
            if not os.path.isabs(logic_path_file):
                logic_path_file = os.path.join(os.getcwd(), logic_path_file)

            # Load from file path
            spec = importlib.util.spec_from_file_location("logic_module", logic_path_file)
            logic_module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(logic_module)

            # Get the strategy class and config
            strategy_class = getattr(logic_module, 'LogicV9AdvancedRegime', None)
            default_config = getattr(logic_module, 'DEFAULT_CONFIG', {})

            if strategy_class is None:
                raise ImportError(f"Could not find LogicV9AdvancedRegime class in {logic_path}")

            # Initialize strategy with broker_adapter instead of mt5_connection
            strategy = strategy_class(
                broker_adapter=broker_adapter,  # CHANGED: Use broker_adapter
                symbol=args.symbol,
                config=default_config,
                logger=logger,
                db_manager=db,
                decision_logger=decision_logger,
                telegram_token=telegram_token,
                telegram_chat_id=telegram_chat_id
            )
            print(f"--- LOADED LOGIC FROM PATH: {logic_path} ---")
        else:
            # Try to import from accounts/ subfolder
            account_path = Path("accounts") / args.logic / f"{args.logic}.py"
            if account_path.exists():
                spec = importlib.util.spec_from_file_location("logic_module", str(account_path))
                logic_module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(logic_module)
                
                strategy_class = getattr(logic_module, 'LogicV9AdvancedRegime', None)
                default_config = getattr(logic_module, 'DEFAULT_CONFIG', {})
                
                if strategy_class is None:
                    raise ImportError(f"Could not find LogicV9AdvancedRegime class in {account_path}")
                
                strategy = strategy_class(
                    broker_adapter=broker_adapter,
                    symbol=args.symbol,
                    config=default_config,
                    logger=logger,
                    db_manager=db,
                    decision_logger=decision_logger,
                    telegram_token=telegram_token,
                    telegram_chat_id=telegram_chat_id
                )
            else:
                raise ImportError(f"Could not find logic file: {args.logic}")

    except ImportError as e:
        print(f"CRITICAL: Could not load logic file {args.logic}: {e}")
        broker_adapter.disconnect()
        return
    except Exception as e:
        print(f"CRITICAL: Error initializing strategy: {e}")
        import traceback
        traceback.print_exc()
        broker_adapter.disconnect()
        return

    # 5. START TELEGRAM LISTENER (in a background thread)
    if telegram_mode == "active" and telegram_token and telegram_chat_id:
        telegram_thread = threading.Thread(
            target=start_telegram_listener,
            args=(telegram_token, strategy, telegram_chat_id),
            daemon=True
        )
        telegram_thread.start()
        logger.info("Telegram listener started in background thread.")
    else:
        logger.info(f"Telegram listener NOT started (mode={telegram_mode})")

    # 5b. START BACKEND API (background)
    start_backend_api()

    # 5c. REGISTER STRATEGY WITH BACKEND
    if register_strategy:
        account_id = strategy_id
        try:
            register_strategy(account_id, strategy)
            logger.info(f"Manipulai backend registered strategy '{account_id}'.")
        except Exception as exc:
            logger.warning(f"Manipulai backend registration failed: {exc}")

    # 6. MAIN LOOP
    print(f"--- 🟢 {strategy_id} IS LIVE ---")
    try:
        while True:
            try:
                # Call bot's main loop methods
                if hasattr(strategy, 'on_loop'):
                    strategy.on_loop()
                if hasattr(strategy, 'on_tick'):
                    strategy.on_tick()
                time.sleep(1)
            except KeyboardInterrupt:
                print("\nStopping...")
                break
            except Exception as e:
                logger.error(f"Error in main loop: {e}", exc_info=True)
                time.sleep(5)  # Wait before retrying
    finally:
        logger.info("Shutting down broker connection...")
        broker_adapter.disconnect()
        logger.info("Bot stopped.")


if __name__ == "__main__":
    run_strategy()
