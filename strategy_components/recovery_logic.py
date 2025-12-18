"""
Recovery Logic Component - Handles TS trades and ping-pong hedging.
Adapted to use BrokerAdapter instead of direct MT5.
"""
from typing import Optional, Dict, Any
from core.broker_adapter import BrokerAdapter
from strategy_components.base_component import StrategyComponent


class RecoveryLogicComponent(StrategyComponent):
    """Manages recovery trades (TS) and ping-pong hedging."""
    
    def __init__(self, broker: BrokerAdapter, symbol: str, config: dict, logger):
        super().__init__("RecoveryLogic", broker, symbol, config, logger)
        self.ts_enabled = True
        self.ping_pong_enabled = True
    
    def is_enabled(self) -> bool:
        return self.enabled
    
    def get_config_keys(self) -> list[str]:
        return [
            "InpTsMagic",
            "InpTsRiskPercent",
            "InpTsStopPips",
            "InpTsPreemptiveThreshold",
            "InpTsFailsafePercent",
            "InpPingPongEntryThreshold",
            "InpPingPongMaxLayers"
        ]
    
    def should_trigger_ts(self, ti_position, current_loss: float, expected_max_loss: float) -> bool:
        """Determine if a TS (recovery) trade should be triggered."""
        if not self.enabled or not self.ts_enabled:
            return False
        
        # Check preemptive threshold
        threshold_pct = self.config.get("InpTsPreemptiveThreshold", 0.65)
        threshold_pct = max(0.50, min(threshold_pct, 0.95))
        preemptive_threshold = threshold_pct * expected_max_loss
        
        # Check failsafe threshold
        failsafe_pct = self.config.get("InpTsFailsafePercent", 0.85)
        failsafe_pct = max(0.60, min(failsafe_pct, 0.98))
        failsafe_threshold = failsafe_pct * expected_max_loss
        
        # Trigger if either threshold is hit
        return current_loss >= preemptive_threshold or current_loss >= failsafe_threshold
    
    def should_trigger_ping_pong(self, positions, floating_pl: float) -> bool:
        """Determine if a ping-pong layer should be added."""
        if not self.enabled or not self.ping_pong_enabled:
            return False
        
        entry_threshold = self.config.get("InpPingPongEntryThreshold", -10.0)
        if floating_pl > entry_threshold:
            return False
        
        # Additional ping-pong logic would go here
        return True
    
    def set_ts_enabled(self, enabled: bool):
        """Enable/disable TS trades."""
        self.ts_enabled = enabled
        self.logger.info(f"TS trades {'ENABLED' if enabled else 'DISABLED'}")
    
    def set_ping_pong_enabled(self, enabled: bool):
        """Enable/disable ping-pong hedging."""
        self.ping_pong_enabled = enabled
        self.logger.info(f"Ping-pong hedging {'ENABLED' if enabled else 'DISABLED'}")
    
    def get_status(self) -> Dict[str, Any]:
        status = super().get_status()
        status.update({
            "ts_enabled": self.ts_enabled,
            "ping_pong_enabled": self.ping_pong_enabled
        })
        return status
