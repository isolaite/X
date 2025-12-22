"""
Volume Configuration - Manages volume source preferences per account.
"""
import os
import json
import logging
from typing import Optional, Dict, Any
from pathlib import Path


class VolumeConfig:
    """Manages volume source configuration."""
    
    CONFIG_FILE = "volume_config.json"
    
    def __init__(self, config_dir: Optional[str] = None):
        """
        Initialize volume configuration.
        
        Args:
            config_dir: Directory to store config file (defaults to current directory)
        """
        self.config_dir = Path(config_dir) if config_dir else Path.cwd()
        self.config_path = self.config_dir / self.CONFIG_FILE
        self.logger = logging.getLogger("VolumeConfig")
        self._config: Dict[str, Any] = self._load_config()
    
    def _load_config(self) -> Dict[str, Any]:
        """Load configuration from file."""
        if self.config_path.exists():
            try:
                with open(self.config_path, 'r') as f:
                    return json.load(f)
            except Exception as e:
                self.logger.error(f"Error loading volume config: {e}")
        
        # Default configuration
        return {
            "default_source": "mt5_volume",  # Default to broker volume
            "account_sources": {},  # Per-account overrides
            "finage_api_key": os.getenv("FINAGE_API_KEY", ""),
            "fallback_enabled": True,
            "cache_ttl": 60
        }
    
    def _save_config(self):
        """Save configuration to file."""
        try:
            self.config_dir.mkdir(parents=True, exist_ok=True)
            with open(self.config_path, 'w') as f:
                json.dump(self._config, f, indent=2)
            self.logger.info(f"Volume config saved to {self.config_path}")
        except Exception as e:
            self.logger.error(f"Error saving volume config: {e}")
    
    def get_volume_source(self, account_id: Optional[str] = None) -> str:
        """
        Get volume source for an account.
        
        Args:
            account_id: Account ID (if None, returns default)
            
        Returns:
            Volume source type string
        """
        if account_id and account_id in self._config.get("account_sources", {}):
            return self._config["account_sources"][account_id]
        return self._config.get("default_source", "mt5_volume")
    
    def set_volume_source(self, source: str, account_id: Optional[str] = None):
        """
        Set volume source preference.
        
        Args:
            source: Volume source type ('finage', 'mt5_volume', 'ctrader_tick', 'estimated_tick')
            account_id: Account ID (if None, sets default)
        """
        valid_sources = ["finage", "mt5_volume", "ctrader_tick", "estimated_tick"]
        if source not in valid_sources:
            self.logger.warning(f"Invalid volume source: {source}")
            return
        
        if account_id:
            if "account_sources" not in self._config:
                self._config["account_sources"] = {}
            self._config["account_sources"][account_id] = source
            self.logger.info(f"Set volume source for account {account_id}: {source}")
        else:
            self._config["default_source"] = source
            self.logger.info(f"Set default volume source: {source}")
        
        self._save_config()
    
    def get_finage_api_key(self) -> str:
        """Get Finage API key from config or environment."""
        return self._config.get("finage_api_key") or os.getenv("FINAGE_API_KEY", "")
    
    def set_finage_api_key(self, api_key: str):
        """Set Finage API key."""
        self._config["finage_api_key"] = api_key
        self._save_config()
        self.logger.info("Finage API key updated")
    
    def is_fallback_enabled(self) -> bool:
        """Check if fallback to other sources is enabled."""
        return self._config.get("fallback_enabled", True)
    
    def set_fallback_enabled(self, enabled: bool):
        """Enable or disable fallback to other volume sources."""
        self._config["fallback_enabled"] = enabled
        self._save_config()
    
    def get_cache_ttl(self) -> int:
        """Get cache TTL in seconds."""
        return self._config.get("cache_ttl", 60)
    
    def set_cache_ttl(self, ttl: int):
        """Set cache TTL in seconds."""
        self._config["cache_ttl"] = ttl
        self._save_config()
    
    def get_all_settings(self) -> Dict[str, Any]:
        """Get all configuration settings."""
        return self._config.copy()


# Global configuration instance
_volume_config = None

def get_volume_config() -> VolumeConfig:
    """Get global volume configuration instance."""
    global _volume_config
    if _volume_config is None:
        _volume_config = VolumeConfig()
    return _volume_config
