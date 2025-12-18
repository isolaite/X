"""
Free Market Data Service
Provides real-time and historical market data from multiple free sources.
Supports: Twelve Data, Alpha Vantage, OANDA, Yahoo Finance
Works without requiring a trading account connection.
"""
import logging
import os
from typing import Optional, List, Dict, Any
from datetime import datetime, timedelta
import time
from abc import ABC, abstractmethod

logger = logging.getLogger("manipulai.market_data")

# Symbol mapping: Trading symbols to Yahoo Finance symbols
SYMBOL_MAP = {
    'XAUUSD': 'GC=F',      # Gold Futures
    'EURUSD': 'EURUSD=X',  # EUR/USD
    'GBPUSD': 'GBPUSD=X',  # GBP/USD
    'USDJPY': 'USDJPY=X',  # USD/JPY
    'USDCHF': 'USDCHF=X',  # USD/CHF
    'AUDUSD': 'AUDUSD=X',  # AUD/USD
    'USDCAD': 'USDCAD=X',  # USD/CAD
    'NZDUSD': 'NZDUSD=X',  # NZD/USD
    'BTCUSD': 'BTC-USD',   # Bitcoin
    'ETHUSD': 'ETH-USD',   # Ethereum
}

# Timeframe mapping: MT5 style to yfinance intervals
TIMEFRAME_MAP = {
    'M1': '1m',
    'M5': '5m',
    'M15': '15m',
    'M30': '30m',
    'H1': '1h',
    'H4': '4h',
    'D1': '1d',
    'W1': '1wk',
    'MN1': '1mo',
}

class MarketDataService:
    """
    Multi-provider market data service.
    Tries providers in order: Twelve Data → Alpha Vantage → Yahoo Finance → OANDA
    """

    def __init__(self):
        from backend.market_data_providers import (
            TwelveDataProvider,
            AlphaVantageProvider,
            YahooFinanceProvider,
            OANDAProvider
        )

        # Initialize all providers
        self.providers = [
            TwelveDataProvider('twelve_data'),
            AlphaVantageProvider('alpha_vantage'),
            YahooFinanceProvider('yahoo_finance'),
            OANDAProvider('oanda'),
        ]

        # Cache for tick data
        self._last_tick_cache = {}
        self._cache_ttl = 1  # 1 second cache

        # Log available providers
        available = [p.name for p in self.providers if p.is_available()]
        if available:
            logger.info(f"Market data service initialized with providers: {', '.join(available)}")
        else:
            logger.warning("No market data providers available. Configure API keys in .env")

    def is_available(self) -> bool:
        """Check if at least one provider is available."""
        return any(p.is_available() for p in self.providers)

    def get_active_provider(self) -> Optional[str]:
        """Get the name of the first available provider."""
        for provider in self.providers:
            if provider.is_available():
                return provider.name
        return None
    
    def get_tick(self, symbol: str) -> Optional[Dict[str, Any]]:
        """
        Get current tick (latest price) for a symbol.
        Tries all available providers in order until one succeeds.

        Args:
            symbol: Trading symbol (e.g., 'XAUUSD', 'EURUSD')

        Returns:
            Dict with bid, ask, time, source, or None if unavailable
        """
        # Check cache
        cache_key = symbol
        if cache_key in self._last_tick_cache:
            cached_data, cached_time = self._last_tick_cache[cache_key]
            if time.time() - cached_time < self._cache_ttl:
                return cached_data

        # Try each provider in order
        for provider in self.providers:
            if not provider.is_available():
                continue

            try:
                tick_data = provider.get_tick(symbol)
                if tick_data:
                    # Cache the result
                    self._last_tick_cache[cache_key] = (tick_data, time.time())
                    logger.debug(f"Got tick for {symbol} from {provider.name}")
                    return tick_data
            except Exception as e:
                logger.warning(f"Provider {provider.name} failed for {symbol}: {e}")
                continue

        logger.warning(f"No provider could fetch tick for {symbol}")
        return None
    
    def get_candles(self, symbol: str, timeframe: str = 'M1', count: int = 200) -> Optional[List[Dict[str, Any]]]:
        """
        Get historical candles for a symbol.
        Tries all available providers in order until one succeeds.

        Args:
            symbol: Trading symbol (e.g., 'XAUUSD', 'EURUSD')
            timeframe: Timeframe (M1, M5, M15, M30, H1, H4, D1, W1, MN1)
            count: Number of candles to fetch

        Returns:
            List of candle dicts with time, open, high, low, close, volume
        """
        # Try each provider in order
        for provider in self.providers:
            if not provider.is_available():
                continue

            try:
                candles = provider.get_candles(symbol, timeframe, count)
                if candles:
                    logger.debug(f"Got {len(candles)} candles for {symbol} from {provider.name}")
                    return candles
            except Exception as e:
                logger.warning(f"Provider {provider.name} failed for {symbol} candles: {e}")
                continue

        logger.warning(f"No provider could fetch candles for {symbol}")
        return None


# Global instance
_market_data_service = MarketDataService()

def get_market_data_service() -> MarketDataService:
    """Get the global market data service instance."""
    return _market_data_service

