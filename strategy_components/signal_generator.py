"""
Signal Generator Component - Generates trading signals from AI, trends, and rapid movement.
Adapted to use BrokerAdapter instead of direct MT5.
"""
import os
import pandas as pd
import numpy as np
import joblib
from typing import Optional, Tuple, Dict, Any
from core.broker_adapter import BrokerAdapter
from strategy_components.base_component import StrategyComponent


def add_ema(df: pd.DataFrame, length: int, col: str):
    df[f"EMA_{length}"] = df[col].ewm(span=length, adjust=False).mean()
    return df


def add_sma(df: pd.DataFrame, length: int, col: str):
    df[f"SMA_{length}"] = df[col].rolling(length).mean()
    return df


def add_adx(df: pd.DataFrame, length: int):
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


def add_rsi(df: pd.DataFrame, length: int):
    if "close" not in df.columns or len(df) < length + 1:
        return df
    delta = df["close"].diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)
    avg_gain = gain.ewm(alpha=1 / length, min_periods=length, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1 / length, min_periods=length, adjust=False).mean()
    rs = avg_gain / avg_loss.replace(0, np.nan)
    rsi = 100 - (100 / (1 + rs))
    df[f"RSI_{length}"] = rsi
    return df


class SignalGenerator(StrategyComponent):
    """Generates trading signals from multiple sources."""
    
    def __init__(self, broker: BrokerAdapter, symbol: str, config: dict, logger):
        super().__init__("SignalGenerator", broker, symbol, config, logger)
        self.model = None
        self.encoder = None
        self.current_model_timestamp = None
        self.pip_size = 0.01
    
    def is_enabled(self) -> bool:
        return self.enabled
    
    def get_config_keys(self) -> list[str]:
        return [
            "InpFastEMAPeriod",
            "InpSlowEMAPeriod",
            "InpRsiPeriod",
            "InpADXPeriod",
            "InpRegimeTimeframe"
        ]
    
    def set_pip_size(self, pip_size: float):
        """Set pip size for calculations."""
        self.pip_size = pip_size
    
    def load_ai_model(self, model_path: str = 'bot_model.joblib') -> bool:
        """Load AI model from file."""
        try:
            if not os.path.exists(model_path):
                self.logger.warning(f"Model file '{model_path}' not found.")
                return False
            model_payload = joblib.load(model_path)
            self.model = model_payload['model']
            self.encoder = model_payload['encoder']
            self.logger.info("✓ Successfully loaded AI model.")
            return True
        except Exception as e:
            self.logger.warning(f"Could not load AI model: {e}")
            return False
    
    def calculate_trend(self, timeframe) -> str:
        """Gets EMA crossover trend for a given timeframe."""
        if not self.enabled:
            return "NEUTRAL"
        
        # Convert timeframe if it's a string
        if isinstance(timeframe, str):
            timeframe = self.broker.get_timeframe_constant(timeframe)
        
        candles = 2 
        count = self.config["InpSlowEMAPeriod"] + candles
        rates = self.broker.get_rates(self.symbol, timeframe, count)
        if rates is None or len(rates) < count:
            self.logger.warning(f"Not enough data for trend calculation on {timeframe}")
            return "NEUTRAL"
        
        # Convert Candle objects to DataFrame
        df_data = {
            'time': [c.time for c in rates],
            'open': [c.open for c in rates],
            'high': [c.high for c in rates],
            'low': [c.low for c in rates],
            'close': [c.close for c in rates],
            'volume': [c.volume for c in rates]
        }
        df = pd.DataFrame(df_data)
        
        add_ema(df, self.config["InpFastEMAPeriod"], "close")
        add_ema(df, self.config["InpSlowEMAPeriod"], "close")
        
        ema_fast = df.iloc[-2][f'EMA_{self.config["InpFastEMAPeriod"]}']
        ema_slow = df.iloc[-2][f'EMA_{self.config["InpSlowEMAPeriod"]}']

        if ema_fast > ema_slow: 
            return "BULLISH"
        if ema_fast < ema_slow: 
            return "BEARISH"
        return "NEUTRAL"
    
    def get_rapid_movement(self, minutes_to_check: int = 2) -> Tuple[str, float]:
        """Calculates price difference over a given number of minutes."""
        if not self.enabled:
            return "neutral", 0.0
        
        timeframe_m1 = self.broker.get_timeframe_constant("M1")
        rates = self.broker.get_rates(self.symbol, timeframe_m1, minutes_to_check + 1)
        if rates is None or len(rates) < minutes_to_check + 1:
            return "neutral", 0.0

        # Convert Candle objects to DataFrame
        df_data = {
            'time': [c.time for c in rates],
            'open': [c.open for c in rates],
            'close': [c.close for c in rates]
        }
        df = pd.DataFrame(df_data)
        
        current_price = df.iloc[-2]['close']
        price_xmin_ago = df.iloc[-1-minutes_to_check]['open']
        price_diff_pips = (current_price - price_xmin_ago) / self.pip_size
        
        direction = "neutral"
        if price_diff_pips > 0:
            direction = "buy"
        elif price_diff_pips < 0:
            direction = "sell"
        
        return direction, abs(price_diff_pips)
    
    def predict_direction(self, market_features: dict) -> Tuple[Optional[str], float]:
        """Uses AI model to predict market direction."""
        if not self.enabled or not self.model or not self.encoder:
            return None, 0.0
        
        try:
            features_live = {
                'rsi_value': market_features.get('rsi_value'),
                'adx_value': market_features.get('adx_value'),
                'momentum_10m': market_features.get('momentum_10m'),
                'market_regime': market_features.get('market_regime', 'NEUTRAL')
            }
            live_df = pd.DataFrame([features_live])
            numeric_features = ['rsi_value', 'adx_value', 'momentum_10m']
            live_df[numeric_features] = live_df[numeric_features].fillna(0.0)
            encoded_features = self.encoder.transform(live_df[['market_regime']])
            X_numeric = live_df[numeric_features].values
            X_live = np.concatenate([X_numeric, encoded_features], axis=1)
            prediction = self.model.predict(X_live)[0]
            probabilities = self.model.predict_proba(X_live)[0]
            confidence = probabilities[prediction]
            direction = "BUY" if prediction == 1 else "SELL"
            return direction, confidence
        except Exception as e:
            self.logger.error(f"Error during AI prediction: {e}")
            return None, 0.0
    
    def get_market_context(self, s_trend: str, z_trend: str, r_trend: str, current_regime: str, macro_bias: int = 0) -> dict:
        """Get comprehensive market context for decision making."""
        if not self.enabled:
            return {}
        
        tick = self.broker.get_tick(self.symbol)
        if not tick:
            self.logger.warning("Could not get tick for market context.")
            return {}

        # 1. Get Momentum (M10)
        timeframe_m10 = self.broker.get_timeframe_constant("M10")
        rates_m10 = self.broker.get_rates(self.symbol, timeframe_m10, 3)
        momentum_10m = 0.0 
        if rates_m10 and len(rates_m10) >= 3:
            price_now = rates_m10[-2].close
            price_prev = rates_m10[-3].close
            momentum_10m = price_now - price_prev

        # 2. Get D1 Indicators
        candles_needed = 250
        timeframe_str = self.config.get("InpRegimeTimeframe", "D1")
        if isinstance(timeframe_str, str):
            timeframe = self.broker.get_timeframe_constant(timeframe_str)
        else:
            timeframe = timeframe_str
        
        rates = self.broker.get_rates(self.symbol, timeframe, candles_needed)
        if not rates or len(rates) < 200: 
            self.logger.warning("Could not get enough candle data for AI context.")
            indicator_values = {}
        else:
            # Convert Candle objects to DataFrame
            df_data = {
                'time': [c.time for c in rates],
                'open': [c.open for c in rates],
                'high': [c.high for c in rates],
                'low': [c.low for c in rates],
                'close': [c.close for c in rates],
                'volume': [c.volume for c in rates]
            }
            rates_df = pd.DataFrame(df_data)
            
            add_sma(rates_df, self.config["InpRegimeMAFastPeriod"], "close")
            add_sma(rates_df, self.config["InpRegimeMASlowPeriod"], "close")
            add_adx(rates_df, self.config["InpADXPeriod"])
            add_rsi(rates_df, self.config["InpRsiPeriod"])

            last_candle = rates_df.iloc[-2]
            
            indicator_values = {
                "sma_50": last_candle.get(f'SMA_{self.config["InpRegimeMAFastPeriod"]}'),
                "sma_200": last_candle.get(f'SMA_{self.config["InpRegimeMASlowPeriod"]}'),
                "adx_value": last_candle.get(f'ADX_{self.config["InpADXPeriod"]}'),
                "rsi_value": last_candle.get(f'RSI_{self.config["InpRsiPeriod"]}')
            }

        # 3. Combine all context
        return {
            "price": tick.bid,
            "market_regime": current_regime,
            "trend_s": s_trend,
            "trend_z": z_trend,
            "trend_r": r_trend,
            "momentum_10m": momentum_10m,
            "macro_bias": macro_bias,
            **indicator_values 
        }
    
    def get_status(self) -> Dict[str, Any]:
        status = super().get_status()
        status.update({
            "ai_model_loaded": self.model is not None,
            "pip_size": self.pip_size
        })
        return status
