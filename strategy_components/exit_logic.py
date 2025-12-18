"""
Exit Logic Component - Handles all trade exit conditions.
Adapted to use BrokerAdapter instead of direct MT5.
"""
from typing import Optional, Dict, Any
from core.broker_adapter import BrokerAdapter
from strategy_components.base_component import StrategyComponent


class ExitLogicComponent(StrategyComponent):
    """Manages all exit conditions for trades."""
    
    def __init__(self, broker: BrokerAdapter, symbol: str, config: dict, logger):
        super().__init__("ExitLogic", broker, symbol, config, logger)
        self.profit_exit_enabled = True
        self.loss_exit_enabled = True
        self.trend_exit_enabled = True
    
    def is_enabled(self) -> bool:
        return self.enabled
    
    def get_config_keys(self) -> list[str]:
        return [
            "InpTsProfitExitPercent",
            "InpTiProfitExitPercent",
            "InpGlobalProfitPercent",
            "InpMaxDailyLossPercent"
        ]
    
    def should_exit_profit(self, floating_pl: float, has_ts: bool, initial_balance: float) -> bool:
        """Check if profit exit conditions are met."""
        if not self.enabled or not self.profit_exit_enabled:
            return False
        
        if has_ts:
            ts_profit_exit = (self.config["InpTsProfitExitPercent"] / 100.0) * initial_balance
            if floating_pl >= ts_profit_exit:
                return True
        
        return False
    
    def should_exit_loss(self, daily_loss: float, max_daily_loss_threshold: float) -> bool:
        """Check if loss exit conditions are met."""
        if not self.enabled or not self.loss_exit_enabled:
            return False
        
        return daily_loss <= max_daily_loss_threshold
    
    def should_exit_trend(self, current_regime: str, position_type: int) -> bool:
        """Check if trend exit conditions are met."""
        if not self.enabled or not self.trend_exit_enabled:
            return False
        
        # Close losing trades in confirmed trend
        # position_type: 0 = BUY, 1 = SELL
        if current_regime == "BULLISH" and position_type == 1:  # SELL in bullish
            return True
        if current_regime == "BEARISH" and position_type == 0:  # BUY in bearish
            return True
        
        return False
    
    def set_profit_exit_enabled(self, enabled: bool):
        """Enable/disable profit exits."""
        self.profit_exit_enabled = enabled
    
    def set_loss_exit_enabled(self, enabled: bool):
        """Enable/disable loss exits."""
        self.loss_exit_enabled = enabled
    
    def set_trend_exit_enabled(self, enabled: bool):
        """Enable/disable trend exits."""
        self.trend_exit_enabled = enabled
    
    def get_status(self) -> Dict[str, Any]:
        status = super().get_status()
        status.update({
            "profit_exit_enabled": self.profit_exit_enabled,
            "loss_exit_enabled": self.loss_exit_enabled,
            "trend_exit_enabled": self.trend_exit_enabled
        })
        return status
