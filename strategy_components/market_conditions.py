"""
Market Conditions Component - Checks market safety and conditions.
Adapted to use BrokerAdapter instead of direct MT5.
"""
from typing import Tuple, Dict, Any
from datetime import datetime, timezone
import pandas as pd
from core.broker_adapter import BrokerAdapter
from strategy_components.base_component import StrategyComponent


class MarketConditionsComponent(StrategyComponent):
    """Checks market conditions and safety."""
    
    def __init__(self, broker: BrokerAdapter, symbol: str, config: dict, logger):
        super().__init__("MarketConditions", broker, symbol, config, logger)
        self.pip_size = 0.01
        self.market_is_open = True
    
    def is_enabled(self) -> bool:
        return self.enabled
    
    def get_config_keys(self) -> list[str]:
        return [
            "InpRangeRapidMovePips",
            "InpRangeRapidMoveMinutes"
        ]
    
    def set_pip_size(self, pip_size: float):
        """Set pip size for calculations."""
        self.pip_size = pip_size
    
    def is_market_safe(self) -> bool:
        """Checks if market conditions are safe for trading."""
        if not self.enabled:
            return True
        
        tick = self.broker.get_tick(self.symbol)
        if not tick:
            return False

        # Spread check
        spread_dollar_value = tick.ask - tick.bid
        if spread_dollar_value > 0.50:
            self.logger.warning(f"High spread detected: ${spread_dollar_value:.2f}")
            return False

        # Stale tick check
        # tick.time is int (Unix timestamp) or datetime
        if isinstance(tick.time, int):
            last_tick_time = datetime.fromtimestamp(tick.time, tz=timezone.utc)
        else:
            last_tick_time = tick.time if tick.time.tzinfo else tick.time.replace(tzinfo=timezone.utc)
        time_diff = (datetime.now(timezone.utc) - last_tick_time).total_seconds()
        if time_diff > 120:
            self.logger.warning(f"Market frozen: No ticks for {time_diff:.0f} seconds")
            return False

        return True
    
    def is_market_open(self) -> bool:
        """Checks if market is open."""
        if not self.enabled:
            return True
        
        now_utc = datetime.now(timezone.utc)
        weekday = now_utc.weekday()
        
        if weekday == 5:  # Saturday
            return False
        if weekday == 4 and (now_utc.hour > 21 or (now_utc.hour == 21 and now_utc.minute >= 58)):  # Friday
            return False
        if weekday == 6 and now_utc.hour < 22:  # Sunday
            return False
        
        return True
    
    def is_recent_volatility_low(self) -> bool:
        """Checks if recent volatility is low (for range trades)."""
        if not self.enabled:
            return True
        
        pips_threshold = self.config.get("InpRangeRapidMovePips", 10.0)
        minutes_to_check = self.config.get("InpRangeRapidMoveMinutes", 5)
        
        if pips_threshold <= 0 or minutes_to_check <= 0:
            return True
        
        timeframe = self.broker.get_timeframe_constant("M1")
        rates = self.broker.get_rates(self.symbol, timeframe, minutes_to_check)
        if rates is None or len(rates) < minutes_to_check:
            return False
        
        # Convert Candle objects to DataFrame
        df_data = {
            'high': [c.high for c in rates],
            'low': [c.low for c in rates]
        }
        df = pd.DataFrame(df_data)
        
        period_high = df['high'].max()
        period_low = df['low'].min()
        movement_pips = (period_high - period_low) / self.pip_size
        
        return movement_pips < pips_threshold
    
    def get_status(self) -> Dict[str, Any]:
        status = super().get_status()
        status.update({
            "market_is_open": self.is_market_open(),
            "market_is_safe": self.is_market_safe(),
            "pip_size": self.pip_size
        })
        return status
