"""
Component Manager - Orchestrates all strategy components.
This is the "glue" that ties all components together.
Adapted to use BrokerAdapter instead of direct MT5.
"""
from typing import Dict, Any, Optional, Tuple
from core.broker_adapter import BrokerAdapter
from strategy_components import (
    RegimeCalculator,
    SignalGenerator,
    TradeEntryComponent,
    RecoveryLogicComponent,
    BasketManagerComponent,
    ExitLogicComponent,
    VolumeCalculatorComponent,
    MarketConditionsComponent
)
from strategy_components.economic_events import EconomicEventComponent


class StrategyComponentManager:
    """Manages all strategy components and provides unified interface."""
    
    def __init__(self, broker: BrokerAdapter, symbol: str, config: dict, logger, db_manager=None):
        self.broker = broker
        self.symbol = symbol
        self.config = config
        self.logger = logger
        self.db = db_manager
        
        # Initialize all components (they will need to be adapted to use broker adapter)
        # For now, pass broker as mt5_connection for backward compatibility during migration
        self.regime = RegimeCalculator(broker, symbol, config, logger)
        self.signals = SignalGenerator(broker, symbol, config, logger)
        self.entry = TradeEntryComponent(broker, symbol, config, logger)
        self.recovery = RecoveryLogicComponent(broker, symbol, config, logger)
        self.basket = BasketManagerComponent(broker, symbol, config, logger)
        self.exit = ExitLogicComponent(broker, symbol, config, logger)
        self.volume = VolumeCalculatorComponent(broker, symbol, config, logger)
        self.market = MarketConditionsComponent(broker, symbol, config, logger)
        
        # Economic events component (requires db_manager)
        self.economic_events = None
        if db_manager:
            self.economic_events = EconomicEventComponent(db_manager, logger)
        
        # Component registry for easy access
        self.components = {
            "regime": self.regime,
            "signals": self.signals,
            "entry": self.entry,
            "recovery": self.recovery,
            "basket": self.basket,
            "exit": self.exit,
            "volume": self.volume,
            "market": self.market,
            "economic_events": self.economic_events
        }
    
    def initialize(self, pip_size: float):
        """Initialize components that need additional setup."""
        self.signals.set_pip_size(pip_size)
        self.market.set_pip_size(pip_size)
        self.signals.load_ai_model()
    
    def get_component(self, name: str):
        """Get a component by name."""
        return self.components.get(name)
    
    def enable_component(self, name: str, enabled: bool = True):
        """Enable or disable a component."""
        component = self.components.get(name)
        if component:
            component.set_enabled(enabled)
        else:
            self.logger.warning(f"Component '{name}' not found")
    
    def get_all_status(self) -> Dict[str, Any]:
        """Get status of all components."""
        return {
            name: component.get_status() 
            for name, component in self.components.items()
        }
    
    def get_enabled_components(self) -> Dict[str, Any]:
        """Get only enabled components."""
        return {
            name: component 
            for name, component in self.components.items() 
            if component.is_enabled()
        }
    
    def update_regime(self):
        """Update regime calculation."""
        self.regime.update_regime()
    
    def get_current_regime(self) -> str:
        """Get current market regime."""
        return self.regime.current_regime
    
    def is_regime_confirmed(self) -> bool:
        """Check if regime is confirmed."""
        return self.regime.is_confirmed()
    
    def get_trends(self) -> Dict[str, str]:
        """Get all trend calculations."""
        # Use broker adapter to get timeframe constants
        timeframe_m10 = self.broker.get_timeframe_constant("M10")
        timeframe_h1 = self.broker.get_timeframe_constant("H1")
        timeframe_d1 = self.broker.get_timeframe_constant("D1")
        
        return {
            "s_trend": self.signals.calculate_trend(timeframe_m10),
            "z_trend": self.signals.calculate_trend(timeframe_h1),
            "r_trend": self.signals.calculate_trend(timeframe_d1)
        }
    
    def get_rapid_movement(self, minutes_to_check: int = 2) -> Tuple[str, float]:
        """Get rapid movement details."""
        return self.signals.get_rapid_movement(minutes_to_check)
    
    def get_market_context(self, macro_bias: int = 0) -> Dict[str, Any]:
        """Get comprehensive market context."""
        trends = self.get_trends()
        return self.signals.get_market_context(
            trends["s_trend"],
            trends["z_trend"],
            trends["r_trend"],
            self.get_current_regime(),
            macro_bias
        )
    
    def get_rapid_movement(self, minutes: int = 2) -> tuple[str, float]:
        """Get rapid movement detection."""
        return self.signals.get_rapid_movement(minutes)
    
    def calculate_ts_volume(self, ti_volume: float) -> float:
        """Calculate TS volume."""
        return self.volume.calculate_ts_volume(ti_volume)
    
    def should_close_basket(self, total_profit: float, trade_count: int) -> bool:
        """Check if basket should be closed."""
        return self.basket.should_close_basket(total_profit, trade_count)
    
    def get_basket_target(self, trade_count: int) -> float:
        """Get basket profit target."""
        return self.basket.get_basket_target(trade_count)
    
    def should_exit_profit(self, floating_pl: float, has_ts: bool, initial_balance: float) -> bool:
        """Check profit exit conditions."""
        return self.exit.should_exit_profit(floating_pl, has_ts, initial_balance)
    
    def should_exit_loss(self, daily_loss: float, max_daily_loss_threshold: float) -> bool:
        """Check loss exit conditions."""
        return self.exit.should_exit_loss(daily_loss, max_daily_loss_threshold)
    
    def is_market_safe(self) -> bool:
        """Check if market is safe for trading."""
        return self.market.is_market_safe()
    
    def is_market_open(self) -> bool:
        """Check if market is open."""
        return self.market.is_market_open()
    
    def is_recent_volatility_low(self) -> bool:
        """Check if volatility is low."""
        return self.market.is_recent_volatility_low()
    
    # --- Economic Events Methods ---
    
    def get_economic_signal(self) -> Optional[Dict[str, Any]]:
        """
        Get trading signal from economic events.
        
        Returns:
            Dict with direction, confidence, volume_multiplier, events, reason
            or None if no signal.
        """
        if not self.economic_events:
            return None
        return self.economic_events.get_economic_signal()
    
    def is_high_impact_event_pending(self) -> Tuple[bool, Optional[str]]:
        """
        Check if a high-impact economic event is about to be released.
        
        Returns:
            (should_pause: bool, event_name: str or None)
        """
        if not self.economic_events:
            return False, None
        return self.economic_events.is_high_impact_event_pending()
    
    def get_economic_events_status(self) -> Dict[str, Any]:
        """Get status of economic events component."""
        if not self.economic_events:
            return {'enabled': False, 'reason': 'No db_manager provided'}
        return self.economic_events.get_status()

