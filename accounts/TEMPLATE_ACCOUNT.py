"""
Template Account Logic File for Manipulai
Shows how to adapt account files from PRINCESS_LIVE to use BrokerAdapter.

KEY CHANGES FROM PRINCESS_LIVE:
1. Change constructor: mt5_connection → broker_adapter: BrokerAdapter
2. Replace self.mt5 with self.broker throughout
3. Update RiskManager/PositionManager initialization
4. Update StrategyComponentManager initialization
5. Replace MT5 calls with broker adapter calls
6. Update DEFAULT_CONFIG timeframe constants to strings
"""

import sys
import os
from pathlib import Path

# Add project root to path
_current_dir = Path(__file__).resolve().parent
_root_dir = _current_dir.parent
if str(_root_dir) not in sys.path:
    sys.path.insert(0, str(_root_dir))

from datetime import datetime, timedelta, timezone
import logging
import json

# Import core modules (adapted for broker adapter)
from core.broker_adapter import BrokerAdapter, OrderDirection
from core.postgres_manager import PostgresManager
from core.risk_manager import RiskManager
from core.position_manager import PositionManager
from core.circuit_breakers import CircuitBreakers
from core.silent_mode import SilentMode
from core.decision_logger import DecisionLogger
from strategy_components.component_manager import StrategyComponentManager

# Optional: Telegram integration (if needed)
# from core.telegram_manager import TelegramIntegration


# Default configuration - UPDATE TIMEFRAME CONSTANTS TO STRINGS
DEFAULT_CONFIG = {
    # --- Regime Filter ---
    "InpRegimeMAFastPeriod": 50,
    "InpRegimeMASlowPeriod": 200,
    "InpRegimeTimeframe": "D1",  # CHANGED: Was mt5.TIMEFRAME_D1, now string
    # --- ADX Filter ---
    "InpADXPeriod": 14,
    "InpADXTrendThreshold": 20.0,
    # --- Magic Numbers ---
    "InpTiMagic": 1000,
    "InpTsMagic": 2000,
    "InpNewsMagic": 3000,
    # --- TI Trade Settings ---
    "InpTiRiskPercent": 1.0,
    "InpTiStopPips": 350.0,
    "InpTiVirtualStopPips": 200.0,
    # --- TS (Recovery) Trade Settings ---
    "InpTsRiskPercent": 2.0,
    "InpTsStopPips": 100.0,
    "InpTsPreemptiveThreshold": 0.65,
    "InpTsFailsafePercent": 0.85,
    "InpRRRatio": 2.0,
    # --- Risk Management ---
    "InpAggressiveModeThreshold": 1000.0,
    "InpAggressiveTiRiskPercent": 10.0,
    "InpAggressiveTsRiskPercent": 10.0,
    "InpMaxDailyLossPercent": 2000.0,
    "InpMaxHedgeTrades": 4,
    # --- Trend Calculation ---
    "InpFastEMAPeriod": 12,
    "InpSlowEMAPeriod": 26,
    # --- RSI Indicator ---
    "InpRsiPeriod": 14,
    # --- Component Enable/Disable ---
    "ComponentRegimeEnabled": True,
    "ComponentSignalsEnabled": True,
    "ComponentEntryEnabled": True,
    "ComponentRecoveryEnabled": True,
    "ComponentBasketEnabled": True,
    "ComponentExitEnabled": True,
    "ComponentVolumeEnabled": True,
    "ComponentMarketEnabled": True,
    # Add more config as needed...
}


class LogicV9AdvancedRegime:
    """
    Trading bot logic adapted for Manipulai with BrokerAdapter.
    """

    def __init__(
        self,
        broker_adapter: BrokerAdapter,  # CHANGED: Was mt5_connection
        symbol: str,
        config: dict,
        logger: logging.Logger,
        db_manager: PostgresManager,
        decision_logger: DecisionLogger,
        telegram_token: str = "",
        telegram_chat_id: str = ""
    ):
        # CHANGED: Use broker_adapter instead of mt5_connection
        self.broker = broker_adapter  # or self.broker_adapter
        self.symbol = symbol
        self.config = config
        self.name = "logic_v9_AdvancedRegime"
        self.logger = logger
        self.db = db_manager
        self.decision_logger = decision_logger

        # Initialize pip_size early
        self.pip_size = 0.01  # Default, will be recalculated in _initial_setup

        # CHANGED: Initialize core modules with broker_adapter
        # self.telegram = TelegramIntegration(telegram_token, telegram_chat_id, logger)  # Optional
        self.risk_manager = RiskManager(broker_adapter, symbol, self.pip_size, logger)  # CHANGED
        self.position_manager = PositionManager(broker_adapter, symbol, logger)  # CHANGED
        
        # Circuit breakers (no changes needed)
        def close_all_callback(reason: str):
            self._close_all_trades_on_symbol(reason)
        def set_trading_callback(enabled: bool):
            self.set_trading_enabled(enabled)
        
        self.circuit_breakers = CircuitBreakers(
            logger,
            lambda msg: self.logger.info(f"Alert: {msg}"),  # Simplified alert callback
            close_all_callback,
            set_trading_callback
        )
        
        # Silent mode (no changes needed)
        def save_silent_callback(enabled: bool, tickets: list):
            payload = {
                "silent_mode_enabled": enabled,
                "silent_tickets": tickets,
            }
            update_data = {"silent_state_json": json.dumps(payload)}
            try:
                # Update database (adjust based on your DB interface)
                self.db.table('bot_config').update(update_data) \
                    .eq('strategy_name', self.name) \
                    .eq('symbol', self.symbol) \
                    .execute()
            except Exception as e:
                self.logger.error(f"Could not update silent state in DB: {e}")
        
        self.silent_mode = SilentMode(logger, save_silent_callback)
        
        # CHANGED: Initialize Strategy Components with broker_adapter
        self.components = StrategyComponentManager(
            broker_adapter,  # CHANGED: Was mt5_connection
            symbol,
            config,
            logger,
            db_manager=db_manager
        )
        
        # Initialize state variables
        self.trading_is_globally_enabled = True
        self.manual_pause_active = False
        self.silent_trades: set[int] = set()
        self.current_equity = 0.0
        self.initial_balance = 0.0
        self.account_currency = ""
        
        # Initialize components
        self._initial_setup()

    def _initial_setup(self):
        """Initial setup - adapted for broker adapter."""
        self.logger.info("Initializing...")

        # CHANGED: Get account info via broker adapter
        account_info = self.broker.get_account_info()
        if not account_info:
            raise ConnectionError("Failed to get account info from broker.")
        
        self.account_currency = account_info.currency
        self.initial_balance = account_info.balance
        self.current_equity = account_info.equity
        self.logger.info(f"Account Currency: {self.account_currency}, Balance: {self.initial_balance:.2f}, Equity: {self.current_equity:.2f}")
        
        # Initialize components with pip_size
        self.components.initialize(self.pip_size)
        
        # CHANGED: Get symbol info via broker adapter
        symbol_info = self.broker.get_symbol_info(self.symbol)
        if not symbol_info:
            self.logger.error("Failed to get symbol info, cannot calculate pip size.")
            self.pip_size = 0.01
        else:
            point_size = symbol_info.point
            points_per_pip = 10 if symbol_info.digits in [3, 5] else 1
            self.pip_size = points_per_pip * point_size
        
        # Update risk manager with correct pip size
        self.risk_manager.pip_size = self.pip_size
        
        self.logger.info("Initialization complete.")

    def _get_positions(self, include_silent: bool = False):
        """Get positions - adapted for broker adapter."""
        # CHANGED: Use position_manager which uses broker adapter
        return self.position_manager.get_positions(
            symbol=self.symbol,
            include_silent=include_silent,
            silent_trades=self.silent_trades if not include_silent else None
        )

    def _close_all_trades_on_symbol(self, reason: str):
        """Close all trades - adapted for broker adapter."""
        # CHANGED: Use position_manager
        self.position_manager.close_all_positions(reason, include_silent=False, silent_trades=self.silent_trades)

    def set_trading_enabled(self, enabled: bool):
        """Enable/disable trading."""
        self.trading_is_globally_enabled = enabled
        self.logger.info(f"Trading {'ENABLED' if enabled else 'DISABLED'}")

    def set_manual_pause(self, paused: bool):
        """Set manual pause state."""
        self.manual_pause_active = paused
        self.logger.info(f"Manual pause {'ACTIVE' if paused else 'INACTIVE'}")

    def trigger_force_execution(self, direction: str, silent: bool = False):
        """Force execute a trade - adapted for broker adapter."""
        if not self.broker.is_connected():
            return {"blocked": "Not connected to broker"}
        
        # CHANGED: Use broker adapter to place order
        order_direction = OrderDirection.BUY if direction.upper() == "BUY" else OrderDirection.SELL
        
        # Calculate volume (simplified - use your actual volume calculation)
        volume = 0.01  # Default, should calculate based on risk
        
        result = self.broker.place_order(
            symbol=self.symbol,
            direction=order_direction,
            volume=volume,
            magic=self.config["InpTiMagic"] if not silent else self.config.get("InpNewsMagic", 3000),
            comment="Force execution"
        )
        
        if result.success:
            if silent and result.ticket:
                self.silent_trades.add(result.ticket)
            return {"deal_ticket": result.ticket}
        else:
            return {"blocked": result.error}

    # Add more methods as needed...
    # All MT5 calls should be replaced with broker adapter calls:
    # - self.mt5.account_info() → self.broker.get_account_info()
    # - self.mt5.symbol_info() → self.broker.get_symbol_info()
    # - self.mt5.symbol_info_tick() → self.broker.get_tick()
    # - self.mt5.copy_rates_from_pos() → self.broker.get_rates()
    # - self.mt5.positions_get() → self.broker.get_positions()
    # - self.mt5.order_send() → self.broker.place_order()
    # - mt5.POSITION_TYPE_BUY → OrderDirection.BUY
    # - mt5.TIMEFRAME_M5 → self.broker.get_timeframe_constant("M5")

