"""
Finage API Client - Provides real OHLCV volume data for forex/CFD symbols.
"""
import os
import logging
import requests
from typing import Optional, List, Dict, Any
from datetime import datetime
from enum import Enum


class FinageInterval(Enum):
    """Finage supported intervals."""
    ONE_MIN = "1min"
    FIVE_MIN = "5min"
    FIFTEEN_MIN = "15min"
    THIRTY_MIN = "30min"
    ONE_HOUR = "1hour"
    FOUR_HOUR = "4hour"
    ONE_DAY = "1day"


class FinageClient:
    """Client for Finage API to fetch real volume data."""
    
    def __init__(self, api_key: Optional[str] = None, logger: Optional[logging.Logger] = None):
        """
        Initialize Finage client.
        
        Args:
            api_key: Finage API key (or set FINAGE_API_KEY env var)
            logger: Logger instance
        """
        self.api_key = api_key or os.getenv("FINAGE_API_KEY")
        self.logger = logger or logging.getLogger("FinageClient")
        self.base_url = "https://api.finage.co.uk"
        
        if not self.api_key:
            self.logger.warning("No Finage API key provided. Set FINAGE_API_KEY environment variable.")
    
    def get_ohlcv(
        self, 
        symbol: str, 
        interval: str = "1min", 
        limit: int = 100
    ) -> List[Dict[str, Any]]:
        """
        Get OHLCV data with real volume from Finage.
        
        Args:
            symbol: Trading symbol (e.g., 'XAUUSD', 'EURUSD')
            interval: Time interval ('1min', '5min', '15min', '1hour', '1day')
            limit: Number of bars to fetch
            
        Returns:
            List of bar dictionaries with real volume
        """
        if not self.api_key:
            self.logger.error("Cannot fetch Finage data: No API key")
            return []
        
        try:
            url = f"{self.base_url}/last/forex/ohlcv"
            params = {
                "symbol": symbol,
                "interval": interval,
                "limit": limit,
                "apikey": self.api_key,
            }
            
            self.logger.debug(f"Fetching Finage OHLCV for {symbol}, interval={interval}, limit={limit}")
            response = requests.get(url, params=params, timeout=10)
            response.raise_for_status()
            
            data = response.json()
            
            # Normalize to internal bar schema
            bars = []
            for bar in data:
                bars.append({
                    "time": datetime.fromtimestamp(bar["t"] / 1000.0),
                    "timestamp": int(bar["t"] / 1000),
                    "open": float(bar["o"]),
                    "high": float(bar["h"]),
                    "low": float(bar["l"]),
                    "close": float(bar["c"]),
                    "volume": float(bar["v"]),  # Real volume from Finage
                    "source": "finage"
                })
            
            self.logger.info(f"Fetched {len(bars)} bars from Finage for {symbol}")
            return bars
            
        except requests.exceptions.RequestException as e:
            self.logger.error(f"Finage API request failed: {e}")
            return []
        except Exception as e:
            self.logger.error(f"Error processing Finage data: {e}")
            return []
    
    def get_last_bar(self, symbol: str, interval: str = "1min") -> Optional[Dict[str, Any]]:
        """
        Get the most recent bar with volume.
        
        Args:
            symbol: Trading symbol
            interval: Time interval
            
        Returns:
            Single bar dictionary or None
        """
        bars = self.get_ohlcv(symbol, interval, limit=1)
        return bars[0] if bars else None
    
    def get_tick_data(
        self, 
        symbol: str, 
        from_timestamp: Optional[int] = None,
        to_timestamp: Optional[int] = None
    ) -> List[Dict[str, Any]]:
        """
        Get tick-by-tick data from Finage (if available).
        
        Args:
            symbol: Trading symbol
            from_timestamp: Start timestamp (Unix seconds)
            to_timestamp: End timestamp (Unix seconds)
            
        Returns:
            List of tick dictionaries
        """
        if not self.api_key:
            self.logger.error("Cannot fetch Finage tick data: No API key")
            return []
        
        try:
            url = f"{self.base_url}/last/trade/forex/{symbol}"
            params = {
                "apikey": self.api_key,
            }
            
            if from_timestamp:
                params["from"] = from_timestamp
            if to_timestamp:
                params["to"] = to_timestamp
            
            self.logger.debug(f"Fetching Finage tick data for {symbol}")
            response = requests.get(url, params=params, timeout=10)
            response.raise_for_status()
            
            data = response.json()
            
            ticks = []
            if isinstance(data, list):
                for tick in data:
                    ticks.append({
                        "time": datetime.fromtimestamp(tick.get("t", 0) / 1000.0),
                        "timestamp": int(tick.get("t", 0) / 1000),
                        "price": float(tick.get("p", 0)),
                        "volume": float(tick.get("v", 0)),
                        "source": "finage"
                    })
            
            self.logger.info(f"Fetched {len(ticks)} ticks from Finage for {symbol}")
            return ticks
            
        except requests.exceptions.RequestException as e:
            self.logger.error(f"Finage tick data request failed: {e}")
            return []
        except Exception as e:
            self.logger.error(f"Error processing Finage tick data: {e}")
            return []
    
    def is_available(self) -> bool:
        """Check if Finage API is available and configured."""
        return bool(self.api_key)
