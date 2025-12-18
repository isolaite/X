"""
Volume Calculator Component - Handles all volume calculations.
Adapted to use BrokerAdapter instead of direct MT5.
"""
from typing import Optional, Dict, Any
from core.broker_adapter import BrokerAdapter
from strategy_components.base_component import StrategyComponent


class VolumeCalculatorComponent(StrategyComponent):
    """Manages volume calculations for different trade types."""
    
    def __init__(self, broker: BrokerAdapter, symbol: str, config: dict, logger):
        super().__init__("VolumeCalculator", broker, symbol, config, logger)
        # Default multiplier increased to 3.0x for faster loss recovery
        self.ts_volume_multiplier = config.get('ts_volume_multiplier', 2.0)
        self.risk_multiplier = 1.0
    
    def is_enabled(self) -> bool:
        return self.enabled
    
    def get_config_keys(self) -> list[str]:
        return [
            "ts_volume_multiplier",
            "ti_sl_step_percent"
        ]
    
    def calculate_ts_volume(self, ti_volume: float) -> float:
        """
        Calculates the volume for a TS trade based on the volume of the last TI trade.
        Uses configurable multiplier (default 1.5x) instead of fixed +0.05.
        """
        if not self.enabled:
            return ti_volume
        
        symbol_info = self.broker.get_symbol_info(self.symbol)
        if not symbol_info:
            self.logger.error("TS Volume calc: missing symbol info.")
            return 0.0
        
        min_lot = symbol_info.volume_min
        max_lot = symbol_info.volume_max
        vol_step = symbol_info.volume_step
        
        if ti_volume <= 0:
            self.logger.warning("TS Volume calc: TI volume is 0.0, fallback to min lot.")
            ts_volume = min_lot
        else:
            # Use multiplier (default 3.0x for aggressive recovery)
            multiplier = self.ts_volume_multiplier or 2.0
            ts_volume = ti_volume * multiplier
        
        # Clamp and round
        if ts_volume < min_lot:
            ts_volume = min_lot
        if ts_volume > max_lot:
            ts_volume = max_lot
        
        # Snap to broker step
        if vol_step > 0:
            ts_volume = round(ts_volume / vol_step) * vol_step
        
        return round(ts_volume, 2)
    
    def set_ts_multiplier(self, multiplier: float):
        """Set TS volume multiplier."""
        self.ts_volume_multiplier = multiplier
        self.logger.info(f"TS volume multiplier set to {multiplier}")
    
    def set_risk_multiplier(self, multiplier: float):
        """Set risk multiplier for aggressive mode."""
        self.risk_multiplier = multiplier
    
    def get_status(self) -> Dict[str, Any]:
        status = super().get_status()
        status.update({
            "ts_volume_multiplier": self.ts_volume_multiplier,
            "risk_multiplier": self.risk_multiplier
        })
        return status
