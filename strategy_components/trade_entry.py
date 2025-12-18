"""
Trade Entry Component - Handles all trade entry logic (TI, breakout, range trades).
Adapted to use BrokerAdapter instead of direct MT5.
"""
from typing import Optional, Dict, Any
from core.broker_adapter import BrokerAdapter
from strategy_components.base_component import StrategyComponent


class TradeEntryComponent(StrategyComponent):
    """Manages trade entry logic for different trade types."""
    
    def __init__(self, broker: BrokerAdapter, symbol: str, config: dict, logger):
        super().__init__("TradeEntry", broker, symbol, config, logger)
        self.ti_enabled = True
        self.breakout_enabled = config.get("InpBreakoutEnabled", True)
        self.range_enabled = True
    
    def is_enabled(self) -> bool:
        return self.enabled
    
    def get_config_keys(self) -> list[str]:
        return [
            "InpTiMagic",
            "InpBreakoutMagic",
            "InpRangeMagic",
            "InpBreakoutEnabled",
            "InpBreakoutPipsThreshold",
            "InpBreakoutTimeframeMinutes"
        ]
    
    def should_enter_ti(self, context: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Determine if a TI (Trend Initiation) trade should be entered."""
        if not self.enabled or not self.ti_enabled:
            return None
        
        # This is a placeholder - actual logic would check signals, confluence, etc.
        # The main logic file will call this and provide the context
        return None
    
    def should_enter_breakout(self, context: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Determine if a breakout trade should be entered."""
        if not self.enabled or not self.breakout_enabled:
            return None
        
        # Placeholder - actual breakout detection logic
        return None
    
    def should_enter_range(self, context: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Determine if a range-bound trade should be entered."""
        if not self.enabled or not self.range_enabled:
            return None
        
        # Placeholder - actual range detection logic
        return None
    
    def set_ti_enabled(self, enabled: bool):
        """Enable/disable TI trades."""
        self.ti_enabled = enabled
        self.logger.info(f"TI trades {'ENABLED' if enabled else 'DISABLED'}")
    
    def set_breakout_enabled(self, enabled: bool):
        """Enable/disable breakout trades."""
        self.breakout_enabled = enabled
        self.logger.info(f"Breakout trades {'ENABLED' if enabled else 'DISABLED'}")
    
    def set_range_enabled(self, enabled: bool):
        """Enable/disable range trades."""
        self.range_enabled = enabled
        self.logger.info(f"Range trades {'ENABLED' if enabled else 'DISABLED'}")
    
    def get_status(self) -> Dict[str, Any]:
        status = super().get_status()
        status.update({
            "ti_enabled": self.ti_enabled,
            "breakout_enabled": self.breakout_enabled,
            "range_enabled": self.range_enabled
        })
        return status
