"""
Basket Manager Component - Handles basket profit targets and victory laps.
Adapted to use BrokerAdapter instead of direct MT5.
"""
from typing import Optional, Dict, Any
from datetime import datetime, timezone
from core.broker_adapter import BrokerAdapter
from strategy_components.base_component import StrategyComponent


class BasketManagerComponent(StrategyComponent):
    """Manages basket profit targets and victory lap trades."""
    
    def __init__(self, broker: BrokerAdapter, symbol: str, config: dict, logger):
        super().__init__("BasketManager", broker, symbol, config, logger)
        self.victory_lap_enabled = True
    
    def is_enabled(self) -> bool:
        return self.enabled
    
    def get_config_keys(self) -> list[str]:
        return [
            "InpPingPongTargetBase",
            "InpPingPongTargetMid",
            "InpPingPongTargetEmergency",
            "InpRangeExitEnabled",
            "InpRangeExitMinProfit"
        ]
    
    def get_basket_target(self, trade_count: int) -> float:
        """Returns dynamic basket target based on number of trades."""
        if not self.enabled:
            return 999999.0  # Never hit if disabled
        
        base = self.config.get("InpPingPongTargetBase", 5.0)
        mid = self.config.get("InpPingPongTargetMid", 3.0)
        emergency = self.config.get("InpPingPongTargetEmergency", 1.0)

        if trade_count <= 3:
            return base
        if trade_count <= 5:
            return min(base, mid)
        return min(base, mid, emergency)
    
    def should_close_basket(self, total_profit: float, trade_count: int) -> bool:
        """Determine if basket should be closed."""
        if not self.enabled:
            return False
        
        target = self.get_basket_target(trade_count)
        
        # Friday discount logic
        now = datetime.now(timezone.utc)
        is_friday_discount = (now.weekday() == 4 and now.hour >= 20)
        if is_friday_discount:
            target = min(target, 0.50)
        
        return total_profit >= target
    
    def should_place_victory_lap(self, winning_direction: str, rapid_movement_direction: str) -> bool:
        """Determine if a victory lap trade should be placed."""
        if not self.enabled or not self.victory_lap_enabled:
            return False
        
        # Only place if momentum confirms
        return rapid_movement_direction == winning_direction
    
    def set_victory_lap_enabled(self, enabled: bool):
        """Enable/disable victory lap trades."""
        self.victory_lap_enabled = enabled
        self.logger.info(f"Victory lap trades {'ENABLED' if enabled else 'DISABLED'}")
    
    def get_status(self) -> Dict[str, Any]:
        status = super().get_status()
        status.update({
            "victory_lap_enabled": self.victory_lap_enabled
        })
        return status
