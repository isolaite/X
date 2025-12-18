"""
Core modules for manipulai trading bot.
"""
from .broker_adapter import BrokerAdapter, AccountInfo, SymbolInfo, Tick, Candle, Position, OrderResult, OrderDirection
from .mt5_adapter import MT5Adapter
from .ctrader_adapter import CTraderAdapter
from .risk_manager import RiskManager
from .position_manager import PositionManager
from .silent_mode import SilentMode
from .circuit_breakers import CircuitBreakers
from .postgres_manager import PostgresManager
from .decision_logger import DecisionLogger

# Optional imports (may not exist yet)
try:
    from .telegram_manager import TelegramIntegration
except ImportError:
    TelegramIntegration = None

try:
    from .ai_analyzer import AIAnalyzer
except ImportError:
    AIAnalyzer = None

try:
    from .economic_calendar import EconomicCalendar
except ImportError:
    EconomicCalendar = None

__all__ = [
    "BrokerAdapter", "AccountInfo", "SymbolInfo", "Tick", "Candle", "Position", "OrderResult", "OrderDirection",
    "MT5Adapter", "CTraderAdapter",
    "RiskManager", "PositionManager", "SilentMode", "CircuitBreakers", "PostgresManager", "DecisionLogger",
    "TelegramIntegration", "AIAnalyzer", "EconomicCalendar"
]
