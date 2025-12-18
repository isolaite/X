"""
Market Data Providers
Base classes and implementations for different market data sources.

Supported Providers:
1. Twelve Data - Primary (800 calls/day free)
2. Alpha Vantage - Fallback (25 calls/day free)
3. OANDA - Forex only (unlimited free)
4. Yahoo Finance - Fallback (rate limited)
"""
import logging
import os
import requests
from typing import Optional, List, Dict, Any
from datetime import datetime, timedelta
from abc import ABC, abstractmethod

logger = logging.getLogger("manipulai.market_data")


class MarketDataProvider(ABC):
    """Base class for market data providers."""
    
    def __init__(self, name: str):
        self.name = name
        self._available = False
        self._initialize()
    
    @abstractmethod
    def _initialize(self):
        """Initialize the provider (check API keys, load libraries, etc.)"""
        pass
    
    @abstractmethod
    def get_tick(self, symbol: str) -> Optional[Dict[str, Any]]:
        """Get current tick (latest price) for a symbol."""
        pass
    
    @abstractmethod
    def get_candles(self, symbol: str, timeframe: str, count: int) -> Optional[List[Dict[str, Any]]]:
        """Get historical candles for a symbol."""
        pass
    
    def is_available(self) -> bool:
        """Check if provider is available."""
        return self._available


class TwelveDataProvider(MarketDataProvider):
    """
    Twelve Data API Provider
    Free tier: 800 API calls/day, 8 calls/minute
    Supports: Stocks, Forex, Crypto, Commodities
    Website: https://twelvedata.com/
    """
    
    # Symbol mapping
    SYMBOL_MAP = {
        'XAUUSD': 'XAU/USD',
        'EURUSD': 'EUR/USD',
        'GBPUSD': 'GBP/USD',
        'USDJPY': 'USD/JPY',
        'USDCHF': 'USD/CHF',
        'AUDUSD': 'AUD/USD',
        'USDCAD': 'USD/CAD',
        'NZDUSD': 'NZD/USD',
        'BTCUSD': 'BTC/USD',
        'ETHUSD': 'ETH/USD',
    }
    
    # Timeframe mapping
    TIMEFRAME_MAP = {
        'M1': '1min',
        'M5': '5min',
        'M15': '15min',
        'M30': '30min',
        'H1': '1h',
        'H4': '4h',
        'D1': '1day',
        'W1': '1week',
        'MN1': '1month',
    }
    
    def _initialize(self):
        """Initialize Twelve Data provider."""
        self.api_key = os.getenv('TWELVE_DATA_API_KEY', '')
        self.base_url = 'https://api.twelvedata.com'
        
        if self.api_key:
            self._available = True
            logger.info(f"Twelve Data provider initialized with API key")
        else:
            logger.warning("Twelve Data API key not found. Set TWELVE_DATA_API_KEY in .env")
    
    def _get_symbol(self, symbol: str) -> str:
        """Convert trading symbol to Twelve Data format."""
        return self.SYMBOL_MAP.get(symbol, symbol)
    
    def _get_interval(self, timeframe: str) -> str:
        """Convert MT5 timeframe to Twelve Data interval."""
        return self.TIMEFRAME_MAP.get(timeframe.upper(), '1min')
    
    def get_tick(self, symbol: str) -> Optional[Dict[str, Any]]:
        """Get current price from Twelve Data."""
        if not self._available:
            return None
        
        try:
            td_symbol = self._get_symbol(symbol)
            url = f"{self.base_url}/price"
            params = {
                'symbol': td_symbol,
                'apikey': self.api_key
            }
            
            response = requests.get(url, params=params, timeout=10)
            response.raise_for_status()
            data = response.json()
            
            if 'price' in data:
                price = float(data['price'])
                spread = price * 0.0001  # Estimate 0.01% spread
                
                return {
                    'symbol': symbol,
                    'bid': price - spread / 2,
                    'ask': price + spread / 2,
                    'time': datetime.now().isoformat(),
                    'source': 'twelve_data'
                }
            
            return None
            
        except Exception as e:
            logger.error(f"Twelve Data get_tick error for {symbol}: {e}")
            return None
    
    def get_candles(self, symbol: str, timeframe: str, count: int) -> Optional[List[Dict[str, Any]]]:
        """Get historical candles from Twelve Data."""
        if not self._available:
            return None
        
        try:
            td_symbol = self._get_symbol(symbol)
            interval = self._get_interval(timeframe)
            
            url = f"{self.base_url}/time_series"
            params = {
                'symbol': td_symbol,
                'interval': interval,
                'outputsize': min(count, 5000),  # Max 5000
                'apikey': self.api_key
            }
            
            response = requests.get(url, params=params, timeout=30)
            response.raise_for_status()
            data = response.json()
            
            if 'values' in data:
                candles = []
                for item in reversed(data['values'][:count]):  # Reverse to get chronological order
                    candles.append({
                        'time': item['datetime'],
                        'open': float(item['open']),
                        'high': float(item['high']),
                        'low': float(item['low']),
                        'close': float(item['close']),
                        'volume': int(float(item.get('volume', 0))),
                    })
                return candles
            
            return None
            
        except Exception as e:
            logger.error(f"Twelve Data get_candles error for {symbol}: {e}")
            return None


class AlphaVantageProvider(MarketDataProvider):
    """
    Alpha Vantage API Provider
    Free tier: 25 API calls/day, 5 calls/minute
    Supports: Stocks, Forex, Crypto, Commodities
    Website: https://www.alphavantage.co/
    """

    # Symbol mapping for forex
    FOREX_SYMBOLS = {
        'EURUSD': ('EUR', 'USD'),
        'GBPUSD': ('GBP', 'USD'),
        'USDJPY': ('USD', 'JPY'),
        'USDCHF': ('USD', 'CHF'),
        'AUDUSD': ('AUD', 'USD'),
        'USDCAD': ('USD', 'CAD'),
        'NZDUSD': ('NZD', 'USD'),
    }

    def _initialize(self):
        """Initialize Alpha Vantage provider."""
        self.api_key = os.getenv('ALPHA_VANTAGE_API_KEY', '')
        self.base_url = 'https://www.alphavantage.co/query'

        if self.api_key:
            self._available = True
            logger.info(f"Alpha Vantage provider initialized with API key")
        else:
            logger.warning("Alpha Vantage API key not found. Set ALPHA_VANTAGE_API_KEY in .env")

    def get_tick(self, symbol: str) -> Optional[Dict[str, Any]]:
        """Get current price from Alpha Vantage."""
        if not self._available:
            return None

        try:
            if symbol in self.FOREX_SYMBOLS:
                from_currency, to_currency = self.FOREX_SYMBOLS[symbol]
                params = {
                    'function': 'CURRENCY_EXCHANGE_RATE',
                    'from_currency': from_currency,
                    'to_currency': to_currency,
                    'apikey': self.api_key
                }

                response = requests.get(self.base_url, params=params, timeout=10)
                response.raise_for_status()
                data = response.json()

                if 'Realtime Currency Exchange Rate' in data:
                    rate_data = data['Realtime Currency Exchange Rate']
                    price = float(rate_data['5. Exchange Rate'])
                    spread = price * 0.0001

                    return {
                        'symbol': symbol,
                        'bid': price - spread / 2,
                        'ask': price + spread / 2,
                        'time': rate_data['6. Last Refreshed'],
                        'source': 'alpha_vantage'
                    }

            return None

        except Exception as e:
            logger.error(f"Alpha Vantage get_tick error for {symbol}: {e}")
            return None

    def get_candles(self, symbol: str, timeframe: str, count: int) -> Optional[List[Dict[str, Any]]]:
        """Get historical candles from Alpha Vantage."""
        if not self._available:
            return None

        try:
            if symbol in self.FOREX_SYMBOLS:
                from_currency, to_currency = self.FOREX_SYMBOLS[symbol]

                # Map timeframe to Alpha Vantage interval
                interval_map = {
                    'M1': '1min', 'M5': '5min', 'M15': '15min', 'M30': '30min',
                    'H1': '60min', 'D1': 'daily', 'W1': 'weekly', 'MN1': 'monthly'
                }
                interval = interval_map.get(timeframe.upper(), '1min')

                # Choose function based on interval
                if interval in ['1min', '5min', '15min', '30min', '60min']:
                    function = 'FX_INTRADAY'
                    params = {
                        'function': function,
                        'from_symbol': from_currency,
                        'to_symbol': to_currency,
                        'interval': interval,
                        'outputsize': 'full' if count > 100 else 'compact',
                        'apikey': self.api_key
                    }
                else:
                    function = 'FX_DAILY' if interval == 'daily' else 'FX_WEEKLY' if interval == 'weekly' else 'FX_MONTHLY'
                    params = {
                        'function': function,
                        'from_symbol': from_currency,
                        'to_symbol': to_currency,
                        'outputsize': 'full' if count > 100 else 'compact',
                        'apikey': self.api_key
                    }

                response = requests.get(self.base_url, params=params, timeout=30)
                response.raise_for_status()
                data = response.json()

                # Find the time series key
                time_series_key = None
                for key in data.keys():
                    if 'Time Series' in key:
                        time_series_key = key
                        break

                if time_series_key and time_series_key in data:
                    time_series = data[time_series_key]
                    candles = []

                    for timestamp in sorted(list(time_series.keys()), reverse=True)[:count]:
                        bar = time_series[timestamp]
                        candles.append({
                            'time': timestamp,
                            'open': float(bar['1. open']),
                            'high': float(bar['2. high']),
                            'low': float(bar['3. low']),
                            'close': float(bar['4. close']),
                            'volume': 0,  # Forex doesn't have volume
                        })

                    return list(reversed(candles))  # Return in chronological order

            return None

        except Exception as e:
            logger.error(f"Alpha Vantage get_candles error for {symbol}: {e}")
            return None


class OANDAProvider(MarketDataProvider):
    """
    OANDA API Provider
    Free tier: Unlimited (no API key required for basic rates)
    Supports: Forex only (200+ currency pairs)
    Website: https://www.oanda.com/
    """

    FOREX_SYMBOLS = {
        'EURUSD': 'EUR_USD',
        'GBPUSD': 'GBP_USD',
        'USDJPY': 'USD_JPY',
        'USDCHF': 'USD_CHF',
        'AUDUSD': 'AUD_USD',
        'USDCAD': 'USD_CAD',
        'NZDUSD': 'NZD_USD',
    }

    def _initialize(self):
        """Initialize OANDA provider."""
        self.base_url = 'https://www.oanda.com/fx-for-business/historical-rates/api/data/update'
        self._available = True  # No API key required
        logger.info("OANDA provider initialized (forex only)")

    def get_tick(self, symbol: str) -> Optional[Dict[str, Any]]:
        """Get current price from OANDA."""
        if not self._available or symbol not in self.FOREX_SYMBOLS:
            return None

        try:
            # OANDA doesn't have a simple tick endpoint, use candles with 1 bar
            candles = self.get_candles(symbol, 'M1', 1)
            if candles and len(candles) > 0:
                last_candle = candles[-1]
                price = last_candle['close']
                spread = price * 0.0001

                return {
                    'symbol': symbol,
                    'bid': price - spread / 2,
                    'ask': price + spread / 2,
                    'time': last_candle['time'],
                    'source': 'oanda'
                }

            return None

        except Exception as e:
            logger.error(f"OANDA get_tick error for {symbol}: {e}")
            return None

    def get_candles(self, symbol: str, timeframe: str, count: int) -> Optional[List[Dict[str, Any]]]:
        """Get historical candles from OANDA."""
        # OANDA free API has limited historical data access
        # This is a simplified implementation
        return None  # Not implemented for free tier


class YahooFinanceProvider(MarketDataProvider):
    """
    Yahoo Finance Provider (via yfinance library)
    Free tier: Rate limited (varies)
    Supports: Stocks, Forex, Crypto, Commodities
    """

    SYMBOL_MAP = {
        'XAUUSD': 'GC=F',
        'EURUSD': 'EURUSD=X',
        'GBPUSD': 'GBPUSD=X',
        'USDJPY': 'USDJPY=X',
        'USDCHF': 'USDCHF=X',
        'AUDUSD': 'AUDUSD=X',
        'USDCAD': 'USDCAD=X',
        'NZDUSD': 'NZDUSD=X',
        'BTCUSD': 'BTC-USD',
        'ETHUSD': 'ETH-USD',
    }

    TIMEFRAME_MAP = {
        'M1': '1m', 'M5': '5m', 'M15': '15m', 'M30': '30m',
        'H1': '1h', 'H4': '4h', 'D1': '1d', 'W1': '1wk', 'MN1': '1mo',
    }

    def _initialize(self):
        """Initialize Yahoo Finance provider."""
        try:
            import yfinance as yf
            self._yf = yf
            self._available = True
            logger.info("Yahoo Finance provider initialized")
        except ImportError as e:
            logger.warning(f"yfinance not installed: {e}")
            self._yf = None
        except Exception as e:
            logger.error(f"Error loading yfinance: {e}")
            self._yf = None

    def get_tick(self, symbol: str) -> Optional[Dict[str, Any]]:
        """Get current price from Yahoo Finance."""
        if not self._available:
            return None

        try:
            yahoo_symbol = self.SYMBOL_MAP.get(symbol, symbol)
            ticker = self._yf.Ticker(yahoo_symbol)
            info = ticker.info

            price = info.get('regularMarketPrice') or info.get('currentPrice') or info.get('previousClose')

            if price is None:
                hist = ticker.history(period='1d', interval='1m')
                if not hist.empty:
                    price = hist['Close'].iloc[-1]

            if price is not None:
                spread = price * 0.0001
                return {
                    'symbol': symbol,
                    'bid': float(price - spread / 2),
                    'ask': float(price + spread / 2),
                    'time': datetime.now().isoformat(),
                    'source': 'yahoo_finance'
                }

            return None

        except Exception as e:
            logger.error(f"Yahoo Finance get_tick error for {symbol}: {e}")
            return None

    def get_candles(self, symbol: str, timeframe: str, count: int) -> Optional[List[Dict[str, Any]]]:
        """Get historical candles from Yahoo Finance."""
        if not self._available:
            return None

        try:
            yahoo_symbol = self.SYMBOL_MAP.get(symbol, symbol)
            interval = self.TIMEFRAME_MAP.get(timeframe.upper(), '1m')

            # Determine period
            if timeframe in ['M1', 'M5', 'M15', 'M30']:
                period = '7d'
            elif timeframe in ['H1', 'H4']:
                period = '60d'
            elif timeframe == 'D1':
                period = '1y'
            elif timeframe == 'W1':
                period = '2y'
            else:
                period = '5y'

            ticker = self._yf.Ticker(yahoo_symbol)
            hist = ticker.history(period=period, interval=interval)

            if hist.empty:
                return None

            candles = []
            for index, row in hist.tail(count).iterrows():
                candles.append({
                    'time': index.isoformat(),
                    'open': float(row['Open']),
                    'high': float(row['High']),
                    'low': float(row['Low']),
                    'close': float(row['Close']),
                    'volume': int(row['Volume']) if 'Volume' in row else 0,
                })

            return candles

        except Exception as e:
            logger.error(f"Yahoo Finance get_candles error for {symbol}: {e}")
            return None

