"""
Broker Adapter - Abstract interface for broker connectivity.
Allows switching between MT5, cTrader, and other brokers without changing bot logic.
"""
from abc import ABC, abstractmethod
from typing import Optional, List, Dict, Any
from dataclasses import dataclass
from enum import Enum


class OrderDirection(Enum):
    BUY = "BUY"
    SELL = "SELL"


@dataclass
class AccountInfo:
    """Account information from broker."""
    login: int
    balance: float
    equity: float
    margin: float
    margin_free: float
    margin_level: float
    currency: str
    server: str
    leverage: int


@dataclass
class SymbolInfo:
    """Symbol information from broker."""
    name: str
    point: float
    digits: int
    volume_min: float
    volume_max: float
    volume_step: float
    trade_stops_level: int
    spread: int
    contract_size: float


@dataclass
class Tick:
    """Current tick data."""
    symbol: str
    time: int
    bid: float
    ask: float
    last: float
    volume: int


@dataclass
class Candle:
    """OHLCV candle data."""
    time: int
    open: float
    high: float
    low: float
    close: float
    volume: int
    spread: int


@dataclass
class Position:
    """Open position information."""
    ticket: int
    symbol: str
    type: int  # 0=BUY, 1=SELL
    volume: float
    price_open: float
    price_current: float
    profit: float
    swap: float
    sl: float
    tp: float
    time: int
    magic: int
    comment: str


@dataclass
class OrderResult:
    """Result of placing an order."""
    success: bool
    ticket: Optional[int] = None
    error: Optional[str] = None


class BrokerAdapter(ABC):
    """
    Abstract broker adapter interface.
    All broker-specific implementations must inherit from this class.
    """
    
    @abstractmethod
    def connect(self) -> bool:
        """Connect to broker. Returns True if successful."""
        pass
    
    @abstractmethod
    def disconnect(self) -> bool:
        """Disconnect from broker. Returns True if successful."""
        pass
    
    @abstractmethod
    def is_connected(self) -> bool:
        """Check if connected to broker."""
        pass
    
    @abstractmethod
    def get_account_info(self) -> Optional[AccountInfo]:
        """Get account information."""
        pass
    
    @abstractmethod
    def get_symbol_info(self, symbol: str) -> Optional[SymbolInfo]:
        """Get symbol information."""
        pass
    
    @abstractmethod
    def get_tick(self, symbol: str) -> Optional[Tick]:
        """Get current tick for symbol."""
        pass
    
    @abstractmethod
    def get_rates(self, symbol: str, timeframe: int, count: int, start_pos: int = 0) -> Optional[List[Candle]]:
        """
        Get historical candle data.
        Args:
            symbol: Trading symbol
            timeframe: Timeframe constant (M1, M5, H1, D1, etc.)
            count: Number of candles to retrieve
            start_pos: Starting position (0 = most recent)
        """
        pass
    
    @abstractmethod
    def get_positions(self, symbol: Optional[str] = None, ticket: Optional[int] = None) -> List[Position]:
        """Get open positions. Filter by symbol or ticket if provided."""
        pass
    
    @abstractmethod
    def get_position_by_ticket(self, ticket: int) -> Optional[Position]:
        """Get position by ticket ID."""
        pass
    
    @abstractmethod
    def place_order(
        self,
        symbol: str,
        direction: OrderDirection,
        volume: float,
        sl: Optional[float] = None,
        tp: Optional[float] = None,
        magic: Optional[int] = None,
        comment: str = ""
    ) -> OrderResult:
        """Place a market order."""
        pass
    
    @abstractmethod
    def modify_position(
        self,
        ticket: int,
        sl: Optional[float] = None,
        tp: Optional[float] = None
    ) -> bool:
        """Modify position SL/TP."""
        pass
    
    @abstractmethod
    def close_position(self, ticket: int, volume: Optional[float] = None) -> bool:
        """Close position (or partial close if volume specified)."""
        pass
    
    @abstractmethod
    def close_all_positions(self, symbol: Optional[str] = None) -> int:
        """Close all positions. Returns number of positions closed."""
        pass
    
    @abstractmethod
    def calculate_profit(
        self,
        symbol: str,
        direction: OrderDirection,
        volume: float,
        entry_price: float,
        exit_price: float
    ) -> float:
        """Calculate profit/loss for a trade."""
        pass
    
    @abstractmethod
    def calculate_margin(
        self,
        symbol: str,
        direction: OrderDirection,
        volume: float,
        price: float
    ) -> float:
        """Calculate margin required for a trade."""
        pass
    
    @abstractmethod
    def get_timeframe_constant(self, timeframe_str: str) -> int:
        """
        Convert timeframe string to broker-specific constant.
        Examples: "M1" -> MT5.TIMEFRAME_M1 or cTrader equivalent
        """
        pass

