"""
Regime Calculator Component - Determines market regime (BULLISH/BEARISH/RANGING).
Adapted to use BrokerAdapter instead of direct MT5.
"""
from typing import Dict, Any
import pandas as pd
import numpy as np
from core.broker_adapter import BrokerAdapter
from strategy_components.base_component import StrategyComponent


def add_sma(df: pd.DataFrame, length: int, col: str):
    df[f"SMA_{length}"] = df[col].rolling(length).mean()
    return df


def add_adx(df: pd.DataFrame, length: int):
    """Append ADX_<len> column using Wilder's smoothing."""
    if not {"high", "low", "close"}.issubset(df.columns) or len(df) < length + 1:
        return df
    up = df["high"].diff()
    down = -df["low"].diff()
    plus_dm = np.where((up > down) & (up > 0), up, 0.0)
    minus_dm = np.where((down > up) & (down > 0), down, 0.0)

    tr_components = pd.concat(
        [
            df["high"] - df["low"],
            (df["high"] - df["close"].shift(1)).abs(),
            (df["low"] - df["close"].shift(1)).abs(),
        ],
        axis=1,
    )
    tr = tr_components.max(axis=1)

    atr = tr.ewm(alpha=1 / length, min_periods=length, adjust=False).mean()
    plus_di = 100 * pd.Series(plus_dm).ewm(alpha=1 / length, min_periods=length, adjust=False).mean() / atr
    minus_di = 100 * pd.Series(minus_dm).ewm(alpha=1 / length, min_periods=length, adjust=False).mean() / atr
    dx = (abs(plus_di - minus_di) / (plus_di + minus_di).replace(0, np.nan)) * 100
    adx = dx.ewm(alpha=1 / length, min_periods=length, adjust=False).mean()
    df[f"ADX_{length}"] = adx
    return df


class RegimeCalculator(StrategyComponent):
    """Calculates market regime based on MA crossovers and ADX."""
    
    def __init__(self, broker: BrokerAdapter, symbol: str, config: dict, logger):
        super().__init__("RegimeCalculator", broker, symbol, config, logger)
        self.current_regime = "NEUTRAL"
        self.previous_regime = "NEUTRAL"
        self.regime_confirmation_count = 0
    
    def is_enabled(self) -> bool:
        return self.enabled
    
    def get_config_keys(self) -> list[str]:
        return [
            "InpRegimeMAFastPeriod",
            "InpRegimeMASlowPeriod",
            "InpRegimeTimeframe",
            "InpADXPeriod",
            "InpADXTrendThreshold",
            "InpRegimeConfirmationTicks"
        ]
    
    def calculate_regime(self) -> str:
        """Determines the long-term trend bias (Regime)."""
        if not self.enabled:
            return "NEUTRAL"
        
        candles_needed = self.config["InpRegimeMASlowPeriod"] + self.config["InpADXPeriod"]
        
        # Get timeframe constant from broker adapter
        timeframe_str = self.config.get("InpRegimeTimeframe", "D1")
        if isinstance(timeframe_str, str):
            timeframe = self.broker.get_timeframe_constant(timeframe_str)
        else:
            timeframe = timeframe_str  # Assume it's already a constant
        
        rates = self.broker.get_rates(self.symbol, timeframe, candles_needed)
        if rates is None or len(rates) < candles_needed:
            self.logger.warning("Not enough data for regime calculation.")
            return "NEUTRAL"

        # Convert Candle objects to DataFrame
        df_data = {
            'time': [c.time for c in rates],
            'open': [c.open for c in rates],
            'high': [c.high for c in rates],
            'low': [c.low for c in rates],
            'close': [c.close for c in rates],
            'volume': [c.volume for c in rates],
            'spread': [c.spread for c in rates]
        }
        df = pd.DataFrame(df_data)

        add_adx(df, self.config["InpADXPeriod"])
        adx_value = df.iloc[-2][f'ADX_{self.config["InpADXPeriod"]}']

        if adx_value < self.config["InpADXTrendThreshold"]:
            return "RANGING"

        add_sma(df, self.config["InpRegimeMAFastPeriod"], "close")
        add_sma(df, self.config["InpRegimeMASlowPeriod"], "close")
        
        ma_fast = df.iloc[-2][f'SMA_{self.config["InpRegimeMAFastPeriod"]}'] 
        ma_slow = df.iloc[-2][f'SMA_{self.config["InpRegimeMASlowPeriod"]}']

        if ma_fast > ma_slow: 
            return "BULLISH"
        if ma_fast < ma_slow: 
            return "BEARISH"
        return "NEUTRAL"
    
    def update_regime(self):
        """Updates regime and handles confirmation logic."""
        self.current_regime = self.calculate_regime()
        
        if self.current_regime == self.previous_regime:
            self.regime_confirmation_count += 1
        else:
            self.regime_confirmation_count = 0
            self.previous_regime = self.current_regime
    
    def is_confirmed(self) -> bool:
        """Check if regime is confirmed (has been stable for required ticks)."""
        required_ticks = self.config.get("InpRegimeConfirmationTicks", 3)
        return self.regime_confirmation_count >= required_ticks
    
    def get_status(self) -> Dict[str, Any]:
        status = super().get_status()
        status.update({
            "current_regime": self.current_regime,
            "previous_regime": self.previous_regime,
            "confirmation_count": self.regime_confirmation_count,
            "is_confirmed": self.is_confirmed()
        })
        return status
