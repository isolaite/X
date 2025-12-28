"""
Manipulai Backend - FastAPI application.
Provides REST API for controlling trading bots and accessing broker data.
"""
import os
import sys
import asyncio
from pathlib import Path
from typing import Optional, List, Any, Dict
from fastapi import FastAPI, Depends, HTTPException, status, WebSocket, Query
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from dotenv import load_dotenv
import uuid

from backend.order_flow_ws import router as order_flow_router

# Add project root to path
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.append(str(ROOT))

# Load .env file from backend directory first, then project root
BACKEND_DIR = Path(__file__).resolve().parent
load_dotenv(BACKEND_DIR / ".env")  # Try backend/.env first
load_dotenv(ROOT / ".env")  # Then try root .env (overrides backend/.env if exists)

# Setup logging
import logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("manipulai")

# Suppress CancelledError during shutdown (normal FastAPI/Starlette behavior)
logging.getLogger("uvicorn.lifespan.on").setLevel(logging.WARNING)
logging.getLogger("starlette.routing").setLevel(logging.WARNING)

app = FastAPI(title="Manipulai API", version="0.1.0")
security = HTTPBasic()

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://localhost:3000",
        "http://127.0.0.1:5173",
        "http://127.0.0.1:3000",
        "https://app.manipulai.com",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["*"],
)

app.include_router(order_flow_router)

# Initialize connection pool and broker cache on startup
@app.on_event("startup")
async def startup_event():
    """Initialize database connection pool and reconnect previously connected accounts on startup."""
    from backend.db_pool import init_pool, get_db_connection
    from backend.broker_cache import get_broker_cache
    from backend.account_manager import AccountManager
    from psycopg2.extras import RealDictCursor

    # Initialize database connection pool (optional - only if DB_PASSWORD is set)
    db_password = os.getenv("DB_PASSWORD", "") or os.getenv("DB_PASS", "")
    if db_password:
        try:
            minconn = int(os.getenv("DB_POOL_MIN", "2"))
            maxconn = int(os.getenv("DB_POOL_MAX", "20"))
            init_pool(minconn=minconn, maxconn=maxconn)
            logger.info("Database connection pool initialized")
        except Exception as e:
            logger.warning(f"Database connection failed (app will continue without database): {e}")
            logger.info("Some features requiring database will be unavailable. Set DB_PASSWORD in .env to enable database features.")
    else:
        logger.info("DB_PASSWORD not set - running without database. Some features will be unavailable.")
        logger.info("To enable database features, set DB_PASSWORD in your .env file.")

    # Initialize broker cache
    cache_ttl = int(os.getenv("BROKER_CACHE_TTL", "300"))  # 5 minutes default
    max_cache = int(os.getenv("BROKER_CACHE_MAX", "100"))
    broker_cache = get_broker_cache()
    broker_cache.cache_ttl = cache_ttl
    broker_cache.max_cache_size = max_cache

    # Auto-reconnect previously connected accounts (skippable via env)
    if db_password:
        try:
            from backend.env import skip_account_auto_reconnect

            if skip_account_auto_reconnect():
                logger.info("SKIP_ACCOUNT_AUTO_RECONNECT set — skipping auto-reconnect of previously connected accounts on startup")
            else:
                logger.info("Checking for previously connected accounts to auto-reconnect...")
                with get_db_connection() as conn:
                    with conn.cursor(cursor_factory=RealDictCursor) as cur:
                        # Get all accounts that were connected (have credentials saved)
                        cur.execute("""
                            SELECT id, broker_type, mt5_login, ctrader_account_id
                            FROM trade_control.accounts
                            WHERE (broker_type = 'mt5' AND mt5_login IS NOT NULL)
                               OR (broker_type = 'ctrader' AND ctrader_account_id IS NOT NULL)
                            ORDER BY updated_at DESC
                        """)
                        accounts = cur.fetchall()

                        if accounts:
                            logger.info(f"Found {len(accounts)} previously connected accounts, reconnecting...")
                            account_manager = AccountManager()

                            for account in accounts:
                                try:
                                    account_id = account['id']
                                    logger.info(f"Auto-reconnecting account: {account_id} ({account['broker_type']})")

                                    # Connect account for manual trading (creates AccountListener)
                                    result = account_manager.connect_account_for_manual_trading(account_id, None)

                                    if result and result.get('ok'):
                                        logger.info(f"✅ Auto-reconnected account: {account_id}")
                                    else:
                                        logger.warning(f"Failed to auto-reconnect account: {account_id}")
                                except Exception as e:
                                    logger.warning(f"Error auto-reconnecting account {account.get('id')}: {e}")
                        else:
                            logger.info("No previously connected accounts found")
        except Exception as e:
            logger.warning(f"Could not auto-reconnect accounts: {e}")

    # Load scheduled actions from database
    if db_password:
        try:
            from backend.scheduled_actions_db import load_scheduled_actions
            logger.info("Loading scheduled actions from database...")
            actions_by_account = load_scheduled_actions()

            # Restore to controller's in-memory storage
            for account_id, actions in actions_by_account.items():
                controller._scheduled_actions[account_id] = actions
                logger.info(f"Restored {len(actions)} scheduled actions for account {account_id}")

            if actions_by_account:
                total_actions = sum(len(actions) for actions in actions_by_account.values())
                logger.info(f"✅ Loaded {total_actions} scheduled actions from database across {len(actions_by_account)} accounts")
            else:
                logger.info("No pending scheduled actions found in database")
        except Exception as e:
            logger.warning(f"Could not load scheduled actions from database: {e}")

    # Register controller in bot_bridge so strategy can access it
    from backend.bot_bridge import register_controller
    register_controller(controller)

    logger.info("Application startup complete")

@app.on_event("shutdown")
async def shutdown_event():
    """Clean up resources on shutdown."""
    try:
        from backend.db_pool import close_pool
        from backend.broker_cache import get_broker_cache
        
        # Close broker cache connections
        get_broker_cache().clear()
        
        # Close database connection pool
        close_pool()
        
        logger.info("Application shutdown complete")
    except asyncio.CancelledError:
        # Normal during shutdown, ignore
        pass
    except Exception as e:
        # Log other errors but don't fail
        logger.warning(f"Error during shutdown cleanup: {e}")


def authenticate(credentials: HTTPBasicCredentials = Depends(security)):
    """
    Authenticate user against database.
    Falls back to environment variables if database is unavailable.
    """
    from backend.db_auth import verify_password
    
    # Try database authentication first
    db_auth_success = False
    try:
        if verify_password(credentials.username, credentials.password):
            return credentials.username
        db_auth_success = False
    except Exception as e:
        # If database auth fails, fall back to env vars for backward compatibility
        import logging
        logger = logging.getLogger(__name__)
        logger.warning(f"Database authentication failed, falling back to env vars: {e}")
        db_auth_success = False
    
    # Fall back to environment variables
    USERNAME = os.getenv("MANIPULAI_USER", "admin")
    PASSWORD = os.getenv("MANIPULAI_PASS", "changeme")
    
    if credentials.username == USERNAME and credentials.password == PASSWORD:
        return credentials.username
    
    # Authentication failed
    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid credentials",
        headers={"WWW-Authenticate": "Basic"},
    )


# ---------- Models ----------

class Account(BaseModel):
    id: str
    name: str
    balance: float
    equity: float
    margin: float
    margin_level: float
    trading_enabled: bool
    manual_pause: bool
    broker_type: Optional[str] = 'ctrader'  # 'ctrader' or 'mt5'


class Trade(BaseModel):
    ticket: int
    symbol: str
    direction: str  # BUY/SELL
    volume: float
    price_open: float
    price_current: float
    profit: float
    swap: float
    sl: Optional[float]
    tp: Optional[float]
    silent: bool = False
    magic: int
    time: Optional[int] = None  # Unix timestamp when position was opened
    close_on_resume: bool = False


class ForceTradeRequest(BaseModel):
    account_id: str
    direction: str  # BUY/SELL
    volume: Optional[float] = None
    silent: bool = False


class ConfigUpdateRequest(BaseModel):
    account_id: str
    config_key: str
    config_value: Any


# ---------- Bot Controller ----------

class BotController:
    """Controller for managing bot instances."""
    
    def __init__(self):
        from backend.bot_bridge import get_bot, list_accounts as bridge_list_accounts
        self.get_bot = get_bot
        self.bridge_list_accounts = bridge_list_accounts
        # Store scheduled closes: {account_id: set(ticket1, ticket2, ...)}
        self._scheduled_closes = {}
        # Store scheduled actions: {account_id: [action_data1, action_data2, ...]}
        # Each action_data will have a unique 'id', 'type', 'params', 'timestamp'
        self._scheduled_actions = {}
    
    def _get_bot(self, account_id: str):
        """Get bot instance by account ID."""
        bot = self.get_bot(account_id)
        if not bot:
            raise HTTPException(status_code=404, detail="Account not found or not running")
        return bot
    
    def get_broker_for_account(self, account_id: str):
        """
        Get broker connection for an account, regardless of whether bot is running.
        This allows trading and data access without starting the bot.
        Returns broker adapter or None if connection fails.
        """
        # PRIORITY 1: Try to get broker from manually connected account (via connector_manager)
        from core.account_connector import connector_manager
        broker = connector_manager.get_broker_for_account(account_id)
        if broker:
            logger.info(f"Got broker from connector_manager for {account_id} (manually connected account)")
            return broker

        # PRIORITY 2: Try to get broker from running bot
        bot = self.get_bot(account_id)
        if bot:
            broker = getattr(bot, 'broker', None) or getattr(bot, 'broker_adapter', None)
            if broker and broker.is_connected():
                logger.info(f"Got broker from running bot for {account_id}")
                return broker

        # PRIORITY 3: Bot not running and not manually connected - create connection from database (legacy fallback)
        from backend.db_pool import get_db_connection
        from backend.broker_cache import get_broker_cache
        from psycopg2.extras import RealDictCursor
        from core.mt5_adapter import MT5Adapter
        from core.ctrader_adapter import CTraderAdapter
        import logging
        
        try:
            db_password = os.getenv("DB_PASSWORD", "") or os.getenv("DB_PASS", "")
            if not db_password:
                logger.warning(f"Cannot get broker for {account_id}: Database not configured")
                return None
            
            with get_db_connection() as conn:
                with conn.cursor(cursor_factory=RealDictCursor) as cur:
                    cur.execute("""
                        SELECT broker_type, ctrader_account_id, ctrader_password, ctrader_server,
                               mt5_login, mt5_password, mt5_server, mt5_path
                        FROM trade_control.accounts
                        WHERE id = %s
                    """, (account_id,))
                    acc_data = cur.fetchone()
            
            if not acc_data:
                logger.warning(f"Account {account_id} not found in database")
                return None
            
            broker_cache = get_broker_cache()
            broker = None
            
            if acc_data['broker_type'] == 'mt5' and acc_data['mt5_login'] and acc_data['mt5_password']:
                cache_key = "mt5_global"  # MT5 only supports one connection
                
                def create_broker():
                    temp_logger = logging.getLogger(f"Broker-{account_id}")
                    try:
                        logger.info(f"Creating MT5Adapter for account {account_id}: login={acc_data['mt5_login']}, server={acc_data['mt5_server'] or 'ICMarkets-Demo'}, path={acc_data['mt5_path'] or 'auto-detect'}")
                        adapter = MT5Adapter(
                            login=int(acc_data['mt5_login']),
                            password=acc_data['mt5_password'],
                            server=acc_data['mt5_server'] or 'ICMarkets-Demo',
                            path=acc_data['mt5_path'] or None,
                            logger=temp_logger
                        )
                        logger.info(f"MT5Adapter created successfully for {account_id}")
                        return adapter
                    except Exception as e:
                        logger.error(f"Failed to create MT5Adapter for {account_id}: {e}", exc_info=True)
                        return None
                
                broker = broker_cache.get_or_create(cache_key, create_broker, account_id=account_id)
                
            elif acc_data['broker_type'] == 'ctrader' and acc_data['ctrader_account_id'] and acc_data['ctrader_password']:
                cache_key = f"ctrader_{acc_data['ctrader_account_id']}_{acc_data['ctrader_server'] or 'cTrader-Demo'}"
                
                def create_broker():
                    temp_logger = logging.getLogger(f"Broker-{account_id}")
                    return CTraderAdapter(
                        account_id=acc_data['ctrader_account_id'],
                        password=acc_data['ctrader_password'],
                        server=acc_data['ctrader_server'] or 'cTrader-Demo',
                        logger=temp_logger
                    )
                
                broker = broker_cache.get_or_create(cache_key, create_broker, account_id=account_id)
                
                # If connection failed, log more details
                if not broker:
                    logger.error(f"Failed to get broker connection for {account_id}. Check MT5 terminal is running and accessible.")
                elif not broker.is_connected():
                    logger.warning(f"Broker created for {account_id} but not connected. Connection may have failed.")
            
            return broker
            
        except Exception as e:
            logger.error(f"Error getting broker for account {account_id}: {e}", exc_info=True)
            return None
    
    def add_scheduled_close(self, account_id: str, ticket: int):
        """Add a ticket to scheduled closes for an account."""
        if account_id not in self._scheduled_closes:
            self._scheduled_closes[account_id] = set()
        self._scheduled_closes[account_id].add(ticket)
        logger.info(f"Scheduled close on resume for account {account_id}, ticket {ticket}")
    
    def remove_scheduled_close(self, account_id: str, ticket: int):
        """Remove a ticket from scheduled closes for an account."""
        if account_id in self._scheduled_closes:
            self._scheduled_closes[account_id].discard(ticket)
            if not self._scheduled_closes[account_id]:
                del self._scheduled_closes[account_id]
    
    def get_scheduled_closes(self, account_id: str) -> set:
        """Get set of scheduled close tickets for an account."""
        return self._scheduled_closes.get(account_id, set())
    
    def is_trading_live(self, account_id: str) -> bool:
        """Check if trading is currently live for an account.
        
        Returns True if the broker is connected and able to place trades.
        This allows manual trading even when the bot is not running.
        """
        try:
            # Check if broker is connected - this is what matters for manual trading
            broker = self.get_broker_for_account(account_id)
            if not broker:
                logger.debug(f"is_trading_live: No broker found for {account_id}")
                return False
            
            if not broker.is_connected():
                logger.debug(f"is_trading_live: Broker not connected for {account_id}")
                return False
            
            # If we have a bot with market conditions, use that
            bot = self.get_bot(account_id)
            if bot:
                strategy = getattr(bot, 'strategy', None)
                if strategy:
                    components = getattr(strategy, 'components', None)
                    if components:
                        market_conditions = getattr(components, 'market_conditions', None)
                        if market_conditions:
                            is_open = market_conditions.is_market_open()
                            logger.debug(f"is_trading_live: Using bot market conditions for {account_id}: {is_open}")
                            return is_open
            
            # If no bot or no market conditions, assume trading is live if broker is connected
            # This allows manual trading to work even without a bot running
            logger.debug(f"is_trading_live: Broker connected, no bot market conditions - assuming live for {account_id}")
            return True
            
        except Exception as e:
            logger.error(f"Error checking if trading is live for {account_id}: {e}", exc_info=True)
            # If we can't check but broker is connected, assume live (allow manual trading)
            try:
                broker = self.get_broker_for_account(account_id)
                if broker and broker.is_connected():
                    logger.debug(f"is_trading_live: Error occurred but broker connected - assuming live for {account_id}")
                    return True
            except:
                pass
            return False
    
    def add_scheduled_action(self, account_id: str, action_type: str, params: Optional[dict] = None) -> str:
        """Schedule an action to execute when trading resumes. Returns action_id."""
        from backend.scheduled_actions_db import save_scheduled_action, get_user_id_for_account
        from backend.db_pool import USE_POOL

        action_id = str(uuid.uuid4())
        if account_id not in self._scheduled_actions:
            self._scheduled_actions[account_id] = []

        action_data = {
            'id': action_id,
            'type': action_type,
            'params': params or {},
            'timestamp': None  # Will be set when executed
        }
        self._scheduled_actions[account_id].append(action_data)
        logger.info(f"Scheduled action '{action_type}' with ID '{action_id}' for account {account_id} to execute on trading resume")

        # Persist to database
        if USE_POOL:
            try:
                user_id = get_user_id_for_account(account_id)
                if user_id:
                    save_scheduled_action(account_id, user_id, action_id, action_type, params or {})
                else:
                    logger.warning(f"Could not find user_id for account {account_id}, action not persisted to database")
            except Exception as e:
                logger.error(f"Failed to persist scheduled action to database: {e}")

        return action_id
    
    def remove_scheduled_action(self, account_id: str, action_id: str):
        """Remove a scheduled action by its ID."""
        from backend.scheduled_actions_db import remove_scheduled_action as db_remove_action
        from backend.db_pool import USE_POOL

        if account_id in self._scheduled_actions:
            self._scheduled_actions[account_id] = [action for action in self._scheduled_actions[account_id] if action['id'] != action_id]
            if not self._scheduled_actions[account_id]:
                del self._scheduled_actions[account_id]
            logger.info(f"Removed scheduled action '{action_id}' for account {account_id}")

        # Remove from database
        if USE_POOL:
            try:
                db_remove_action(action_id)
            except Exception as e:
                logger.error(f"Failed to remove scheduled action from database: {e}")

    def update_scheduled_action(self, account_id: str, action_id: str, new_params: dict) -> bool:
        """Update an existing scheduled action's parameters."""
        from backend.scheduled_actions_db import update_scheduled_action_params
        from backend.db_pool import USE_POOL

        updated = False
        if account_id in self._scheduled_actions:
            for i, action in enumerate(self._scheduled_actions[account_id]):
                if action['id'] == action_id:
                    self._scheduled_actions[account_id][i]['params'].update(new_params)
                    logger.info(f"Updated scheduled action '{action_id}' for account {account_id} with new params: {new_params}")
                    updated = True
                    break

        if not updated:
            logger.warning(f"Scheduled action '{action_id}' for account {account_id} not found for update.")
            return False

        # Update in database
        if USE_POOL:
            try:
                update_scheduled_action_params(action_id, new_params)
            except Exception as e:
                logger.error(f"Failed to update scheduled action in database: {e}")

        return True

    def get_scheduled_actions(self, account_id: str) -> List[dict]:
        """Get all scheduled actions for an account."""
        return self._scheduled_actions.get(account_id, [])
    
    def has_scheduled_action(self, account_id: str, action_type: str) -> bool:
        """Check if an action is scheduled for an account."""
        return account_id in self._scheduled_actions and any(action['type'] == action_type for action in self._scheduled_actions[account_id])
    
    def list_accounts(self, username: Optional[str] = None) -> List[Account]:
        """List all accounts from database, filtered by user if provided."""
        from backend.db_pool import get_db_connection
        from backend.db_auth import get_user_id
        from psycopg2.extras import RealDictCursor
        
        # Get user_id if username provided
        user_id = None
        if username:
            user_id = get_user_id(username)
        
        # Get accounts from database
        db_accounts = []
        try:
            db_password = os.getenv("DB_PASSWORD", "") or os.getenv("DB_PASS", "")
            if not db_password:
                # If no password, skip database and only return running bots
                logger.warning("DB_PASSWORD/DB_PASS not set, skipping database account loading")
            else:
                with get_db_connection() as conn:
                    with conn.cursor(cursor_factory=RealDictCursor) as cur:
                        if user_id:
                            # Filter by user_id
                            cur.execute("""
                                SELECT id, name, broker_type, trading_enabled, manual_pause,
                                       last_balance, last_equity, ctrader_account_id, mt5_login
                                FROM trade_control.accounts
                                WHERE user_id = %s
                                ORDER BY created_at DESC
                            """, (user_id,))
                        else:
                            # Admin or no user filter - show all
                            cur.execute("""
                                SELECT id, name, broker_type, trading_enabled, manual_pause,
                                       last_balance, last_equity, ctrader_account_id, mt5_login
                                FROM trade_control.accounts
                                ORDER BY created_at DESC
                            """)
                        db_accounts = cur.fetchall()
        except Exception as e:
            print(f"Error loading accounts from database: {e}")
        
        # Get running bot account IDs
        running_account_ids = set(self.bridge_list_accounts())
        
        accounts = []
        for db_acc in db_accounts:
            acc_id = db_acc['id']
            is_running = acc_id in running_account_ids
            
            # If running, get live status from bot
            if is_running:
                try:
                    accounts.append(self.get_status(acc_id))
                    continue
                except Exception:
                    pass  # Fall through to use DB data
            
            # Use database data for non-running accounts
            # Use account name from database, or fall back to account ID
            account_name = db_acc.get('name') or acc_id
            # If name is still the account ID, try to use broker account identifier
            if account_name == acc_id:
                if db_acc.get('mt5_login'):
                    account_name = f"MT5-{db_acc['mt5_login']}"
                elif db_acc.get('ctrader_account_id'):
                    account_name = f"cTrader-{db_acc['ctrader_account_id']}"
            
            accounts.append(Account(
                id=acc_id,
                name=account_name,
                balance=float(db_acc['last_balance'] or 0),
                equity=float(db_acc['last_equity'] or 0),
                margin=0.0,
                margin_level=0.0,
                trading_enabled=db_acc['trading_enabled'] or False,
                manual_pause=db_acc['manual_pause'] or False,
                broker_type=db_acc.get('broker_type', 'ctrader')  # Include broker type
            ))
        
        return accounts
    
    def get_status(self, account_id: str, username: Optional[str] = None) -> Account:
        """
        Get account status. Shows connection status and bot status separately.
        Account can be connected for manual trading without bot running.
        """
        from backend.db_pool import get_db_connection
        from backend.db_auth import get_user_id
        from psycopg2.extras import RealDictCursor
        from core.account_connector import connector_manager

        # Get user_id if username provided
        user_id = None
        if username:
            user_id = get_user_id(username)

        # Check if account is manually connected (via connector_manager)
        manually_connected_broker = connector_manager.get_broker_for_account(account_id)

        # Check if bot is running
        bot = self.get_bot(account_id)

        # Try to get broker from bot if running
        broker = None
        if bot:
            broker = getattr(bot, 'broker', None) or getattr(bot, 'broker_adapter', None)

        # If no broker from bot, use manually connected broker
        if not broker and manually_connected_broker:
            broker = manually_connected_broker
            logger.info(f"Using manually connected broker for account status: {account_id}")

        # If we have a broker (from bot or manual connection), get live account info
        if broker and broker.is_connected():
                try:
                    account_info = broker.get_account_info()
                    if account_info:
                        # Bot status - only True if bot is actually running
                        trading_enabled = getattr(bot, "trading_is_globally_enabled", False) if bot else False
                        manual_pause = getattr(bot, "manual_pause_active", False) if bot else False
                        
                        # Update database with latest info
                        try:
                            db_password = os.getenv("DB_PASSWORD", "") or os.getenv("DB_PASS", "")
                            if db_password:
                                with get_db_connection() as conn:
                                    with conn.cursor() as cur:
                                        cur.execute("""
                                            UPDATE trade_control.accounts
                                            SET last_balance = %s, last_equity = %s,
                                                trading_enabled = %s, manual_pause = %s,
                                                updated_at = now()
                                            WHERE id = %s
                                        """, (account_info.balance, account_info.equity, 
                                              trading_enabled, manual_pause, account_id))
                        except Exception as e:
                            pass  # Don't fail if DB update fails
                        
                        # Get broker_type from database if available
                        broker_type = 'ctrader'  # default
                        try:
                            db_password = os.getenv("DB_PASSWORD", "") or os.getenv("DB_PASS", "")
                            if db_password:
                                with get_db_connection() as conn:
                                    with conn.cursor(cursor_factory=RealDictCursor) as cur:
                                        cur.execute("""
                                            SELECT broker_type FROM trade_control.accounts WHERE id = %s
                                        """, (account_id,))
                                        acc_row = cur.fetchone()
                                        if acc_row:
                                            broker_type = acc_row.get('broker_type', 'ctrader')
                        except Exception:
                            pass  # Use default if can't fetch
                        
                        # Get account name from database if available
                        account_name = getattr(bot, "name", account_id)
                        try:
                            with get_db_connection() as name_conn:
                                with name_conn.cursor(cursor_factory=RealDictCursor) as name_cur:
                                    name_cur.execute("""
                                        SELECT name FROM trade_control.accounts WHERE id = %s
                                    """, (account_id,))
                                    name_row = name_cur.fetchone()
                                    if name_row and name_row.get('name'):
                                        account_name = name_row['name']
                        except Exception:
                            pass  # Use bot name or account_id as fallback
                        
                        return Account(
                            id=account_id,
                            name=account_name,
                            broker_type=broker_type,
                            balance=account_info.balance,
                            equity=account_info.equity,
                            margin=account_info.margin,
                            margin_level=account_info.margin_level,
                            trading_enabled=trading_enabled,
                            manual_pause=manual_pause
                        )
                except Exception as e:
                    logger.warning(f"Failed to get account info from broker for {account_id}: {e}")
        
        # Bot not running - try to connect broker temporarily to get live account info
        # But only if database values are stale (older than 60 seconds)
        try:
            from backend.db_pool import get_db_connection
            from backend.broker_cache import get_broker_cache
            from psycopg2.extras import RealDictCursor
            from core.mt5_adapter import MT5Adapter
            from core.ctrader_adapter import CTraderAdapter
            from datetime import datetime, timezone
            
            db_password = os.getenv("DB_PASSWORD", "") or os.getenv("DB_PASS", "")
            if not db_password:
                raise HTTPException(status_code=404, detail="Account not found or not running. Database not configured.")
            
            # Get account data from database
            with get_db_connection() as conn:
                with conn.cursor(cursor_factory=RealDictCursor) as cur:
                    cur.execute("""
                        SELECT id, name, broker_type, trading_enabled, manual_pause,
                               last_balance, last_equity, updated_at,
                               ctrader_account_id, ctrader_password, ctrader_server,
                               mt5_login, mt5_password, mt5_server, mt5_path
                        FROM trade_control.accounts
                        WHERE id = %s
                    """, (account_id,))
                    acc_data = cur.fetchone()
            
            if not acc_data:
                raise HTTPException(status_code=404, detail="Account not found in database")
            
            # Check if database values are fresh (updated within last 60 seconds)
            # If so, skip broker connection attempt to reduce spam
            should_try_connect = True
            if acc_data.get('updated_at'):
                try:
                    updated_at = acc_data['updated_at']
                    if isinstance(updated_at, str):
                        updated_at = datetime.fromisoformat(updated_at.replace('Z', '+00:00'))
                    if updated_at.tzinfo is None:
                        updated_at = updated_at.replace(tzinfo=timezone.utc)
                    
                    now = datetime.now(timezone.utc)
                    age_seconds = (now - updated_at).total_seconds()
                    
                    # Only try to connect if data is older than 60 seconds
                    if age_seconds < 60:
                        should_try_connect = False
                        logger.debug(f"Account {account_id} data is fresh ({int(age_seconds)}s old), skipping broker connection")
                except Exception as e:
                    logger.debug(f"Could not check account data age: {e}")
            
            # Try to connect to broker to get live account info using helper
            account_info = None
            
            if not should_try_connect:
                # Skip connection attempt, use database values
                logger.debug(f"Skipping broker connection for {account_id} - data is fresh")
            else:
                try:
                    # Use helper to get broker connection
                    broker = self.get_broker_for_account(account_id)
                    if broker:
                        try:
                            account_info = broker.get_account_info()
                            if account_info:
                                logger.debug(f"Fetched account info: balance={account_info.balance}, equity={account_info.equity}")
                        except Exception as e:
                            logger.debug(f"Broker connection failed for {account_id}: {e}")
                except Exception as e:
                    # Log at debug level to reduce noise (expected for timeouts)
                    logger.debug(f"Could not fetch live account info for {account_id}: {e}")
            
            # Use live account info if available, otherwise use database values
            if account_info and account_info.balance > 0:
                # Update database with live values
                try:
                    with get_db_connection() as conn:
                        with conn.cursor() as cur:
                            cur.execute("""
                                UPDATE trade_control.accounts
                                SET last_balance = %s, last_equity = %s, updated_at = now()
                                WHERE id = %s
                            """, (account_info.balance, account_info.equity, account_id))
                    logger.debug(f"Updated database with live account info for {account_id}")
                except Exception as e:
                    logger.debug(f"Failed to update database with account info: {e}")
                
                return Account(
                    id=acc_data['id'],
                    name=acc_data['name'] or acc_data['id'],
                    balance=account_info.balance,
                    equity=account_info.equity,
                    margin=account_info.margin,
                    margin_level=account_info.margin_level,
                    trading_enabled=acc_data['trading_enabled'] or False,
                    manual_pause=acc_data['manual_pause'] or False,
                    broker_type=acc_data.get('broker_type', 'ctrader')
                )
            else:
                if account_info is None:
                    logger.debug(f"Could not fetch account info from broker for {account_id} - broker connection may have failed")
                elif account_info.balance == 0:
                    logger.warning(f"Account info returned balance=0 for {account_id} - this may be incorrect")
            
            # Fallback to database values
            db_balance = float(acc_data['last_balance'] or 0)
            db_equity = float(acc_data['last_equity'] or 0)
            logger.info(f"Using database values for {account_id}: balance={db_balance}, equity={db_equity}")
            
            return Account(
                id=acc_data['id'],
                name=acc_data['name'] or acc_data['id'],
                balance=db_balance,
                equity=db_equity,
                margin=0.0,
                margin_level=0.0,
                trading_enabled=acc_data['trading_enabled'] or False,
                manual_pause=acc_data['manual_pause'] or False,
                broker_type=acc_data.get('broker_type', 'ctrader')
            )
        except HTTPException:
            raise
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Failed to get account status: {str(e)}")
    
    def list_trades(self, account_id: str) -> List[Trade]:
        """List open trades for account. Works with or without bot running."""
        import logging
        logger = logging.getLogger(__name__)
        
        # Get broker connection (from bot if running, or directly from account)
        bot = self.get_bot(account_id)
        broker = None
        silent_trades = set()
        
        if bot:
            # Bot is running - get broker and silent trades from bot
            broker = getattr(bot, 'broker', None) or getattr(bot, 'broker_adapter', None)
            silent_trades = getattr(bot, "silent_trades", set())
        
        # If no broker from bot, get connection directly
        if not broker:
            broker = self.get_broker_for_account(account_id)
        
        if not broker:
            logger.warning(f"No broker connection available for {account_id}")
            return []
        
        # Get positions from broker
        try:
            positions = broker.get_positions()
            
            # Get pending TP/SL modifications from database
            pending_sl_tp = {}
            from backend.db_pool import get_db_connection, USE_POOL
            from psycopg2.extras import RealDictCursor
            if USE_POOL:
                try:
                    with get_db_connection() as conn:
                        with conn.cursor(cursor_factory=RealDictCursor) as cur:
                            cur.execute("""
                                SELECT ticket, sl, tp, status
                                FROM trade_control.pending_sl_tp_modifications
                                WHERE account_id = %s AND status IN ('pending', 'applied')
                            """, (account_id,))
                            for row in cur.fetchall():
                                pending_sl_tp[row['ticket']] = {
                                    'sl': float(row['sl']) if row['sl'] is not None else None,
                                    'tp': float(row['tp']) if row['tp'] is not None else None,
                                    'status': row['status']
                                }
                except Exception as e:
                    logger.warning(f"Failed to load pending TP/SL from database: {e}")
            
            trades = []
            for pos in positions:
                direction = "BUY" if pos.type == 0 else "SELL"
                scheduled_close = pos.ticket in self.get_scheduled_closes(account_id)
                
                # Use pending TP/SL from database if available, otherwise use broker values
                # Pending values take precedence as they represent user's intended values
                pending = pending_sl_tp.get(pos.ticket, {})
                sl_value = pending.get('sl') if pending.get('sl') is not None else (pos.sl if pos.sl > 0 else None)
                tp_value = pending.get('tp') if pending.get('tp') is not None else (pos.tp if pos.tp > 0 else None)
                
                trades.append(
                    Trade(
                        ticket=pos.ticket,
                        symbol=pos.symbol,
                        direction=direction,
                        volume=pos.volume,
                        price_open=pos.price_open,
                        price_current=pos.price_current,
                        profit=pos.profit,
                        swap=pos.swap,
                        sl=sl_value,
                        tp=tp_value,
                        silent=pos.ticket in silent_trades,
                        magic=pos.magic,
                        time=getattr(pos, 'time', None),  # Include time field from position
                        close_on_resume=scheduled_close
                    )
                )
            return trades
        except Exception as e:
            logger.error(f"Error getting trades for {account_id}: {e}", exc_info=True)
            return []
        try:
            import psycopg2
            from psycopg2.extras import RealDictCursor
            from core.mt5_adapter import MT5Adapter
            from core.ctrader_adapter import CTraderAdapter
            
            db_password = os.getenv("DB_PASSWORD", "") or os.getenv("DB_PASS", "")
            if not db_password:
                logger.warning(f"DB_PASSWORD/DB_PASS not set, cannot fetch trades for {account_id}")
                return []
            
            from backend.db_pool import get_db_connection
            from psycopg2.extras import RealDictCursor
            
            with get_db_connection() as conn:
                with conn.cursor(cursor_factory=RealDictCursor) as cur:
                    cur.execute("""
                        SELECT broker_type, ctrader_account_id, ctrader_password, ctrader_server,
                               mt5_login, mt5_password, mt5_server, mt5_path
                        FROM trade_control.accounts
                        WHERE id = %s
                    """, (account_id,))
                    acc_data = cur.fetchone()
            
            if not acc_data:
                logger.warning(f"Account {account_id} not found in DB, cannot fetch trades.")
                return []
            
            # Use broker cache to avoid connection spam
            from backend.broker_cache import get_broker_cache
            broker_cache = get_broker_cache()
            broker = None
            try:
                if acc_data['broker_type'] == 'ctrader':
                    if acc_data['ctrader_account_id'] and acc_data['ctrader_password']:
                        cache_key = f"ctrader_{acc_data['ctrader_account_id']}_{acc_data['ctrader_server'] or 'cTrader-Demo'}"
                        
                        def create_broker():
                            temp_logger = logging.getLogger(f"TempBroker-{account_id}")
                            return CTraderAdapter(
                                account_id=acc_data['ctrader_account_id'],
                                password=acc_data['ctrader_password'],
                                server=acc_data['ctrader_server'] or 'cTrader-Demo',
                                logger=temp_logger
                            )
                        
                        broker = broker_cache.get_or_create(
                            cache_key,
                            create_broker,
                            account_id=acc_data['ctrader_account_id']
                        )
                        
                        if broker:
                            positions = broker.get_positions()
                            
                            # Get pending TP/SL modifications from database
                            pending_sl_tp = {}
                            from backend.db_pool import get_db_connection, USE_POOL
                            from psycopg2.extras import RealDictCursor
                            if USE_POOL:
                                try:
                                    with get_db_connection() as conn:
                                        with conn.cursor(cursor_factory=RealDictCursor) as cur:
                                            cur.execute("""
                                                SELECT ticket, sl, tp, status
                                                FROM trade_control.pending_sl_tp_modifications
                                                WHERE account_id = %s AND status IN ('pending', 'applied')
                                            """, (account_id,))
                                            for row in cur.fetchall():
                                                pending_sl_tp[row['ticket']] = {
                                                    'sl': float(row['sl']) if row['sl'] is not None else None,
                                                    'tp': float(row['tp']) if row['tp'] is not None else None,
                                                    'status': row['status']
                                                }
                                except Exception as e:
                                    logger.warning(f"Failed to load pending TP/SL from database: {e}")
                            
                            trades = []
                            for pos in positions:
                                direction = "BUY" if pos.type == 0 else "SELL"
                                scheduled_close = pos.ticket in self.get_scheduled_closes(account_id)
                                
                                # Use pending TP/SL from database if available, otherwise use broker values
                                pending = pending_sl_tp.get(pos.ticket, {})
                                sl_value = pending.get('sl') if pending.get('sl') is not None else (pos.sl if pos.sl > 0 else None)
                                tp_value = pending.get('tp') if pending.get('tp') is not None else (pos.tp if pos.tp > 0 else None)
                                
                                trades.append(
                                    Trade(
                                        ticket=pos.ticket,
                                        symbol=pos.symbol,
                                        direction=direction,
                                        volume=pos.volume,
                                        price_open=pos.price_open,
                                        price_current=pos.price_current,
                                        profit=pos.profit,
                                        swap=pos.swap,
                                        sl=sl_value,
                                        tp=tp_value,
                                        silent=False,
                                        magic=pos.magic,
                                        time=getattr(pos, 'time', None),  # Include time field from position
                                        close_on_resume=scheduled_close
                                    )
                                )
                            return trades
                        return []
                elif acc_data['broker_type'] == 'mt5':
                    if acc_data['mt5_login'] and acc_data['mt5_password']:
                        cache_key = "mt5_global"  # MT5 only supports one connection
                        
                        def create_broker():
                            try:
                                logger.info(f"Creating MT5Adapter for account {acc_data['id']} with login {acc_data['mt5_login']}")
                                adapter = MT5Adapter(
                                    login=int(acc_data['mt5_login']),
                                    password=acc_data['mt5_password'],
                                    server=acc_data['mt5_server'] or 'ICMarkets-Demo',
                                    path=acc_data['mt5_path'] or None
                                )
                                logger.info(f"MT5Adapter created successfully: {adapter}")
                                return adapter
                            except Exception as e:
                                logger.error(f"Failed to create MT5Adapter: {e}", exc_info=True)
                                return None
                        
                        broker = broker_cache.get_or_create(cache_key, create_broker, account_id=account_id)
                        if broker:
                            try:
                                positions = broker.get_positions()
                                
                                # Get pending TP/SL modifications from database
                                pending_sl_tp = {}
                                from backend.db_pool import get_db_connection, USE_POOL
                                from psycopg2.extras import RealDictCursor
                                if USE_POOL:
                                    try:
                                        with get_db_connection() as conn:
                                            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                                                cur.execute("""
                                                    SELECT ticket, sl, tp, status
                                                    FROM trade_control.pending_sl_tp_modifications
                                                    WHERE account_id = %s AND status IN ('pending', 'applied')
                                                """, (account_id,))
                                                for row in cur.fetchall():
                                                    pending_sl_tp[row['ticket']] = {
                                                        'sl': float(row['sl']) if row['sl'] is not None else None,
                                                        'tp': float(row['tp']) if row['tp'] is not None else None,
                                                        'status': row['status']
                                                    }
                                    except Exception as e:
                                        logger.warning(f"Failed to load pending TP/SL from database: {e}")
                                
                                trades = []
                                for pos in positions:
                                    direction = "BUY" if pos.type == 0 else "SELL"
                                    
                                    # Use pending TP/SL from database if available, otherwise use broker values
                                    pending = pending_sl_tp.get(pos.ticket, {})
                                    sl_value = pending.get('sl') if pending.get('sl') is not None else (pos.sl if pos.sl > 0 else None)
                                    tp_value = pending.get('tp') if pending.get('tp') is not None else (pos.tp if pos.tp > 0 else None)
                                    
                                    trades.append(
                                        Trade(
                                            ticket=pos.ticket,
                                            symbol=pos.symbol,
                                            direction=direction,
                                            volume=pos.volume,
                                            price_open=pos.price_open,
                                            price_current=pos.price_current,
                                            profit=pos.profit,
                                            swap=pos.swap,
                                            sl=sl_value,
                                            tp=tp_value,
                                            silent=False,
                                            magic=pos.magic,
                                            time=getattr(pos, 'time', None)  # Include time field from position
                                        )
                                    )
                                return trades
                            except Exception as e:
                                broker_cache.invalidate(cache_key)
                                logger.debug(f"Failed to get positions from MT5 for {account_id}: {e}")
                                return []
                        return []
                else:
                    logger.debug(f"Unknown broker type: {acc_data['broker_type']}")
                    return []
            except Exception as e:
                logger.error(f"Error creating broker connection for {account_id}: {e}", exc_info=True)
                return []
        except Exception as e:
            logger.error(f"Could not fetch trades without bot running: {e}", exc_info=True)
            return []
        
        # Bot is running - get trades from bot
        broker = getattr(bot, 'broker', None) or getattr(bot, 'broker_adapter', None)
        
        if not broker:
            return []
        
        try:
            positions = broker.get_positions()
            silent_trades = getattr(bot, "silent_trades", set())
            
            trades = []
            for pos in positions:
                direction = "BUY" if pos.type == 0 else "SELL"
                scheduled_close = pos.ticket in self.get_scheduled_closes(account_id)
                trades.append(
                    Trade(
                        ticket=pos.ticket,
                        symbol=pos.symbol,
                        direction=direction,
                        volume=pos.volume,
                        price_open=pos.price_open,
                        price_current=pos.price_current,
                        profit=pos.profit,
                        swap=pos.swap,
                        sl=pos.sl if pos.sl > 0 else None,
                        tp=pos.tp if pos.tp > 0 else None,
                        silent=pos.ticket in silent_trades,
                        magic=pos.magic,
                        time=getattr(pos, 'time', None),  # Include time field from position
                        close_on_resume=scheduled_close
                    )
                )
            return trades
        except Exception as e:
            # If broker connection fails, return empty list instead of error
            logger.warning(f"Error getting trades for {account_id}: {e}")
            return []
    
    def start(self, account_id: str, user: Optional[str] = None):
        """
        Start bot trading with strategy logic.
        If AccountListener exists, replace it with BotRunner that loads strategy.py
        """
        import psycopg2
        from psycopg2.extras import RealDictCursor
        from core.mt5_adapter import MT5Adapter
        from core.ctrader_adapter import CTraderAdapter
        from backend.db_pool import get_db_connection
        from backend.account_listener import AccountListener
        from backend.bot_runner import BotRunner
        from backend.bot_bridge import register_bot, get_bot as bridge_get_bot

        # Check what's currently registered
        existing = self.get_bot(account_id)

        # If it's already a BotRunner with strategy, just enable trading
        if existing and isinstance(existing, BotRunner):
            if hasattr(existing, 'set_trading_enabled'):
                existing.set_trading_enabled(True)
            logger.info(f"BotRunner already exists for {account_id}, enabling trading")
            return {"ok": True, "message": "Bot strategy activated"}

        # If it's an AccountListener, we need to replace it with BotRunner
        if existing and isinstance(existing, AccountListener):
            logger.info(f"Replacing AccountListener with BotRunner for {account_id}")
            # Stop the listener
            existing.stop()
            # Get the broker from the listener (reuse the connection)
            broker = existing.broker_adapter
            logger.info(f"Reusing broker connection from AccountListener for {account_id}")
        else:
            # No existing listener or bot - need to create broker connection from database
            broker = None
            logger.info(f"No AccountListener found for {account_id}, will create new broker connection")

        # Get account data and create broker if needed
        try:
            db_password = os.getenv("DB_PASSWORD", "") or os.getenv("DB_PASS", "")
            if not db_password:
                raise HTTPException(
                    status_code=500,
                    detail="Database password not configured. Please set DB_PASSWORD or DB_PASS in your .env file."
                )

            with get_db_connection() as conn:
                with conn.cursor(cursor_factory=RealDictCursor) as cur:
                    cur.execute("""
                        SELECT broker_type, ctrader_account_id, ctrader_password, ctrader_server,
                               ctrader_client_id, ctrader_client_secret,
                               mt5_login, mt5_password, mt5_server, mt5_path
                        FROM trade_control.accounts
                        WHERE id = %s
                    """, (account_id,))
                    acc_data = cur.fetchone()

            if not acc_data:
                raise HTTPException(status_code=404, detail="Account not found in database")

            # Create broker adapter if we don't already have one from AccountListener
            if not broker:
                import logging
                broker_logger = logging.getLogger(f"Bot-{account_id}")

                if acc_data['broker_type'] == 'ctrader':
                    if not acc_data['ctrader_account_id'] or not acc_data['ctrader_password']:
                        raise HTTPException(status_code=400, detail="cTrader credentials not configured")

                    broker = CTraderAdapter(
                        account_id=acc_data['ctrader_account_id'],
                        password=acc_data['ctrader_password'],
                        server=acc_data['ctrader_server'] or 'cTrader-Demo',
                        logger=broker_logger
                    )
                elif acc_data['broker_type'] == 'mt5':
                    if not acc_data['mt5_login'] or not acc_data['mt5_password']:
                        raise HTTPException(status_code=400, detail="MT5 credentials not configured")

                    # Get MT5 path: use account-specific path, or try user's default, or None
                    mt5_path = acc_data['mt5_path']
                    if not mt5_path and user:
                        # Try to get user's default MT5 path from settings
                        try:
                            from backend.db_auth import get_user_id
                            user_id = get_user_id(user)
                            if user_id:
                                with get_db_connection() as settings_conn:
                                    with settings_conn.cursor(cursor_factory=RealDictCursor) as settings_cur:
                                        settings_cur.execute("""
                                            SELECT default_mt5_path
                                            FROM trade_control.users
                                            WHERE id = %s
                                        """, (user_id,))
                                        user_settings = settings_cur.fetchone()
                                        if user_settings and user_settings.get('default_mt5_path'):
                                            mt5_path = user_settings['default_mt5_path']
                                            broker_logger.info(f"Using user's default MT5 path: {mt5_path}")
                        except Exception as e:
                            broker_logger.debug(f"Could not load user default MT5 path: {e}")

                    broker = MT5Adapter(
                        login=int(acc_data['mt5_login']),
                        password=acc_data['mt5_password'],
                        server=acc_data['mt5_server'] or 'ICMarkets-Demo',
                        path=mt5_path or None,
                        logger=broker_logger
                    )
                else:
                    raise HTTPException(status_code=400, detail=f"Unknown broker type: {acc_data['broker_type']}")

                # Connect broker
                if not broker.connect():
                    raise HTTPException(status_code=500, detail="Failed to connect to broker")

                logger.info(f"Created new broker connection for {account_id}")
            else:
                logger.info(f"Reusing existing broker connection for {account_id}")

            # Get strategy path from database if available (optional column)
            strategy_path = None
            try:
                with get_db_connection() as strategy_conn:
                    with strategy_conn.cursor(cursor_factory=RealDictCursor) as cur:
                        # Check if strategy_path column exists first
                        cur.execute("""
                            SELECT column_name
                            FROM information_schema.columns
                            WHERE table_schema = 'trade_control'
                            AND table_name = 'accounts'
                            AND column_name = 'strategy_path'
                        """)
                        if cur.fetchone():
                            # Column exists, try to get strategy_path
                            cur.execute("""
                                SELECT strategy_path FROM trade_control.accounts
                                WHERE id = %s
                            """, (account_id,))
                            acc_data_strategy = cur.fetchone()
                            if acc_data_strategy and acc_data_strategy.get('strategy_path'):
                                strategy_path = acc_data_strategy['strategy_path']
            except Exception as e:
                logger.debug(f"Could not fetch strategy_path (column may not exist): {e}")

            # Create BotRunner with strategy logic (this will load and execute strategy.py)
            bot = BotRunner(account_id, broker, strategy_path)

            # Register bot in bridge (replaces AccountListener if it was there)
            from backend.bot_bridge import list_accounts as bridge_list_accounts
            register_bot(account_id, bot)
            logger.info(f"Registered BotRunner '{account_id}' in bridge. Broker type: {type(broker).__name__}")
            logger.info(f"Currently registered accounts after registration: {bridge_list_accounts()}")

            # Start bot in background thread (this loads strategy and runs on_loop/on_tick)
            bot.start()

            # Enable trading (strategy logic will now execute)
            bot.set_trading_enabled(True)

            logger.info(f"✅ BotRunner started for {account_id} - strategy.py logic is now active")
            
            # Update database with account info
            try:
                account_info = broker.get_account_info()
                if account_info:
                    with get_db_connection() as update_conn:
                        with update_conn.cursor() as update_cur:
                            update_cur.execute("""
                                UPDATE trade_control.accounts
                                SET last_balance = %s, last_equity = %s,
                                    trading_enabled = true, updated_at = now()
                                WHERE id = %s
                            """, (account_info.balance, account_info.equity, account_id))
            except Exception as e:
                logger.debug(f"Failed to update account info in database: {e}")
            
            return {"ok": True, "message": "Bot created and started successfully"}
            
        except HTTPException:
            raise
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Failed to start bot: {str(e)}")
    
    def stop(self, account_id: str):
        """
        Stop bot trading strategy.
        Replaces BotRunner with AccountListener to maintain connection without strategy.
        """
        from backend.account_listener import AccountListener
        from backend.bot_runner import BotRunner
        from backend.bot_bridge import register_bot

        bot = self.get_bot(account_id)
        if not bot:
            raise HTTPException(status_code=404, detail="Bot not running")

        # If it's a BotRunner, stop it and replace with AccountListener
        if isinstance(bot, BotRunner):
            logger.info(f"Stopping BotRunner for {account_id} and replacing with AccountListener")

            # Get the broker before stopping
            broker = bot.broker_adapter

            # Disable trading and stop the bot
            if hasattr(bot, 'set_trading_enabled'):
                bot.set_trading_enabled(False)
            if hasattr(bot, 'stop'):
                bot.stop()

            # Create AccountListener to maintain connection without strategy
            listener = AccountListener(account_id, broker)

            # Register listener in bot bridge (replaces BotRunner)
            register_bot(account_id, listener)

            # Start listener thread (keeps connection alive, no strategy)
            listener.start()

            logger.info(f"✅ Replaced BotRunner with AccountListener for {account_id} - connection maintained, strategy stopped")
        else:
            # It's already an AccountListener or something else, just disable trading
            logger.info(f"Stopping {type(bot).__name__} for {account_id}")
            if hasattr(bot, 'set_trading_enabled'):
                bot.set_trading_enabled(False)

        # Update database
        try:
            db_password = os.getenv("DB_PASSWORD", "")
            if db_password:
                with get_db_connection() as conn:
                    with conn.cursor() as cur:
                        cur.execute("""
                            UPDATE trade_control.accounts
                            SET trading_enabled = false, updated_at = now()
                            WHERE id = %s
                        """, (account_id,))
        except Exception as e:
            logger.warning(f"Failed to update database: {e}")

        return {"ok": True, "message": "Bot strategy stopped. Account connection maintained for manual trading and charts."}
    
    def pause(self, account_id: str):
        """Pause bot trading."""
        bot = self.get_bot(account_id)
        if not bot:
            raise HTTPException(status_code=404, detail="Bot not running")
        if hasattr(bot, 'set_manual_pause'):
            bot.set_manual_pause(True)
        return {"ok": True}
    
    def play(self, account_id: str):
        """Resume bot trading."""
        bot = self.get_bot(account_id)
        if not bot:
            raise HTTPException(status_code=404, detail="Bot not running")
        if hasattr(bot, 'set_manual_pause'):
            bot.set_manual_pause(False)
        return {"ok": True}
    
    def force_trade(self, req: ForceTradeRequest):
        """Force place a trade. Works with or without bot running."""
        from core.broker_adapter import OrderDirection
        
        # Try to get broker from bot first, then from account connection
        bot = self.get_bot(req.account_id)
        broker = None
        if bot:
            broker = getattr(bot, 'broker', None) or getattr(bot, 'broker_adapter', None)
            # If bot has trigger_force_execution, use it (bot-specific logic)
            if hasattr(bot, 'trigger_force_execution'):
                bot.trigger_force_execution(req.direction, silent=req.silent)
                return {"ok": True}
        
        # If no broker from bot, get connection directly
        if not broker:
            broker = self.get_broker_for_account(req.account_id)
        
        if not broker:
            raise HTTPException(status_code=500, detail="Broker not connected. Please ensure the account is configured.")
        
        # Place order directly via broker
        direction = OrderDirection.BUY if req.direction.upper() == "BUY" else OrderDirection.SELL
        volume = req.volume if req.volume is not None else 0.01  # Use frontend volume, fallback to default
        
        result = broker.place_order(
            symbol="XAUUSD",  # Default symbol, could be made configurable
            direction=direction,
            volume=volume
        )
        
        if result.success:
            return {"ok": True, "ticket": result.ticket}
        else:
            raise HTTPException(status_code=500, detail=f"Trade failed: {result.error}")


controller = BotController()


# ---------- Routes ----------

@app.get("/")
def root():
    return {"name": "Manipulai API", "version": "0.1.0", "status": "running"}


@app.get("/health")
def health():
    return {"status": "ok"}


# ---------- Authentication Endpoints ----------

# Add the new imports for manual trading
from backend.manual_trading_routes import manual_trading_router
from backend.public_market_data import public_market_router
from core.market_data_service import MarketDataService

# Include the new routers
app.include_router(manual_trading_router, prefix="/api/manual", tags=["manual_trading"])
app.include_router(public_market_router, prefix="/public")

class RegisterRequest(BaseModel):
    username: str
    password: str
    email: str


class VerifyEmailRequest(BaseModel):
    token: str


class LoginRequest(BaseModel):
    username: str
    password: str
    two_factor_code: Optional[str] = None


class Enable2FARequest(BaseModel):
    code: str  # Verification code to confirm 2FA setup


@app.post("/api/register")
def register(req: RegisterRequest):
    """Register a new user account."""
    from backend.db_auth import create_user, get_user_info

    # Validate input
    if len(req.username) < 3:
        raise HTTPException(status_code=400, detail="Username must be at least 3 characters")
    if len(req.password) < 8:
        raise HTTPException(status_code=400, detail="Password must be at least 8 characters")
    if not req.email or "@" not in req.email:
        raise HTTPException(status_code=400, detail="Valid email address is required")

    # Check if username already exists
    if get_user_info(req.username):
        raise HTTPException(status_code=400, detail="Username already exists")

    # Create user
    success, verification_token = create_user(
        username=req.username,
        password=req.password,
        email=req.email,
        is_admin=False
    )

    if not success:
        raise HTTPException(status_code=400, detail="Failed to create user. Username may already exist.")

    # Send verification email
    from backend.email_service import get_email_service
    email_service = get_email_service()
    email_sent = email_service.send_verification_email(req.email, req.username, verification_token)

    if email_sent:
        return {
            "ok": True,
            "message": "Account created successfully. Please check your email for verification link."
        }
    else:
        # If email service is disabled or fails, return token (for development)
        return {
            "ok": True,
            "message": "Account created successfully. Email service is not configured. Use the verification token below.",
            "verification_token": verification_token,  # Only returned if email fails
            "email_sent": False
        }


@app.post("/api/verify-email")
def verify_email(req: VerifyEmailRequest):
    """Verify email address using verification token."""
    from backend.db_auth import verify_email_token

    success, username = verify_email_token(req.token)
    if not success:
        raise HTTPException(status_code=400, detail="Invalid or expired verification token")

    return {
        "ok": True,
        "message": f"Email verified successfully for user: {username}"
    }


@app.post("/api/login")
def login(req: LoginRequest):
    """Login endpoint (returns success, 2FA required status)."""
    from backend.db_auth import verify_password, get_user_info, verify_2fa_code

    # Verify password
    if not verify_password(req.username, req.password):
        raise HTTPException(status_code=401, detail="Invalid username or password")

    # Get user info
    user_info = get_user_info(req.username)
    if not user_info:
        raise HTTPException(status_code=401, detail="User not found")

    # Check if email is verified (skip for admin)
    if not user_info.get('is_admin') and not user_info.get('email_verified'):
        raise HTTPException(
            status_code=403,
            detail="Please verify your email address before logging in. Check your email for the verification link."
        )

    # Check if 2FA is enabled
    if user_info.get('two_factor_enabled'):
        if not req.two_factor_code:
            return {
                "ok": True,
                "two_factor_required": True,
                "message": "Two-factor authentication required. Please provide your 2FA code."
            }

        # Verify 2FA code
        if not verify_2fa_code(req.username, req.two_factor_code):
            raise HTTPException(status_code=401, detail="Invalid 2FA code")

    # Login successful
    return {
        "ok": True,
        "two_factor_required": False,
        "message": "Login successful",
        "username": req.username,
        "is_admin": user_info.get('is_admin', False)
    }


@app.post("/api/2fa/enable")
def enable_2fa_endpoint(user=Depends(authenticate)):
    """Generate 2FA secret and QR code."""
    from backend.db_auth import generate_2fa_secret
    import qrcode
    import io
    import base64

    success, secret, provisioning_uri = generate_2fa_secret(user)
    if not success:
        raise HTTPException(status_code=500, detail="Failed to generate 2FA secret")

    # Generate QR code
    qr = qrcode.QRCode(version=1, box_size=10, border=5)
    qr.add_data(provisioning_uri)
    qr.make(fit=True)

    img = qr.make_image(fill_color="black", back_color="white")
    buffer = io.BytesIO()
    img.save(buffer, format='PNG')
    qr_code_base64 = base64.b64encode(buffer.getvalue()).decode()

    return {
        "ok": True,
        "secret": secret,  # For manual entry
        "qr_code": f"data:image/png;base64,{qr_code_base64}",
        "provisioning_uri": provisioning_uri,
        "message": "Scan the QR code with your authenticator app, then verify with a code to enable 2FA."
    }


@app.post("/api/2fa/verify")
def verify_2fa_setup(req: Enable2FARequest, user=Depends(authenticate)):
    """Verify 2FA code and enable 2FA for the user."""
    from backend.db_auth import verify_2fa_code, enable_2fa

    # Verify the code
    if not verify_2fa_code(user, req.code):
        raise HTTPException(status_code=400, detail="Invalid 2FA code")

    # Enable 2FA
    if not enable_2fa(user):
        raise HTTPException(status_code=500, detail="Failed to enable 2FA")

    return {
        "ok": True,
        "message": "Two-factor authentication enabled successfully"
    }


@app.post("/api/2fa/disable")
def disable_2fa_endpoint(user=Depends(authenticate)):
    """Disable 2FA for the current user."""
    from backend.db_auth import disable_2fa

    if not disable_2fa(user):
        raise HTTPException(status_code=500, detail="Failed to disable 2FA")

    return {
        "ok": True,
        "message": "Two-factor authentication disabled successfully"
    }


@app.get("/api/accounts", response_model=List[Account])
def api_list_accounts(user=Depends(authenticate)):
    return controller.list_accounts(user)


class ConnectAccountRequest(BaseModel):
    account_id: str
    broker_type: str  # 'ctrader' or 'mt5'
    # cTrader fields
    ctrader_account_id: Optional[str] = None
    ctrader_password: Optional[str] = None
    ctrader_server: Optional[str] = None
    ctrader_client_id: Optional[str] = None
    ctrader_client_secret: Optional[str] = None
    # MT5 fields
    mt5_login: Optional[str] = None
    mt5_password: Optional[str] = None
    mt5_server: Optional[str] = None
    mt5_path: Optional[str] = None


# IMPORTANT: This route must come BEFORE /accounts/{account_id} to avoid route conflicts
@app.post("/api/accounts/connect")
def api_connect_account(req: ConnectAccountRequest, user=Depends(authenticate)):
    """
    Connect to an account and save credentials to database.
    This connects the account for manual trading and charts WITHOUT starting the bot.
    User must explicitly click START to begin automated trading.
    """
    from backend.db_pool import get_db_connection
    from backend.db_auth import get_user_id
    from backend.account_manager import AccountManager

    try:
        db_password = os.getenv("DB_PASSWORD", "") or os.getenv("DB_PASS", "")
        if not db_password:
            raise HTTPException(
                status_code=500,
                detail="Database not configured. Account storage requires PostgreSQL. Please set DB_PASSWORD in your .env file. See docs/DATABASE_OPTIONAL.md for setup instructions."
            )

        # Get user_id for the logged-in user
        user_id = get_user_id(user)
        if not user_id:
            raise HTTPException(status_code=401, detail="User not found")

        # Save account credentials to database
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    INSERT INTO trade_control.accounts (
                        id, name, broker_type, user_id,
                        ctrader_account_id, ctrader_password, ctrader_server,
                        ctrader_client_id, ctrader_client_secret,
                        mt5_login, mt5_password, mt5_server, mt5_path,
                        trading_enabled, manual_pause
                    ) VALUES (
                        %s, %s, %s, %s,
                        %s, %s, %s,
                        %s, %s,
                        %s, %s, %s, %s,
                        false, false
                    )
                    ON CONFLICT (id) DO UPDATE SET
                        name = EXCLUDED.name,
                        broker_type = EXCLUDED.broker_type,
                        user_id = EXCLUDED.user_id,
                        -- Only update cTrader fields if they are provided (not NULL)
                        ctrader_account_id = COALESCE(EXCLUDED.ctrader_account_id, trade_control.accounts.ctrader_account_id),
                        ctrader_password = COALESCE(EXCLUDED.ctrader_password, trade_control.accounts.ctrader_password),
                        ctrader_server = COALESCE(EXCLUDED.ctrader_server, trade_control.accounts.ctrader_server),
                        ctrader_client_id = COALESCE(EXCLUDED.ctrader_client_id, trade_control.accounts.ctrader_client_id),
                        ctrader_client_secret = COALESCE(EXCLUDED.ctrader_client_secret, trade_control.accounts.ctrader_client_secret),
                        -- Only update MT5 fields if they are provided (not NULL)
                        mt5_login = COALESCE(EXCLUDED.mt5_login, trade_control.accounts.mt5_login),
                        mt5_password = COALESCE(EXCLUDED.mt5_password, trade_control.accounts.mt5_password),
                        mt5_server = COALESCE(EXCLUDED.mt5_server, trade_control.accounts.mt5_server),
                        mt5_path = COALESCE(EXCLUDED.mt5_path, trade_control.accounts.mt5_path),
                        updated_at = now()
            """, (
                req.account_id,
                req.account_id,  # Use account_id as name if not provided
                req.broker_type,
                user_id,  # Link to user
                req.ctrader_account_id,
                req.ctrader_password,
                req.ctrader_server,
                req.ctrader_client_id,
                req.ctrader_client_secret,
                req.mt5_login,
                req.mt5_password,
                req.mt5_server,
                req.mt5_path
            ))

        # Now connect the account for manual trading (without starting bot)
        # This allows immediate chart access and manual trading
        account_manager = AccountManager()
        connection_result = account_manager.connect_account_for_manual_trading(req.account_id, user)

        # Use the connection result message
        connection_test_result = connection_result.get('message', None) if connection_result else None

        # SKIP the old connection test - it disconnects MT5 which breaks the AccountListener connection
        # The account_manager already tested the connection above
        if False and req.broker_type == 'ctrader' and req.ctrader_account_id and req.ctrader_password:
            try:
                from core.ctrader_adapter import CTraderAdapter
                import logging
                logger = logging.getLogger("ConnectionTest")
                
                # Create adapter and test connection
                adapter = CTraderAdapter(
                    account_id=req.ctrader_account_id,
                    password=req.ctrader_password,
                    server=req.ctrader_server or 'cTrader-Demo',
                    logger=logger
                )
                
                # Try to connect
                try:
                    if adapter.connect():
                        connection_test_result = "Connection test successful! Credentials are valid."
                        adapter.disconnect()
                    else:
                        connection_test_result = "Connection test failed - please verify your cTrader credentials"
                except Exception as conn_error:
                    # This will catch authentication errors from the adapter
                    error_msg = str(conn_error)
                    if "401" in error_msg or "unauthorized" in error_msg.lower() or "Invalid" in error_msg.lower() or "authentication" in error_msg.lower():
                        raise HTTPException(
                            status_code=401,
                            detail=f"cTrader authentication failed: {error_msg}. Please check your account ID ({req.ctrader_account_id}), password, and server ({req.ctrader_server or 'cTrader-Demo'}) are correct."
                        )
                    raise
            except HTTPException:
                raise
            except Exception as e:
                error_msg = str(e)
                if "401" in error_msg or "unauthorized" in error_msg.lower():
                    raise HTTPException(
                        status_code=401,
                        detail=f"cTrader authentication failed: {error_msg}"
                    )
                connection_test_result = f"Connection test error: {error_msg}"
        elif False and req.broker_type == 'mt5' and req.mt5_login and req.mt5_password:
            # SKIP MT5 connection test - it disconnects MT5 which breaks the AccountListener connection
            # The account_manager already tested the connection above
            try:
                from core.mt5_adapter import MT5Adapter
                import logging
                logger = logging.getLogger("ConnectionTest")
                
                # Create adapter and test connection
                logger.info(f"Creating MT5Adapter for connection test with login {req.mt5_login}")
                adapter = MT5Adapter(
                    login=int(req.mt5_login),
                    password=req.mt5_password,
                    server=req.mt5_server or 'ICMarkets-Demo',
                    path=req.mt5_path or None
                )
                logger.info(f"MT5Adapter created for connection test: {adapter}")
                
                # Try to connect
                try:
                    if adapter.connect():
                        account_info = adapter.get_account_info()
                        if account_info:
                            connection_test_result = f"Connection test successful! Connected to MT5 account {account_info.login} on {account_info.server}. Balance: ${account_info.balance:.2f}"
                        else:
                            connection_test_result = "Connection test successful! (Account info not available)"
                        adapter.disconnect()
                    else:
                        connection_test_result = "Connection test failed - please verify your MT5 credentials and ensure MT5 terminal is running"
                except Exception as conn_error:
                    error_msg = str(conn_error)
                    if "401" in error_msg or "unauthorized" in error_msg.lower() or "Invalid" in error_msg.lower() or "authentication" in error_msg.lower() or "login" in error_msg.lower():
                        raise HTTPException(
                            status_code=401,
                            detail=f"MT5 authentication failed: {error_msg}. Please check your login ({req.mt5_login}), password, and server ({req.mt5_server or 'ICMarkets-Demo'}) are correct."
                        )
                    raise
            except HTTPException:
                raise
            except Exception as e:
                error_msg = str(e)
                if "401" in error_msg or "unauthorized" in error_msg.lower() or "login" in error_msg.lower():
                    raise HTTPException(
                        status_code=401,
                        detail=f"MT5 authentication failed: {error_msg}"
                    )
                connection_test_result = f"Connection test error: {error_msg}"
        
        # After successful connection, fetch and sync historical trades
        try:
            # Get adapter if we created one during connection test
            broker_adapter = None
            if req.broker_type == 'mt5' and req.mt5_login and req.mt5_password:
                try:
                    from core.mt5_adapter import MT5Adapter
                    broker_adapter = MT5Adapter(
                        login=int(req.mt5_login),
                        password=req.mt5_password,
                        server=req.mt5_server or 'ICMarkets-Demo',
                        path=req.mt5_path or None
                    )
                    if broker_adapter.connect():
                        sync_historical_trades(req.account_id, req.broker_type, broker_adapter)
                        try:
                            broker_adapter.disconnect()
                        except:
                            pass
                except Exception as e:
                    logger.debug(f"Could not sync MT5 historical trades: {e}")
            elif req.broker_type == 'ctrader' and req.ctrader_account_id and req.ctrader_password:
                try:
                    from core.ctrader_adapter import CTraderAdapter
                    import logging
                    temp_logger = logging.getLogger("SyncBroker")
                    broker_adapter = CTraderAdapter(
                        account_id=req.ctrader_account_id,
                        password=req.ctrader_password,
                        server=req.ctrader_server or 'cTrader-Demo',
                        logger=temp_logger
                    )
                    if broker_adapter.connect():
                        sync_historical_trades(req.account_id, req.broker_type, broker_adapter)
                        try:
                            broker_adapter.disconnect()
                        except:
                            pass
                except Exception as e:
                    logger.debug(f"Could not sync cTrader historical trades: {e}")
        except Exception as sync_error:
            logger.warning(f"Failed to sync historical trades for {req.account_id}: {sync_error}")
            # Don't fail the connection if sync fails

        # Return success message indicating account is connected for manual trading
        message = "Account connected successfully! "
        if connection_test_result:
            message += connection_test_result
        else:
            message += "You can now view live charts and trade manually. Click START to begin automated trading."

        return {
            "ok": True,
            "message": message,
            "connected": True,
            "bot_running": False
        }
    except HTTPException:
        raise
    except Exception as e:
        error_msg = str(e)
        if "password" in error_msg.lower() or "authentication" in error_msg.lower() or "fe_sendauth" in error_msg.lower():
            raise HTTPException(
                status_code=500,
                detail="Database connection failed: Password not configured. Please create a .env file in the backend directory with: DB_PASSWORD=your_postgres_password"
            )
        raise HTTPException(status_code=500, detail=f"Failed to connect account: {error_msg}")


def sync_historical_trades(account_id: str, broker_type: str, adapter):
    """Fetch and save historical trades from broker when account connects."""
    logger.info(f"Starting historical trade sync for account {account_id} (broker_type: {broker_type})")
    try:
        from backend.db_pool import get_db_connection, USE_POOL
        from datetime import datetime, timedelta, timezone
        
        if not USE_POOL:
            logger.warning(f"Database pool not available, skipping historical trade sync for {account_id}")
            return
        
        if not adapter:
            logger.warning(f"No broker adapter provided for historical trade sync for {account_id}")
            return
        
        # Ensure adapter is connected
        if not adapter.is_connected():
            logger.info(f"Broker adapter not connected, attempting to connect for {account_id}")
            if not adapter.connect():
                logger.error(f"Failed to connect broker adapter for historical trade sync for {account_id}")
                return
            logger.info(f"Successfully connected broker adapter for {account_id}")
        
        # Fetch historical trades (last 90 days)
        date_from = datetime.now(timezone.utc) - timedelta(days=90)
        date_to = datetime.now(timezone.utc)
        logger.info(f"Fetching historical trades from {date_from.date()} to {date_to.date()} for account {account_id}")
        
        historical_trades = []
        
        # Try to use adapter's get_deal_history method if available
        if hasattr(adapter, 'get_deal_history'):
            logger.info(f"Using adapter.get_deal_history() for {account_id}")
            deals = adapter.get_deal_history(date_from, date_to)
        elif hasattr(adapter, '_mt5') and adapter._mt5:
            logger.info(f"Using direct MT5 API for {account_id}")
            try:
                import MetaTrader5 as mt5
                # Get deals (closed positions)
                deals = mt5.history_deals_get(date_from, date_to)
                if deals:
                    logger.info(f"Fetched {len(deals)} deals directly from MT5 for {account_id}")
                else:
                    error = mt5.last_error()
                    logger.warning(f"MT5.history_deals_get() returned None for {account_id}. Error: {error}")
                    deals = None
            except Exception as e:
                logger.error(f"Error calling MT5.history_deals_get() for {account_id}: {e}", exc_info=True)
                deals = None
        else:
            logger.warning(f"Broker adapter for {account_id} does not support historical deal fetching")
            deals = None
        
        if deals:
            try:
                # Group deals by position to reconstruct trades
                position_deals = {}
                for deal in deals:
                    pos_id = deal.position_id
                    if pos_id not in position_deals:
                        position_deals[pos_id] = []
                    position_deals[pos_id].append(deal)
                
                # Convert to trade format
                for pos_id, deals_list in position_deals.items():
                    if len(deals_list) >= 2:  # At least open and close
                        open_deal = deals_list[0] if deals_list[0].entry == 0 else None
                        close_deal = deals_list[-1] if deals_list[-1].entry == 1 else None
                        
                        if open_deal and close_deal:
                            historical_trades.append({
                                'ticket': pos_id,
                                'symbol': open_deal.symbol,
                                'direction': 'BUY' if open_deal.type == 0 else 'SELL',
                                'volume': open_deal.volume,
                                'price_open': open_deal.price,
                                'price_close': close_deal.price,
                                'profit': close_deal.profit,
                                'open_time': datetime.fromtimestamp(open_deal.time, tz=timezone.utc),
                                'close_time': datetime.fromtimestamp(close_deal.time, tz=timezone.utc)
                            })
            except Exception as e:
                logger.error(f"Error processing MT5 historical deals for {account_id}: {e}", exc_info=True)
        else:
            logger.info(f"No deals found for account {account_id} in the last 90 days")
        
        # Save to database if we have trades
        if historical_trades:
            logger.info(f"Saving {len(historical_trades)} historical trades to database for account {account_id}")
            try:
                with get_db_connection() as conn:
                    with conn.cursor() as cur:
                        for trade in historical_trades:
                            # Save to bot.trades table if it exists
                            try:
                                cur.execute("""
                                    INSERT INTO bot.trades (
                                        account_id, strategy_id, deal_ticket, symbol, trade_type,
                                        open_time, open_price, volume,
                                        close_time, close_price, profit,
                                        created_at, updated_at
                                    ) VALUES (
                                        %s, %s, %s, %s, %s,
                                        %s, %s, %s,
                                        %s, %s, %s,
                                        CURRENT_TIMESTAMP, CURRENT_TIMESTAMP
                                    )
                                    ON CONFLICT (account_id, deal_ticket) DO UPDATE SET
                                        close_time = EXCLUDED.close_time,
                                        close_price = EXCLUDED.close_price,
                                        profit = EXCLUDED.profit,
                                        updated_at = CURRENT_TIMESTAMP
                                """, (
                                    account_id,
                                    account_id,  # Use account_id as strategy_id
                                    trade['ticket'],
                                    trade['symbol'],
                                    trade['direction'],
                                    trade['open_time'],
                                    trade['price_open'],
                                    trade['volume'],
                                    trade['close_time'],
                                    trade['price_close'],
                                    trade['profit']
                                ))
                            except Exception as e:
                                # Table might not exist, skip
                                logger.warning(f"Could not save trade {trade.get('ticket', 'unknown')} to bot.trades for {account_id}: {e}")
                                pass
                        conn.commit()
                        logger.info(f"Successfully synced {len(historical_trades)} historical trades to database for account {account_id}")
            except Exception as e:
                logger.error(f"Error saving historical trades to database for {account_id}: {e}", exc_info=True)
        else:
            logger.info(f"No historical trades to save for account {account_id}")
    except Exception as e:
        logger.error(f"Error syncing historical trades for {account_id}: {e}", exc_info=True)


@app.delete("/api/accounts/{account_id}")
def api_delete_account(account_id: str, user=Depends(authenticate)):
    """Delete/disconnect an account from the database."""
    from backend.db_pool import get_db_connection
    from backend.db_auth import get_user_id

    try:
        db_password = os.getenv("DB_PASSWORD", "") or os.getenv("DB_PASS", "")
        if not db_password:
            raise HTTPException(
                status_code=500,
                detail="Database not configured. Account deletion requires PostgreSQL. Please set DB_PASSWORD in your .env file."
            )

        # Get user_id for the logged-in user
        user_id = get_user_id(user)
        if not user_id:
            raise HTTPException(status_code=401, detail="User not found")

        with get_db_connection() as conn:
            with conn.cursor() as cur:
                # Check if account exists and belongs to user (or user is admin)
                cur.execute("""
                    SELECT id, user_id FROM trade_control.accounts WHERE id = %s
                """, (account_id,))
                account = cur.fetchone()

                if not account:
                    raise HTTPException(status_code=404, detail="Account not found")

                # Check if user owns the account or is admin
                is_admin = user == "admin"  # Simple check - you may want to check is_admin flag from users table
                account_user_id = account[1] if account[1] else None

                if not is_admin and account_user_id != user_id:
                    raise HTTPException(status_code=403, detail="You don't have permission to delete this account")

                # Delete related records from bot schema that don't have FK constraints
                cur.execute("""
                    DELETE FROM bot.trades WHERE account_id = %s
                """, (account_id,))

                cur.execute("""
                    DELETE FROM bot.bot_config WHERE account_id = %s
                """, (account_id,))

                cur.execute("""
                    DELETE FROM bot.bot_decision_log WHERE account_id = %s
                """, (account_id,))

                cur.execute("""
                    DELETE FROM bot.bot_performance_log WHERE account_id = %s
                """, (account_id,))

                cur.execute("""
                    DELETE FROM bot.logs WHERE account_id = %s
                """, (account_id,))

                cur.execute("""
                    DELETE FROM bot.signals WHERE account_id = %s
                """, (account_id,))

                # Delete the account (CASCADE will handle related records in trade_control schema)
                cur.execute("""
                    DELETE FROM trade_control.accounts WHERE id = %s
                """, (account_id,))

                if cur.rowcount == 0:
                    raise HTTPException(status_code=404, detail="Account not found")

        # Also remove from broker cache if it exists
        try:
            from backend.broker_cache import get_broker_cache
            broker_cache = get_broker_cache()
            # Invalidate any cached connections for this account
            # We can't easily find the cache key, but connections will expire naturally
            logger.info(f"Account {account_id} deleted. Cached broker connections will expire naturally.")
        except Exception as e:
            logger.debug(f"Could not clear broker cache for {account_id}: {e}")

        return {
            "ok": True,
            "message": f"Account {account_id} has been disconnected and removed."
        }
    except HTTPException:
        raise
    except Exception as e:
        error_msg = str(e)
        logger.error(f"Failed to delete account: {error_msg}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to delete account: {error_msg}")


@app.get("/api/accounts/{account_id}", response_model=Account)
def api_get_account(account_id: str, user=Depends(authenticate)):
    """Get account details. Can be used to view account page."""
    return controller.get_status(account_id, user)


@app.get("/api/user/current-account")
def api_get_current_account(user=Depends(authenticate)):
    """Get the current user's primary account info for dropdown display."""
    from backend.db_pool import get_db_connection
    from backend.db_auth import get_user_id
    from psycopg2.extras import RealDictCursor
    
    try:
        user_id = get_user_id(user)
        if not user_id:
            raise HTTPException(status_code=404, detail="User not found")
        
        db_password = os.getenv("DB_PASSWORD", "") or os.getenv("DB_PASS", "")
        if not db_password:
            raise HTTPException(status_code=500, detail="Database not configured")
        
        # Get user's first account (or most recently used)
        with get_db_connection() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute("""
                    SELECT id, name, broker_type, trading_enabled, manual_pause,
                           last_balance, last_equity, updated_at
                    FROM trade_control.accounts
                    WHERE user_id = %s
                    ORDER BY updated_at DESC NULLS LAST, created_at DESC
                    LIMIT 1
                """, (user_id,))
                account = cur.fetchone()
        
        if not account:
            # No account found - return default
            return {
                "account_id": user,
                "account_name": user,
                "has_accounts": False
            }
        
        # Check if bot is running
        bot = controller.get_bot(account['id'])
        is_running = bot is not None
        
        return {
            "account_id": account['id'],
            "account_name": account['name'] or account['id'],
            "broker_type": account.get('broker_type', 'ctrader'),
            "balance": float(account['last_balance'] or 0),
            "equity": float(account['last_equity'] or 0),
            "trading_enabled": account['trading_enabled'] or False,
            "is_running": is_running,
            "has_accounts": True
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting current account: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to get current account: {str(e)}")


@app.get("/api/accounts/{account_id}/trades", response_model=List[Trade])
def api_get_trades(account_id: str, user=Depends(authenticate)):
    return controller.list_trades(account_id)


@app.post("/api/accounts/{account_id}/start")
def api_start(account_id: str, user=Depends(authenticate)):
    return controller.start(account_id, user=user)


@app.post("/api/accounts/{account_id}/stop")
def api_stop(account_id: str, user=Depends(authenticate)):
    return controller.stop(account_id)


@app.post("/api/accounts/{account_id}/pause")
def api_pause(account_id: str, user=Depends(authenticate)):
    return controller.pause(account_id)


@app.post("/api/accounts/{account_id}/play")
def api_play(account_id: str, user=Depends(authenticate)):
    return controller.play(account_id)


@app.post("/api/force_trade")
def api_force_trade(req: ForceTradeRequest, user=Depends(authenticate)):
    return controller.force_trade(req)


@app.post("/api/accounts/{account_id}/close_all")
def api_close_all(account_id: str, debug: bool = Query(False), user=Depends(authenticate)):
    """Close all positions. Works with or without bot running.

    If `debug=true` is provided, return per-ticket close results in `details` for diagnostics.
    """
    from backend.trading_actions import close_all
    
    # Try to get broker from manually connected account or running bot
    broker = controller.get_broker_for_account(account_id)
    if not broker:
        raise HTTPException(status_code=500, detail="Broker not connected. Please connect your account first.")
    
    result = close_all(account_id, broker, debug=debug)

    # If debug requested, always return status 200 with details to aid diagnostics
    if debug:
        return {
            "ok": result.get('success', False),
            "closed": result.get('closed', 0),
            "total": result.get('total', 0),
            "errors": result.get('errors', []),
            "details": result.get('details', [])
        }

    if result['success']:
        return {"ok": True, "closed": result['closed'], "total": result['total']}
    else:
        raise HTTPException(status_code=500, detail=f"Failed to close positions: {', '.join(result['errors'])}")


@app.post("/api/accounts/{account_id}/close_buys")
def api_close_buys(account_id: str, user=Depends(authenticate)):
    """Close all buy positions. Works with or without bot running."""
    from backend.trading_actions import close_buys
    
    # Try to get broker from bot first, then from account connection
    broker = controller.get_broker_for_account(account_id)
    if not broker:
        raise HTTPException(status_code=500, detail="Broker not connected. Please ensure the account is configured.")
    
    result = close_buys(account_id, broker)
    if result['success']:
        return {"ok": True, "closed": result['closed'], "total": result['total']}
    else:
        raise HTTPException(status_code=500, detail=f"Failed to close BUY positions: {', '.join(result['errors'])}")


@app.post("/api/accounts/{account_id}/close_sells")
def api_close_sells(account_id: str, user=Depends(authenticate)):
    """Close all sell positions. Works with or without bot running."""
    from backend.trading_actions import close_sells
    
    # Try to get broker from bot first, then from account connection
    broker = controller.get_broker_for_account(account_id)
    if not broker:
        raise HTTPException(status_code=500, detail="Broker not connected. Please ensure the account is configured.")
    
    result = close_sells(account_id, broker)
    if result['success']:
        return {"ok": True, "closed": result['closed'], "total": result['total']}
    else:
        raise HTTPException(status_code=500, detail=f"Failed to close SELL positions: {', '.join(result['errors'])}")


@app.post("/api/accounts/{account_id}/close_profitable_buys")
def api_close_profitable_buys(account_id: str, user=Depends(authenticate)):
    """Close only profitable buy positions."""
    broker = controller.get_broker_for_account(account_id)
    if not broker:
        raise HTTPException(status_code=500, detail="Broker not connected. Please ensure the account is configured.")
    
    # Get all positions and filter for profitable BUYs
    positions = broker.get_positions()
    closed = 0
    errors = []
    profitable_buys = [p for p in positions if p.type == 0 and p.profit > 0]
    
    for position in profitable_buys:
        result = broker.close_position(position.ticket)
        # Check if result is OrderResult object or dict
        if hasattr(result, 'success'):
            if result.success:
                closed += 1
            else:
                errors.append(f"Ticket {position.ticket}: {result.error or 'Unknown error'}")
        elif isinstance(result, dict) and result.get('success'):
            closed += 1
        else:
            error_msg = result.get('error', 'Unknown error') if isinstance(result, dict) else str(result)
            errors.append(f"Ticket {position.ticket}: {error_msg}")
    
    if errors:
        logger.warning(f"Closed {closed}/{len(profitable_buys)} profitable BUY positions with errors: {errors}")
    
    return {"ok": True, "closed": closed, "total": len(profitable_buys), "errors": errors if errors else None}


@app.post("/api/accounts/{account_id}/close_profitable_sells")
def api_close_profitable_sells(account_id: str, user=Depends(authenticate)):
    """Close only profitable sell positions."""
    broker = controller.get_broker_for_account(account_id)
    if not broker:
        raise HTTPException(status_code=500, detail="Broker not connected. Please ensure the account is configured.")
    
    # Get all positions and filter for profitable SELLs
    positions = broker.get_positions()
    closed = 0
    errors = []
    profitable_sells = [p for p in positions if p.type == 1 and p.profit > 0]
    
    for position in profitable_sells:
        result = broker.close_position(position.ticket)
        # Check if result is OrderResult object or dict
        if hasattr(result, 'success'):
            if result.success:
                closed += 1
            else:
                errors.append(f"Ticket {position.ticket}: {result.error or 'Unknown error'}")
        elif isinstance(result, dict) and result.get('success'):
            closed += 1
        else:
            error_msg = result.get('error', 'Unknown error') if isinstance(result, dict) else str(result)
            errors.append(f"Ticket {position.ticket}: {error_msg}")
    
    if errors:
        logger.warning(f"Closed {closed}/{len(profitable_sells)} profitable SELL positions with errors: {errors}")
    
    return {"ok": True, "closed": closed, "total": len(profitable_sells), "errors": errors if errors else None}


@app.post("/api/accounts/{account_id}/close_losing_buys")
def api_close_losing_buys(account_id: str, user=Depends(authenticate)):
    """Close only losing buy positions."""
    broker = controller.get_broker_for_account(account_id)
    if not broker:
        raise HTTPException(status_code=500, detail="Broker not connected. Please ensure the account is configured.")
    
    # Get all positions and filter for losing BUYs
    positions = broker.get_positions()
    closed = 0
    errors = []
    losing_buys = [p for p in positions if p.type == 0 and p.profit < 0]
    
    for position in losing_buys:
        result = broker.close_position(position.ticket)
        # Check if result is OrderResult object or dict
        if hasattr(result, 'success'):
            if result.success:
                closed += 1
            else:
                errors.append(f"Ticket {position.ticket}: {result.error or 'Unknown error'}")
        elif isinstance(result, dict) and result.get('success'):
            closed += 1
        else:
            error_msg = result.get('error', 'Unknown error') if isinstance(result, dict) else str(result)
            errors.append(f"Ticket {position.ticket}: {error_msg}")
    
    if errors:
        logger.warning(f"Closed {closed}/{len(losing_buys)} losing BUY positions with errors: {errors}")
    
    return {"ok": True, "closed": closed, "total": len(losing_buys), "errors": errors if errors else None}


@app.post("/api/accounts/{account_id}/close_losing_sells")
def api_close_losing_sells(account_id: str, user=Depends(authenticate)):
    """Close only losing sell positions."""
    broker = controller.get_broker_for_account(account_id)
    if not broker:
        raise HTTPException(status_code=500, detail="Broker not connected. Please ensure the account is configured.")
    
    # Get all positions and filter for losing SELLs
    positions = broker.get_positions()
    closed = 0
    errors = []
    losing_sells = [p for p in positions if p.type == 1 and p.profit < 0]
    
    for position in losing_sells:
        result = broker.close_position(position.ticket)
        # Check if result is OrderResult object or dict
        if hasattr(result, 'success'):
            if result.success:
                closed += 1
            else:
                errors.append(f"Ticket {position.ticket}: {result.error or 'Unknown error'}")
        elif isinstance(result, dict) and result.get('success'):
            closed += 1
        else:
            error_msg = result.get('error', 'Unknown error') if isinstance(result, dict) else str(result)
            errors.append(f"Ticket {position.ticket}: {error_msg}")
    
    if errors:
        logger.warning(f"Closed {closed}/{len(losing_sells)} losing SELL positions with errors: {errors}")
    
    return {"ok": True, "closed": closed, "total": len(losing_sells), "errors": errors if errors else None}


@app.post("/api/accounts/{account_id}/close_profitable_all")
def api_close_profitable_all(account_id: str, user=Depends(authenticate)):
    """Close all profitable positions."""
    broker = controller.get_broker_for_account(account_id)
    if not broker:
        raise HTTPException(status_code=500, detail="Broker not connected. Please ensure the account is configured.")
    
    # Get all positions and filter for profitable
    positions = broker.get_positions()
    closed = 0
    errors = []
    profitable_positions = [p for p in positions if p.profit > 0]
    
    for position in profitable_positions:
        result = broker.close_position(position.ticket)
        # Check if result is OrderResult object or dict
        if hasattr(result, 'success'):
            if result.success:
                closed += 1
            else:
                errors.append(f"Ticket {position.ticket}: {result.error or 'Unknown error'}")
        elif isinstance(result, dict) and result.get('success'):
            closed += 1
        else:
            error_msg = result.get('error', 'Unknown error') if isinstance(result, dict) else str(result)
            errors.append(f"Ticket {position.ticket}: {error_msg}")
    
    if errors:
        logger.warning(f"Closed {closed}/{len(profitable_positions)} profitable positions with errors: {errors}")
    
    return {"ok": True, "closed": closed, "total": len(profitable_positions), "errors": errors if errors else None}


@app.post("/api/accounts/{account_id}/close_losing_all")
def api_close_losing_all(account_id: str, user=Depends(authenticate)):
    """Close all losing positions."""
    broker = controller.get_broker_for_account(account_id)
    if not broker:
        raise HTTPException(status_code=500, detail="Broker not connected. Please ensure the account is configured.")
    
    # Get all positions and filter for losing
    positions = broker.get_positions()
    closed = 0
    errors = []
    losing_positions = [p for p in positions if p.profit < 0]
    
    for position in losing_positions:
        result = broker.close_position(position.ticket)
        # Check if result is OrderResult object or dict
        if hasattr(result, 'success'):
            if result.success:
                closed += 1
            else:
                errors.append(f"Ticket {position.ticket}: {result.error or 'Unknown error'}")
        elif isinstance(result, dict) and result.get('success'):
            closed += 1
        else:
            error_msg = result.get('error', 'Unknown error') if isinstance(result, dict) else str(result)
            errors.append(f"Ticket {position.ticket}: {error_msg}")
    
    if errors:
        logger.warning(f"Closed {closed}/{len(losing_positions)} losing positions with errors: {errors}")
    
    return {"ok": True, "closed": closed, "total": len(losing_positions), "errors": errors if errors else None}


@app.post("/api/accounts/{account_id}/remove_all_sl_tp")
def api_remove_all_sl_tp(account_id: str, user=Depends(authenticate)):
    """Remove all TP/SL from all open positions."""
    broker = controller.get_broker_for_account(account_id)
    if not broker:
        raise HTTPException(status_code=500, detail="Broker not connected. Please ensure the account is configured.")
    
    positions = broker.get_positions()
    modified = 0
    errors = []
    
    for position in positions:
        # Only modify if position has TP or SL set
        if position.tp or position.sl:
            result = broker.modify_position(ticket=position.ticket, sl=0, tp=0)
            # Check if result is OrderResult object or dict
            if hasattr(result, 'success'):
                if result.success:
                    modified += 1
                else:
                    errors.append(f"Ticket {position.ticket}: {result.error or 'Unknown error'}")
            elif isinstance(result, dict) and result.get('success'):
                modified += 1
            else:
                error_msg = result.get('error', 'Unknown error') if isinstance(result, dict) else str(result)
                errors.append(f"Ticket {position.ticket}: {error_msg}")
    
    if errors:
        logger.warning(f"Removed TP/SL from {modified}/{len(positions)} positions with errors: {errors}")
    
    return {"ok": True, "modified": modified, "total": len(positions), "errors": errors if errors else None}


@app.post("/api/accounts/{account_id}/modify_position/{ticket}")
def api_modify_position(account_id: str, ticket: int, request: dict = None, user=Depends(authenticate)):
    """
    Modify Stop Loss and/or Take Profit for a position, or schedule a close.
    Works with or without bot running.
    """
    from backend.trading_actions import modify_sl_tp, close_position
    from backend.db_pool import get_db_connection, USE_POOL
    from psycopg2.extras import RealDictCursor
    
    if not request or not isinstance(request, dict):
        raise HTTPException(status_code=400, detail="Request body required with 'sl', 'tp', 'is_close' or 'close_with_tp' fields")
    
    sl = request.get('sl')
    tp = request.get('tp')
    is_close = request.get('is_close', False)
    close_with_tp = request.get('close_with_tp', None) # Can be a float for TP to close at

    broker = controller.get_broker_for_account(account_id)
    if not broker:
        raise HTTPException(status_code=500, detail="Broker not connected. Please ensure the account is configured.")
    
    is_trading_live = controller.is_trading_live(account_id)

    # --- Handle Close Trade Scenario ---
    if is_close:
        if not is_trading_live:
            # Market is closed, schedule the close action
            params = {'ticket': ticket, 'symbol': request.get('symbol')}
            if close_with_tp is not None:
                params['tp'] = close_with_tp # Schedule to close with this TP
            
            action_id = controller.add_scheduled_action(account_id, 'close_trade', params)
            
            # Also remove it from _scheduled_closes if it was there as a simple scheduled close
            # This is important to ensure the new, more detailed scheduled_action takes precedence
            if ticket in controller._scheduled_closes.get(account_id, set()):
                controller.remove_scheduled_close(account_id, ticket)

            # Store pending TP/SL for scheduled close_trade if provided
            if USE_POOL and (sl is not None or tp is not None):
                try:
                    with get_db_connection() as conn:
                        with conn.cursor() as cur:
                            cur.execute("""
                                INSERT INTO trade_control.pending_sl_tp_modifications 
                                (account_id, ticket, sl, tp, status, action_id)
                                VALUES (%s, %s, %s, %s, 'pending', %s)
                                ON CONFLICT (account_id, ticket) 
                                DO UPDATE SET 
                                    sl = EXCLUDED.sl,
                                    tp = EXCLUDED.tp,
                                    status = 'pending',
                                    action_id = EXCLUDED.action_id,
                                    updated_at = NOW()
                            """, (account_id, ticket, sl, tp, action_id))
                            conn.commit()
                except Exception as e:
                    logger.warning(f"Failed to store pending TP/SL for scheduled close_trade in database: {e}")

            return {"ok": True, "ticket": ticket, "message": f"Market closed. Scheduled trade {ticket} to close when market reopens.", "action_id": action_id}
        else:
            # Market is live, close the trade immediately
            result = close_position(account_id, broker, ticket)
            if result['success']:
                # If closing with TP, attempt to modify TP first before closing
                if close_with_tp is not None:
                    modify_result = modify_sl_tp(account_id, broker, ticket, sl=None, tp=close_with_tp)
                    if not modify_result['success']:
                        logger.warning(f"Failed to set TP {close_with_tp} before closing trade {ticket}: {modify_result.get('error', 'Unknown error')}")
                
                # Remove any existing scheduled closes or TP/SL modifications for this trade
                controller.remove_scheduled_close(account_id, ticket)
                if USE_POOL:
                    try:
                        with get_db_connection() as conn:
                            with conn.cursor() as cur:
                                cur.execute("DELETE FROM trade_control.pending_sl_tp_modifications WHERE account_id = %s AND ticket = %s", (account_id, ticket))
                                conn.commit()
                    except Exception as e:
                        logger.warning(f"Failed to clear pending TP/SL from database for closed trade {ticket}: {e}")

                return {"ok": True, "ticket": ticket, "message": f"Position {ticket} closed successfully"}
            else:
                error_msg = result.get('error', 'Unknown error')
                raise HTTPException(status_code=400, detail=f"Failed to close position {ticket}: {error_msg}")

    # --- Handle SL/TP Modification Scenario ---
    # Both None is invalid for SL/TP modification if not closing
    # But allow 0 values (which means remove TP/SL)
    if sl is None and tp is None:
        raise HTTPException(status_code=400, detail="At least one of 'sl' or 'tp' must be provided for modification.")
    
    # Don't convert 0 to None here - let MT5 adapter handle it
    # MT5 adapter will omit sl/tp from request when they are 0
    
    # Get current position to calculate profit-based TP/SL if needed
    positions = broker.get_positions()
    position = next((p for p in positions if p.ticket == ticket), None)
    
    if not position:
        raise HTTPException(status_code=404, detail=f"Position {ticket} not found")
    
    # Log the received values for debugging
    position_type = 'BUY' if position.type == 0 else 'SELL'
    logger.info(f"Received TP/SL modification request for ticket {ticket}: sl={sl}, tp={tp}, position profit={position.profit}, entry={position.price_open}, type={position_type}")
    
    # Get symbol info for proper price calculation
    try:
        import MetaTrader5 as mt5
        symbol_info = mt5.symbol_info(position.symbol)
    except Exception as e:
        logger.warning(f"Could not import MT5 or get symbol info: {e}")
        symbol_info = None
    
    if symbol_info:
        # Calculate price per profit unit (how much price needs to change for $1 profit)
        # For forex: profit = (price_change * volume * contract_size) / point
        # For gold/commodities: profit = price_change * volume * contract_size
        contract_size = symbol_info.trade_contract_size
        point = symbol_info.point
        
        # Frontend now sends absolute price levels directly
        # No conversion needed - just validate and use the price as-is
        
        if tp is not None and tp != 0:
            logger.info(f"Received TP modification request for ticket {ticket}: tp={tp}, position profit={position.profit}, entry={position.price_open}, type={'BUY' if position.type == 0 else 'SELL'}")
        
        if sl is not None and sl != 0:
            logger.info(f"Received SL modification request for ticket {ticket}: sl={sl}, position profit={position.profit}, entry={position.price_open}, type={'BUY' if position.type == 0 else 'SELL'}")
    else:
        logger.warning(f"Could not get symbol info for {position.symbol}, using values as-is")
    
    if not is_trading_live:
        # Market is closed, schedule the SL/TP modification action
        params = {'ticket': ticket, 'symbol': request.get('symbol')}
        if sl is not None:
            params['sl'] = sl
        if tp is not None:
            params['tp'] = tp
        
        action_id = controller.add_scheduled_action(account_id, 'modify_sl_tp', params)

        # Store pending TP/SL in database for persistence
        if USE_POOL:
            try:
                with get_db_connection() as conn:
                    with conn.cursor() as cur:
                        cur.execute("""
                            INSERT INTO trade_control.pending_sl_tp_modifications 
                            (account_id, ticket, sl, tp, status, action_id)
                            VALUES (%s, %s, %s, %s, 'pending', %s)
                            ON CONFLICT (account_id, ticket) 
                            DO UPDATE SET 
                                sl = EXCLUDED.sl,
                                tp = EXCLUDED.tp,
                                status = 'pending',
                                action_id = EXCLUDED.action_id,
                                updated_at = NOW()
                        """, (account_id, ticket, sl, tp, action_id))
                        conn.commit()
            except Exception as e:
                logger.warning(f"Failed to store pending TP/SL in database: {e}")

        return {"ok": True, "ticket": ticket, "message": f"Market closed. Scheduled SL/TP modification for {ticket} when market reopens.", "action_id": action_id}
    else:
        # Market is live, modify SL/TP immediately
        logger.info(f"Calling modify_sl_tp with final values: ticket={ticket}, sl={sl}, tp={tp}")
        result = modify_sl_tp(account_id, broker, ticket, sl, tp)
        logger.info(f"modify_sl_tp result: success={result.get('success')}, error={result.get('error')}")
        
        if result['success']:
            # Store in database for persistence across display mode changes
            if USE_POOL:
                try:
                    with get_db_connection() as conn:
                        with conn.cursor() as cur:
                            cur.execute("""
                                INSERT INTO trade_control.pending_sl_tp_modifications 
                                (account_id, ticket, sl, tp, status, applied_at)
                                VALUES (%s, %s, %s, %s, 'applied', NOW())
                                ON CONFLICT (account_id, ticket) 
                                DO UPDATE SET 
                                    sl = EXCLUDED.sl,
                                    tp = EXCLUDED.tp,
                                    status = 'applied',
                                    applied_at = NOW(),
                                    updated_at = NOW()
                            """, (account_id, ticket, sl, tp))
                            conn.commit()
                except Exception as e:
                    logger.warning(f"Failed to store TP/SL in database: {e}")
            
            # Remove any pending scheduled modifications if a live modification succeeded
            if USE_POOL:
                try:
                    with get_db_connection() as conn:
                        with conn.cursor() as cur:
                            cur.execute("DELETE FROM trade_control.pending_sl_tp_modifications WHERE account_id = %s AND ticket = %s AND status = 'pending'", (account_id, ticket))
                            conn.commit()
                except Exception as e:
                    logger.warning(f"Failed to clear pending TP/SL from database for trade {ticket}: {e}")

            return {"ok": True, "ticket": ticket, "message": f"Position {ticket} modified successfully"}
        else:
            error_msg = result.get('error', 'Unknown error')
            raise HTTPException(status_code=400, detail=f"Failed to modify S/L/T/P for position {ticket}: {error_msg}")


@app.post("/api/accounts/{account_id}/close_position/{ticket}")
def api_close_position(account_id: str, ticket: int, user=Depends(authenticate)):
    """Close a single position by ticket. Works with or without bot running."""
    import time
    from backend.trading_actions import close_position
    
    # Try to get broker from bot first, then from account connection
    broker = controller.get_broker_for_account(account_id)
    if not broker:
        raise HTTPException(status_code=500, detail="Broker not connected. Please ensure the account is configured.")
    
    result = close_position(account_id, broker, ticket)
    if result['success']:
        # Give MT5 a moment to process the closed trade before returning
        time.sleep(0.3)  # 300ms delay to allow MT5 to process
        
        # Remove from scheduled closes if it was scheduled
        controller.remove_scheduled_close(account_id, ticket)
        
        return {"ok": True, "closed": True, "message": f"Position {ticket} closed successfully", "ticket": ticket}
    else:
        raise HTTPException(status_code=400, detail=result.get('error', f"Failed to close position {ticket}"))


@app.post("/api/accounts/{account_id}/schedule_close_on_resume/{ticket}")
def api_schedule_close_on_resume(account_id: str, ticket: int, user=Depends(authenticate)):
    """Schedule a position to close when trading resumes (after broker stop, weekend, etc.)."""
    # Store the scheduled close
    controller.add_scheduled_close(account_id, ticket)
    
    return {"ok": True, "scheduled": True, "message": f"Position {ticket} scheduled to close when trading resumes", "ticket": ticket}


@app.post("/api/accounts/{account_id}/cancel_schedule_close_on_resume/{ticket}")
def api_cancel_schedule_close_on_resume(account_id: str, ticket: int, user=Depends(authenticate)):
    """Cancel a scheduled close on resume for a position."""
    # Remove the scheduled close
    controller.remove_scheduled_close(account_id, ticket)
    
    return {"ok": True, "cancelled": True, "message": f"Scheduled close cancelled for position {ticket}", "ticket": ticket}


@app.get("/api/accounts/{account_id}/is_trading_live")
def api_is_trading_live(account_id: str, user=Depends(authenticate)):
    """Check if trading is currently live for an account."""
    is_live = controller.is_trading_live(account_id)
    return {"ok": True, "is_live": is_live}


@app.post("/api/accounts/{account_id}/scheduled_actions/{action_id}")
def api_update_scheduled_action(account_id: str, action_id: str, request: dict, user=Depends(authenticate)):
    """Update an existing scheduled action's parameters."""
    if not request or not isinstance(request, dict):
        raise HTTPException(status_code=400, detail="Request body required with new parameters.")
    
    success = controller.update_scheduled_action(account_id, action_id, request)
    if not success:
        raise HTTPException(status_code=404, detail=f"Scheduled action {action_id} not found.")
    return {"ok": True, "action_id": action_id, "updated": True}


@app.post("/api/accounts/{account_id}/scheduled_actions")
def api_schedule_action(account_id: str, request: dict, user=Depends(authenticate)):
    """Schedule an action to be executed when trading resumes."""
    action_type = request.get('action_type')
    if not action_type:
        raise HTTPException(status_code=400, detail="'action_type' is required.")

    # Add other valid actions here as they are implemented in scheduled_action_executor.py
    valid_actions = ['close_sells', 'close_buys', 'close_all', 'buy', 'sell', 
                     'hedge', 'quick_recovery', 'hedged_pause', 'ultimate_hedge', 
                     'alert', 'stop_alert', 'modify_sl_tp', 'trade_alert', 'equity_alert', 'close_trade',
                     'check_alerts']  # Add check_alerts to valid actions
    
    if action_type not in valid_actions:
        raise HTTPException(status_code=400, detail=f"Invalid action type. Must be one of: {valid_actions}")
    
    params = request.get('params', {}) if isinstance(request, dict) else {}
    action_id = controller.add_scheduled_action(account_id, action_type, params)
    return {"ok": True, "action_type": action_type, "action_id": action_id, "scheduled": True}

@app.post("/api/accounts/{account_id}/cancel_scheduled_action/{action_id}")
def api_cancel_scheduled_action(account_id: str, action_id: str, user=Depends(authenticate)):
    """Cancel a scheduled action by its ID."""
    controller.remove_scheduled_action(account_id, action_id)
    return {"ok": True, "action_id": action_id, "cancelled": True}


class ScheduledActionsResponse(BaseModel):
    ok: bool
    actions: List[Dict]

@app.get("/api/accounts/{account_id}/scheduled_actions", response_model=ScheduledActionsResponse)
def api_get_scheduled_actions(account_id: str, user=Depends(authenticate)):
    """Get all scheduled actions for an account."""
    actions = controller.get_scheduled_actions(account_id)
    return {"ok": True, "actions": actions}


@app.post("/api/accounts/{account_id}/execute_scheduled_actions")
def api_execute_scheduled_actions(account_id: str, user=Depends(authenticate)):
    """
    Execute all scheduled actions immediately if trading is live.
    This is called automatically when trading resumes to execute pending actions.
    """
    from backend.scheduled_action_executor import execute_scheduled_actions
    
    # Check if trading is live
    if not controller.is_trading_live(account_id):
        return {"ok": False, "message": "Trading is not live, actions remain scheduled", "executed": 0}
    
    # Get broker
    broker = controller.get_broker_for_account(account_id)
    if not broker:
        raise HTTPException(status_code=500, detail="Broker not connected")
    
    # Execute all scheduled actions
    result = execute_scheduled_actions(account_id, broker)
    
    return {
        "ok": True,
        "executed": result['executed'],
        "results": result['results'],
        "errors": result['errors']
    }


@app.get("/api/accounts/{account_id}/user_settings")
def api_get_account_user_settings(account_id: str, user=Depends(authenticate)):
    """Get all user settings for an account."""
    from backend.user_settings_db import get_all_user_settings
    from backend.db_auth import get_user_id
    from backend.db_pool import USE_POOL

    if not USE_POOL:
        return {"ok": True, "settings": {}}

    try:
        user_id = get_user_id(user)
        if not user_id:
            raise HTTPException(status_code=404, detail="User not found")

        settings = get_all_user_settings(account_id, user_id)
        return {"ok": True, "settings": settings}
    except Exception as e:
        logger.error(f"Error getting user settings for account {account_id}: {e}")
        raise HTTPException(status_code=500, detail=f"Error getting user settings: {e}")


@app.post("/api/accounts/{account_id}/user_settings")
def api_save_account_user_setting(account_id: str, request: dict, user=Depends(authenticate)):
    """Save a user setting for an account."""
    from backend.user_settings_db import save_user_setting
    from backend.db_auth import get_user_id
    from backend.db_pool import USE_POOL

    if not USE_POOL:
        return {"ok": True}

    try:
        user_id = get_user_id(user)
        if not user_id:
            raise HTTPException(status_code=404, detail="User not found")

        setting_key = request.get('setting_key')
        setting_value = request.get('setting_value')

        if not setting_key:
            raise HTTPException(status_code=400, detail="setting_key is required")

        save_user_setting(account_id, user_id, setting_key, setting_value)
        return {"ok": True}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error saving user setting for account {account_id}: {e}")
        raise HTTPException(status_code=500, detail=f"Error saving user setting: {e}")


# ---------- cTrader OAuth Endpoints ----------

class OAuthCallbackRequest(BaseModel):
    code: str
    state: str
    callback_url: str


@app.get("/api/accounts/{account_id}/oauth/authorize-url")
def api_get_oauth_authorize_url(account_id: str, redirect_uri: Optional[str] = None, user=Depends(authenticate)):
    """Get OAuth authorization URL for cTrader account."""
    try:
        from core.ctrader_oauth_manager import get_oauth_manager
        
        oauth_manager = get_oauth_manager(logger)
        
        # Use provided redirect_uri or default
        if not redirect_uri:
            redirect_uri = os.getenv("CTRADER_REDIRECT_URI", "http://localhost:3000/ctrader-callback")
        
        # Generate authorization URL
        auth_url = oauth_manager.generate_authorization_url(
            account_id=account_id,
            redirect_uri=redirect_uri,
            scope="trading"
        )
        
        return {
            "ok": True,
            "authorization_url": auth_url,
            "redirect_uri": redirect_uri,
            "message": "Visit the authorization URL to authorize your cTrader account"
        }
    except Exception as e:
        logger.error(f"Error generating OAuth authorization URL for account {account_id}: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to generate authorization URL: {e}")


@app.post("/api/accounts/{account_id}/oauth/callback")
async def api_oauth_callback(account_id: str, request: OAuthCallbackRequest):
    """Handle OAuth callback from cTrader."""
    try:
        from core.ctrader_oauth_manager import handle_oauth_callback
        from backend.account_manager import AccountManager
        from core.account_connector import CTraderOAuthConnector, connector_manager
        
        # Construct the full callback URL from individual parameters
        # This matches the TypeScript reference implementation
        callback_url = f"{request.callback_url}?code={request.code}&state={request.state}"
        
        success, message, token_data = await handle_oauth_callback(callback_url, logger)
        
        if success:
            # IMPORTANT: After successful OAuth, store tokens and let frontend trigger connection
            # This prevents duplicate connection attempts and timeout issues
            try:
                # Extract account info from OAuth response and update database
                oauth_account_id = token_data.get('account_id') if token_data else None
                oauth_server = token_data.get('server') or 'cTrader-Demo'  # Default server

                # Insert or update account in database
                if oauth_account_id:
                    try:
                        from backend.db_pool import get_db_connection
                        with get_db_connection() as conn:
                            with conn.cursor() as cur:
                                # Check if account exists
                                cur.execute("""
                                    SELECT 1 FROM trade_control.accounts WHERE id = %s
                                """, (account_id,))
                                exists = cur.fetchone()
                                if exists:
                                    # Update existing account
                                    cur.execute("""
                                        UPDATE trade_control.accounts 
                                        SET ctrader_account_id = %s, ctrader_server = %s, updated_at = now()
                                        WHERE id = %s
                                    """, (oauth_account_id, oauth_server, account_id))
                                    logger.info(f"Updated account {account_id} with OAuth account_id: {oauth_account_id}, server: {oauth_server}")
                                else:
                                    # Insert new account (minimal fields, expand as needed)
                                    cur.execute("""
                                        INSERT INTO trade_control.accounts (
                                            id, name, broker_type, ctrader_account_id, ctrader_server, trading_enabled, manual_pause, updated_at
                                        ) VALUES (
                                            %s, %s, %s, %s, %s, false, false, now()
                                        )
                                    """, (account_id, f"cTrader {oauth_account_id}", 'ctrader', oauth_account_id, oauth_server))
                                    logger.info(f"Inserted new cTrader account {account_id} with OAuth account_id: {oauth_account_id}, server: {oauth_server}")
                                conn.commit()
                    except Exception as db_error:
                        logger.warning(f"Could not insert/update database with OAuth account info: {db_error}")

                # Store OAuth tokens in database (already done by handle_oauth_callback)
                # Now create connector but DON'T connect immediately - let frontend trigger it



                # Force commit after upsert to ensure visibility
                from backend.db_pool import get_db_connection
                with get_db_connection() as upsert_conn:
                    upsert_conn.commit()

                # Use a fresh connection to fetch the latest account data
                from psycopg2.extras import RealDictCursor
                with get_db_connection() as conn:
                    with conn.cursor(cursor_factory=RealDictCursor) as cur:
                        cur.execute("""
                            SELECT ctrader_account_id, ctrader_access_token, ctrader_refresh_token, ctrader_token_expires_at, ctrader_server
                            FROM trade_control.accounts WHERE id = %s
                        """, (account_id,))
                        acc_row = cur.fetchone()

                oauth_connector = CTraderOAuthConnector(
                    account_id=account_id,
                    ctrader_account_id=acc_row['ctrader_account_id'] if acc_row else oauth_account_id,
                    access_token=acc_row['ctrader_access_token'] if acc_row else (token_data.get('access_token') if token_data else None),
                    refresh_token=acc_row['ctrader_refresh_token'] if acc_row else (token_data.get('refresh_token') if token_data else None),
                    token_expires_at=acc_row['ctrader_token_expires_at'] if acc_row else (token_data.get('expires_in') if token_data else None),
                    server=acc_row['ctrader_server'] if acc_row else oauth_server,
                    logger=logger
                )

                # Add the connector to the manager (but don't connect yet)
                connector_manager.add_connector(oauth_connector)
                logger.info(f"✅ OAuth completed for account {account_id}. Tokens stored, ready for connection.")

                # Use account_manager to setup the account (but it won't connect if we just stored tokens)
                account_manager = AccountManager()
                setup_result = account_manager.connect_account_for_manual_trading(account_id, None)

                if setup_result and setup_result.get('ok'):
                    logger.info(f"✅ AccountManager setup completed for account {account_id}")
                else:
                    logger.info(f"AccountManager setup result for {account_id}: {setup_result}")

                oauth_message = f"{message} OAuth tokens stored successfully. The account will be available for connection."

            except Exception as conn_error:
                logger.error(f"Error setting up account after OAuth for {account_id}: {conn_error}")
                oauth_message = f"{message} OAuth completed but account setup failed. Please try connecting manually from the accounts page."

            return {
                "ok": True,
                "message": oauth_message,
                "account_id": account_id,
                "expires_in": token_data.get('expires_in') if token_data else None,
                "tokens_stored": True  # Indicate that tokens are stored and ready for connection
            }
        else:
            raise HTTPException(status_code=400, detail=message)
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error handling OAuth callback for account {account_id}: {e}")
        raise HTTPException(status_code=500, detail=f"OAuth callback failed: {e}")


@app.get("/api/accounts/{account_id}/oauth/status")
async def api_get_oauth_status(account_id: str, user=Depends(authenticate)):
    """Get OAuth status for cTrader account."""
    try:
        from core.ctrader_oauth_manager import get_oauth_manager
        from backend.db_pool import get_db_connection
        from psycopg2.extras import RealDictCursor
        
        oauth_manager = get_oauth_manager(logger)
        
        # Get tokens from database (this is an async method)
        token_data = await oauth_manager.get_tokens_from_database(account_id)
        
        if not token_data:
            return {
                "ok": True,
                "authorized": False,
                "message": "No OAuth tokens found for this account"
            }
        
        # Check if token is expired
        token_expires_at = token_data.get('token_expires_at')
        is_expired = oauth_manager.is_token_expired(token_expires_at) if token_expires_at else True
        
        # Calculate time until expiration
        time_until_expiry = None
        if token_expires_at and not is_expired:
            from datetime import datetime, timezone
            now = datetime.now(timezone.utc)
            if isinstance(token_expires_at, str):
                token_expires_at = datetime.fromisoformat(token_expires_at.replace('Z', '+00:00'))
            
            # Ensure token_expires_at is timezone-aware if it's naive
            if hasattr(token_expires_at, 'tzinfo') and token_expires_at.tzinfo is None:
                token_expires_at = token_expires_at.replace(tzinfo=timezone.utc)
            
            time_until_expiry = int((token_expires_at - now).total_seconds())
        
        return {
            "ok": True,
            "authorized": True,
            "token_expires_at": token_expires_at.isoformat() if token_expires_at else None,
            "is_expired": is_expired,
            "time_until_expiry_seconds": time_until_expiry,
            "has_refresh_token": bool(token_data.get('refresh_token'))
        }
    except Exception as e:
        logger.error(f"Error getting OAuth status for account {account_id}: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to get OAuth status: {e}")


@app.post("/api/accounts/{account_id}/oauth/refresh")
async def api_oauth_refresh_tokens(account_id: str, user=Depends(authenticate)):
    """Refresh OAuth access tokens for cTrader account."""
    try:
        from core.ctrader_oauth_manager import get_oauth_manager
        
        oauth_manager = get_oauth_manager(logger)
        
        # Ensure we have a valid access token (will refresh if needed)
        access_token = await oauth_manager.ensure_valid_access_token(account_id)
        
        if access_token:
            return {
                "ok": True,
                "message": "Access token refreshed successfully",
                "account_id": account_id
            }
        else:
            raise HTTPException(status_code=400, detail="Failed to refresh access token. Please re-authorize your account.")
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error refreshing OAuth tokens for account {account_id}: {e}")
        raise HTTPException(status_code=500, detail=f"Token refresh failed: {e}")


@app.delete("/api/accounts/{account_id}/oauth/disconnect")
def api_oauth_disconnect(account_id: str, user=Depends(authenticate)):
    """Disconnect OAuth tokens for cTrader account."""
    try:
        from backend.db_pool import get_db_connection
        
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                # Clear OAuth tokens from database
                cur.execute("""
                    UPDATE trade_control.accounts 
                    SET 
                        ctrader_access_token = NULL,
                        ctrader_refresh_token = NULL,
                        ctrader_token_expires_at = NULL,
                        ctrader_oauth_code = NULL,
                        ctrader_oauth_redirect_uri = NULL,
                        updated_at = now()
                    WHERE id = %s
                """, (account_id,))
                
                if cur.rowcount == 0:
                    raise HTTPException(status_code=404, detail="Account not found")
        
        return {
            "ok": True,
            "message": "OAuth tokens cleared successfully",
            "account_id": account_id
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error disconnecting OAuth for account {account_id}: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to disconnect OAuth: {e}")


@app.post("/api/accounts/{account_id}/buy")
def api_buy(account_id: str, user=Depends(authenticate)):
    """Place a buy order immediately. Always executes instantly regardless of market hours."""
    # Try to get broker from bot first, then from account connection
    bot = controller.get_bot(account_id)
    broker = None
    if bot:
        broker = getattr(bot, 'broker', None) or getattr(bot, 'broker_adapter', None)

    # If no broker from bot, get connection directly
    if not broker:
        broker = controller.get_broker_for_account(account_id)

    if not broker:
        raise HTTPException(status_code=500, detail="Broker not connected. Please ensure the account is configured.")

    # Get symbol and volume from bot or use defaults
    symbol = getattr(bot, 'symbol', 'XAUUSD') if bot else 'XAUUSD'
    volume = getattr(bot, 'default_volume', 0.01) if bot else 0.01

    from core.broker_adapter import OrderDirection

    logger.info(f"Placing BUY order for account {account_id}: symbol={symbol}, volume={volume}")
    
    result = broker.place_order(
        symbol=symbol,
        direction=OrderDirection.BUY,
        volume=volume,
        sl=None,
        tp=None
    )
    
    if result and result.success:
        logger.info(f"BUY order placed successfully: ticket={result.ticket}")
        return {"ok": True, "ticket": result.ticket}
    else:
        error_msg = result.error if result else "Unknown error"
        logger.error(f"Failed to place BUY order: {error_msg}")
        raise HTTPException(status_code=400, detail=f"Failed to place buy order: {error_msg}")
    
    return {"ok": True, "ticket": result.ticket if result else None}


@app.post("/api/accounts/{account_id}/sell")
def api_sell(account_id: str, user=Depends(authenticate)):
    """Place a sell order immediately. Always executes instantly regardless of market hours."""
    # Try to get broker from bot first, then from account connection
    bot = controller.get_bot(account_id)
    broker = None
    if bot:
        broker = getattr(bot, 'broker', None) or getattr(bot, 'broker_adapter', None)

    # If no broker from bot, get connection directly
    if not broker:
        broker = controller.get_broker_for_account(account_id)

    if not broker:
        raise HTTPException(status_code=500, detail="Broker not connected. Please ensure the account is configured.")

    # Get symbol and volume from bot or use defaults
    symbol = getattr(bot, 'symbol', 'XAUUSD') if bot else 'XAUUSD'
    volume = getattr(bot, 'default_volume', 0.01) if bot else 0.01

    from core.broker_adapter import OrderDirection

    logger.info(f"Placing SELL order for account {account_id}: symbol={symbol}, volume={volume}")
    
    result = broker.place_order(
        symbol=symbol,
        direction=OrderDirection.SELL,
        volume=volume,
        sl=None,
        tp=None
    )
    
    if result and result.success:
        logger.info(f"SELL order placed successfully: ticket={result.ticket}")
        return {"ok": True, "ticket": result.ticket}
    else:
        error_msg = result.error if result else "Unknown error"
        logger.error(f"Failed to place SELL order: {error_msg}")
        raise HTTPException(status_code=400, detail=f"Failed to place sell order: {error_msg}")
    
    return {"ok": True, "ticket": result.ticket if result else None}


@app.post("/api/trade_alert")
def api_trade_alert(request: dict, user=Depends(authenticate)):
    """Set a trade alert for equity or price conditions."""
    from backend.trading_actions.alert_actions import set_alert
    
    account_id = request.get('account_id')
    if not account_id:
        raise HTTPException(status_code=400, detail="account_id is required")
    
    # Get broker for the account
    broker = controller.get_broker_for_account(account_id)
    if not broker:
        raise HTTPException(status_code=500, detail="Broker not connected. Please ensure the account is configured.")
    
    symbol = request.get('symbol', 'XAUUSD')
    alert_type = request.get('alert_type', 'equity')
    condition_type = request.get('condition_type', 'above')
    threshold_value = request.get('threshold_value', 0.0)
    message = request.get('message')
    
    result = set_alert(
        account_id=account_id,
        broker=broker,
        symbol=symbol,
        alert_type=alert_type,
        condition_type=condition_type,
        threshold_value=threshold_value,
        message=message
    )
    
    if result['success']:
        return {"ok": True, "alert_id": result.get('alert_id'), "message": result['message']}
    else:
        raise HTTPException(status_code=400, detail=result['error'])


@app.post("/api/equity_alert")
def api_equity_alert(request: dict, user=Depends(authenticate)):
    """Set an equity alert (convenience endpoint)."""
    from backend.trading_actions.alert_actions import set_alert
    
    account_id = request.get('account_id')
    if not account_id:
        raise HTTPException(status_code=400, detail="account_id is required")
    
    # Get broker for the account
    broker = controller.get_broker_for_account(account_id)
    if not broker:
        raise HTTPException(status_code=500, detail="Broker not connected. Please ensure the account is configured.")
    
    condition_type = request.get('condition_type', 'above')
    threshold_value = request.get('threshold_value', 0.0)
    message = request.get('message')
    
    result = set_alert(
        account_id=account_id,
        broker=broker,
        symbol=None,  # No symbol needed for equity alerts
        alert_type='equity',
        condition_type=condition_type,
        threshold_value=threshold_value,
        message=message
    )
    
    if result['success']:
        return {"ok": True, "alert_id": result.get('alert_id'), "message": result['message']}
    else:
        raise HTTPException(status_code=400, detail=result['error'])


@app.get("/api/accounts/{account_id}/alerts")
def api_get_alerts(account_id: str, user=Depends(authenticate)):
    """Get all active alerts for an account."""
    from backend.alerts_db import AlertsDB
    
    alerts = AlertsDB.get_active_alerts(account_id)
    return {"ok": True, "alerts": alerts}


@app.get("/api/accounts/{account_id}/notifications")
def api_get_notifications(account_id: str, user=Depends(authenticate)):
    """Get unread notifications for an account."""
    from backend.alerts_db import AlertsDB
    
    notifications = AlertsDB.get_unread_notifications(account_id)
    return {"ok": True, "notifications": notifications}


@app.post("/api/notifications/{notification_id}/read")
def api_mark_notification_read(notification_id: int, user=Depends(authenticate)):
    """Mark a notification as read."""
    from backend.alerts_db import AlertsDB
    
    success = AlertsDB.mark_notification_read(notification_id)
    if success:
        return {"ok": True, "message": "Notification marked as read"}
    else:
        raise HTTPException(status_code=404, detail="Notification not found")


@app.delete("/api/alerts/{alert_id}")
def api_delete_alert(alert_id: int, account_id: str, user=Depends(authenticate)):
    """Delete an alert."""
    from backend.alerts_db import AlertsDB
    
    success = AlertsDB.delete_alert(alert_id, account_id)
    if success:
        return {"ok": True, "message": "Alert deleted"}
    else:
        raise HTTPException(status_code=404, detail="Alert not found")


@app.post("/api/accounts/{account_id}/quick_recovery")
def api_quick_recovery(account_id: str, user=Depends(authenticate)):
    """Trigger quick recovery."""
    bot = controller.get_bot(account_id)
    if not bot:
        raise HTTPException(status_code=404, detail="Bot not running. Start the bot first.")
    if hasattr(bot, 'trigger_quick_recovery'):
        bot.trigger_quick_recovery()
    return {"ok": True, "message": "Quick recovery triggered"}


@app.post("/api/stop_alert")
def api_stop_alert(request: dict, user=Depends(authenticate)):
    """Stop/disable alerts."""
    from backend.trading_actions.alert_actions import stop_alert
    
    account_id = request.get('account_id')
    if not account_id:
        raise HTTPException(status_code=400, detail="account_id is required")
    
    # Get broker for the account
    broker = controller.get_broker_for_account(account_id)
    if not broker:
        raise HTTPException(status_code=500, detail="Broker not connected. Please ensure the account is configured.")
    
    symbol = request.get('symbol')
    
    result = stop_alert(
        account_id=account_id,
        broker=broker,
        symbol=symbol
    )
    
    if result['success']:
        return {"ok": True, "message": result['message']}
    else:
        raise HTTPException(status_code=400, detail=result['error'])


@app.post("/api/accounts/{account_id}/ignore_recovery")
def api_ignore_recovery(account_id: str, user=Depends(authenticate)):
    """Ignore recovery."""
    bot = controller.get_bot(account_id)
    if not bot:
        raise HTTPException(status_code=404, detail="Bot not running. Start the bot first.")
    if hasattr(bot, 'ignore_recovery'):
        bot.ignore_recovery()
    return {"ok": True, "message": "Recovery ignored"}


@app.post("/api/accounts/{account_id}/silent_toggle")
def api_silent_toggle(account_id: str, user=Depends(authenticate)):
    """Toggle silent mode."""
    bot = controller.get_bot(account_id)
    if not bot:
        raise HTTPException(status_code=404, detail="Bot not running. Start the bot first.")
    if hasattr(bot, 'toggle_silent_mode'):
        bot.toggle_silent_mode()
    return {"ok": True, "message": "Silent mode toggled"}


@app.post("/api/accounts/{account_id}/reset_defaults")
def api_reset_defaults(account_id: str, user=Depends(authenticate)):
    """Reset all settings to defaults."""
    bot = controller.get_bot(account_id)
    if not bot:
        raise HTTPException(status_code=404, detail="Bot not running. Start the bot first.")
    if hasattr(bot, 'reset_to_defaults'):
        bot.reset_to_defaults()
    return {"ok": True, "message": "Settings reset to defaults"}


@app.websocket("/api/ws/{account_id}/trades")
async def websocket_trades(websocket: WebSocket, account_id: str):
    """WebSocket endpoint for real-time trade/position updates. Works with both manually connected accounts and running bots.
    
    Sends updates every second with current positions, prices, and profit/loss.
    """
    import asyncio
    await websocket.accept()
    logger.info(f"WebSocket trades connection for {account_id}")

    try:
        # PRIORITY 1: Try to get broker from manually connected account (via connector_manager)
        from core.account_connector import connector_manager
        broker = connector_manager.get_broker_for_account(account_id)
        if broker:
            logger.info(f"WebSocket trades: Got broker from connector_manager for {account_id}")

        # PRIORITY 2: Try to get broker from running bot
        if not broker:
            bot = controller._get_bot(account_id)
            broker = getattr(bot, 'broker', None) or getattr(bot, 'broker_adapter', None)
            if broker:
                logger.info(f"WebSocket trades: Got broker from running bot for {account_id}")

        # PRIORITY 3: Try to get broker from cache if bot not running
        if not broker:
            from backend.broker_cache import get_broker_cache
            broker_cache = get_broker_cache()

            # Get account data to determine broker type
            from backend.db_pool import get_db_connection
            from psycopg2.extras import RealDictCursor

            try:
                with get_db_connection() as conn:
                    with conn.cursor(cursor_factory=RealDictCursor) as cur:
                        cur.execute("""
                            SELECT broker_type, ctrader_account_id, ctrader_password, ctrader_server,
                                   mt5_login, mt5_password, mt5_server, mt5_path
                            FROM trade_control.accounts WHERE id = %s
                        """, (account_id,))
                        acc_data = cur.fetchone()

                        if acc_data:
                            if acc_data['broker_type'] == 'mt5' and acc_data['mt5_login']:
                                cache_key = "mt5_global"  # MT5 only supports one connection
                                broker = broker_cache.get(cache_key)
                            elif acc_data['broker_type'] == 'ctrader' and acc_data['ctrader_account_id']:
                                cache_key = f"ctrader_{acc_data['ctrader_account_id']}_{acc_data['ctrader_server'] or 'cTrader-Demo'}"
                                broker = broker_cache.get(cache_key)
            except Exception as e:
                logger.debug(f"Could not get broker from cache: {e}")

        if not broker or not broker.is_connected():
            logger.warning(f"WebSocket trades: Broker not connected for {account_id}")
            await websocket.send_json({"error": "Broker not connected. Please connect your account first."})
            await websocket.close(code=1008, reason="Broker not connected")
            return

        # Get silent trades if bot is running
        bot = controller._get_bot(account_id)
        silent_trades = getattr(bot, "silent_trades", set()) if bot else set()

        while True:
            try:
                # Get current positions from broker
                positions = broker.get_positions()
                trades = []
                for pos in positions:
                    direction = "BUY" if pos.type == 0 else "SELL"
                    trades.append({
                        "ticket": pos.ticket,
                        "symbol": pos.symbol,
                        "direction": direction,
                        "volume": pos.volume,
                        "price_open": pos.price_open,
                        "price_current": pos.price_current,
                        "profit": pos.profit,
                        "swap": pos.swap,
                        "sl": pos.sl if pos.sl > 0 else None,
                        "tp": pos.tp if pos.tp > 0 else None,
                        "silent": pos.ticket in silent_trades,
                        "magic": pos.magic
                    })
                
                await websocket.send_json({
                    "trades": trades,
                    "timestamp": asyncio.get_event_loop().time()
                })
                await asyncio.sleep(0.5)  # Update every 500ms for near real-time
            except asyncio.CancelledError:
                # Connection was cancelled - normal shutdown
                break
            except Exception as e:
                # Check if it's a connection closed error
                error_str = str(e).lower()
                if 'connection closed' in error_str or '1005' in error_str or '1006' in error_str:
                    logger.info(f"WebSocket trades connection closed for {account_id}")
                    break
                logger.error(f"Error getting trades in WebSocket: {e}")
                # Check if connection is still open before continuing
                try:
                    await websocket.send_json({"error": f"Error: {str(e)}"})
                    await asyncio.sleep(2)  # Wait longer on error
                except:
                    # Connection closed, exit loop
                    break
    except asyncio.CancelledError:
        logger.info(f"WebSocket trades connection cancelled for {account_id}")
    except Exception as e:
        error_str = str(e).lower()
        if 'connection closed' in error_str or '1005' in error_str or '1006' in error_str:
            logger.info(f"WebSocket trades connection closed for {account_id}")
        else:
            logger.error(f"WebSocket trades error: {e}")
    finally:
        try:
            await websocket.close()
        except:
            pass  # Connection already closed


@app.websocket("/api/ws/{account_id}/prices")
async def websocket_prices(websocket: WebSocket, account_id: str):
    """WebSocket endpoint for real-time price tick updates.
    
    Sends live price ticks for the specified symbol every 500ms.
    
    Query parameters (passed via URL query string):
        symbol: Trading symbol (default: XAUUSD)
    
    Returns JSON messages with tick data:
        {
            "symbol": "XAUUSD",
            "time": 1234567890,
            "bid": 2650.50,
            "ask": 2650.70,
            "last": 2650.60,
            "volume": 1000
        }
    """
    await websocket.accept()
    
    # Get symbol from query parameters
    symbol = websocket.query_params.get("symbol", "XAUUSD")
    
    logger.info(f"WebSocket prices connection for {account_id}, symbol: {symbol}")

    try:
        # PRIORITY 1: Try to get broker from manually connected account (via connector_manager)
        from core.account_connector import connector_manager
        broker = connector_manager.get_broker_for_account(account_id)
        if broker:
            logger.info(f"WebSocket prices: Got broker from connector_manager for {account_id}")

        # PRIORITY 2: Try to get broker from running bot
        if not broker:
            bot = controller._get_bot(account_id)
            broker = getattr(bot, 'broker', None) or getattr(bot, 'broker_adapter', None)
            if broker:
                logger.info(f"WebSocket prices: Got broker from running bot for {account_id}")

        # PRIORITY 3: Try to get broker from cache if bot not running
        if not broker:
            from backend.broker_cache import get_broker_cache
            broker_cache = get_broker_cache()

            # Get account data to determine broker type
            from backend.db_pool import get_db_connection
            from psycopg2.extras import RealDictCursor

            try:
                with get_db_connection() as conn:
                    with conn.cursor(cursor_factory=RealDictCursor) as cur:
                        cur.execute("""
                            SELECT broker_type, ctrader_account_id, ctrader_password, ctrader_server,
                                   mt5_login, mt5_password, mt5_server, mt5_path
                            FROM trade_control.accounts WHERE id = %s
                        """, (account_id,))
                        acc_data = cur.fetchone()

                        if acc_data:
                            if acc_data['broker_type'] == 'mt5' and acc_data['mt5_login']:
                                cache_key = "mt5_global"  # MT5 only supports one connection
                                broker = broker_cache.get(cache_key)
                            elif acc_data['broker_type'] == 'ctrader' and acc_data['ctrader_account_id']:
                                cache_key = f"ctrader_{acc_data['ctrader_account_id']}_{acc_data['ctrader_server'] or 'cTrader-Demo'}"
                                broker = broker_cache.get(cache_key)
            except Exception as e:
                logger.debug(f"Could not get broker from cache: {e}")

        if not broker or not broker.is_connected():
            logger.warning(f"WebSocket prices: Broker not connected for {account_id}")
            await websocket.send_json({"error": "Broker not connected. Please connect your account first."})
            await websocket.close(code=1008, reason="Broker not connected")
            return

        # Stream price ticks
        last_tick_time = 0
        error_count = 0
        max_errors = 5
        
        while True:
            try:
                # Get current tick from broker
                tick = broker.get_tick(symbol)
                
                if tick and tick.time > last_tick_time:
                    # Send tick data to client
                    tick_data = {
                        "symbol": tick.symbol,
                        "time": tick.time,
                        "bid": float(tick.bid) if tick.bid else None,
                        "ask": float(tick.ask) if tick.ask else None,
                        "last": float(tick.last) if tick.last else None,
                        "volume": int(tick.volume) if tick.volume else 0
                    }
                    
                    await websocket.send_json(tick_data)
                    last_tick_time = tick.time
                    error_count = 0  # Reset error count on success
                elif not tick:
                    # No tick data available - send error occasionally but don't spam
                    if error_count == 0:
                        await websocket.send_json({"error": f"No tick data available for {symbol}"})
                    error_count += 1
                    if error_count >= max_errors:
                        logger.warning(f"WebSocket prices: Too many errors getting tick for {symbol}, closing connection")
                        break
                
                # Update every 500ms for near real-time updates
                await asyncio.sleep(0.5)
                
            except asyncio.CancelledError:
                # Connection was cancelled - normal shutdown
                break
            except Exception as e:
                # Check if it's a connection closed error
                error_str = str(e).lower()
                if 'connection closed' in error_str or '1005' in error_str or '1006' in error_str:
                    logger.info(f"WebSocket prices connection closed for {account_id}, symbol: {symbol}")
                    break
                logger.error(f"Error getting tick in WebSocket: {e}", exc_info=True)
                error_count += 1
                if error_count >= max_errors:
                    logger.warning(f"WebSocket prices: Too many errors, closing connection")
                    break
                await asyncio.sleep(1)  # Wait longer on error
                
    except Exception as e:
        logger.error(f"WebSocket prices error: {e}", exc_info=True)
    finally:
        try:
            await websocket.close()
        except:
            pass


@app.get("/api/accounts/{account_id}/trades/history")
def get_trade_history(account_id: str, days: int = 30, force_refresh: bool = False, user=Depends(authenticate)):
    """Get closed trades/deal history from broker."""
    try:
        from backend.broker_cache import get_broker_cache
        from backend.db_pool import get_db_connection, USE_POOL
        from psycopg2.extras import RealDictCursor
        from core.mt5_adapter import MT5Adapter
        from core.ctrader_adapter import CTraderAdapter
        from datetime import datetime, timedelta, timezone
        
        broker_cache = get_broker_cache()
        broker = None
        original_account_id = account_id
        
        # Try to get broker from running bot first
        bot = controller.get_bot(account_id)
        logger.debug(f"Bot lookup for {account_id}: {bot is not None}")
        
        # If account_id is "admin" and no bot found, try to get first registered bot
        if not bot and account_id == "admin":
            from backend.bot_bridge import list_accounts
            registered_accounts = list_accounts()
            logger.info(f"No bot found for 'admin'. Registered accounts: {registered_accounts}")
            if registered_accounts:
                first_account_id = registered_accounts[0]
                logger.info(f"Trying first registered account: {first_account_id}")
                bot = controller.get_bot(first_account_id)
                if bot:
                    account_id = first_account_id  # Use the actual account_id for database lookup
                    logger.info(f"Using bot from account {first_account_id} for 'admin' request")
        
        if bot:
            # Bot stores broker as broker_adapter (manipulai) or broker (legacy) or mt5 (PRINCESS_LIVE style)
            broker_adapter = getattr(bot, 'broker_adapter', None)
            broker_alt = getattr(bot, 'broker', None)
            mt5_direct = getattr(bot, 'mt5', None)
            
            logger.debug(f"Bot attributes for {account_id}: broker_adapter={broker_adapter is not None}, broker={broker_alt is not None}, mt5={mt5_direct is not None}, bot_type={type(bot).__name__}")
            
            # For MT5 direct access (PRINCESS_LIVE style), use it directly
            if mt5_direct and not broker_adapter and not broker_alt:
                broker = mt5_direct
            else:
                broker = broker_adapter or broker_alt
            
            logger.info(f"Got broker from bot for {account_id}: broker_adapter={broker_adapter is not None}, broker={broker_alt is not None}, mt5={mt5_direct is not None}, final={broker is not None}, broker_type={type(broker).__name__ if broker else None}")
            # If broker exists, use it - don't check is_connected() as it may return False
            # even when the broker is actually working (as we can see from list_trades working)
        
        # If broker not found from bot, try to get from database if available
        if not broker:
            # If database is available, get credentials from database
            if USE_POOL:
                try:
                    with get_db_connection() as conn:
                        with conn.cursor(cursor_factory=RealDictCursor) as cur:
                            # First, try to find the account by id (including "admin")
                            cur.execute("""
                                SELECT id, broker_type, ctrader_account_id, ctrader_password, ctrader_server,
                                       mt5_login, mt5_password, mt5_server, mt5_path
                                FROM trade_control.accounts WHERE id = %s
                            """, (account_id,))
                            acc_data = cur.fetchone()
                            
                            # If account_id is "admin" and no account found with id='admin', try to get first account
                            if not acc_data and account_id == "admin":
                                logger.info(f"No account found with id='admin', trying first account in database")
                                cur.execute("""
                                    SELECT id, broker_type, ctrader_account_id, ctrader_password, ctrader_server,
                                           mt5_login, mt5_password, mt5_server, mt5_path
                                    FROM trade_control.accounts 
                                    ORDER BY created_at DESC 
                                    LIMIT 1
                                """)
                                acc_data = cur.fetchone()
                                if acc_data and 'id' in acc_data:
                                    logger.info(f"Using first account from database: {acc_data['id']}")
                            
                            if acc_data:
                                # Use the account_id from database (which contains the MT5 login number)
                                if 'id' in acc_data:
                                    actual_account_id = acc_data['id']
                                    if actual_account_id != account_id:
                                        logger.info(f"Account lookup: '{account_id}' -> '{actual_account_id}' (MT5 login: {acc_data.get('mt5_login', 'N/A')})")
                                    account_id = actual_account_id
                                
                                if acc_data['broker_type'] == 'mt5' and acc_data['mt5_login']:
                                    # Validate credentials before attempting connection
                                    mt5_login = acc_data['mt5_login']
                                    mt5_password = acc_data['mt5_password']
                                    mt5_server = acc_data['mt5_server'] or 'ICMarkets-Demo'
                                    mt5_path = acc_data['mt5_path'] or None
                                    
                                    # Check if credentials are valid
                                    if not mt5_login:
                                        logger.error(f"MT5 login is empty for account {account_id}")
                                    elif not mt5_password:
                                        logger.error(f"MT5 password is empty for account {account_id}")
                                    else:
                                        try:
                                            # Ensure login is an integer
                                            mt5_login_int = int(mt5_login)
                                            logger.info(f"Attempting MT5 connection for account {account_id}: login={mt5_login_int}, server={mt5_server}, path={mt5_path or 'auto-detect'}")
                                            
                                            cache_key = "mt5_global"  # MT5 only supports one connection
                                            
                                            def create_broker():
                                                print(f"DEBUG: create_broker() called for account {account_id}")
                                                try:
                                                    print(f"DEBUG: Importing MT5Adapter...")
                                                    from core.mt5_adapter import MT5Adapter
                                                    print(f"DEBUG: MT5Adapter imported successfully")
                                                    temp_logger = logging.getLogger(f"MT5Adapter-{account_id}")
                                                    logger.info(f"Creating MT5Adapter for account {account_id} with login {mt5_login_int}")
                                                    print(f"DEBUG: About to create MT5Adapter with login={mt5_login_int}")
                                                    adapter = MT5Adapter(
                                                        login=mt5_login_int,
                                                        password=mt5_password,
                                                        server=mt5_server,
                                                        path=mt5_path,
                                                        logger=temp_logger
                                                    )
                                                    logger.info(f"MT5Adapter created successfully: {adapter}")
                                                    print(f"DEBUG: MT5Adapter created: {adapter}")
                                                    return adapter
                                                except Exception as e:
                                                    print(f"DEBUG: Exception in create_broker: {e}")
                                                    logger.error(f"Failed to create MT5Adapter: {e}", exc_info=True)
                                                    return None
                                            
                                            broker = broker_cache.get_or_create(cache_key, create_broker, account_id=account_id)
                                            if broker:
                                                logger.info(f"Created and connected MT5 broker from database for account {account_id}")
                                            else:
                                                logger.error(f"MT5 broker creation/connection failed for account {account_id}. Check credentials and MT5 connection.")
                                                logger.error(f"  Login: {acc_data.get('mt5_login')}, Server: {acc_data.get('mt5_server') or 'ICMarkets-Demo'}, Path: {acc_data.get('mt5_path') or 'auto-detect'}")
                                                logger.error(f"  Make sure MT5 terminal is running and logged in. Check MT5Adapter logs for detailed error.")
                                        except ValueError as e:
                                            logger.error(f"MT5 login '{mt5_login}' is not a valid integer for account {account_id}: {e}")
                                        except Exception as e:
                                            logger.error(f"Error creating MT5 adapter for account {account_id}: {e}", exc_info=True)
                                elif acc_data['broker_type'] == 'ctrader' and acc_data['ctrader_account_id']:
                                    cache_key = f"ctrader_{acc_data['ctrader_account_id']}_{acc_data['ctrader_server'] or 'cTrader-Demo'}"
                                    
                                    def create_broker():
                                        temp_logger = logging.getLogger(f"TempBroker-{account_id}")
                                        return CTraderAdapter(
                                            account_id=acc_data['ctrader_account_id'],
                                            password=acc_data['ctrader_password'],
                                            server=acc_data['ctrader_server'] or 'cTrader-Demo',
                                            logger=temp_logger
                                        )
                                    
                                    broker = broker_cache.get_or_create(cache_key, create_broker, account_id=account_id)
                                    if broker:
                                        logger.info(f"Created and connected cTrader broker from database for account {account_id}")
                                    else:
                                        logger.error(f"cTrader broker creation/connection failed for account {account_id}. Check credentials and cTrader connection.")
                            else:
                                logger.warning(f"No account found in database for {original_account_id}")
                except Exception as e:
                    logger.error(f"Could not get broker for trade history from database: {e}", exc_info=True)
            else:
                logger.warning(f"Database pool not available (USE_POOL=False) for account {original_account_id}")
        
        if not broker:
            # Try to get broker connection directly (without bot)
            broker = controller.get_broker_for_account(original_account_id)
        
        if not broker:
            registered_accounts = controller.bridge_list_accounts()
            logger.warning(f"No broker found for {original_account_id} - bot running: {bot is not None}, registered accounts: {registered_accounts}, USE_POOL: {USE_POOL}")
            raise HTTPException(status_code=503, detail="Broker not connected. Please ensure the account is configured and credentials are correct.")
        
        # Try to use the broker - don't fail on is_connected() check, let the actual operation fail if needed
        logger.debug(f"Using broker for {account_id} to get trade history")
        
        # For MT5, try to get deal history
        closed_trades = []
        if hasattr(broker, '_mt5') and broker._mt5:
            try:
                import MetaTrader5 as mt5
                from datetime import datetime, timedelta, timezone
                
                # Get deals from the last N days
                date_from = datetime.now(timezone.utc) - timedelta(days=days)
                date_to = datetime.now(timezone.utc)
                
                # If force_refresh is True, add a delay to ensure MT5 has processed recent closes
                # MT5 may take time to finalize deal data, especially for recently closed positions
                if force_refresh:
                    import time
                    time.sleep(0.5)  # 500ms delay to allow MT5 to process recently closed trades
                
                # Get deals (closed positions) - always fetch fresh from MT5
                deals = mt5.history_deals_get(date_from, date_to)
                
                if deals:
                    logger.info(f"Fetched {len(deals)} deals from MT5 for account {account_id}")
                    
                    # Group deals by position ticket to reconstruct closed trades
                    # Use position_id, but also handle deals where position_id might be 0 or missing
                    position_deals = {}
                    deal_ticket_map = {}  # Map deal.ticket to deal for fallback
                    
                    for deal in deals:
                        # Skip deals that are not position-related (balance operations, etc.)
                        # Only process deals related to actual trades
                        if deal.entry == mt5.DEAL_ENTRY_IN or deal.entry == mt5.DEAL_ENTRY_OUT:
                            pos_id = deal.position_id
                            if pos_id == 0:
                                # Some deals might have position_id = 0, use deal.ticket as identifier
                                pos_id = deal.ticket
                            
                            if pos_id not in position_deals:
                                position_deals[pos_id] = []
                            position_deals[pos_id].append(deal)
                            deal_ticket_map[deal.ticket] = deal
                    
                    logger.info(f"Grouped into {len(position_deals)} positions")
                    
                    # Convert to trade format
                    # Group by position_id to match MT5 History tab exactly
                    for pos_id, deal_list in position_deals.items():
                        # Sort deals by time to ensure proper ordering
                        deal_list.sort(key=lambda d: d.time)
                        
                        # Find all entry and exit deals (there may be multiple exits for partial closes)
                        entry_deals = [d for d in deal_list if d.entry == mt5.DEAL_ENTRY_IN]
                        exit_deals = [d for d in deal_list if d.entry == mt5.DEAL_ENTRY_OUT]
                        
                        if not entry_deals:
                            # If no entry deal found, skip this position
                            logger.debug(f"No entry deal found for position {pos_id}, skipping")
                            continue
                        
                        # Use the first entry deal as the main entry point
                        entry_deal = entry_deals[0]
                        
                        # Process exit deals - aggregate all partial closes into one trade entry
                        # This matches MT5 History tab which shows one entry per position
                        if exit_deals:
                            # Aggregate all exit deals for this position
                            # Sum up profits, swaps, commissions, and volumes across all exit deals
                            total_profit = 0.0
                            total_swap = 0.0
                            total_commission = 0.0
                            total_volume = 0.0
                            
                            # Use the last exit deal for close time and price (final close)
                            last_exit_deal = exit_deals[-1]
                            
                            # Sum all exit deals
                            for exit_deal in exit_deals:
                                total_profit += float(exit_deal.profit) if exit_deal.profit else 0.0
                                total_swap += float(exit_deal.swap) if exit_deal.swap else 0.0
                                total_commission += float(exit_deal.commission) if hasattr(exit_deal, 'commission') and exit_deal.commission else 0.0
                                total_volume += float(exit_deal.volume) if exit_deal.volume > 0 else 0.0
                            
                            # If volume wasn't properly calculated from exits, use entry volume
                            if total_volume <= 0:
                                total_volume = float(entry_deal.volume)
                            
                            # Calculate total profit including swap and commission (matches MT5 display)
                            total_profit_with_fees = total_profit + total_swap + total_commission
                            
                            open_time_dt = datetime.fromtimestamp(entry_deal.time, tz=timezone.utc)
                            close_time_dt = datetime.fromtimestamp(last_exit_deal.time, tz=timezone.utc)
                            
                            # Use position_id as ticket to match MT5 History tab
                            # This is the key identifier MT5 uses
                            ticket = pos_id if pos_id > 0 else (entry_deal.position_id if entry_deal.position_id > 0 else entry_deal.ticket)
                            
                            # Extract close reason from the last exit deal (most recent close reason)
                            close_reason = None
                            closed_by_bot = False
                            deal_comment = str(last_exit_deal.comment) if last_exit_deal.comment else ""
                            deal_reason = last_exit_deal.reason if hasattr(last_exit_deal, 'reason') else None
                            
                            # Check deal.reason first (most reliable indicator)
                            # DEAL_REASON constants: 100=Client, 101=Mobile, 102=Web, 103=Expert (bot), 104=SL, 105=TP
                            if deal_reason == 103:  # DEAL_REASON_EXPERT
                                closed_by_bot = True
                                if '[sl]' in deal_comment.lower() or 'stop loss' in deal_comment.lower():
                                    close_reason = "Bot: Stop Loss"
                                elif '[tp]' in deal_comment.lower() or 'take profit' in deal_comment.lower():
                                    close_reason = "Bot: Take Profit"
                                elif 'trend flip' in deal_comment.lower():
                                    close_reason = "Bot: Trend Flip"
                                elif 'loss limit' in deal_comment.lower():
                                    close_reason = "Bot: Loss Limit"
                                elif 'profit target' in deal_comment.lower():
                                    close_reason = "Bot: Profit Target"
                                elif deal_comment.strip():
                                    close_reason = f"Bot: {deal_comment}"
                                else:
                                    close_reason = "Bot: Auto Close"
                            elif deal_reason == 104:  # DEAL_REASON_SL
                                close_reason = "Stop Loss Hit"
                                closed_by_bot = False  # MT5 itself closes SL, but could be from bot's SL
                                # Check if comment suggests bot involvement
                                if deal_comment and ('[sl]' in deal_comment.lower() or 'stop loss' in deal_comment.lower()):
                                    close_reason = "Bot: Stop Loss"
                                    closed_by_bot = True
                            elif deal_reason == 105:  # DEAL_REASON_TP
                                close_reason = "Take Profit Hit"
                                closed_by_bot = False  # MT5 itself closes TP, but could be from bot's TP
                                # Check if comment suggests bot involvement
                                if deal_comment and ('[tp]' in deal_comment.lower() or 'take profit' in deal_comment.lower()):
                                    close_reason = "Bot: Take Profit"
                                    closed_by_bot = True
                            elif deal_reason == 100 or deal_reason == 101 or deal_reason == 102:  # Client/Mobile/Web
                                close_reason = "Manual Close"
                                closed_by_bot = False
                            else:
                                # Fallback: parse comment for common patterns
                                deal_comment_lower = deal_comment.lower()
                                if '[sl]' in deal_comment_lower or 'stop loss' in deal_comment_lower:
                                    close_reason = "Bot: Stop Loss"
                                    closed_by_bot = True
                                elif '[tp]' in deal_comment_lower or 'take profit' in deal_comment_lower:
                                    close_reason = "Bot: Take Profit"
                                    closed_by_bot = True
                                elif 'trend flip' in deal_comment_lower:
                                    close_reason = "Bot: Trend Flip"
                                    closed_by_bot = True
                                elif 'telegram' in deal_comment_lower:
                                    close_reason = "Manual: Telegram"
                                    closed_by_bot = False
                                elif deal_comment and deal_comment.strip():
                                    # If comment exists, might be bot-related
                                    if any(keyword in deal_comment_lower for keyword in ['bot', 'expert', 'ea', 'strategy']):
                                        close_reason = f"Bot: {deal_comment}"
                                        closed_by_bot = True
                                    else:
                                        close_reason = f"Manual: {deal_comment}"
                                        closed_by_bot = False
                                else:
                                    close_reason = "Manual Close"
                                    closed_by_bot = False
                            
                            closed_trades.append({
                                "ticket": ticket,  # Use position_id to match MT5 History tab
                                "position_id": pos_id if pos_id > 0 else (entry_deal.position_id if entry_deal.position_id > 0 else None),
                                "symbol": entry_deal.symbol,
                                "direction": "BUY" if entry_deal.type == mt5.DEAL_TYPE_BUY else "SELL",
                                "price_open": float(entry_deal.price),
                                "price_close": float(last_exit_deal.price),  # Use last exit deal's price
                                "volume": total_volume,
                                "profit": total_profit_with_fees,  # Total profit including swap and commission
                                "swap": total_swap,
                                "commission": total_commission,
                                "open_time": open_time_dt.isoformat(),
                                "close_time": close_time_dt.isoformat(),
                                "closeTime": close_time_dt.isoformat(),
                                "openTime": open_time_dt.isoformat(),
                                "close_reason": close_reason,
                                "closed_by_bot": closed_by_bot,
                            })
                        else:
                            # If there's an entry but no exit yet, this is still an open trade
                            # But we'll include it anyway if the position_id suggests it should be closed
                            # (This handles edge cases where the exit deal might be missing)
                            logger.debug(f"Position {pos_id} has entry but no exit deal - might be open trade")
                    
                    logger.info(f"Processed {len(closed_trades)} closed trades from {len(deals)} deals")
                    
                    # Sort closed trades by close time (most recent first)
                    closed_trades.sort(key=lambda t: t.get("close_time") or t.get("closeTime") or "", reverse=True)
                else:
                    error = mt5.last_error()
                    logger.warning(f"MT5.history_deals_get() returned None for account {account_id}. Error: {error}")
            except Exception as e:
                logger.debug(f"Could not get MT5 deal history: {e}")
        
        # For cTrader, closed trades would need to be fetched differently
        # This is a limitation - cTrader API may not provide historical deals easily
        
        # If no trades from broker, try to get from database (synced historical trades)
        if len(closed_trades) == 0 and USE_POOL:
            try:
                with get_db_connection() as conn:
                    with conn.cursor(cursor_factory=RealDictCursor) as cur:
                        # Get trades from bot.trades table
                        date_from = datetime.now(timezone.utc) - timedelta(days=days)
                        cur.execute("""
                            SELECT deal_ticket as ticket, symbol, trade_type as direction,
                                   open_price as price_open, close_price as price_close,
                                   volume, profit, open_time, close_time, close_reason
                            FROM bot.trades
                            WHERE account_id = %s
                            AND close_time IS NOT NULL
                            AND close_time >= %s
                            ORDER BY close_time DESC
                        """, (account_id, date_from))
                        db_trades = cur.fetchall()
                        
                        if db_trades:
                            for trade in db_trades:
                                # Determine if closed by bot based on close_reason
                                close_reason = trade.get('close_reason') or "Manual Close"
                                closed_by_bot = False
                                close_reason_lower = close_reason.lower()
                                
                                # Check if close_reason indicates bot closure
                                if any(keyword in close_reason_lower for keyword in ['sl', 'tp', 'trend flip', 'loss limit', 'profit target', 'bot', 'expert']):
                                    closed_by_bot = True
                                    if not close_reason.startswith('Bot:') and not close_reason.startswith('Manual:'):
                                        close_reason = f"Bot: {close_reason}"
                                
                                closed_trades.append({
                                    "ticket": trade['ticket'],
                                    "symbol": trade['symbol'],
                                    "direction": trade['direction'],
                                    "price_open": float(trade['price_open']),
                                    "price_close": float(trade['price_close']),
                                    "volume": float(trade['volume']),
                                    "profit": float(trade['profit']) if trade['profit'] else 0.0,
                                    "open_time": trade['open_time'].isoformat() if trade['open_time'] else None,
                                    "close_time": trade['close_time'].isoformat() if trade['close_time'] else None,
                                    "closeTime": trade['close_time'].isoformat() if trade['close_time'] else None,
                                    "openTime": trade['open_time'].isoformat() if trade['open_time'] else None,
                                    "close_reason": close_reason,
                                    "closed_by_bot": closed_by_bot,
                                })
                            logger.info(f"Retrieved {len(db_trades)} historical trades from database for account {account_id}")
            except Exception as e:
                logger.debug(f"Could not get trades from database: {e}")
        
        return {"trades": closed_trades, "count": len(closed_trades)}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting trade history: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to get trade history: {str(e)}")


@app.get("/api/accounts/{account_id}/messages/bot")
def get_bot_messages(account_id: str, limit: int = 100, user=Depends(authenticate)):
    """Get bot messages for an account."""
    try:
        from backend.db_pool import get_db_connection, USE_POOL
        from psycopg2.extras import RealDictCursor

        if not USE_POOL:
            return {"messages": []}

        with get_db_connection() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute("""
                    SELECT id, message, message_type, level, created_at
                    FROM trade_control.bot_messages
                    WHERE account_id = %s
                    ORDER BY created_at DESC
                    LIMIT %s
                """, (account_id, limit))
                messages = cur.fetchall()

                return {
                    "messages": [
                        {
                            "id": msg["id"],
                            "text": msg["message"],
                            "type": msg["message_type"],
                            "level": msg["level"],
                            "timestamp": msg["created_at"].isoformat() if msg["created_at"] else None
                        }
                        for msg in messages
                    ]
                }
    except Exception as e:
        logger.error(f"Error getting bot messages: {e}", exc_info=True)
        return {"messages": []}


@app.get("/api/accounts/{account_id}/messages/user")
def get_user_messages(account_id: str, limit: int = 100, user=Depends(authenticate)):
    """Get user messages for an account."""
    try:
        from backend.db_pool import get_db_connection, USE_POOL
        from psycopg2.extras import RealDictCursor

        if not USE_POOL:
            return {"messages": []}

        with get_db_connection() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute("""
                    SELECT id, message, message_type, created_at, viewed_at
                    FROM trade_control.user_messages
                    WHERE account_id = %s
                    ORDER BY created_at DESC
                    LIMIT %s
                """, (account_id, limit))
                messages = cur.fetchall()

                return {
                    "messages": [
                        {
                            "id": msg["id"],
                            "text": msg["message"],
                            "type": msg["message_type"],
                            "timestamp": msg["created_at"].isoformat() if msg["created_at"] else None,
                            "viewed_at": msg["viewed_at"].isoformat() if msg["viewed_at"] else None
                        }
                        for msg in messages
                    ]
                }
    except Exception as e:
        logger.error(f"Error getting user messages: {e}", exc_info=True)
        return {"messages": []}


@app.post("/api/accounts/{account_id}/messages/user")
def add_user_message(account_id: str, message: dict, user=Depends(authenticate)):
    """Add a user message (alert/notification) for an account."""
    from backend.db_pool import get_db_connection, USE_POOL
    from psycopg2.extras import RealDictCursor
    
    text = message.get("text", "")
    msg_type = message.get("type", "note")  # 'note', 'alert', 'warning', 'success', 'error'
    
    if not text:
        raise HTTPException(status_code=400, detail="Message text is required")
    
    if not USE_POOL:
        # If database not available, just return success (message shown locally)
        return {"ok": True, "message": {"text": text, "type": msg_type}}
    
    try:
        with get_db_connection() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute("""
                    INSERT INTO trade_control.user_messages (account_id, message, message_type, created_at)
                    VALUES (%s, %s, %s, NOW())
                    RETURNING id, account_id, message, message_type, created_at
                """, (account_id, text, msg_type))
                result = cur.fetchone()
                conn.commit()
                
                return {
                    "ok": True,
                    "message": {
                        "id": result["id"],
                        "account_id": result["account_id"],
                        "text": result["message"],
                        "type": result["message_type"],
                        "timestamp": result["created_at"].isoformat() if result["created_at"] else None
                    }
                }
    except Exception as e:
        logger.error(f"Error adding user message: {e}", exc_info=True)
        # Don't fail - message is shown locally anyway
        return {"ok": True, "message": {"text": text, "type": msg_type}}


@app.post("/api/accounts/{account_id}/messages/user/mark_viewed")
def mark_user_messages_viewed(account_id: str, message_ids: dict, user=Depends(authenticate)):
    """Mark user messages as viewed by setting viewed_at timestamp."""
    from backend.db_pool import get_db_connection, USE_POOL
    from psycopg2.extras import RealDictCursor
    
    ids = message_ids.get("ids", [])
    
    if not ids or not isinstance(ids, list):
        raise HTTPException(status_code=400, detail="Message IDs list is required")
    
    if not USE_POOL:
        return {"ok": True, "marked": 0}
    
    try:
        with get_db_connection() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                # Only update messages that haven't been viewed yet (viewed_at IS NULL)
                cur.execute("""
                    UPDATE trade_control.user_messages
                    SET viewed_at = NOW()
                    WHERE account_id = %s
                      AND id = ANY(%s)
                      AND viewed_at IS NULL
                """, (account_id, ids))
                rows_updated = cur.rowcount
                conn.commit()
                
                return {
                    "ok": True,
                    "marked": rows_updated
                }
    except Exception as e:
        logger.error(f"Error marking user messages as viewed: {e}", exc_info=True)
        return {"ok": False, "error": str(e)}


@app.get("/api/accounts/{account_id}/orders/history")
def get_orders_history(account_id: str, days: int = 30, user=Depends(authenticate)):
    """Get order history (pending orders, cancelled orders, etc.) from broker."""
    try:
        from backend.broker_cache import get_broker_cache
        from backend.db_pool import get_db_connection, USE_POOL
        from psycopg2.extras import RealDictCursor
        from core.mt5_adapter import MT5Adapter
        from core.ctrader_adapter import CTraderAdapter
        
        broker_cache = get_broker_cache()
        broker = None
        
        # Try to get broker from running bot first
        bot = controller.get_bot(account_id)
        if bot:
            broker = getattr(bot, 'broker_adapter', None) or getattr(bot, 'broker', None)
            logger.debug(f"Got broker from bot for {account_id}: {broker is not None}")
        
        # If broker not found from bot, try to get from database if available
        if not broker:
            if USE_POOL:
                try:
                    with get_db_connection() as conn:
                        with conn.cursor(cursor_factory=RealDictCursor) as cur:
                            cur.execute("""
                                SELECT broker_type, ctrader_account_id, ctrader_password, ctrader_server,
                                       mt5_login, mt5_password, mt5_server, mt5_path
                                FROM trade_control.accounts WHERE id = %s
                            """, (account_id,))
                            acc_data = cur.fetchone()
                            
                            if acc_data:
                                if acc_data['broker_type'] == 'mt5' and acc_data['mt5_login']:
                                    cache_key = f"mt5_{acc_data['mt5_login']}_{acc_data['mt5_server'] or 'ICMarkets-Demo'}"
                                    
                                    def create_broker():
                                        return MT5Adapter(
                                            login=int(acc_data['mt5_login']),
                                            password=acc_data['mt5_password'],
                                            server=acc_data['mt5_server'] or 'ICMarkets-Demo',
                                            path=acc_data['mt5_path'] or None
                                        )
                                    
                                    broker = broker_cache.get_or_create(cache_key, create_broker, account_id=account_id)
                                elif acc_data['broker_type'] == 'ctrader' and acc_data['ctrader_account_id']:
                                    cache_key = f"ctrader_{acc_data['ctrader_account_id']}_{acc_data['ctrader_server'] or 'cTrader-Demo'}"
                                    
                                    def create_broker():
                                        temp_logger = logging.getLogger(f"TempBroker-{account_id}")
                                        return CTraderAdapter(
                                            account_id=acc_data['ctrader_account_id'],
                                            password=acc_data['ctrader_password'],
                                            server=acc_data['ctrader_server'] or 'cTrader-Demo',
                                            logger=temp_logger
                                        )
                                    
                                    broker = broker_cache.get_or_create(cache_key, create_broker, account_id=account_id)
                except Exception as e:
                    logger.debug(f"Could not get broker for orders history from database: {e}")
        
        if not broker:
            logger.warning(f"No broker found for {account_id} - bot running: {bot is not None if 'bot' in locals() else False}")
            return {"orders": []}
        
        # Get orders from broker
        orders = []
        if hasattr(broker, '_mt5') and broker._mt5:
            try:
                import MetaTrader5 as mt5
                from datetime import datetime, timedelta, timezone
                
                # Get orders from the last N days
                date_from = datetime.now(timezone.utc) - timedelta(days=days)
                date_to = datetime.now(timezone.utc)
                
                # Get order history
                order_history = mt5.history_orders_get(date_from, date_to)
                
                if order_history:
                    for order in order_history:
                        orders.append({
                            "ticket": order.ticket,
                            "symbol": order.symbol,
                            "type": "BUY" if order.type == 0 else "SELL",
                            "volume": order.volume_initial,
                            "price_open": order.price_open,
                            "price_current": order.price_current,
                            "price_stoplimit": order.price_stoplimit,
                            "time_setup": datetime.fromtimestamp(order.time_setup, tz=timezone.utc).isoformat() if order.time_setup else None,
                            "time_done": datetime.fromtimestamp(order.time_done, tz=timezone.utc).isoformat() if order.time_done else None,
                            "time_expiration": datetime.fromtimestamp(order.time_expiration, tz=timezone.utc).isoformat() if order.time_expiration else None,
                            "type_filling": order.type_filling,
                            "type_time": order.type_time,
                            "reason": order.reason,
                            "state": order.state,  # ORDER_STATE_PLACED, ORDER_STATE_CANCELED, etc.
                            "status": "PENDING" if order.state == 1 else "FILLED" if order.state == 2 else "CANCELED" if order.state == 4 else "PARTIAL" if order.state == 3 else "UNKNOWN"
                        })
            except Exception as e:
                logger.debug(f"Could not get MT5 order history: {e}")
        
        return {"orders": orders}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting orders history: {e}", exc_info=True)
        return {"orders": []}


@app.get("/api/accounts/{account_id}/candles")
def get_candles(account_id: str, symbol: str = "XAUUSD", timeframe: str = "M1", count: int = 200, user=Depends(authenticate)):
    """Get historical candles for chart display. Works with both manually connected accounts and running bots."""
    try:
        from backend.broker_cache import get_broker_cache
        from backend.db_pool import get_db_connection, USE_POOL
        from psycopg2.extras import RealDictCursor
        from core.mt5_adapter import MT5Adapter
        from core.ctrader_adapter import CTraderAdapter
        from core.account_connector import connector_manager

        broker_cache = get_broker_cache()
        broker = None
        original_account_id = account_id

        # PRIORITY 1: Try to get broker from manually connected account (via connector_manager)
        # This allows charts to work immediately after connecting, without starting the bot
        broker = connector_manager.get_broker_for_account(account_id)
        if broker:
            logger.info(f"Got broker from connector_manager for {account_id} (manually connected account)")
        else:
            logger.warning(f"No broker found in connector_manager for {account_id}")
            connected_accounts = connector_manager.get_connected_accounts()
            logger.info(f"Connected accounts in connector_manager: {connected_accounts}")

        # PRIORITY 2: Try to get broker from running bot
        if not broker:
            bot = controller.get_bot(account_id)
            logger.debug(f"Bot lookup for {account_id}: {bot is not None}")

            # If account_id is "admin" and no bot found, try to get first registered bot
            if not bot and account_id == "admin":
                from backend.bot_bridge import list_accounts
                registered_accounts = list_accounts()
                logger.info(f"No bot found for 'admin'. Registered accounts: {registered_accounts}")
                if registered_accounts:
                    first_account_id = registered_accounts[0]
                    logger.info(f"Trying first registered account: {first_account_id}")
                    bot = controller.get_bot(first_account_id)
                    if bot:
                        account_id = first_account_id  # Use the actual account_id for database lookup
                        logger.info(f"Using bot from account {first_account_id} for 'admin' request")

            if bot:
                # Bot stores broker as broker_adapter (manipulai) or broker (legacy) or mt5 (PRINCESS_LIVE style)
                broker_adapter = getattr(bot, 'broker_adapter', None)
                broker_alt = getattr(bot, 'broker', None)
                mt5_direct = getattr(bot, 'mt5', None)

                logger.debug(f"Bot attributes for {account_id}: broker_adapter={broker_adapter is not None}, broker={broker_alt is not None}, mt5={mt5_direct is not None}, bot_type={type(bot).__name__}")

                # For MT5 direct access (PRINCESS_LIVE style), use it directly
                if mt5_direct and not broker_adapter and not broker_alt:
                    broker = mt5_direct
                else:
                    broker = broker_adapter or broker_alt

                logger.info(f"Got broker from bot for {account_id}: broker_adapter={broker_adapter is not None}, broker={broker_alt is not None}, mt5={mt5_direct is not None}, final={broker is not None}, broker_type={type(broker).__name__ if broker else None}")
                # If broker exists, use it - don't check is_connected() as it may return False
                # even when the broker is actually working (as we can see from list_trades working)
        
        # If broker not found from bot, try to get from database if available
        if not broker:
            # If database is available, get credentials from database
            if USE_POOL:
                try:
                    with get_db_connection() as conn:
                        with conn.cursor(cursor_factory=RealDictCursor) as cur:
                            # First, try to find the account by id (including "admin")
                            cur.execute("""
                                SELECT id, broker_type, ctrader_account_id, ctrader_password, ctrader_server,
                                       mt5_login, mt5_password, mt5_server, mt5_path
                                FROM trade_control.accounts WHERE id = %s
                            """, (account_id,))
                            acc_data = cur.fetchone()
                            
                            # If account_id is "admin" and no account found with id='admin', try to get first account
                            if not acc_data and account_id == "admin":
                                logger.info(f"No account found with id='admin', trying first account in database")
                                cur.execute("""
                                    SELECT id, broker_type, ctrader_account_id, ctrader_password, ctrader_server,
                                           mt5_login, mt5_password, mt5_server, mt5_path
                                    FROM trade_control.accounts 
                                    ORDER BY created_at DESC 
                                    LIMIT 1
                                """)
                                acc_data = cur.fetchone()
                                if acc_data and 'id' in acc_data:
                                    logger.info(f"Using first account from database: {acc_data['id']}")
                            
                            if acc_data:
                                # Use the account_id from database (which contains the MT5 login number)
                                if 'id' in acc_data:
                                    actual_account_id = acc_data['id']
                                    if actual_account_id != account_id:
                                        logger.info(f"Account lookup: '{account_id}' -> '{actual_account_id}' (MT5 login: {acc_data.get('mt5_login', 'N/A')})")
                                    account_id = actual_account_id
                                
                                if acc_data['broker_type'] == 'mt5' and acc_data['mt5_login']:
                                    # Validate credentials before attempting connection
                                    mt5_login = acc_data['mt5_login']
                                    mt5_password = acc_data['mt5_password']
                                    mt5_server = acc_data['mt5_server'] or 'ICMarkets-Demo'
                                    mt5_path = acc_data['mt5_path'] or None
                                    
                                    # Check if credentials are valid
                                    if not mt5_login:
                                        logger.error(f"MT5 login is empty for account {account_id}")
                                    elif not mt5_password:
                                        logger.error(f"MT5 password is empty for account {account_id}")
                                    else:
                                        try:
                                            # Ensure login is an integer
                                            mt5_login_int = int(mt5_login)
                                            logger.info(f"Attempting MT5 connection for account {account_id}: login={mt5_login_int}, server={mt5_server}, path={mt5_path or 'auto-detect'}")
                                            
                                            cache_key = "mt5_global"  # MT5 only supports one connection
                                            
                                            def create_broker():
                                                print(f"DEBUG: create_broker() called for account {account_id}")
                                                try:
                                                    print(f"DEBUG: Importing MT5Adapter...")
                                                    from core.mt5_adapter import MT5Adapter
                                                    print(f"DEBUG: MT5Adapter imported successfully")
                                                    temp_logger = logging.getLogger(f"MT5Adapter-{account_id}")
                                                    logger.info(f"Creating MT5Adapter for account {account_id} with login {mt5_login_int}")
                                                    print(f"DEBUG: About to create MT5Adapter with login={mt5_login_int}")
                                                    adapter = MT5Adapter(
                                                        login=mt5_login_int,
                                                        password=mt5_password,
                                                        server=mt5_server,
                                                        path=mt5_path,
                                                        logger=temp_logger
                                                    )
                                                    logger.info(f"MT5Adapter created successfully: {adapter}")
                                                    print(f"DEBUG: MT5Adapter created: {adapter}")
                                                    return adapter
                                                except Exception as e:
                                                    print(f"DEBUG: Exception in create_broker: {e}")
                                                    logger.error(f"Failed to create MT5Adapter: {e}", exc_info=True)
                                                    return None
                                            
                                            broker = broker_cache.get_or_create(cache_key, create_broker, account_id=account_id)
                                            if broker:
                                                logger.info(f"Created and connected MT5 broker from database for account {account_id}")
                                            else:
                                                logger.error(f"MT5 broker creation/connection failed for account {account_id}. Check credentials and MT5 connection.")
                                                logger.error(f"  Login: {acc_data.get('mt5_login')}, Server: {acc_data.get('mt5_server') or 'ICMarkets-Demo'}, Path: {acc_data.get('mt5_path') or 'auto-detect'}")
                                                logger.error(f"  Make sure MT5 terminal is running and logged in. Check MT5Adapter logs for detailed error.")
                                        except ValueError as e:
                                            logger.error(f"MT5 login '{mt5_login}' is not a valid integer for account {account_id}: {e}")
                                        except Exception as e:
                                            logger.error(f"Error creating MT5 adapter for account {account_id}: {e}", exc_info=True)
                                elif acc_data['broker_type'] == 'ctrader' and acc_data['ctrader_account_id']:
                                    cache_key = f"ctrader_{acc_data['ctrader_account_id']}_{acc_data['ctrader_server'] or 'cTrader-Demo'}"
                                    
                                    def create_broker():
                                        temp_logger = logging.getLogger(f"TempBroker-{account_id}")
                                        return CTraderAdapter(
                                            account_id=acc_data['ctrader_account_id'],
                                            password=acc_data['ctrader_password'],
                                            server=acc_data['ctrader_server'] or 'cTrader-Demo',
                                            logger=temp_logger
                                        )
                                    
                                    broker = broker_cache.get_or_create(cache_key, create_broker, account_id=account_id)
                                    if broker:
                                        logger.info(f"Created and connected cTrader broker from database for account {account_id}")
                                    else:
                                        logger.error(f"cTrader broker creation/connection failed for account {account_id}. Check credentials and cTrader connection.")
                            else:
                                logger.warning(f"No account found in database for {original_account_id}")
                except Exception as e:
                    logger.error(f"Could not get broker for candles from database: {e}", exc_info=True)
            else:
                logger.warning(f"Database pool not available (USE_POOL=False) for account {original_account_id}")
        
        if not broker:
            # Try to get broker connection directly (without bot)
            broker = controller.get_broker_for_account(original_account_id)
        
        if not broker:
            registered_accounts = controller.bridge_list_accounts()
            logger.warning(f"No broker found for {original_account_id} - bot running: {bot is not None if 'bot' in locals() else False}, registered accounts: {registered_accounts}, USE_POOL: {USE_POOL}")

            # When account is connected, we MUST use broker data - don't fall back to public data
            # This ensures MT5/cTrader data has first priority as requested
            logger.error(f"CRITICAL: No broker available for {original_account_id} but account is connected. Cannot provide broker data.")
            raise HTTPException(
                status_code=503, 
                detail=f"Trading account {original_account_id} is connected but broker (MT5/cTrader) is not available. Please ensure your trading platform is running and connected."
            )
        
        # Try to use the broker - MT5/cTrader data has FIRST PRIORITY
        logger.info(f"Using broker ({type(broker).__name__}) for {account_id} to get candles for {symbol}")
        
        # Verify broker is connected - but don't fail immediately, try to reconnect first
        if not broker.is_connected():
            logger.warning(f"Broker for {account_id} reports not connected, attempting to reconnect...")
            try:
                if hasattr(broker, 'connect'):
                    connected = broker.connect()
                    if not connected:
                        # Try one more time after a short delay
                        import time
                        time.sleep(0.5)
                        connected = broker.connect()
                        
                    if not connected:
                        logger.error(f"Broker reconnection failed for {account_id}")
                        raise HTTPException(
                            status_code=503,
                            detail=f"Broker (MT5/cTrader) for account {account_id} is not connected. Please ensure your trading platform (MT5/cTrader) is running and logged in."
                        )
                    else:
                        logger.info(f"Broker reconnected successfully for {account_id}")
            except HTTPException:
                raise
            except Exception as e:
                logger.error(f"Failed to connect broker for {account_id}: {e}", exc_info=True)
                raise HTTPException(
                    status_code=503,
                    detail=f"Broker (MT5/cTrader) connection failed for account {account_id}: {str(e)}. Please check your trading platform."
                )
        else:
            logger.info(f"Broker for {account_id} is connected and ready")

        # Convert timeframe string to constant
        timeframe_map = {
            "M1": 1, "M5": 5, "M15": 15, "M30": 30,
            "H1": 60, "H4": 240, "D1": 1440, "W1": 10080, "MN1": 43200
        }
        timeframe_constant = broker.get_timeframe_constant(timeframe) if hasattr(broker, 'get_timeframe_constant') else timeframe_map.get(timeframe.upper(), 1)

        # Get historical candles from MT5/cTrader (FIRST PRIORITY)
        # Try multiple times if needed (MT5 can be slow to respond)
        candles = None
        max_attempts = 3
        for attempt in range(1, max_attempts + 1):
            try:
                logger.info(f"Attempt {attempt}/{max_attempts}: Calling broker.get_rates({symbol}, {timeframe_constant}, {count}, 0)")
                candles = broker.get_rates(symbol, timeframe_constant, count, 0)
                
                if candles and len(candles) > 0:
                    logger.info(f"✓ Successfully got {len(candles)} candles from broker for {symbol}")
                    break
                elif candles is None:
                    logger.warning(f"Broker.get_rates returned None for {symbol} (attempt {attempt}/{max_attempts})")
                    if attempt < max_attempts:
                        # Check connection again and try to reconnect
                        if not broker.is_connected():
                            logger.warning("Broker disconnected during get_rates, attempting reconnect...")
                            if hasattr(broker, 'connect'):
                                broker.connect()
                        import time
                        time.sleep(0.5 * attempt)  # Exponential backoff
                else:
                    logger.warning(f"Broker returned empty candles array for {symbol} (attempt {attempt}/{max_attempts})")
                    break
                    
            except Exception as e:
                logger.error(f"Error getting candles from broker ({type(broker).__name__}) for {symbol} (attempt {attempt}/{max_attempts}): {e}")
                if attempt < max_attempts:
                    import time
                    time.sleep(0.5 * attempt)  # Exponential backoff before retry
                else:
                    # Last attempt failed
                    raise HTTPException(
                        status_code=500, 
                        detail=f"Failed to get candles from {type(broker).__name__} for {symbol} after {max_attempts} attempts: {str(e)}. Please ensure the symbol is available in your trading platform."
                    )

        if not candles or len(candles) == 0:
            logger.error(f"Broker returned no candles for {symbol} after {max_attempts} attempts. Symbol may not be available in trading platform.")
            raise HTTPException(
                status_code=404, 
                detail=f"No candle data available for {symbol} from your trading account. Please ensure: 1) This symbol is available in your MT5/cTrader platform, 2) Your trading platform is running and connected, 3) The symbol name matches exactly (case-sensitive)."
            )
        
        # Convert to JSON-serializable format
        result = []
        for candle in candles:
            result.append({
                "time": candle.time,
                "open": candle.open,
                "high": candle.high,
                "low": candle.low,
                "close": candle.close,
                "volume": candle.volume
            })
        
        return {"candles": result, "symbol": symbol, "timeframe": timeframe}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting candles: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to get candles: {str(e)}")


# ---------- News API Endpoints ----------

class NewsRequest(BaseModel):
    trading_pairs: List[str]
    user_groq_key: Optional[str] = None
    user_gemini_key: Optional[str] = None

class NewsArticle(BaseModel):
    id: str
    title: str
    url: str
    source: str
    time: str
    symbol: str
    snippet: str
    image: str
    aiSummary: str
    fullText: Optional[str] = None

# ---------- User Quotes API Endpoints ----------

class UserQuoteRequest(BaseModel):
    trading_pair: str
@app.get("/api/user/quotes")
def api_get_user_quotes(user=Depends(authenticate)):
    """Get user's selected trading pairs/quotes."""
    from backend.db_auth import get_user_id
    from backend.db_pool import get_db_connection
    from psycopg2.extras import RealDictCursor

    logger.info(f"Getting quotes for user: {user}")

    user_id = get_user_id(user)
    if not user_id:
        # Try to find user with case-insensitive match or create if authenticated via env vars
        try:
            with get_db_connection() as conn:
                with conn.cursor(cursor_factory=RealDictCursor) as cur:
                    # Try case-insensitive match first
                    cur.execute("SELECT id, username FROM trade_control.users WHERE LOWER(username) = LOWER(%s)", (user,))
                    result = cur.fetchone()
                    if result:
                        user_id = result['id']
                        logger.info(f"Found user with case-insensitive match: {result['username']} (ID: {user_id})")
                    else:
                        # User authenticated but doesn't exist in DB - create them
                        logger.warning(f"User '{user}' authenticated but not in database. Creating user...")
                        import bcrypt
                        password_hash = bcrypt.hashpw("changeme".encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
                        cur.execute("""
                            INSERT INTO trade_control.users
                            (username, password_hash, is_admin, is_active)
                            VALUES (%s, %s, %s, true)
                            ON CONFLICT (username) DO UPDATE SET username = EXCLUDED.username
                            RETURNING id
                        """, (user, password_hash, user.lower() == 'admin'))
                        result = cur.fetchone()
                        if result:
                            user_id = result['id']
                            logger.info(f"Created user '{user}' in database (ID: {user_id})")
                        else:
                            cur.execute("SELECT id FROM trade_control.users WHERE username = %s", (user,))
                            result = cur.fetchone()
                            if result:
                                user_id = result['id']
        except Exception as e:
            logger.error(f"Error looking up/creating user: {e}")
            raise HTTPException(status_code=500, detail=f"Error with user account: {str(e)}")

    if not user_id:
        raise HTTPException(status_code=404, detail=f"User not found: {user}")

    logger.info(f"User ID resolved: {user_id} for username {user}")

    try:
        with get_db_connection() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute("""
                    SELECT trading_pair
                    FROM trade_control.user_quotes
                    WHERE user_id = %s
                    ORDER BY created_at ASC
                """, (user_id,))
                quotes = cur.fetchall()
                return [q['trading_pair'] for q in quotes]
    except Exception as e:
        logger.error(f"Error getting user quotes: {e}")
        raise HTTPException(status_code=500, detail=f"Error getting user quotes: {e}")


@app.post("/api/user/quotes")
def api_add_user_quote(request: UserQuoteRequest, user=Depends(authenticate)):
    """Add a trading pair to user's quotes."""
    from backend.db_auth import get_user_id
    from backend.db_pool import get_db_connection
    
    logger.info(f"Adding quote request: user={user}, trading_pair={request.trading_pair}")
    
    user_id = get_user_id(user)
    if not user_id:
        # Try to find user with case-insensitive match or create if authenticated via env vars
        from backend.db_pool import get_db_connection
        from backend.db_auth import hash_password
        from psycopg2.extras import RealDictCursor
        try:
            with get_db_connection() as conn:
                with conn.cursor(cursor_factory=RealDictCursor) as cur:
                    # Try case-insensitive match first
                    cur.execute("SELECT id, username FROM trade_control.users WHERE LOWER(username) = LOWER(%s)", (user,))
                    result = cur.fetchone()
                    if result:
                        user_id = result['id']
                        logger.info(f"Found user with case-insensitive match: {result['username']} (ID: {user_id})")
                    else:
                        # User authenticated but doesn't exist in DB - create them
                        # This happens when auth succeeds via env vars but user isn't in DB
                        logger.warning(f"User '{user}' authenticated but not in database. Creating user...")
                        try:
                            # Hash password using bcrypt (same as db_auth does)
                            import bcrypt
                            password_hash = bcrypt.hashpw("changeme".encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
                            cur.execute("""
                                INSERT INTO trade_control.users 
                                (username, password_hash, is_admin, is_active)
                                VALUES (%s, %s, %s, true)
                                ON CONFLICT (username) DO UPDATE SET username = EXCLUDED.username
                                RETURNING id
                            """, (user, password_hash, user.lower() == 'admin'))
                            result = cur.fetchone()
                            if result:
                                user_id = result['id']
                                logger.info(f"Created user '{user}' in database (ID: {user_id})")
                            else:
                                # Try to get it again after insert
                                cur.execute("SELECT id FROM trade_control.users WHERE username = %s", (user,))
                                result = cur.fetchone()
                                if result:
                                    user_id = result['id']
                        except Exception as create_error:
                            logger.error(f"Error creating user: {create_error}")
                            # List all users for debugging
                            cur.execute("SELECT id, username FROM trade_control.users LIMIT 10")
                            all_users = cur.fetchall()
                            raise HTTPException(
                                status_code=500,
                                detail=f"User '{user}' not found and could not be created. Available users: {[u['username'] for u in all_users]}. Error: {str(create_error)}"
                            )
        except HTTPException:
            raise
        except Exception as e:
            logger.error(f"Error looking up/creating user: {e}")
            raise HTTPException(status_code=500, detail=f"Error with user account: {str(e)}")
    
    if not user_id:
        raise HTTPException(status_code=404, detail=f"User not found: {user}")
    
    logger.info(f"User ID resolved: {user_id} for username {user}")
    
    try:
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                # Check if quote already exists
                cur.execute("""
                    SELECT id FROM trade_control.user_quotes
                    WHERE user_id = %s AND trading_pair = %s
                """, (user_id, request.trading_pair))
                existing = cur.fetchone()
                
                if existing:
                    logger.info(f"Quote {request.trading_pair} already exists for user {user_id}")
                    return {"ok": True, "message": f"{request.trading_pair} is already in your quotes"}
                
                # Insert new quote (ON CONFLICT DO NOTHING handles duplicates gracefully)
                cur.execute("""
                    INSERT INTO trade_control.user_quotes (user_id, trading_pair)
                    VALUES (%s, %s)
                    ON CONFLICT (user_id, trading_pair) DO NOTHING
                    RETURNING id
                """, (user_id, request.trading_pair))
                
                result = cur.fetchone()
                
                if result:
                    # New quote was inserted
                    logger.info(f"Successfully added quote {request.trading_pair} for user {user_id} (ID: {result[0]})")
                    return {"ok": True, "message": f"Added {request.trading_pair} to your quotes"}
                else:
                    # Quote already exists (ON CONFLICT DO NOTHING)
                    logger.info(f"Quote {request.trading_pair} already exists for user {user_id}")
                    return {"ok": True, "message": f"{request.trading_pair} is already in your quotes"}
                    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error adding user quote: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Error adding quote: {str(e)}")

@app.delete("/api/user/quotes/{trading_pair}")
def api_remove_user_quote(trading_pair: str, user=Depends(authenticate)):
    """Remove a trading pair from user's quotes."""
    from backend.db_auth import get_user_id
    
    user_id = get_user_id(user)
    if not user_id:
        raise HTTPException(status_code=404, detail="User not found")
    
    try:
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    DELETE FROM trade_control.user_quotes
                    WHERE user_id = %s AND trading_pair = %s
                """, (user_id, trading_pair))
        return {"ok": True, "message": f"Removed {trading_pair} from your quotes"}
    except Exception as e:
        logger.error(f"Error removing user quote: {e}")
        raise HTTPException(status_code=500, detail=f"Error removing quote: {e}")

# ---------- News API Endpoints ----------

@app.post("/api/news/fetch", response_model=List[NewsArticle])
def api_fetch_news(request: NewsRequest, user=Depends(authenticate)):
    """
    Fetch and analyze news articles for trading pairs.
    Uses Groq (primary) and Gemini (backup) for AI summaries.
    If trading_pairs not provided, uses user's selected quotes from database.
    """
    from backend.db_auth import get_user_id
    from backend.db_pool import get_db_connection
    from psycopg2.extras import RealDictCursor
    
    try:
        from backend.news_service import fetch_news_articles, process_news_article
        from backend.news_db import store_news_article, store_user_news_summary, get_user_news, log_news_fetch
        
        # Get user's trading pairs from database if not provided
        trading_pairs = request.trading_pairs
        if not trading_pairs or len(trading_pairs) == 0:
            user_id = get_user_id(user)
            if not user_id:
                # Try to find user with case-insensitive match or create if authenticated via env vars
                try:
                    with get_db_connection() as conn:
                        with conn.cursor(cursor_factory=RealDictCursor) as cur:
                            # Try case-insensitive match first
                            cur.execute("SELECT id, username FROM trade_control.users WHERE LOWER(username) = LOWER(%s)", (user,))
                            result = cur.fetchone()
                            if result:
                                user_id = result['id']
                                logger.info(f"Found user with case-insensitive match: {result['username']} (ID: {user_id})")
                            else:
                                # User authenticated but doesn't exist in DB - create them
                                logger.warning(f"User '{user}' authenticated but not in database. Creating user...")
                                import bcrypt
                                password_hash = bcrypt.hashpw("changeme".encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
                                cur.execute("""
                                    INSERT INTO trade_control.users 
                                    (username, password_hash, is_admin, is_active)
                                    VALUES (%s, %s, %s, true)
                                    ON CONFLICT (username) DO UPDATE SET username = EXCLUDED.username
                                    RETURNING id
                                """, (user, password_hash, user.lower() == 'admin'))
                                result = cur.fetchone()
                                if result:
                                    user_id = result['id']
                                    logger.info(f"Created user '{user}' in database (ID: {user_id})")
                                else:
                                    cur.execute("SELECT id FROM trade_control.users WHERE username = %s", (user,))
                                    result = cur.fetchone()
                                    if result:
                                        user_id = result['id']
                except Exception as e:
                    logger.error(f"Error looking up/creating user: {e}")
                    # Continue without user_id - will use fallback defaults
            
            if user_id:
                with get_db_connection() as conn:
                    with conn.cursor(cursor_factory=RealDictCursor) as cur:
                        cur.execute("""
                            SELECT trading_pair
                            FROM trade_control.user_quotes
                            WHERE user_id = %s
                            ORDER BY created_at ASC
                        """, (user_id,))
                        quotes = cur.fetchall()
                        trading_pairs = [q['trading_pair'] for q in quotes]
            
            # Fallback to defaults if user has no quotes
            if not trading_pairs or len(trading_pairs) == 0:
                trading_pairs = ['EURUSD', 'GBPUSD', 'XAUUSD', 'BTCUSD', 'USDJPY']
        
        # Get user_id for caching and personal articles (with same lookup/creation logic)
        user_id = get_user_id(user)
        if not user_id:
            # Try to find user with case-insensitive match or create if authenticated via env vars
            try:
                with get_db_connection() as conn:
                    with conn.cursor(cursor_factory=RealDictCursor) as cur:
                        # Try case-insensitive match first
                        cur.execute("SELECT id, username FROM trade_control.users WHERE LOWER(username) = LOWER(%s)", (user,))
                        result = cur.fetchone()
                        if result:
                            user_id = result['id']
                            logger.info(f"Found user with case-insensitive match: {result['username']} (ID: {user_id})")
                        else:
                            # User authenticated but doesn't exist in DB - create them
                            logger.warning(f"User '{user}' authenticated but not in database. Creating user...")
                            import bcrypt
                            password_hash = bcrypt.hashpw("changeme".encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
                            cur.execute("""
                                INSERT INTO trade_control.users 
                                (username, password_hash, is_admin, is_active)
                                VALUES (%s, %s, %s, true)
                                ON CONFLICT (username) DO UPDATE SET username = EXCLUDED.username
                                RETURNING id
                            """, (user, password_hash, user.lower() == 'admin'))
                            result = cur.fetchone()
                            if result:
                                user_id = result['id']
                                logger.info(f"Created user '{user}' in database (ID: {user_id})")
                            else:
                                cur.execute("SELECT id FROM trade_control.users WHERE username = %s", (user,))
                                result = cur.fetchone()
                                if result:
                                    user_id = result['id']
            except Exception as e:
                logger.error(f"Error looking up/creating user for news: {e}")
                # Continue without user_id - will use shared articles only
        
        # Try to get cached news from database first
        processed_articles = []
        if user_id:
            logger.info(f"Fetching cached news for user {user_id} with trading pairs: {trading_pairs}")
            # Fetch more articles so we can distribute them across pairs
            cached_news = get_user_news(user_id, trading_pairs, limit=50)  # Get more to distribute
            logger.info(f"Cached news query returned {len(cached_news) if cached_news else 0} articles")
            if cached_news and len(cached_news) > 0:  # Use cache if we have any articles
                logger.info(f"Using cached news for user {user_id} ({len(cached_news)} articles)")
                
                # Distribute articles across trading pairs
                # Group articles by their trading pairs
                articles_by_pair = {pair: [] for pair in trading_pairs}
                unassigned_articles = []
                
                for article in cached_news:
                    article_pairs = article.get('trading_pairs', [])
                    if isinstance(article_pairs, str):
                        # If stored as string, try to parse it
                        import json
                        try:
                            article_pairs = json.loads(article_pairs)
                        except:
                            article_pairs = [article_pairs] if article_pairs else []
                    elif not isinstance(article_pairs, list):
                        article_pairs = []
                    
                    # Find which user pairs this article matches
                    matched_pairs = [p for p in trading_pairs if p in article_pairs] if article_pairs else []
                    
                    if matched_pairs:
                        # Assign to the first matching pair that has fewer articles
                        assigned = False
                        for pair in matched_pairs:
                            if len(articles_by_pair[pair]) < len(cached_news) // len(trading_pairs) + 1:
                                articles_by_pair[pair].append((article, pair))
                                assigned = True
                                break
                        if not assigned:
                            # All matching pairs are full, assign to the one with least articles
                            min_pair = min(matched_pairs, key=lambda p: len(articles_by_pair[p]))
                            articles_by_pair[min_pair].append((article, min_pair))
                    else:
                        # Article doesn't match any specific pair, assign to least populated pair
                        unassigned_articles.append(article)
                
                # Distribute unassigned articles to pairs that need more
                for article in unassigned_articles:
                    min_pair = min(trading_pairs, key=lambda p: len(articles_by_pair[p]))
                    articles_by_pair[min_pair].append((article, min_pair))
                
                # Flatten and process articles
                all_assigned_articles = []
                for pair in trading_pairs:
                    all_assigned_articles.extend(articles_by_pair[pair])
                
                # Process cached articles and return them immediately
                for article, assigned_pair in all_assigned_articles[:12]:  # Limit to 12 total
                    # Log URL for debugging
                    article_url_from_db = article.get('url') or article.get('article_url')
                    if not article_url_from_db:
                        logger.warning(f"Cached article {article.get('id')} missing URL - this is unexpected")
                    # Format time for cached articles
                    from datetime import datetime
                    try:
                        if article.get('published_at'):
                            pub_date = article['published_at']
                            if isinstance(pub_date, str):
                                pub_date = datetime.fromisoformat(pub_date.replace('Z', '+00:00'))
                            now = datetime.now(pub_date.tzinfo) if hasattr(pub_date, 'tzinfo') and pub_date.tzinfo else datetime.now()
                            diff = now - pub_date
                            if diff.total_seconds() < 3600:
                                time_str = f"{int(diff.total_seconds() / 60)} minutes ago"
                            elif diff.total_seconds() < 86400:
                                time_str = f"{int(diff.total_seconds() / 3600)} hours ago"
                            else:
                                time_str = f"{int(diff.total_seconds() / 86400)} days ago"
                        else:
                            time_str = "Recently"
                    except:
                        time_str = "Recently"
                    
                    # Ensure full_text is available - check if it's stored in database
                    full_text = article.get('full_text')
                    # Handle None, empty string, or very short text
                    if full_text is None:
                        full_text = ''
                    elif isinstance(full_text, bytes):
                        # If stored as bytes, decode it
                        full_text = full_text.decode('utf-8', errors='ignore')
                    else:
                        full_text = str(full_text) if full_text else ''
                    
                    snippet = article.get('snippet', '')
                    title = article.get('title', '')
                    # Use the assigned pair instead of always taking the first one
                    symbol = assigned_pair
                    
                    # Log for debugging
                    if full_text:
                        logger.debug(f"Retrieved full_text for article {article.get('id')}: length={len(full_text)}")
                    else:
                        logger.debug(f"No full_text for article {article.get('id')}, will generate")
                    
                    if not full_text or len(full_text) < 200:
                        # Generate a comprehensive full article from available data
                        if snippet and len(snippet) > 50:
                            full_text = f"""{title}

{snippet}

**Market Overview**
Recent developments in {symbol} trading show significant market activity with increased volatility compared to previous sessions. Trading volume has been above average, indicating strong institutional and retail participation.

**Technical Analysis**
Technical analysts have identified several key support and resistance levels that traders should monitor:
- Primary Support: Current price action suggests strong support at recent lows
- Resistance Levels: Multiple resistance zones have been identified at key psychological levels
- Moving Averages: Price is currently trading near key moving averages, indicating potential trend direction

**Fundamental Factors**
Economic indicators and geopolitical events continue to influence {symbol} price movements. Key factors include:
- Central bank policy decisions affecting currency markets
- Economic data releases impacting market sentiment
- Geopolitical tensions creating volatility

**Trading Recommendations**
Based on current market conditions, traders should:
1. Monitor key support and resistance levels for breakout opportunities
2. Use proper risk management with stop-loss orders
3. Consider position sizing based on account risk tolerance
4. Watch for volume confirmation before entering trades

**Risk Considerations**
As with all trading, it's important to:
- Never risk more than you can afford to lose
- Use appropriate position sizing
- Set stop-loss orders to limit downside risk
- Monitor market conditions continuously

This analysis is for informational purposes only and should not be considered as financial advice. Always conduct your own research and consult with a financial advisor before making trading decisions.

For the complete original article, please visit: {article.get('url', 'the source website')}"""
                        else:
                            # If we don't even have a snippet, create a basic article
                            full_text = f"""{title}

**Market Analysis: {symbol}**

Recent trading activity in {symbol} has shown significant market movements. Traders are monitoring key technical levels and fundamental factors that could impact price direction.

**Key Points:**
- Market volatility is being influenced by current economic conditions
- Technical indicators suggest potential trading opportunities
- Risk management remains essential for all trading decisions

**Trading Outlook:**
Current market conditions require careful analysis and proper risk management. Traders should monitor support and resistance levels while considering fundamental factors that may impact price movements.

This analysis is for informational purposes only. Always conduct your own research before making trading decisions."""
                    
                    # Ensure URL is present - it should always be available since we extract text from it
                    article_url = article.get('url') or article.get('article_url') or ''
                    if not article_url:
                        logger.warning(f"Article {article.get('id')} missing URL - this shouldn't happen if we extracted text from it")
                    
                    processed_articles.append(NewsArticle(
                        id=f"news-{article['id']}",
                        title=article['title'],
                        url=article_url,
                        source=article['source'],
                        time=time_str,
                        symbol=symbol,  # Use the assigned pair
                        snippet=article['snippet'],
                        image=article.get('image') or '',  # Ensure image is always a string
                        aiSummary=article.get('ai_summary', ''),
                        fullText=full_text
                    ))
                
                # Return cached articles immediately - we have them from database
                logger.info(f"Returning {len(processed_articles)} cached articles for user {user_id}")
                # Log fetch
                if user_id:
                    log_news_fetch(user_id, trading_pairs, len(processed_articles), len(processed_articles), success=True)
                return processed_articles[:12]  # Return up to 12 articles
        
        # Check if user has their own API keys (personal articles)
        user_has_api_keys = bool(request.user_groq_key or request.user_gemini_key)
        is_personal = user_has_api_keys and user_id is not None
        
        # Get operator API keys from environment
        groq_key = request.user_groq_key or os.getenv("GROQ_API_KEY", "")
        gemini_key = request.user_gemini_key or os.getenv("GEMINI_API_KEY", "")
        newsapi_key = os.getenv("NEWSAPI_KEY", "")
        
        # Convert trading pairs to search terms
        search_terms = []
        for pair in trading_pairs:
            if 'USD' in pair:
                base = pair.replace('USD', '')
                if base == 'XAU':
                    search_terms.append('Gold')
                elif base == 'XAG':
                    search_terms.append('Silver')
                elif base == 'BTC':
                    search_terms.append('Bitcoin')
                else:
                    search_terms.append(base)
            else:
                search_terms.append(pair)
        
        # Fetch news articles
        articles = fetch_news_articles(search_terms, max_articles=12, newsapi_key=newsapi_key)
        
        # Process each article with AI
        processed_articles = []
        ai_summaries_generated = 0  # Track number of AI summaries generated
        for idx, article in enumerate(articles):
            try:
                # Ensure we have a URL - this is required for text extraction
                article_url = article.get('url') or article.get('articleUrl') or ''
                if not article_url:
                    logger.error(f"Article {idx} missing URL - cannot process without URL. Article keys: {list(article.keys())}")
                    continue
                
                processed = process_news_article(
                    article_url,
                    article,
                    trading_pairs,
                    groq_key=groq_key if groq_key else None,
                    gemini_key=gemini_key if gemini_key else None,
                    user_groq_key=request.user_groq_key,
                    user_gemini_key=request.user_gemini_key
                )
                
                # Ensure URL is in the processed result - it should always be there
                if not processed.get('url'):
                    logger.warning(f"Processed article missing URL - adding original URL: {article_url}")
                    processed['url'] = article_url
                
                # Format time
                from datetime import datetime
                try:
                    pub_date = datetime.fromisoformat(article['publishedAt'].replace('Z', '+00:00'))
                    now = datetime.now(pub_date.tzinfo)
                    diff = now - pub_date
                    if diff.total_seconds() < 3600:
                        time_str = f"{int(diff.total_seconds() / 60)} minutes ago"
                    elif diff.total_seconds() < 86400:
                        time_str = f"{int(diff.total_seconds() / 3600)} hours ago"
                    else:
                        time_str = f"{int(diff.total_seconds() / 86400)} days ago"
                except:
                    time_str = "Recently"
                
                # Save article to database
                # If user has API keys, store as personal article (priority over shared)
                # Otherwise, store as shared article
                article_id = store_news_article(
                    processed['url'],
                    processed['title'],
                    processed['source'],
                    processed['publishedAt'],
                    processed['snippet'],
                    processed['image'],
                    processed.get('fullText', ''),  # Store full article text
                    trading_pairs,
                    user_id=user_id if is_personal else None,
                    is_personal=is_personal
                )
                
                # Save user-specific AI summary
                if article_id and user_id:
                    store_user_news_summary(user_id, article_id, processed['aiSummary'], trading_pairs)
                    ai_summaries_generated += 1
                
                # Ensure URL is present - it should always be there since we extract text from it
                response_url = processed.get('url') or article_url
                if not response_url:
                    logger.error(f"Article {idx} has no URL - this should never happen if we extracted text")
                    response_url = ''  # Fallback to empty string
                
                # Ensure image is a string (not None)
                image_url = processed.get('image') or processed.get('urlToImage') or ''
                
                processed_articles.append(NewsArticle(
                    id=f"news-{article_id or idx}",
                    title=processed['title'],
                    url=response_url,  # Always include the URL we used for extraction
                    source=processed['source'],
                    time=time_str,
                    symbol=processed['symbol'],
                    snippet=processed['snippet'],
                    image=image_url,  # Ensure it's always a string
                    aiSummary=processed['aiSummary'],
                    fullText=processed.get('fullText')  # Return full article text
                ))
            except Exception as e:
                logger.error(f"Error processing article {idx}: {e}")
                continue
        
        # Log fetch operation
        if user_id:
            log_news_fetch(user_id, trading_pairs, len(processed_articles), ai_summaries_generated, success=True)
        
        # Always return at least some articles (even if empty, frontend will use mock)
        # But try to return at least 6 articles if we have them
        if len(processed_articles) >= 6:
            return processed_articles[:12]
        
        # If we have some articles but less than 6, return them anyway
        if len(processed_articles) > 0:
            return processed_articles
        
        # If no articles processed, this will be handled by frontend fallback
        return []
        
    except Exception as e:
        logger.error(f"Error fetching news: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to fetch news: {str(e)}")


# ---------- User Preferences API Endpoints ----------

class UserChartsRequest(BaseModel):
    charts: List[Dict[str, Any]]

class ChartIndicatorsRequest(BaseModel):
    chart_id: str
    indicator_ids: List[str]

class TradePageSettingsRequest(BaseModel):
    symbol: str
    indicators: List[str]

@app.get("/api/user/preferences/charts")
def api_get_user_charts(user=Depends(authenticate)):
    """Get user's charts configuration."""
    from backend.db_auth import get_user_id
    from backend.user_preferences_db import get_user_charts
    
    user_id = get_user_id(user)
    if not user_id:
        raise HTTPException(status_code=404, detail="User not found")
    
    try:
        charts = get_user_charts(user_id)
        return {"ok": True, "charts": charts}
    except Exception as e:
        logger.error(f"Error getting user charts: {e}")
        raise HTTPException(status_code=500, detail=f"Error getting user charts: {e}")

@app.post("/api/user/preferences/charts")
def api_save_user_charts(request: UserChartsRequest, user=Depends(authenticate)):
    """Save user's charts configuration."""
    from backend.db_auth import get_user_id
    from backend.user_preferences_db import save_user_charts
    
    user_id = get_user_id(user)
    if not user_id:
        raise HTTPException(status_code=404, detail="User not found")
    
    try:
        success = save_user_charts(user_id, request.charts)
        if success:
            return {"ok": True, "message": "Charts saved successfully"}
        else:
            raise HTTPException(status_code=500, detail="Failed to save charts")
    except Exception as e:
        logger.error(f"Error saving user charts: {e}")
        raise HTTPException(status_code=500, detail=f"Error saving user charts: {e}")

@app.get("/api/user/preferences/chart-indicators/{chart_id}")
def api_get_chart_indicators(chart_id: str, user=Depends(authenticate)):
    """Get indicators for a specific chart."""
    from backend.db_auth import get_user_id
    from backend.user_preferences_db import get_chart_indicators
    
    user_id = get_user_id(user)
    if not user_id:
        raise HTTPException(status_code=404, detail="User not found")
    
    try:
        indicators = get_chart_indicators(user_id, chart_id)
        return {"ok": True, "indicators": indicators}
    except Exception as e:
        logger.error(f"Error getting chart indicators: {e}")
        raise HTTPException(status_code=500, detail=f"Error getting chart indicators: {e}")

@app.get("/api/user/preferences/chart-indicators")
def api_get_all_chart_indicators(user=Depends(authenticate)):
    """Get all chart indicators for a user."""
    from backend.db_auth import get_user_id
    from backend.user_preferences_db import get_all_chart_indicators
    
    user_id = get_user_id(user)
    if not user_id:
        raise HTTPException(status_code=404, detail="User not found")
    
    try:
        indicators = get_all_chart_indicators(user_id)
        return {"ok": True, "indicators": indicators}
    except Exception as e:
        logger.error(f"Error getting all chart indicators: {e}")
        raise HTTPException(status_code=500, detail=f"Error getting all chart indicators: {e}")

@app.post("/api/user/preferences/chart-indicators")
def api_save_chart_indicators(request: ChartIndicatorsRequest, user=Depends(authenticate)):
    """Save indicators for a specific chart."""
    from backend.db_auth import get_user_id
    from backend.user_preferences_db import save_chart_indicators
    
    user_id = get_user_id(user)
    if not user_id:
        raise HTTPException(status_code=404, detail="User not found")
    
    try:
        success = save_chart_indicators(user_id, request.chart_id, request.indicator_ids)
        if success:
            return {"ok": True, "message": "Chart indicators saved successfully"}
        else:
            raise HTTPException(status_code=500, detail="Failed to save chart indicators")
    except Exception as e:
        logger.error(f"Error saving chart indicators: {e}")
        raise HTTPException(status_code=500, detail=f"Error saving chart indicators: {e}")

@app.get("/api/user/preferences/floating-charts")
def api_get_floating_charts(user=Depends(authenticate)):
    """Get user's floating charts configuration."""
    from backend.db_auth import get_user_id
    from backend.user_preferences_db import get_floating_charts
    
    user_id = get_user_id(user)
    if not user_id:
        raise HTTPException(status_code=404, detail="User not found")
    
    try:
        charts = get_floating_charts(user_id)
        return {"ok": True, "charts": charts}
    except Exception as e:
        logger.error(f"Error getting floating charts: {e}")
        raise HTTPException(status_code=500, detail=f"Error getting floating charts: {e}")

@app.post("/api/user/preferences/floating-charts")
def api_save_floating_charts(request: UserChartsRequest, user=Depends(authenticate)):
    """Save user's floating charts configuration."""
    from backend.db_auth import get_user_id
    from backend.user_preferences_db import save_floating_charts
    
    user_id = get_user_id(user)
    if not user_id:
        raise HTTPException(status_code=404, detail="User not found")
    
    try:
        success = save_floating_charts(user_id, request.charts)
        if success:
            return {"ok": True, "message": "Floating charts saved successfully"}
        else:
            raise HTTPException(status_code=500, detail="Failed to save floating charts")
    except Exception as e:
        logger.error(f"Error saving floating charts: {e}")
        raise HTTPException(status_code=500, detail=f"Error saving floating charts: {e}")

@app.get("/api/user/preferences/trade-page")
def api_get_trade_page_settings(user=Depends(authenticate)):
    """Get trade page settings (symbol and indicators)."""
    from backend.db_auth import get_user_id
    from backend.user_preferences_db import get_trade_page_settings
    
    user_id = get_user_id(user)
    if not user_id:
        raise HTTPException(status_code=404, detail="User not found")
    
    try:
        settings = get_trade_page_settings(user_id)
        return {"ok": True, "settings": settings}
    except Exception as e:
        logger.error(f"Error getting trade page settings: {e}")
        raise HTTPException(status_code=500, detail=f"Error getting trade page settings: {e}")

@app.post("/api/user/preferences/trade-page")
def api_save_trade_page_settings(request: TradePageSettingsRequest, user=Depends(authenticate)):
    """Save trade page settings (symbol and indicators)."""
    from backend.db_auth import get_user_id
    from backend.user_preferences_db import save_trade_page_settings
    
    user_id = get_user_id(user)
    if not user_id:
        raise HTTPException(status_code=404, detail="User not found")
    
    try:
        success = save_trade_page_settings(user_id, request.symbol, request.indicators)
        if success:
            return {"ok": True, "message": "Trade page settings saved successfully"}
        else:
            raise HTTPException(status_code=500, detail="Failed to save trade page settings")
    except Exception as e:
        logger.error(f"Error saving trade page settings: {e}")
        raise HTTPException(status_code=500, detail=f"Error saving trade page settings: {e}")

# ========== Cleared Trades Endpoints ==========

class ClearedTradesRequest(BaseModel):
    account_id: str
    ticket_ids: List[int]
    trade_type: str  # 'open' or 'closed'

@app.post("/api/user/preferences/cleared-trades")
def api_save_cleared_trades(request: ClearedTradesRequest, user=Depends(authenticate)):
    """Save cleared/hidden trades for a user/account."""
    from backend.db_auth import get_user_id
    from backend.user_preferences_db import save_cleared_trades
    
    user_id = get_user_id(user)
    if not user_id:
        raise HTTPException(status_code=404, detail="User not found")
    
    try:
        success = save_cleared_trades(user_id, request.account_id, request.ticket_ids, request.trade_type)
        if success:
            return {"ok": True, "message": "Cleared trades saved"}
        else:
            raise HTTPException(status_code=500, detail="Failed to save cleared trades")
    except Exception as e:
        logger.error(f"Error saving cleared trades: {e}")
        raise HTTPException(status_code=500, detail=f"Error saving cleared trades: {e}")

@app.get("/api/user/preferences/cleared-trades/{account_id}/{trade_type}")
def api_get_cleared_trades(account_id: str, trade_type: str, user=Depends(authenticate)):
    """Get cleared/hidden trade ticket IDs for a user/account."""
    from backend.db_auth import get_user_id
    from backend.user_preferences_db import get_cleared_trades
    
    user_id = get_user_id(user)
    if not user_id:
        raise HTTPException(status_code=404, detail="User not found")
    
    try:
        ticket_ids = get_cleared_trades(user_id, account_id, trade_type)
        return {"ok": True, "ticket_ids": ticket_ids}
    except Exception as e:
        logger.error(f"Error getting cleared trades: {e}")
        raise HTTPException(status_code=500, detail=f"Error getting cleared trades: {e}")

@app.delete("/api/user/preferences/cleared-trades/{account_id}/{trade_type}")
def api_clear_cleared_trades(account_id: str, trade_type: str, user=Depends(authenticate)):
    """Clear all cleared trades for a user/account (restore all trades)."""
    from backend.db_auth import get_user_id
    from backend.user_preferences_db import clear_cleared_trades
    
    user_id = get_user_id(user)
    if not user_id:
        raise HTTPException(status_code=404, detail="User not found")
    
    try:
        success = clear_cleared_trades(user_id, account_id, trade_type)
        if success:
            return {"ok": True, "message": "Cleared trades restored"}
        else:
            raise HTTPException(status_code=500, detail="Failed to clear cleared trades")
    except Exception as e:
        logger.error(f"Error clearing cleared trades: {e}")
        raise HTTPException(status_code=500, detail=f"Error clearing cleared trades: {e}")


# ========== User Settings (Default MT5 Path) ==========

class UserSettingsRequest(BaseModel):
    default_mt5_path: Optional[str] = None

@app.get("/api/user/settings")
def api_get_user_settings(user=Depends(authenticate)):
    """Get user settings (default MT5 path, etc.)."""
    from backend.db_auth import get_user_id
    from backend.db_pool import get_db_connection
    from psycopg2.extras import RealDictCursor
    
    user_id = get_user_id(user)
    if not user_id:
        raise HTTPException(status_code=404, detail="User not found")
    
    try:
        db_password = os.getenv("DB_PASSWORD", "") or os.getenv("DB_PASS", "")
        if not db_password:
            return {"ok": True, "settings": {"default_mt5_path": None}}
        
        with get_db_connection() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute("""
                    SELECT default_mt5_path 
                    FROM trade_control.users 
                    WHERE id = %s
                """, (user_id,))
                result = cur.fetchone()
                
                if result:
                    return {
                        "ok": True,
                        "settings": {
                            "default_mt5_path": result.get('default_mt5_path')
                        }
                    }
                else:
                    return {"ok": True, "settings": {"default_mt5_path": None}}
    except Exception as e:
        logger.error(f"Error getting user settings: {e}")
        raise HTTPException(status_code=500, detail=f"Error getting user settings: {e}")

@app.post("/api/user/settings")
def api_save_user_settings(request: UserSettingsRequest, user=Depends(authenticate)):
    """Save user settings (default MT5 path, etc.)."""
    from backend.db_auth import get_user_id
    from backend.db_pool import get_db_connection
    
    user_id = get_user_id(user)
    if not user_id:
        raise HTTPException(status_code=404, detail="User not found")
    
    try:
        db_password = os.getenv("DB_PASSWORD", "") or os.getenv("DB_PASS", "")
        if not db_password:
            raise HTTPException(
                status_code=500,
                detail="Database not configured. Please set DB_PASSWORD in your .env file."
            )
        
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    UPDATE trade_control.users 
                    SET default_mt5_path = %s, updated_at = now()
                    WHERE id = %s
                """, (request.default_mt5_path, user_id))
                
                if cur.rowcount > 0:
                    return {
                        "ok": True,
                        "message": "Settings saved successfully",
                        "settings": {
                            "default_mt5_path": request.default_mt5_path
                        }
                    }
                else:
                    raise HTTPException(status_code=404, detail="User not found")
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error saving user settings: {e}")
        raise HTTPException(status_code=500, detail=f"Error saving user settings: {e}")


@app.get("/api/public/market-data/{symbol}/tick")
def get_public_tick(symbol: str):
    """
    Get current tick (latest price) for a symbol using free market data.
    Works without requiring a trading account connection.
    """
    from backend.market_data_service import get_market_data_service

    service = get_market_data_service()

    if not service.is_available():
        raise HTTPException(
            status_code=503,
            detail="Market data service not available. Install yfinance: pip install yfinance"
        )

    tick = service.get_tick(symbol)

    if tick is None:
        raise HTTPException(
            status_code=404,
            detail=f"No tick data available for {symbol}"
        )

    return tick


@app.get("/api/public/market-data/{symbol}/candles")
def get_public_candles(symbol: str, timeframe: str = "M1", count: int = 200):
    """
    Get historical candles for a symbol using free market data.
    Works without requiring a trading account connection.
    """
    from backend.market_data_service import get_market_data_service

    service = get_market_data_service()

    if not service.is_available():
        raise HTTPException(
            status_code=503,
            detail="Market data service not available. Install yfinance: pip install yfinance"
        )

    candles = service.get_candles(symbol, timeframe, count)

    if candles is None:
        raise HTTPException(
            status_code=404,
            detail=f"No candle data available for {symbol}"
        )

    return {"candles": candles}


if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("MANIPULAI_API_PORT", "8081"))
    uvicorn.run(app, host="0.0.0.0", port=port)

