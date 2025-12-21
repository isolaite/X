"""
Account Connector - Separates broker connection logic from bot trading logic.
This allows users to connect accounts and trade manually without starting the bot.
"""
import logging
import threading
import time
from typing import Optional, Dict, Any, List
from abc import ABC, abstractmethod

from core.broker_adapter import BrokerAdapter
from core.mt5_adapter import MT5Adapter
from core.ctrader_adapter import CTraderAdapter
from backend.db_pool import get_db_connection


def load_oauth_tokens_from_db(account_id: str) -> Optional[Dict[str, Any]]:
    """
    Load OAuth tokens from database for an account.
    
    Args:
        account_id: The account ID to load tokens for
        
    Returns:
        Dictionary containing tokens or None if not found
    """
    try:
        from backend.db_pool import get_db_connection
        from psycopg2.extras import RealDictCursor
        
        with get_db_connection() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute("""
                    SELECT 
                        ctrader_access_token,
                        ctrader_refresh_token,
                        ctrader_token_expires_at,
                        ctrader_account_id,
                        ctrader_server
                    FROM trade_control.accounts 
                    WHERE id = %s
                """, (account_id,))
                row = cur.fetchone()
                
                if row and row['ctrader_access_token']:
                    return {
                        'access_token': row['ctrader_access_token'],
                        'refresh_token': row['ctrader_refresh_token'],
                        'token_expires_at': row['ctrader_token_expires_at'],
                        'ctrader_account_id': row['ctrader_account_id'] or account_id,  # Use OAuth account_id or fallback to database account_id
                        'server': row['ctrader_server'] or 'cTrader-Demo'  # Use OAuth server or default
                    }
                else:
                    return None
    except Exception as e:
        # Log error but don't fail - connector can work without OAuth tokens
        logger = logging.getLogger(__name__)
        logger.debug(f"Could not load OAuth tokens for account {account_id}: {e}")
        return None


class AccountConnector(ABC):
    """Base class for account connectors that handle broker connections."""
    
    def __init__(self, account_id: str, broker_type: str, credentials: Dict[str, Any]):
        self.account_id = account_id
        self.broker_type = broker_type
        self.credentials = credentials
        self.broker_adapter: Optional[BrokerAdapter] = None
        self.is_connected = False
        self.logger = logging.getLogger(f"AccountConnector-{account_id}")
        self._connection_lock = threading.Lock()
        
    @abstractmethod
    def connect(self) -> bool:
        """Connect to the broker. Must be implemented by subclasses."""
        pass
    
    def disconnect(self) -> bool:
        """Disconnect from the broker."""
        with self._connection_lock:
            if self.broker_adapter:
                try:
                    success = self.broker_adapter.disconnect()
                    self.is_connected = False
                    self.logger.info(f"Disconnected from broker for account {self.account_id}")
                    return success
                except Exception as e:
                    self.logger.error(f"Error disconnecting broker: {e}")
                    return False
            return True
    
    def get_broker(self) -> Optional[BrokerAdapter]:
        """Get the broker adapter if connected."""
        with self._connection_lock:
            return self.broker_adapter if self.is_connected else None
    
    def is_broker_connected(self) -> bool:
        """Check if broker is connected."""
        with self._connection_lock:
            return self.is_connected and self.broker_adapter and self.broker_adapter.is_connected()


class MT5Connector(AccountConnector):
    """MT5 account connector for manual trading."""
    
    def __init__(self, account_id: str, login: int, password: str, server: str, path: Optional[str] = None):
        credentials = {
            'login': login,
            'password': password,
            'server': server,
            'path': path
        }
        super().__init__(account_id, 'mt5', credentials)
    
    def connect(self) -> bool:
        """Connect to MT5 broker."""
        with self._connection_lock:
            try:
                self.logger.info(f"Connecting to MT5 account {self.account_id} on server {self.credentials['server']}")
                
                # Create MT5 adapter
                self.broker_adapter = MT5Adapter(
                    path=self.credentials.get('path'),
                    login=self.credentials['login'],
                    password=self.credentials['password'],
                    server=self.credentials['server'],
                    logger=self.logger
                )
                
                # Connect to MT5
                if self.broker_adapter.connect():
                    self.is_connected = True
                    self.logger.info(f"Successfully connected to MT5 account {self.account_id}")
                    return True
                else:
                    self.logger.error(f"Failed to connect to MT5 account {self.account_id}")
                    self.broker_adapter = None
                    return False
                    
            except Exception as e:
                self.logger.error(f"Error connecting to MT5 account {self.account_id}: {e}")
                self.broker_adapter = None
                self.is_connected = False
                return False


class CTraderConnector(AccountConnector):
    """cTrader account connector for manual trading (password-based authentication)."""
    
    def __init__(self, account_id: str, ctrader_account_id: str, password: str, server: str):
        credentials = {
            'ctrader_account_id': ctrader_account_id,
            'password': password,
            'server': server
        }
        super().__init__(account_id, 'ctrader', credentials)
    
    def connect(self) -> bool:
        """Connect to cTrader broker."""
        with self._connection_lock:
            try:
                self.logger.info(f"Connecting to cTrader account {self.account_id}")
                
                # Create cTrader adapter
                self.broker_adapter = CTraderAdapter(
                    account_id=self.credentials['ctrader_account_id'],
                    password=self.credentials['password'],
                    server=self.credentials['server'],
                    logger=self.logger
                )
                
                # Connect to cTrader
                if self.broker_adapter.connect():
                    self.is_connected = True
                    self.logger.info(f"Successfully connected to cTrader account {self.account_id}")
                    return True
                else:
                    self.logger.error(f"Failed to connect to cTrader account {self.account_id}")
                    self.broker_adapter = None
                    return False
                    
            except Exception as e:
                self.logger.error(f"Error connecting to cTrader account {self.account_id}: {e}")
                self.broker_adapter = None
                self.is_connected = False
                return False


class CTraderOAuthConnector(AccountConnector):
    """cTrader account connector for manual trading (OAuth-based authentication)."""
    
    def __init__(self, account_id: str, ctrader_account_id: Optional[str] = None, 
                 access_token: Optional[str] = None, refresh_token: Optional[str] = None, 
                 token_expires_at = None, server: Optional[str] = None, 
                 logger: Optional[logging.Logger] = None, **kwargs):
        
        # If no OAuth tokens provided, try loading from database
        if 'oauth_access_token' not in kwargs:
            tokens = load_oauth_tokens_from_db(account_id)
            if tokens:
                kwargs['oauth_access_token'] = tokens['access_token']
                kwargs['oauth_refresh_token'] = tokens['refresh_token']
        
        # Use provided tokens or fallback to database
        if not access_token and 'oauth_access_token' in kwargs:
            access_token = kwargs['oauth_access_token']
        if not refresh_token and 'oauth_refresh_token' in kwargs:
            refresh_token = kwargs['oauth_refresh_token']
        if not ctrader_account_id and 'ctrader_account_id' in kwargs:
            ctrader_account_id = kwargs['ctrader_account_id']
        if not server and 'server' in kwargs:
            server = kwargs['server']
            
        # Use provided logger or create default
        if logger is None:
            logger = logging.getLogger(f"CTraderOAuthConnector-{account_id}")
        
        credentials = {
            'ctrader_account_id': ctrader_account_id,
            'access_token': access_token,
            'refresh_token': refresh_token,
            'token_expires_at': token_expires_at,
            'server': server
        }
        super().__init__(account_id, 'ctrader_oauth', credentials)
        self.logger = logger
    
    def connect(self) -> bool:
        """Connect to cTrader broker using OAuth tokens."""
        with self._connection_lock:
            try:
                self.logger.info(f"Connecting to cTrader OAuth account {self.account_id}")
                
                # Create cTrader adapter with OAuth tokens passed to constructor
                self.broker_adapter = CTraderAdapter(
                    account_id=self.credentials['ctrader_account_id'],
                    password="",  # Not used for OAuth
                    server=self.credentials['server'],
                    logger=self.logger,
                    access_token=self.credentials['access_token'],
                    refresh_token=self.credentials['refresh_token'],
                    token_expires_at=self.credentials['token_expires_at']
                )
                
                # Connect to cTrader using OAuth tokens
                if self.broker_adapter.connect():
                    self.is_connected = True
                    self.logger.info(f"Successfully connected to cTrader OAuth account {self.account_id}")
                    return True
                else:
                    self.logger.error(f"Failed to connect to cTrader OAuth account {self.account_id}")
                    self.broker_adapter = None
                    return False
                    
            except Exception as e:
                self.logger.error(f"Error connecting to cTrader OAuth account {self.account_id}: {e}")
                self.broker_adapter = None
                self.is_connected = False
                return False


class AccountConnectorManager:
    """Manages multiple account connectors for manual trading."""
    
    def __init__(self):
        self.connectors: Dict[str, AccountConnector] = {}
        self.logger = logging.getLogger("AccountConnectorManager")
    
    def add_connector(self, connector: AccountConnector) -> bool:
        """Add a new account connector."""
        try:
            if connector.account_id in self.connectors:
                self.logger.warning(f"Connector for account {connector.account_id} already exists, disconnecting old one")
                self.disconnect_account(connector.account_id)
            
            self.connectors[connector.account_id] = connector
            self.logger.info(f"Added connector for account {connector.account_id}")
            return True
        except Exception as e:
            self.logger.error(f"Error adding connector for account {connector.account_id}: {e}")
            return False
    
    def connect_account(self, account_id: str) -> bool:
        """Connect to an account using existing connector."""
        connector = self.connectors.get(account_id)
        if not connector:
            self.logger.error(f"No connector found for account {account_id}")
            return False
        
        return connector.connect()
    
    def disconnect_account(self, account_id: str) -> bool:
        """Disconnect from an account."""
        connector = self.connectors.get(account_id)
        if not connector:
            self.logger.warning(f"No connector found for account {account_id}")
            return True
        
        success = connector.disconnect()
        if success:
            self.connectors.pop(account_id, None)
            self.logger.info(f"Disconnected and removed connector for account {account_id}")
        
        return success
    
    def get_broker_for_account(self, account_id: str) -> Optional[BrokerAdapter]:
        """Get broker adapter for an account."""
        connector = self.connectors.get(account_id)
        return connector.get_broker() if connector else None
    
    def is_account_connected(self, account_id: str) -> bool:
        """Check if an account is connected."""
        connector = self.connectors.get(account_id)
        return connector.is_broker_connected() if connector else False
    
    def get_connected_accounts(self) -> List[str]:
        """Get list of connected account IDs."""
        return [acc_id for acc_id, connector in self.connectors.items() 
                if connector.is_broker_connected()]
    
    def disconnect_all(self):
        """Disconnect all accounts."""
        account_ids = list(self.connectors.keys())
        for account_id in account_ids:
            self.disconnect_account(account_id)


# Global connector manager instance
connector_manager = AccountConnectorManager()