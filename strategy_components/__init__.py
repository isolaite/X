"""
Strategy Components Package - Modular strategy components that can be enabled/disabled.
All components adapted to use BrokerAdapter instead of direct MT5.
"""
from strategy_components.base_component import StrategyComponent
from strategy_components.regime_calculator import RegimeCalculator
from strategy_components.signal_generator import SignalGenerator
from strategy_components.trade_entry import TradeEntryComponent
from strategy_components.recovery_logic import RecoveryLogicComponent
from strategy_components.basket_manager import BasketManagerComponent
from strategy_components.exit_logic import ExitLogicComponent
from strategy_components.volume_calculator import VolumeCalculatorComponent
from strategy_components.market_conditions import MarketConditionsComponent
from strategy_components.component_manager import StrategyComponentManager
from strategy_components.economic_events import EconomicEventComponent

__all__ = [
    'StrategyComponent',
    'RegimeCalculator',
    'SignalGenerator',
    'TradeEntryComponent',
    'RecoveryLogicComponent',
    'BasketManagerComponent',
    'ExitLogicComponent',
    'VolumeCalculatorComponent',
    'MarketConditionsComponent',
    'StrategyComponentManager',
    'EconomicEventComponent'
]
