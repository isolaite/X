"""
Volume Provider - Abstraction layer for different volume data sources.
Supports Finage API, cTrader tick volume, MT5 volume, and estimated tick direction.
"""
import logging
from typing import Optional, Dict, Any, List
from enum import Enum


class VolumeSourceType(Enum):
    """Available volume data sources."""
    ESTIMATED_TICK = "estimated_tick"  # Fallback: estimate from tick direction
    FINAGE = "finage"                  # Real volume from Finage API
    CTRADER_TICK = "ctrader_tick"      # Tick volume from cTrader Open API
    MT5_VOLUME = "mt5_volume"          # Real or tick volume from MT5


class VolumeProvider:
    """
    Provides volume data from multiple sources with automatic fallback.
    Priority: Finage > Broker (cTrader/MT5) > Estimated
    """
    
    def __init__(
        self, 
        preferred_source: str = VolumeSourceType.ESTIMATED_TICK.value,
        finage_client = None,
        logger: Optional[logging.Logger] = None
    ):
        """
        Initialize volume provider.
        
        Args:
            preferred_source: Preferred volume source type
            finage_client: FinageClient instance (optional)
            logger: Logger instance
        """
        self.preferred_source = preferred_source
        self.finage_client = finage_client
        self.logger = logger or logging.getLogger("VolumeProvider")
        
        # Cache for Finage data to avoid excessive API calls
        self._finage_cache: Dict[str, List[Dict[str, Any]]] = {}
        self._cache_timestamp: Dict[str, int] = {}
        self._cache_ttl = 60  # Cache for 60 seconds
    
    def get_bar_volume(
        self, 
        symbol: str,
        bar: Optional[Dict[str, Any]] = None,
        broker_bar: Optional[Dict[str, Any]] = None,
        estimated_volume: int = 0
    ) -> int:
        """
        Get volume for a bar from the best available source.
        
        Args:
            symbol: Trading symbol
            bar: Bar data (for Finage source)
            broker_bar: Broker-provided bar data (cTrader/MT5)
            estimated_volume: Fallback estimated volume
            
        Returns:
            Volume value (integer)
        """
        # Try preferred source first
        if self.preferred_source == VolumeSourceType.FINAGE.value:
            volume = self._get_finage_volume(symbol, bar)
            if volume is not None:
                return volume
        
        elif self.preferred_source == VolumeSourceType.CTRADER_TICK.value:
            volume = self._get_ctrader_volume(broker_bar)
            if volume is not None:
                return volume
        
        elif self.preferred_source == VolumeSourceType.MT5_VOLUME.value:
            volume = self._get_mt5_volume(broker_bar)
            if volume is not None:
                return volume
        
        # Fallback chain: try other sources
        # 1. Try Finage if available
        if self.finage_client and self.finage_client.is_available():
            volume = self._get_finage_volume(symbol, bar)
            if volume is not None:
                return volume
        
        # 2. Try broker volume
        if broker_bar:
            volume = self._get_ctrader_volume(broker_bar) or self._get_mt5_volume(broker_bar)
            if volume is not None:
                return volume
        
        # 3. Fall back to estimated volume
        return max(estimated_volume, 1)
    
    def _get_finage_volume(
        self, 
        symbol: str, 
        bar: Optional[Dict[str, Any]] = None
    ) -> Optional[int]:
        """Get volume from Finage API."""
        if not self.finage_client or not self.finage_client.is_available():
            return None
        
        try:
            # If bar already has Finage volume, use it
            if bar and bar.get("source") == "finage" and "volume" in bar:
                return int(bar["volume"])
            
            # Check cache
            import time
            current_time = int(time.time())
            cache_key = f"{symbol}_1min"
            
            if cache_key in self._finage_cache:
                if current_time - self._cache_timestamp.get(cache_key, 0) < self._cache_ttl:
                    cached_bars = self._finage_cache[cache_key]
                    if cached_bars:
                        return int(cached_bars[-1]["volume"])
            
            # Fetch from API
            bars = self.finage_client.get_ohlcv(symbol, interval="1min", limit=1)
            if bars:
                self._finage_cache[cache_key] = bars
                self._cache_timestamp[cache_key] = current_time
                return int(bars[0]["volume"])
            
        except Exception as e:
            self.logger.error(f"Error getting Finage volume: {e}")
        
        return None
    
    def _get_ctrader_volume(self, broker_bar: Optional[Dict[str, Any]]) -> Optional[int]:
        """Get tick volume from cTrader bar."""
        if not broker_bar:
            return None
        
        # cTrader bars have tick_volume or volume field
        volume = broker_bar.get("tick_volume") or broker_bar.get("volume")
        if volume is not None:
            return int(volume)
        
        return None
    
    def _get_mt5_volume(self, broker_bar: Optional[Dict[str, Any]]) -> Optional[int]:
        """Get real or tick volume from MT5 bar."""
        if not broker_bar:
            return None
        
        # MT5 bars have real_volume and tick_volume
        # Prefer real_volume if available (for stocks/futures), otherwise tick_volume
        real_volume = broker_bar.get("real_volume", 0)
        tick_volume = broker_bar.get("tick_volume", 0)
        
        volume = real_volume if real_volume > 0 else tick_volume
        if volume > 0:
            return int(volume)
        
        return None
    
    def get_volume_source_info(self) -> Dict[str, Any]:
        """Get information about current volume source configuration."""
        return {
            "preferred_source": self.preferred_source,
            "finage_available": self.finage_client.is_available() if self.finage_client else False,
            "fallback_enabled": True,
            "cache_ttl": self._cache_ttl
        }
    
    def set_preferred_source(self, source: str):
        """Change the preferred volume source."""
        if source in [s.value for s in VolumeSourceType]:
            self.preferred_source = source
            self.logger.info(f"Volume source changed to: {source}")
        else:
            self.logger.warning(f"Invalid volume source: {source}")
