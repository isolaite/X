"""
Base class for all strategy components.
Each component can be enabled/disabled and configured independently.
Adapted to use BrokerAdapter instead of direct MT5.
"""
from abc import ABC, abstractmethod
from typing import Dict, Any, Optional
from core.broker_adapter import BrokerAdapter


class StrategyComponent(ABC):
    """Base class that all strategy components must inherit from."""
    
    def __init__(self, name: str, broker: BrokerAdapter, symbol: str, config: dict, logger):
        self.name = name
        self.broker = broker  # Changed from mt5_connection to broker
        self.symbol = symbol
        self.config = config
        self.logger = logger
        self.enabled = True
    
    @abstractmethod
    def is_enabled(self) -> bool:
        """Check if this component is enabled."""
        return self.enabled
    
    def set_enabled(self, enabled: bool):
        """Enable or disable this component."""
        self.enabled = enabled
        self.logger.info(f"Component '{self.name}' {'ENABLED' if enabled else 'DISABLED'}")
    
    @abstractmethod
    def get_config_keys(self) -> list[str]:
        """Return list of config keys this component uses."""
        return []
    
    def get_status(self) -> Dict[str, Any]:
        """Get current status of this component."""
        return {
            "name": self.name,
            "enabled": self.enabled
        }
