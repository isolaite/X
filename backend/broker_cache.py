"""
Broker Connection Cache Manager
Caches broker connections to avoid repeated authentication attempts.
Reduces timeout errors and improves performance.
"""
import time
import threading
from typing import Optional, Dict, Tuple, Any
from dataclasses import dataclass
import logging

logger = logging.getLogger("manipulai.broker_cache")

@dataclass
class CachedConnection:
    """Represents a cached broker connection."""
    broker: Any
    account_id: str
    last_used: float
    created_at: float
    is_connected: bool = True

class BrokerConnectionCache:
    """
    Thread-safe cache for broker connections.
    Prevents multiple simultaneous connections to the same account.
    """
    
    def __init__(self, cache_ttl: int = 300, max_cache_size: int = 100):
        """
        Initialize the broker connection cache.
        
        Args:
            cache_ttl: Time to live for cached connections in seconds (default: 5 minutes)
            max_cache_size: Maximum number of cached connections
        """
        self.cache: Dict[str, CachedConnection] = {}
        self.lock = threading.RLock()
        self.cache_ttl = cache_ttl
        self.max_cache_size = max_cache_size
        self.connection_attempts: Dict[str, threading.Event] = {}
        self.last_connection_attempt: Dict[str, float] = {}  # Track last connection attempt time
        self.connection_cooldown = 30  # Minimum seconds between connection attempts for same key
        
    def _cleanup_expired(self):
        """Remove expired connections from cache."""
        current_time = time.time()
        expired_keys = [
            key for key, cached in self.cache.items()
            if current_time - cached.last_used > self.cache_ttl
        ]
        for key in expired_keys:
            try:
                cached = self.cache.pop(key)
                if cached.broker and hasattr(cached.broker, 'disconnect'):
                    try:
                        cached.broker.disconnect()
                    except:
                        pass
            except:
                pass
    
    def _cleanup_oldest(self):
        """Remove oldest connections if cache is full."""
        if len(self.cache) >= self.max_cache_size:
            # Sort by last_used and remove oldest
            sorted_items = sorted(
                self.cache.items(),
                key=lambda x: x[1].last_used
            )
            # Remove oldest 10% of connections
            remove_count = max(1, len(sorted_items) // 10)
            for key, _ in sorted_items[:remove_count]:
                try:
                    cached = self.cache.pop(key)
                    if cached.broker and hasattr(cached.broker, 'disconnect'):
                        try:
                            cached.broker.disconnect()
                        except:
                            pass
                except:
                    pass
    
    def get_or_create(self, cache_key: str, create_func, *args, **kwargs) -> Optional[Any]:
        """
        Get a cached broker connection or create a new one.
        
        Args:
            cache_key: Unique key for this connection (e.g., f"{account_id}_{broker_type}")
            create_func: Function to create a new broker connection
            *args, **kwargs: Arguments to pass to create_func
            
        Returns:
            Broker instance or None if connection failed
        """
        with self.lock:
            # Check if connection is already being created
            if cache_key in self.connection_attempts:
                event = self.connection_attempts[cache_key]
                # Wait for existing connection attempt (max 10 seconds)
                if event.wait(timeout=10):
                    if cache_key in self.cache:
                        cached = self.cache[cache_key]
                        cached.last_used = time.time()
                        if cached.is_connected:
                            return cached.broker
                # If timeout or connection failed, continue to create new one
            
            # Check cache
            if cache_key in self.cache:
                cached = self.cache[cache_key]
                current_time = time.time()
                
                # Check if expired
                if current_time - cached.last_used > self.cache_ttl:
                    # Remove expired connection
                    try:
                        if cached.broker and hasattr(cached.broker, 'disconnect'):
                            cached.broker.disconnect()
                    except:
                        pass
                    del self.cache[cache_key]
                else:
                    # Use cached connection
                    cached.last_used = current_time
                    if cached.is_connected:
                        return cached.broker
            
            # Check cooldown - don't attempt connection if we tried recently
            current_time = time.time()
            if cache_key in self.last_connection_attempt:
                time_since_last = current_time - self.last_connection_attempt[cache_key]
                if time_since_last < self.connection_cooldown:
                    # Too soon since last attempt - return None to use database values
                    logger.debug(f"Connection cooldown active for {cache_key} ({int(time_since_last)}s ago, need {self.connection_cooldown}s)")
                    return None
            
            # Create new connection
            event = threading.Event()
            self.connection_attempts[cache_key] = event
            self.last_connection_attempt[cache_key] = current_time
            
            try:
                logger.info(f"Creating broker for cache_key: {cache_key}")
                broker = create_func(*args, **kwargs)
                logger.info(f"Broker created: {broker}, type: {type(broker)}")
                if broker and hasattr(broker, 'connect'):
                    logger.info(f"Broker has connect method, calling connect()...")
                    # Check if already connected before calling connect()
                    is_already_connected = False
                    if hasattr(broker, 'is_connected'):
                        try:
                            is_already_connected = broker.is_connected()
                        except:
                            pass
                    
                    if is_already_connected:
                        # Already connected, just cache it
                        self._cleanup_expired()
                        self._cleanup_oldest()
                        
                        self.cache[cache_key] = CachedConnection(
                            broker=broker,
                            account_id=kwargs.get('account_id', cache_key),
                            last_used=time.time(),
                            created_at=time.time(),
                            is_connected=True
                        )
                        event.set()
                        return broker
                    else:
                        # Try to connect
                        logger.info(f"Calling broker.connect() for {cache_key}")
                        try:
                            connect_result = broker.connect()
                            logger.info(f"broker.connect() returned: {connect_result}")
                            if connect_result:
                                # Cache the connection
                                self._cleanup_expired()
                                self._cleanup_oldest()
                                
                                self.cache[cache_key] = CachedConnection(
                                    broker=broker,
                                    account_id=kwargs.get('account_id', cache_key),
                                    last_used=time.time(),
                                    created_at=time.time(),
                                    is_connected=True
                                )
                                event.set()
                                return broker
                            else:
                                # Connection failed - log details
                                logger.error(f"Broker connection failed for {cache_key}. Check broker logs for details.")
                                logger.error(f"broker.connect() returned False for {cache_key}")
                                if hasattr(broker, 'logger'):
                                    # The broker's logger should have logged the error
                                    pass
                                event.set()
                                return None
                        except Exception as conn_error:
                            logger.error(f"Exception during broker.connect() for {cache_key}: {conn_error}", exc_info=True)
                            event.set()
                            return None
                else:
                    event.set()
                    return broker
            except Exception as e:
                # Log at debug level to reduce noise (expected for timeouts)
                logger.debug(f"Broker connection failed for {cache_key}: {e}")
                event.set()
                return None
            finally:
                # Clean up event after a delay
                def cleanup_event():
                    time.sleep(1)
                    with self.lock:
                        self.connection_attempts.pop(cache_key, None)
                threading.Thread(target=cleanup_event, daemon=True).start()
    
    def invalidate(self, cache_key: str):
        """Remove a connection from cache."""
        with self.lock:
            if cache_key in self.cache:
                cached = self.cache.pop(cache_key)
                try:
                    if cached.broker and hasattr(cached.broker, 'disconnect'):
                        cached.broker.disconnect()
                except:
                    pass
    
    def clear(self):
        """Clear all cached connections."""
        with self.lock:
            for cached in self.cache.values():
                try:
                    if cached.broker and hasattr(cached.broker, 'disconnect'):
                        cached.broker.disconnect()
                except:
                    pass
            self.cache.clear()
            self.connection_attempts.clear()

# Global broker cache instance
_broker_cache = BrokerConnectionCache()

def get_broker_cache() -> BrokerConnectionCache:
    """Get the global broker connection cache."""
    return _broker_cache

