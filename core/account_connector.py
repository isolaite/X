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
    """cTrader account connector for manual trading."""
    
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