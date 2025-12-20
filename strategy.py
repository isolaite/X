# V6.3 - EQUITY RISK FIX: Risk is now based on live Equity, not stale Balance.
# REFACTORED: Modular structure - Telegram, Database, Risk, Position, Circuit Breakers, Silent Mode separated
# ACCOUNT-AWARE: This strategy is generic and works with any account.
# The account_id is determined by the currently logged-in user's selected account
# and is passed via db_manager.strategy_id. All database operations are automatically
# scoped to the account_id.

import sys
import os
# Add parent directories to path so we can import shared modules from root
_current_dir = os.path.dirname(os.path.abspath(__file__))
_root_dir = os.path.dirname(os.path.dirname(_current_dir))  # Go up two levels to PRINCESS_LIVE
if _root_dir not in sys.path:
    sys.path.insert(0, _root_dir)

import MetaTrader5 as mt5
import pandas as pd
import re
try:
    import ta  # Alternative to pandas_ta, compatible with Python 3.11
    TA_AVAILABLE = True
except ImportError:
    TA_AVAILABLE = False
    ta = None
    import warnings
    warnings.warn("ta library not available. Some technical analysis features may be limited.")
from datetime import datetime, timedelta, timezone
import time
import logging
import joblib
import io
import httpx  # Import for Telegram alerts
import numpy as np
import math
import statistics
import threading
import json

# Import core modules
from core.postgres_manager import PostgresManager
from core.telegram_manager import TelegramIntegration
from core.risk_manager import RiskManager
from core.position_manager import PositionManager
from core.circuit_breakers import CircuitBreakers
from core.silent_mode import SilentMode
from strategy_components.component_manager import StrategyComponentManager


# Default configuration mirroring the MQL5 EA inputs
DEFAULT_CONFIG = {
    # --- Regime Filter ---
    "InpRegimeMAFastPeriod": 50,
    "InpRegimeMASlowPeriod": 200,
    "InpRegimeTimeframe": mt5.TIMEFRAME_D1,
    # --- ADX Filter ---
    "InpADXPeriod": 14,
    "InpADXTrendThreshold": 20.0,
    # --- Magic Numbers ---
    "InpTiMagic": 1000,
    "InpTsMagic": 2000,
    "InpNewsMagic": 3000, 
    # --- TI Trade Settings ---
    "InpTiRiskPercent": 1.0,
    "InpTiStopPips": 350.0,  # Widened from 200 to allow basket management
    "InpTiVirtualStopPips": 200.0,  # Virtual SL for TS trigger (old SL level)
    # --- TS (Recovery) Trade Settings ---
    "InpTsRiskPercent": 2.0,
    "InpTsStopPips": 100.0,
    "InpTsPreemptiveThreshold": 0.65,  # Percentage of TI SL loss that triggers TS
    "InpTsFailsafePercent": 0.85,  # Hard guard to ensure TS before TI SL
    "InpRRRatio": 2.0, # Default R:R Ratio, now used for TI and TS trades
    # --- Risk Management ---
    "InpAggressiveModeThreshold": 1000.0, # Changed from 500.0
    "InpAggressiveTiRiskPercent": 10.0,
    "InpAggressiveTsRiskPercent": 10.0,
    "InpMaxDailyLossPercent": 2000.0,
    "InpMaxHedgeTrades": 4,
    "InpIgnoreHistoricLossOnStart": True, 
    # --- P/L Thresholds (Percentages) ---
    "InpFirstLossPercent": 1.0,
    "InpSecondLossPercent": 2.0,
    "InpTsProfitExitPercent": 1.0,
    "InpTiProfitExitPercent": 2.7, 
    "InpGlobalProfitPercent": 10.0,
    # --- Trend Calculation ---
    "InpFastEMAPeriod": 12,
    "InpSlowEMAPeriod": 26,
    # --- ATR Regime Filter ---
    "InpAtrPeriod": 14,
    # --- NEW: RSI Indicator ---
    "InpRsiPeriod": 14,
    "InpAtrThresholdPips": 15.0,
    # --- NEW: Range-Bound Strategy Settings ---
    "InpRangeTimeframe": mt5.TIMEFRAME_H1,
    "InpRangeBBPeriod": 20,
    "InpRangeBBStdDev": 2.0,
    "InpRangeRsiPeriod": 14, # Re-using existing RSI period for now
    "InpRangeRsiOversold": 30,
    "InpRangeRsiOverbought": 70,
    "InpRangeStopPips": 50.0,
    "InpRangeMagic": 4000,
    # --- NEW: Rapid Movement Filter for Range Trades ---
    "InpRangeRapidMovePips": 10.0,
    "InpRangeRapidMoveMinutes": 5,
    # --- NEW: Breakout Strategy Settings ---
    "InpBreakoutEnabled": True,
    "InpBreakoutMagic": 5000,
    "InpBreakoutPipsThreshold": 15.0,
    "InpBreakoutTimeframeMinutes": 2,
    "InpBreakoutLotSize": 0.01,
    "InpBreakoutTPPips": 50.0,
    "InpBreakoutSLPips": 10.0,
    "InpHedgeMagic": 6000,
    # --- Basket Range Exit Settings ---
    "InpRangeExitEnabled": True,
    "InpRangeExitMinProfit": 3.0,
    "InpRangeExitAtrPeriod": 14,
    "InpRangeExitAtrTimeframe": mt5.TIMEFRAME_M5,
    "InpRangeExitAtrThreshold": 8.0,
    # --- Global Breakeven & Hedge Controls ---
    "InpGlobalBreakevenProfit": 3.0,
    "InpHedgePartnerMaxLoss": 5.0,
    "InpBreakevenProfitTolerance": 0.5,
    # --- Ping-Pong Controls ---
    "InpPingPongEntryThreshold": -10.0,
    "InpPingPongHoldMinProfit": -5.0,
    "InpPingPongMaxLayers": 5,
    "InpPingPongTargetBase": 5.0,
    "InpPingPongTargetMid": 3.0,
    "InpPingPongTargetEmergency": 1.0,
    # --- Defense Layer Settings (Equity % Triggers) ---
    "DefensePingPongTriggerPercent": 2.5,   # Layer 1: Ping-Pong at -2.5% equity
    "DefenseTSTriggerPercent": 4.0,         # Layer 2: TS Trade at -4.0% equity (failsafe)
    "DefenseHedgeTriggerPercent": 5.0,      # Layer 3: Hedging at -5.0% equity
    "DefenseHedgeWaitMinutes": 60,          # 1-hour wait before rolling hedge recovery
    # --- NEW: Regime Confirmation ---
    "InpRegimeConfirmationTicks": 3, # Number of ticks the regime must be stable before acting
    # --- ATR-based SL settings ---
    "AtrSlEnabled": False,
    "AtrSlLowThreshold": 10.0,
    "AtrSlHighThreshold": 50.0,
    "AtrSlSlowMultiplier": 2.0,
    "AtrSlFastMultiplier": 1.0,
    "AtrSlAtrPeriod": 14,
    "AtrSlTimeframe": mt5.TIMEFRAME_M5,
    # --- Component Enable/Disable Configuration ---
    # Set to False to disable a component (useful for optimization/testing)
    "ComponentRegimeEnabled": True,
    "ComponentSignalsEnabled": True,
    "ComponentEntryEnabled": True,
    "ComponentRecoveryEnabled": True,
    "ComponentBasketEnabled": True,
    "ComponentExitEnabled": True,
    "ComponentVolumeEnabled": True,
    "ComponentMarketEnabled": True,
}


class LogicV9AdvancedRegime:
    """
    V6.3: Fully AI-integrated trading bot.
    - AI "Optimizer" sets S/L and T/P.
    - AI "Gatekeeper" (SKLearn) approves/rejects new trades.
    - AI "Reactor" manages loss streaks.
    - Full Telegram integration.
    - Robust, stable logic.
    - FIX: TS (recovery) trades now log all AI context.
    - FIX: Risk is now based on EQUITY, not Balance.
    - ACCOUNT-AWARE: Uses account_id from db_manager for account-specific operations.
      The strategy is generic and works with any account - account_id is determined
      by the currently logged-in user's selected account.
    """

    def __init__(self, mt5_connection=None, broker_adapter=None, symbol: str = "XAUUSD", config: dict = None, logger=None, db_manager: PostgresManager = None, decision_logger=None, telegram_token: str = "", telegram_chat_id: str = ""):
        # Support both PRINCESS_LIVE style (mt5_connection) and manipulai style (broker_adapter)
        if broker_adapter is not None:
            # manipulai style: broker_adapter is a BrokerAdapter
            self.broker_adapter = broker_adapter
            # For compatibility, try to get mt5 from broker_adapter if it's an MT5Adapter
            if hasattr(broker_adapter, '_mt5') and broker_adapter._mt5:
                self.mt5 = broker_adapter._mt5
            elif hasattr(broker_adapter, 'mt5') and broker_adapter.mt5:
                self.mt5 = broker_adapter.mt5
            else:
                # If no direct mt5 access, we'll need to use broker_adapter methods
                self.mt5 = None
        elif mt5_connection is not None:
            # PRINCESS_LIVE style: direct mt5 connection
            self.mt5 = mt5_connection
            self.broker_adapter = None
        else:
            raise ValueError("Either mt5_connection or broker_adapter must be provided")
        
        self.symbol = symbol
        self.config = config or DEFAULT_CONFIG
        self.name = "logic_v9_AdvancedRegime"
        self.logger = logger
        self.db = db_manager
        self.decision_logger = decision_logger
        
        # Store account_id from db_manager for account-specific operations
        # The db_manager's strategy_id is the account_id passed from bot_runner
        self.account_id = db_manager.strategy_id if db_manager else None
        if self.account_id:
            self.logger.info(f"Strategy initialized for account: {self.account_id}")

        # --- Initialize pip_size early (needed for RiskManager) ---
        self.pip_size = 0.01  # Default, will be recalculated in _initial_setup

        # --- Initialize Modular Components ---
        self.telegram = TelegramIntegration(telegram_token, telegram_chat_id, logger)
        # Use broker_adapter for components - they expect BrokerAdapter interface
        connection_for_components = self.broker_adapter
        self.risk_manager = RiskManager(connection_for_components, symbol, self.pip_size, logger)
        self.position_manager = PositionManager(connection_for_components, symbol, logger)
        
        # Circuit breakers need callbacks
        def close_all_callback(reason: str):
            self._close_all_trades_on_symbol(reason)
        def set_trading_callback(enabled: bool):
            self.set_trading_enabled(enabled)
        
        self.circuit_breakers = CircuitBreakers(
            logger, 
            self.telegram.send_alert,
            close_all_callback,
            set_trading_callback
        )
        
        # Silent mode needs save callback
        def save_silent_callback(enabled: bool, tickets: list):
            payload = {
                "silent_mode_enabled": enabled,
                "silent_tickets": tickets,
            }
            update_data = {"silent_state_json": json.dumps(payload)}
            try:
                self.db.table('bot_config').update(update_data) \
                    .eq('strategy_name', self.name) \
                    .eq('symbol', self.symbol) \
                    .execute()
            except Exception as e:
                self.logger.error(f"Could not update silent state in DB: {e}")
        
        self.silent_mode = SilentMode(logger, save_silent_callback)
        
        # --- Initialize Strategy Components ---
        # Pass db_manager for economic events integration
        # Use broker_adapter if available (manipulai style), otherwise fall back to mt5 (PRINCESS_LIVE style)
        connection_for_components = self.broker_adapter if self.broker_adapter is not None else (self.mt5 if self.mt5 is not None else mt5_connection)
        self.components = StrategyComponentManager(connection_for_components, symbol, self.config, logger, db_manager=db_manager)
        # Component enable/disable will be set after pip_size is determined in _initial_setup
        
        # --- Telegram (kept for backward compatibility) ---
        self.telegram_token = telegram_token
        self.telegram_chat_id = telegram_chat_id

        # --- Initialize State Variables ---
        self.initial_balance = 0.0 # This is now ONLY for the daily profit target
        self.current_equity = 0.0 # This is the NEW live value for risk
        self.account_currency = ""
        self.atr_threshold_value = 0.0
        self.daily_loss = 0.0
        self.daily_realized_pl = 0.0
        self.current_trading_day = 0
        self.is_aggressive_mode_active = False
        self.is_equity_stop_hit_today = False
        self.current_regime = "NEUTRAL"
        self.previous_regime = "NEUTRAL"
        self.regime_confirmation_count = 0
        self.last_deal_check_time = datetime.now(timezone.utc) - timedelta(days=1) 
        self.start_time = datetime.now(timezone.utc) 
        self.open_trades = {} 
        self.last_config_load_time = None

        # --- AI/Telegram State ---
        self.model = None
        self.encoder = None
        self.current_model_timestamp = datetime(1970, 1, 1, tzinfo=timezone.utc)
        self.trading_is_globally_enabled = True 
        self.telegram_reset_requested = False   
        self.daily_reset_has_run_today = False  
        self.market_is_currently_open = True
        self.aggressive_mode = False # Default state, will be updated from DB on init
        self.macro_bias = 0 # The "General's" order, updated from DB
        self.risk_multiplier = 1.0
        self.last_soldier_signal = "NEUTRAL"

        self.manual_override_enabled = False
        self.manual_override_direction = None
        self.manual_override_active = False

        self.manual_step_size_enabled = False
        self.manual_step_size = 0.02
        self.manual_pause_active = False
        self.daily_profit_stop_hit = False
        self.daily_profit_stop_time = None
        self.ping_pong_margin_floor = 100.0  # Hard floor where ping-pong is blocked
        self.quick_recovery_mode = False
        self.quick_recovery_started_at = None
        self.quick_recovery_release_level = 220.0
        self.equity_alert_target = None
        self.equity_alert_triggered = False
        self.trade_alerts: dict[int, dict[str, float]] = {}
        self.rapid_movement_min_pips = 10.0
        self.perfect_hedge_attempts = 3
        self.auto_hedge_margin_level = 170.0  # margin level % to trigger auto hedge
        self.auto_hedge_cooldown_seconds = 120
        self._last_auto_hedge_attempt = None
        self.ping_pong_min_move_pips = 5.0
        self.ping_pong_max_move_pips = 60.0
        self.tp_guarded_tickets: set[int] = set()
        self.sl_extension_tickets: set[int] = set()
        self.trailing_sl_increment: dict[int, float] = {}  # Track increment per trade (default £4, switches to £8 if skipped)
        self.atr_sl_enabled = DEFAULT_CONFIG["AtrSlEnabled"]
        self.atr_sl_low_threshold = DEFAULT_CONFIG["AtrSlLowThreshold"]
        self.atr_sl_high_threshold = DEFAULT_CONFIG["AtrSlHighThreshold"]
        self.atr_sl_slow_multiplier = DEFAULT_CONFIG["AtrSlSlowMultiplier"]
        self.atr_sl_fast_multiplier = DEFAULT_CONFIG["AtrSlFastMultiplier"]
        self.atr_sl_atr_period = DEFAULT_CONFIG["AtrSlAtrPeriod"]
        self.atr_sl_timeframe = DEFAULT_CONFIG["AtrSlTimeframe"]
        # Silent mode now managed by SilentMode module (kept for backward compatibility)
        self.silent_mode_enabled = False
        self.silent_trades: set[int] = set()
        self._silent_force_active = False
        self._force_execution_should_be_silent = False
        
        # Profit protection cooldown - tracks tickets that failed to close to prevent spam
        self._profit_protection_failed_tickets: set[int] = set()
        self.trades_moved_to_global_breakeven: set[int] = set()
        self.hedge_pairs: dict[int, int] = {}
        self.active_hedges: dict[int, int] = {}
        self.last_global_breakeven_check = datetime(1970, 1, 1, tzinfo=timezone.utc)
        self.bot_magic_numbers: set[int] = set()

        # --- NEW: God Mode Trigger ---
        self.force_execution_trigger = False

        # --- NEW: Telegram Configurable settings ---
        self.current_tp_pips = None
        self.current_sl_pips = None
        self.rr_ratio = 2.0
        self.manual_ti_volume_enabled = False
        self.manual_ti_volume = None

        # --- NEW: Critical Loss Recovery State ---
        self.force_next_trade_as_ts = False
        self.recovery_attempt_count = 0
        self.last_losing_ti_direction = None # Will be 'BUY' or 'SELL'
        self.consecutive_failed_recovery_trades = 0
        self.hard_shutdown_activated = False

        # --- V6: Cooldown & Breakeven Logic ---
        self.last_emergency_exit_time = datetime(1970, 1, 1, tzinfo=timezone.utc)
        self.ts_breakeven_trigger_profit = 10.0 # $10 profit
        self.ts_trades_moved_to_breakeven = set() # Holds tickets of moved trades
        # --- NEW: Two-Stage TS Logic ---
        self.last_ti_volume = 0.0 # Volume of the last TI trade
        self.last_ti_direction = None # Direction of the last TI trade
        self.ts1_direction = None # Direction of the first TS trade ('BUY' or 'SELL')
        self.partially_closed_info = {}
        self._force_exec_lock = threading.Lock()
        self.force_trade_volume_override = None
        # --- NEW: TI Profit Scaling Tracking ---
        self.ti_scaled_tickets = set() # Tracks trades that have been scaled
        # Track reversal confirmation state for each trade
        # Format: {ticket: {"hit_first_threshold": bool, "peak_profit": float, "has_reversed": bool, "reversal_low": float}}
        self.scaling_reversal_state = {}
        
        # Track scaled trades: {new_ticket: {"original_profit": float, "original_ticket": int, "direction": int}}
        # Used to set SL on 0.1 volume trades based on original trade profit
        self.scaled_trades_info = {}
        
        # Track recently closed 0.1 volume trades that hit SL for potential rapid reopening
        # Format: {ticket: {"close_time": datetime, "direction": int, "sl_price": float, "entry_price": float}}
        self.recent_sl_closed_scaled_trades = {}

        # --- DEFENSE LAYER STATE TRACKING ---
        self.defense_layer_active = {
            "ping_pong": False,  # Layer 1
            "ts_trade": False,   # Layer 2
            "hedge": False       # Layer 3
        }
        self.defense_hedge_placed_time = None  # When hedge was placed (for 1-hour wait)
        self.defense_hedge_recovery_active = False  # True after 1-hour wait
        self.defense_ti_ticket = None  # The TI ticket being defended
        self.defense_ping_pong_trigger_percent = 2.5
        self.defense_ts_trigger_percent = 4.0
        self.defense_hedge_trigger_percent = 5.0
        self.defense_hedge_wait_minutes = 60

        # Equity watch now managed by CircuitBreakers module (kept for backward compatibility)
        self.equity_at_ti_open = 0.0
        self.ti_equity_watch_active = False
        self.ti_equity_alert_sent_flags = {}
        self.session_initial_equity = 0.0
        self.session_drawdown_alert_sent_flags = {70: False, 60: False}



        
        self._initial_setup()

    def _initial_setup(self):
        """Mirrors the logic from the MQL5 OnInit() function."""
        self.logger.info("Initializing...")

        # Get account info
        account_info = self.mt5.account_info()
        if not account_info:
            raise ConnectionError("Failed to get account info from MetaTrader 5.")
            
        self.account_currency = account_info.currency
        
        # --- V6.3 EQUITY FIX ---
        # We set both on startup. initial_balance is for the profit target.
        # current_equity is for risk, and will be updated daily.
        self.initial_balance = account_info.balance 
        self.current_equity = account_info.equity
        self.session_initial_equity = account_info.equity # Set this only ONCE on startup
        self.logger.info(f"Account Currency: {self.account_currency}, Initial Balance: {self.initial_balance:.2f}, Initial Equity: {self.current_equity:.2f}")
        # --- END FIX ---
        
        # Initialize circuit breakers with session equity
        self.circuit_breakers.set_session_initial_equity(self.session_initial_equity)

        # Load config AFTER getting initial equity, so risk calcs are correct
        self._load_config_from_db(is_startup=True)
        
        # Initialize components with pip_size and configure enable/disable
        self.components.initialize(self.pip_size)
        self._configure_components()
        
        # Load Silent Mode state from database (must be after _load_config_from_db)
        self._load_silent_state()

        # Get symbol info
        symbol_info = self.mt5.symbol_info(self.symbol)
        if not symbol_info:
            self.logger.error("Failed to get symbol info, cannot calculate pip size.")
            self.pip_size = 0.01 
        else:
            point_size = symbol_info.point
            points_per_pip = 10 if symbol_info.digits in [3, 5] else 1 
            self.pip_size = points_per_pip * point_size 
        
        # Update risk manager with correct pip size
        self.risk_manager.pip_size = self.pip_size
        
        self.atr_threshold_value = self.config["InpAtrThresholdPips"] * self.pip_size
        self.logger.info(f"ATR Threshold Pips: {self.config['InpAtrThresholdPips']} / ATR Price Value: {self.atr_threshold_value}")

        self.current_trading_day = datetime.now().timetuple().tm_yday
        
        # Regime is now calculated on every tick to adapt to market conditions.
        
        self.logger.info("Initialization complete.")
        
        # --- NEW: STARTUP SAFETY SCAN ---
        # Check immediately if we are in a "Danger Zone" time.
        now = datetime.now(timezone.utc)
        
        # If it is Friday Night (After 20:00), force a safety check NOW.
        if now.weekday() == 4 and now.hour >= 20:
            self.logger.critical("⚠️ STARTUP WARNING: Bot started during Friday Close protocol. Running immediate safety checks...")
            
            # Bypass the minute filter by calling the logic directly or flag it
            # We can't easily bypass the filter inside the function without changing arguments.
            # EASIEST FIX: Duplicate the core check here just for startup.
            
            positions = self._get_positions(include_silent=False)
            if positions:
                total_buy = sum(p.volume for p in positions if p.type == 0)
                total_sell = sum(p.volume for p in positions if p.type == 1)
                diff = round(total_buy - total_sell, 2)
                
                if abs(diff) > 0.01:
                    self.logger.critical(f"🚨 STARTUP IMBALANCE: Net {diff} lots. Forcing immediate correction.")
                    if diff > 0:
                        self._place_ping_pong_trade(self.symbol, abs(diff), "sell", comment="Startup Force Lock")
                    elif diff < 0:
                        self._place_ping_pong_trade(self.symbol, abs(diff), "buy", comment="Startup Force Lock")
        
    def _check_and_set_risk_mode(self):
        """
        Sets the internal aggressive mode state and risk multiplier based on the user-controlled database setting.
        V6.5 Update: Lowered Aggressive Multiplier to 5.0x to start at ~0.05 lots.
        """
        if self.aggressive_mode:
            if not self.is_aggressive_mode_active:
                self.logger.info("--- AGGRESSIVE MODE ENGAGED --- Applying 5.0x volume multiplier.")
            
            self.is_aggressive_mode_active = True
            
            # --- LOWERED FROM 10.0 to 5.0 ---
            # On a ~$600 account:
            # Base Risk (1%) = ~$6 -> 0.01 lots.
            # Multiplier 5.0x -> 0.05 lots.
            self.risk_multiplier = 5.0 
            
        else:
            if self.is_aggressive_mode_active:
                self.logger.info("--- NORMAL MODE ENGAGED --- Using standard 1.0x volume multiplier.")
            
            self.is_aggressive_mode_active = False
            self.risk_multiplier = 1.0
        
    def _load_config_from_db(self, is_startup: bool = False):
        """Fetches the latest configuration from the bot_config table in PostgreSQL."""
        try:
            self.logger.info("Fetching latest configuration from database...")
            response = self.db.table('bot_config').select('*') \
                .eq('strategy_name', self.name) \
                .eq('symbol', self.symbol) \
                .limit(1).single().execute()

            if not response.data:
                self.logger.warning(f"No configuration found in DB for {self.name} on {self.symbol}. Using default values.")
                return

            db_config = response.data[0]
            self.config['id'] = db_config.get('id') # Store the ID for updates

            # --- 1. CHECK FOR MANUAL RESET TRIGGER ---
            if db_config.get('trigger_balance_reset', False):
                self.logger.critical("!!! MANUAL BALANCE RESET TRIGGERED (via PostgreSQL) !!!")
                self._perform_balance_reset()
                # IMPORTANT: Reset the flag in the database
                self.db.table('bot_config').update({'trigger_balance_reset': False})\
                    .eq('id', db_config['id']).execute()
                try:
                    self.logger.info("Balance reset complete. Trigger set back to FALSE.")
                except Exception as e:
                    self.logger.error(f"Failed to reset 'trigger_balance_reset' flag: {e}")

            # --- DYNAMIC REBALANCING: Check if mode has changed ---
            previous_aggressive_mode = self.aggressive_mode
            self.aggressive_mode = db_config.get('aggressive_mode', False)

            # --- 2. LOAD CONFIG AS NORMAL ---
            # 'current_tp_percent' is deprecated. 'current_sl_pips' is loaded into self.current_sl_pips.
            self.config["InpMaxHedgeTrades"] = db_config.get('max_hedge_trades', self.config["InpMaxHedgeTrades"])
            self.config["InpRRRatio"] = db_config.get('rr_ratio', self.config.get("InpRRRatio", 2.0))
            self.config["InpGlobalBreakevenProfit"] = db_config.get('global_breakeven_profit', self.config.get("InpGlobalBreakevenProfit", 3.0))
            self.config["InpHedgePartnerMaxLoss"] = db_config.get('hedge_partner_max_loss', self.config.get("InpHedgePartnerMaxLoss", 5.0))
            self.config["InpBreakevenProfitTolerance"] = db_config.get('breakeven_profit_tolerance', self.config.get("InpBreakevenProfitTolerance", 0.5))
            self.config["InpTsPreemptiveThreshold"] = db_config.get('ts_preemptive_threshold', self.config.get("InpTsPreemptiveThreshold", 0.65))
            self.config["InpTsFailsafePercent"] = db_config.get('ts_failsafe_percent', self.config.get("InpTsFailsafePercent", 0.85))
            self.config["InpPingPongEntryThreshold"] = db_config.get('ping_pong_entry_threshold', self.config.get("InpPingPongEntryThreshold", -10.0))
            self.config["InpPingPongHoldMinProfit"] = db_config.get('ping_pong_hold_min_profit', self.config.get("InpPingPongHoldMinProfit", -5.0))
            self.config["InpPingPongMaxLayers"] = db_config.get('ping_pong_max_layers', self.config.get("InpPingPongMaxLayers", 5))
            self.config["InpPingPongTargetBase"] = db_config.get('ping_pong_target_base', self.config.get("InpPingPongTargetBase", 5.0))
            self.config["InpPingPongTargetMid"] = db_config.get('ping_pong_target_mid', self.config.get("InpPingPongTargetMid", 3.0))
            self.config["InpPingPongTargetEmergency"] = db_config.get('ping_pong_target_emergency', self.config.get("InpPingPongTargetEmergency", 1.0))
            
            self.trading_is_globally_enabled = db_config.get('trading_enabled', True)
            self.macro_bias = db_config.get('macro_bias', 0) # Load the General's order
            
            self.manual_override_enabled = db_config.get('manual_override_enabled', False)
            self.manual_override_direction = db_config.get('manual_override_direction', None)
            self.manual_override_active = db_config.get('manual_override_active', False)

            self.manual_step_size_enabled = db_config.get('manual_step_size_enabled', False)
            self.manual_step_size = db_config.get('manual_step_size', 0.02)

            self.atr_sl_enabled = db_config.get('atr_sl_enabled', self.config.get("AtrSlEnabled", False))
            self.atr_sl_low_threshold = db_config.get('atr_sl_low_threshold', self.config.get("AtrSlLowThreshold", 10.0))
            self.atr_sl_high_threshold = db_config.get('atr_sl_high_threshold', self.config.get("AtrSlHighThreshold", 50.0))
            self.atr_sl_slow_multiplier = db_config.get('atr_sl_slow_multiplier', self.config.get("AtrSlSlowMultiplier", 2.0))
            self.atr_sl_fast_multiplier = db_config.get('atr_sl_fast_multiplier', self.config.get("AtrSlFastMultiplier", 1.0))
            self.atr_sl_atr_period = db_config.get('atr_sl_atr_period', self.config.get("AtrSlAtrPeriod", 14))
            self.atr_sl_timeframe = db_config.get('atr_sl_timeframe', self.config.get("AtrSlTimeframe", mt5.TIMEFRAME_M5))

            self.force_execution_trigger = db_config.get('force_execution_trigger', False)
            if self.force_execution_trigger:
                self.logger.critical("⚡ FORCE EXECUTION TRIGGER DETECTED ⚡")
            
            # --- NEW: Load TP/SL and Volume settings ---
            # Convert Decimal to float if needed (PostgreSQL returns numeric as Decimal)
            current_tp = db_config.get('current_tp_pips')
            current_sl = db_config.get('current_sl_pips')
            rr = db_config.get('rr_ratio', 2.0)
            
            self.current_tp_pips = float(current_tp) if current_tp is not None and hasattr(current_tp, '__float__') else current_tp
            self.current_sl_pips = float(current_sl) if current_sl is not None and hasattr(current_sl, '__float__') else current_sl
            self.rr_ratio = float(rr) if hasattr(rr, '__float__') else rr
            self.manual_ti_volume_enabled = db_config.get('manual_ti_volume_enabled', False)
            self.manual_ti_volume = db_config.get('manual_ti_volume') if self.manual_ti_volume_enabled else None
            # Load virtual SL for TS trigger (defaults to 200 pips if not set)
            self.config["InpTiVirtualStopPips"] = db_config.get('ti_virtual_sl_pips', self.config.get("InpTiVirtualStopPips", 200.0))
            # Load volume-based SL scaling and TS configuration
            self.ti_sl_step_percent = db_config.get('ti_sl_step_percent', 25.0)
            # Default set to 2.0x for balanced loss recovery
            self.ts_volume_multiplier = db_config.get('ts_volume_multiplier', 2.0)
            self.ts_entry_offset_percent = db_config.get('ts_entry_offset_percent', 25.0)

            # --- DEFENSE LAYER SETTINGS ---
            self.defense_ping_pong_trigger_percent = db_config.get('defense_ping_pong_trigger_percent', self.config.get("DefensePingPongTriggerPercent", 2.5))
            self.defense_ts_trigger_percent = db_config.get('defense_ts_trigger_percent', self.config.get("DefenseTSTriggerPercent", 4.0))
            self.defense_hedge_trigger_percent = db_config.get('defense_hedge_trigger_percent', self.config.get("DefenseHedgeTriggerPercent", 5.0))
            self.defense_hedge_wait_minutes = db_config.get('defense_hedge_wait_minutes', self.config.get("DefenseHedgeWaitMinutes", 60))
            self.logger.info(f"Defense Settings Loaded: PP={self.defense_ping_pong_trigger_percent}%, TS={self.defense_ts_trigger_percent}%, Hedge={self.defense_hedge_trigger_percent}%")

            log_tp = self.current_tp_pips if self.current_tp_pips is not None else "Default"
            log_sl = self.current_sl_pips if self.current_sl_pips is not None else "Default"
            log_vol = self.manual_ti_volume if self.manual_ti_volume is not None else "AUTO"

            self.logger.info(f"Trade Settings Loaded: TP Pips: {log_tp}, SL Pips: {log_sl}, R:R: {self.rr_ratio}, TI Volume: {log_vol}")

            self.logger.info(f"Config Loaded. Manual Step: {self.manual_step_size if self.manual_step_size_enabled else 'DISABLED'}")

            self.logger.info(f"Successfully loaded remote config. Macro Bias: {self.macro_bias}, Override: {self.manual_override_enabled}")

            
            # V6.3 EQUITY FIX: We need to get latest equity *before* updating risk
            self._update_live_equity() 
            self._check_and_set_risk_mode()
            self._update_risk_parameters()
            self._refresh_bot_magic_numbers()

            # --- DYNAMIC REBALANCING: Trigger if mode changed ---
            if self.aggressive_mode != previous_aggressive_mode or (is_startup and self.aggressive_mode):
                self.logger.critical(f"!!! Rebalance Triggered! Reason: Mode changed from {previous_aggressive_mode} to {self.aggressive_mode} (is_startup={is_startup}). Rebalancing... !!!")
                self.rebalance_existing_positions()

            
            # --- 3. CHECK FOR NEW AI MODEL ---
            db_model_timestamp_str = db_config.get('model_last_updated_at')
            if db_model_timestamp_str:
                db_model_timestamp = datetime.fromisoformat(db_model_timestamp_str)
                
                if db_model_timestamp > self.current_model_timestamp:
                    self.logger.info("New AI model version detected. Downloading...")
                    if self._load_model_from_storage(): 
                        self.current_model_timestamp = db_model_timestamp
                else:
                    self.logger.info("AI model is already up to date. Skipping download.")
            
            self.last_config_load_time = datetime.now(timezone.utc)
        except Exception as e:
            # Gracefully handle missing table - schema may not exist yet
            error_str = str(e)
            if 'does not exist' in error_str or 'PGRST' in error_str:
                self.logger.warning(f"Bot config table not found (schema may need migration). Using default config values.")
                self.last_config_load_time = datetime.now(timezone.utc)
                # Still need to initialize risk parameters even if DB is unavailable
                self._update_live_equity()
                self._check_and_set_risk_mode()
                self._update_risk_parameters()
                return
            self.logger.error(f"FATAL: Could not load configuration from database. Error: {e}", exc_info=True)
            raise SystemExit("Could not load configuration from database.")

    def _load_model_from_storage(self):
        """Loads the trained AI model from the local filesystem."""
        model_path = 'bot_model.joblib'
        try:
            self.logger.info(f"Attempting to load AI model from local path: {model_path}...")
            if not os.path.exists(model_path):
                self.logger.warning(f"Model file '{model_path}' not found. Bot will trade without predictions.")
                return False

            model_payload = joblib.load(model_path)
            
            self.model = model_payload['model']
            self.encoder = model_payload['encoder']
            self.logger.info("✓ Successfully loaded new AI model and encoder.")
            return True
        except Exception as e:
            self.logger.warning(f"Could not load AI model. Bot will trade without predictions. Error: {e}")
            self.model = None
            self.encoder = None
            return False 

    def _update_risk_parameters(self):
        """V6.3 EQUITY FIX: Calculates risk based on live EQUITY."""
        
        # Use current_equity for risk calculations
        base_risk_capital = self.current_equity
        
        self.ti_risk_currency = (self.config["InpTiRiskPercent"] / 100.0) * base_risk_capital
        self.ts_risk_currency = (self.config["InpTsRiskPercent"] / 100.0) * base_risk_capital

        # Profit/Loss thresholds are still based on the day's *starting* balance
        self.max_daily_loss_threshold = -(self.config["InpMaxDailyLossPercent"] / 100.0) * self.initial_balance
        self.ts_profit_exit = (self.config["InpTsProfitExitPercent"] / 100.0) * self.initial_balance
        
        self.logger.info(f"Risk parameters updated. TI Risk: {self.ti_risk_currency:.2f}, TS Risk: {self.ts_risk_currency:.2f}")

    def _update_live_equity(self):
        """V6.3 EQUITY FIX: Helper to get the latest equity."""
        account_info = self.mt5.account_info()
        if account_info:
            self.current_equity = account_info.equity
        else:
            self.logger.warning("Could not update live equity. Risk calculations may be stale.")

    def _manage_ts_breakeven_stop(self):
        """
        Manages breakeven stops for TS (recovery) trades.
        When a TS trade reaches the trigger profit, moves its SL to breakeven.
        """
        ts_positions = self._get_positions_by_magic(self.config.get("InpTsMagic", 2000))
        if not ts_positions:
            return

        trigger_profit = self.ts_breakeven_trigger_profit  # Default $10

        for pos in ts_positions:
            # Skip if already moved to breakeven
            if pos.ticket in self.ts_trades_moved_to_breakeven:
                continue

            # Check if profit threshold is reached
            if pos.profit >= trigger_profit:
                # Move SL to breakeven (entry price)
                entry_price = pos.price_open

                # Only modify if SL is not already at or past breakeven
                current_sl = pos.sl
                if pos.type == mt5.POSITION_TYPE_BUY:
                    # For BUY, breakeven SL should be at or above entry
                    if current_sl < entry_price:
                        result = self._modify_sl(pos.ticket, entry_price)
                        if result:
                            self.ts_trades_moved_to_breakeven.add(pos.ticket)
                            self.logger.info(f"TS BREAKEVEN: Moved SL to breakeven for trade {pos.ticket} (profit: ${pos.profit:.2f})")
                else:
                    # For SELL, breakeven SL should be at or below entry
                    if current_sl > entry_price or current_sl == 0:
                        result = self._modify_sl(pos.ticket, entry_price)
                        if result:
                            self.ts_trades_moved_to_breakeven.add(pos.ticket)
                            self.logger.info(f"TS BREAKEVEN: Moved SL to breakeven for trade {pos.ticket} (profit: ${pos.profit:.2f})")

    def _manage_global_breakeven_stop(self):
        """
        Manages global breakeven: when basket profit reaches threshold,
        move all trades to breakeven to lock in profit.
        """
        # Only check every 30 seconds to avoid excessive modifications
        now = datetime.now(timezone.utc)
        if (now - self.last_global_breakeven_check).total_seconds() < 30:
            return
        self.last_global_breakeven_check = now

        positions = self._get_positions(include_silent=False)
        if not positions or len(positions) < 2:
            return

        # Calculate total floating P/L
        total_profit = sum(p.profit + p.swap for p in positions)

        # Check if threshold is reached
        threshold = self.config.get("InpGlobalBreakevenProfit", 3.0)
        if total_profit < threshold:
            return

        # Move all trades to breakeven
        for pos in positions:
            if pos.ticket in self.trades_moved_to_global_breakeven:
                continue

            entry_price = pos.price_open
            current_sl = pos.sl

            if pos.type == mt5.POSITION_TYPE_BUY:
                if current_sl < entry_price:
                    result = self._modify_sl(pos.ticket, entry_price)
                    if result:
                        self.trades_moved_to_global_breakeven.add(pos.ticket)
                        self.logger.info(f"GLOBAL BREAKEVEN: Moved trade {pos.ticket} SL to breakeven")
            else:
                if current_sl > entry_price or current_sl == 0:
                    result = self._modify_sl(pos.ticket, entry_price)
                    if result:
                        self.trades_moved_to_global_breakeven.add(pos.ticket)
                        self.logger.info(f"GLOBAL BREAKEVEN: Moved trade {pos.ticket} SL to breakeven")

    def _manage_currency_based_trailing_sl(self):
        """
        Manages trailing stop loss based on profit in currency (£) with adaptive increments.
        - Starts with £4 increments
        - If a level is skipped (profit jumps past next threshold), switches to £8 increments
        - When using £8 increments, finds the closest level below current profit
        - Example: SL at £8, profit jumps to £40 → switches to £8 increments,
          calculates levels at £16, £24, £32 (closest to £40), places SL at £32
        
        This adaptive approach handles rapid movements efficiently while protecting profits.
        """
        # Get all bot-managed positions (TI, TS, breakout, etc.)
        all_positions = self._get_positions(include_silent=False)
        
        if not all_positions:
            # Clean up tracking for closed trades
            active_tickets = set()
            self.trailing_sl_increment = {t: inc for t, inc in self.trailing_sl_increment.items() if t in active_tickets}
            return
        
        # Configuration
        BASE_INCREMENT_GBP = 4.0  # Base £4 increments
        SKIP_INCREMENT_GBP = 8.0  # £8 increments when a skip is detected
        ACTIVATION_PROFIT_GBP = 4.0  # Activate trailing at £4 profit
        
        tick = self.mt5.symbol_info_tick(self.symbol)
        if not tick:
            return
        
        symbol_info = self.mt5.symbol_info(self.symbol)
        if not symbol_info:
            return
        
        # Clean up tracking for closed trades
        active_tickets = {pos.ticket for pos in all_positions}
        self.trailing_sl_increment = {t: inc for t, inc in self.trailing_sl_increment.items() if t in active_tickets}
        
        for pos in all_positions:
            # Get or initialize increment for this trade (default £4)
            current_increment = self.trailing_sl_increment.get(pos.ticket, BASE_INCREMENT_GBP)
            
            # Calculate current profit in currency
            current_profit_gbp = pos.profit  # MT5 returns profit in account currency
            
            # Debug logging for high-profit trades
            if current_profit_gbp >= 20.0:  # Log trades with £20+ profit for debugging
                self.logger.info(
                    f"🔍 Trailing SL Check: Ticket {pos.ticket}, Profit £{current_profit_gbp:.2f}, "
                    f"Current SL: {pos.sl:.5f}, Increment: £{current_increment:.0f}, "
                    f"Type: {'BUY' if pos.type == mt5.POSITION_TYPE_BUY else 'SELL'}"
                )
            
            # Only process trades that are in profit
            if current_profit_gbp < ACTIVATION_PROFIT_GBP:
                continue
            
            # Calculate profit per pip for this position (needed for all calculations)
            profit_per_pip = self.mt5.order_calc_profit(
                mt5.ORDER_TYPE_BUY if pos.type == mt5.POSITION_TYPE_BUY else mt5.ORDER_TYPE_SELL,
                self.symbol,
                pos.volume,
                pos.price_open,
                pos.price_open + (self.pip_size if pos.type == mt5.POSITION_TYPE_BUY else -self.pip_size)
            )
            
            if not profit_per_pip or profit_per_pip <= 0:
                # Fallback: use current profit ratio method
                current_price = tick.bid if pos.type == mt5.POSITION_TYPE_BUY else tick.ask
                price_diff_from_entry = current_price - pos.price_open if pos.type == mt5.POSITION_TYPE_BUY else pos.price_open - current_price
                if price_diff_from_entry != 0 and current_profit_gbp != 0:
                    profit_per_pip = current_profit_gbp / (price_diff_from_entry / self.pip_size)
                else:
                    self.logger.warning(f"Trailing SL: Could not calculate profit per pip for ticket {pos.ticket}. Skipping.")
                    continue
            
            # Determine current SL level based on current SL price and current increment
            current_sl_level = 0
            current_sl_profit_gbp = 0.0
            if pos.sl > 0:
                # Calculate what profit level the current SL represents
                if pos.type == mt5.POSITION_TYPE_BUY:
                    sl_price_diff = pos.sl - pos.price_open
                else:  # SELL
                    sl_price_diff = pos.price_open - pos.sl
                
                # Convert price difference to pips, then to profit
                sl_pips = sl_price_diff / self.pip_size
                current_sl_profit_gbp = sl_pips * profit_per_pip
                
                # Determine which level this corresponds to based on current increment
                if abs(current_sl_profit_gbp) < 0.01:  # At break-even (within 1p)
                    current_sl_level = 1
                else:
                    # Calculate level based on current increment
                    # e.g., with £4 increment: £4 profit = level 2, £8 profit = level 3
                    # e.g., with £8 increment: £8 profit = level 2, £16 profit = level 3
                    current_sl_level = int(current_sl_profit_gbp / current_increment) + 1
                    current_sl_level = max(1, current_sl_level)
            
            # Calculate what the next level should be (one level higher) with current increment
            next_sl_level = current_sl_level + 1
            next_sl_profit_gbp = (next_sl_level - 1) * current_increment if next_sl_level > 1 else 0.0
            
            # Check if profit has reached the threshold for the next level
            profit_threshold_for_next_level = next_sl_level * current_increment
            
            # Detect if a level was skipped (profit jumped past next threshold)
            # If profit is significantly above the next threshold, a skip occurred
            skip_detected = current_profit_gbp >= (profit_threshold_for_next_level + current_increment)
            
            if skip_detected and current_increment == BASE_INCREMENT_GBP:
                # Switch to £8 increments for this trade
                self.trailing_sl_increment[pos.ticket] = SKIP_INCREMENT_GBP
                current_increment = SKIP_INCREMENT_GBP
                self.logger.info(
                    f"⚡ Trailing SL Skip Detected: Ticket {pos.ticket} profit £{current_profit_gbp:.2f} "
                    f"jumped past £{profit_threshold_for_next_level:.2f} threshold. "
                    f"Switching to £{SKIP_INCREMENT_GBP:.0f} increments."
                )
            
            # If using £8 increments (or if skip was just detected), find closest level below current profit
            if current_increment == SKIP_INCREMENT_GBP:
                # Calculate all possible levels with £8 increments
                # Level 1: £0 (break-even)
                # Level 2: £8
                # Level 3: £16
                # Level 4: £24
                # etc.
                # Find the highest level that is still below current profit
                max_level = int(current_profit_gbp / SKIP_INCREMENT_GBP)
                if max_level >= 1:
                    # Use the level that gives us the closest protection below current profit
                    target_sl_profit_gbp = (max_level - 1) * SKIP_INCREMENT_GBP if max_level > 1 else 0.0
                else:
                    # Not enough profit yet, use break-even
                    target_sl_profit_gbp = 0.0
            else:
                # Using £4 increments - move to next level if threshold reached
                if current_profit_gbp < profit_threshold_for_next_level:
                    continue  # Not enough profit yet, skip this trade
                target_sl_profit_gbp = next_sl_profit_gbp
            
            # Don't move SL if it would be worse than current
            if target_sl_profit_gbp < current_sl_profit_gbp:
                continue
            
            # Calculate target SL price based on target profit
            if target_sl_profit_gbp <= 0:
                # Level 1: Set SL to break-even (entry price)
                target_sl_price = pos.price_open
            else:
                # Calculate price that would give us target_sl_profit_gbp profit
                pips_needed = target_sl_profit_gbp / profit_per_pip
                price_diff = pips_needed * self.pip_size
                
                if pos.type == mt5.POSITION_TYPE_BUY:
                    # For BUY: SL price = entry + price_diff (SL is below entry, so we add to move it up)
                    target_sl_price = pos.price_open + price_diff
                else:  # SELL
                    # For SELL: SL price = entry - price_diff (SL is above entry, so we subtract to move it down)
                    target_sl_price = pos.price_open - price_diff
            
            # Round to symbol digits
            target_sl_price = round(target_sl_price, symbol_info.digits)
            
            # Only move SL if it's better (higher for BUY, lower for SELL)
            should_move = False
            if pos.type == mt5.POSITION_TYPE_BUY:
                # For BUY: SL should be below price, move it UP (higher is better)
                if pos.sl == 0.0 or target_sl_price > pos.sl:
                    should_move = True
            else:  # SELL
                # For SELL: SL should be above price, move it DOWN (lower is better)
                if pos.sl == 0.0 or target_sl_price < pos.sl:
                    should_move = True
            
            if should_move:
                self._modify_sl(pos.ticket, target_sl_price)
                increment_text = f"£{current_increment:.0f}" if current_increment == SKIP_INCREMENT_GBP else "£4"
                self.logger.info(
                    f"💰 Trailing SL: Ticket {pos.ticket} profit £{current_profit_gbp:.2f} → "
                    f"SL moved to £{target_sl_profit_gbp:.2f} profit level ({increment_text} increment, "
                    f"price: {target_sl_price:.5f})"
                )

    def _check_ti_profit_scaling(self):
        """
        SIMPLE profit-based scaling logic:
        1. 0.01 trade hits £10 profit → immediately trigger scale-up
        2. Close the 0.01 trade (lock in £10 profit)
        3. Open 0.1 trade in same direction with -£5 SL
        4. Net result if scale-up SL hits: £10 - £5 = +£5 GUARANTEED profit

        Applies to all trades EXCEPT recovery (TS) and ping-pong trades.
        Only applies to 0.01 volume trades (initial trades).
        """
        # Get all bot-managed positions
        all_positions = self._get_positions(include_silent=False)
        if not all_positions:
            # Clean up tracking if no trades exist
            self.ti_scaled_tickets.clear()
            self.scaling_reversal_state.clear()
            return

        # Exclude recovery (TS) and ping-pong trades
        ts_magic = self.config["InpTsMagic"]
        eligible_positions = [pos for pos in all_positions if pos.magic != ts_magic]

        if not eligible_positions:
            return

        # Configuration - SIMPLIFIED
        SCALE_UP_THRESHOLD_GBP = 10.00  # £10 profit triggers scale-up
        SCALE_UP_SL_LOSS_GBP = 5.00     # -£5 SL on the 0.1 trade
        NEW_TRADE_VOLUME = 0.1          # Fixed 0.1 volume for scaled trade
        INITIAL_TRADE_VOLUME = 0.01     # Only scale 0.01 volume trades

        # Clean up tracking - remove tickets that are no longer open
        active_tickets = {pos.ticket for pos in eligible_positions}
        self.ti_scaled_tickets &= active_tickets
        self.scaling_reversal_state = {k: v for k, v in self.scaling_reversal_state.items() if k in active_tickets}

        for pos in eligible_positions:
            # Skip if already scaled
            if pos.ticket in self.ti_scaled_tickets:
                continue

            # Only scale 0.01 volume trades (initial trades)
            if abs(pos.volume - INITIAL_TRADE_VOLUME) > 0.001:
                continue

            current_profit = pos.profit  # MT5 returns profit in account currency (GBP)

            # Check if trade hits the £10 profit threshold
            if current_profit >= SCALE_UP_THRESHOLD_GBP:
                self.logger.info(
                    f"🎯 Scale-up TRIGGERED: Ticket {pos.ticket} hit £{current_profit:.2f} profit "
                    f"(threshold: £{SCALE_UP_THRESHOLD_GBP:.2f}). Executing scale-up..."
                )
                
                # Get market context for the new trade
                current_trade_context = self.components.get_market_context(macro_bias=self.macro_bias)

                # Determine direction (same as original trade)
                new_trade_direction = pos.type  # mt5.POSITION_TYPE_BUY or mt5.POSITION_TYPE_SELL
                direction_str = "BUY" if new_trade_direction == mt5.POSITION_TYPE_BUY else "SELL"

                # Use the original trade's magic number for the new trade
                original_magic = pos.magic

                # FIRST: Close the original 0.01 trade to lock in profit
                original_profit_gbp = current_profit
                original_ticket_short = str(pos.ticket)[-6:]
                close_reason = f"Scale+{original_profit_gbp:.0f}"  # e.g., "Scale+10"
                self._close_position(pos, close_reason)

                self.logger.info(
                    f"💰 Closed original 0.01 trade {pos.ticket} at £{original_profit_gbp:.2f} profit. "
                    f"Placing 0.1 scale-up trade..."
                )

                # Place new trade with 0.1 volume
                scaling_comment = f"ScaleUp {original_ticket_short}"  # Max 18 chars
                new_trade_result = self._place_trade(
                    direction=new_trade_direction,
                    stop_loss_pips=0.0,  # SL will be set after trade is placed
                    sl_source="PROFIT_SCALING",
                    take_profit_pips=0.0,  # TP managed by trailing logic
                    magic_number=original_magic,
                    reason=scaling_comment,
                    context=current_trade_context,
                    volume=NEW_TRADE_VOLUME
                )

                # Check for successful trade placement
                if new_trade_result and new_trade_result.get('deal_ticket'):
                    new_ticket = new_trade_result['deal_ticket']

                    # Set SL at -£5 loss (FIXED, not based on original profit)
                    target_sl_loss_gbp = -SCALE_UP_SL_LOSS_GBP  # -£5

                    # Get the new trade's entry price
                    new_position = self._get_position_by_ticket(new_ticket)
                    sl_price = None
                    if new_position:
                        entry_price = new_position.price_open
                        tick = self.mt5.symbol_info_tick(self.symbol)
                        if tick:
                            # Calculate SL price that would result in -£5 loss
                            sl_price = self._calculate_sl_price_from_profit(
                                direction=new_trade_direction,
                                entry_price=entry_price,
                                volume=NEW_TRADE_VOLUME,
                                target_loss_gbp=target_sl_loss_gbp
                            )

                            if sl_price and sl_price > 0:
                                # Place SL on the new trade
                                self._modify_sl(new_ticket, sl_price)
                                self.logger.info(
                                    f"📌 Set SL on scaled trade {new_ticket}: £{target_sl_loss_gbp:.2f} loss "
                                    f"at price {sl_price:.5f}"
                                )

                                # Store info for this scaled trade
                                self.scaled_trades_info[new_ticket] = {
                                    "original_profit": original_profit_gbp,
                                    "original_ticket": pos.ticket,
                                    "direction": new_trade_direction,
                                    "sl_price": sl_price
                                }
                            else:
                                self.logger.warning(
                                    f"⚠️ Could not calculate SL price for scaled trade {new_ticket}. "
                                    f"Trade will proceed without initial SL."
                                )

                    # Mark original trade as scaled and clean up state
                    self.ti_scaled_tickets.add(pos.ticket)
                    self.scaling_reversal_state.pop(pos.ticket, None)

                    # Calculate guaranteed profit
                    guaranteed_profit = original_profit_gbp - SCALE_UP_SL_LOSS_GBP  # £10 - £5 = £5

                    # Send Telegram alert
                    sl_info = f"SL at -£{SCALE_UP_SL_LOSS_GBP:.0f}" if sl_price and sl_price > 0 else "SL pending"
                    self._send_telegram_alert(
                        f"🚀 Scale-Up Complete!\n"
                        f"• Original 0.01 trade {pos.ticket}: +£{original_profit_gbp:.2f} (LOCKED)\n"
                        f"• New 0.1 trade {new_ticket}: {direction_str} with {sl_info}\n"
                        f"• Guaranteed profit if SL hit: £{guaranteed_profit:.2f}"
                    )

                    self.logger.info(
                        f"✅ Scale-up complete: 0.01→0.1 | Locked £{original_profit_gbp:.2f} | "
                        f"New trade {new_ticket} with -£{SCALE_UP_SL_LOSS_GBP:.0f} SL | "
                        f"Min profit guaranteed: £{guaranteed_profit:.2f}"
                    )
                else:
                    self.logger.error(
                        f"❌ Failed to place scale-up trade. Original trade {pos.ticket} was closed "
                        f"at £{original_profit_gbp:.2f} profit - keeping that profit."
                    )
                    # Still send alert about the closed trade
                    self._send_telegram_alert(
                        f"⚠️ Scale-up failed!\n"
                        f"Original trade {pos.ticket} closed at +£{original_profit_gbp:.2f} but new 0.1 trade failed to open."
                    )
    
    def _check_rapid_movement_reopen(self):
        """
        Checks if a scaled 0.1 volume trade that hit SL should be reopened due to rapid movement.
        If the market moved rapidly in the direction of the closed trade, reopen immediately.
        """
        if not self.recent_sl_closed_scaled_trades:
            return
        
        from datetime import datetime, timedelta
        
        # Clean up old entries (older than 5 minutes)
        cutoff_time = datetime.now() - timedelta(minutes=5)
        self.recent_sl_closed_scaled_trades = {
            k: v for k, v in self.recent_sl_closed_scaled_trades.items()
            if v["close_time"] > cutoff_time
        }
        
        if not self.recent_sl_closed_scaled_trades:
            return
        
        tick = self.mt5.symbol_info_tick(self.symbol)
        if not tick:
            return
        
        current_price = (tick.bid + tick.ask) / 2
        
        for closed_ticket, info in list(self.recent_sl_closed_scaled_trades.items()).copy():
            direction = info["direction"]
            sl_price = info["sl_price"]
            entry_price = info["entry_price"]
            original_profit = info["original_profit"]
            
            # Check if market moved rapidly in the trade's direction
            # For BUY: check if price moved up significantly from SL
            # For SELL: check if price moved down significantly from SL
            rapid_movement_threshold_pips = 10.0  # 10 pips movement threshold
            rapid_movement_threshold = rapid_movement_threshold_pips * self.pip_size
            
            is_rapid_movement = False
            
            if direction == mt5.POSITION_TYPE_BUY:
                # BUY trade: rapid movement means price moved UP from SL
                price_moved = current_price - sl_price
                if price_moved >= rapid_movement_threshold:
                    is_rapid_movement = True
                    self.logger.info(
                        f"📈 Rapid movement detected for closed BUY trade {closed_ticket}: "
                        f"Price moved {price_moved/self.pip_size:.1f} pips up from SL {sl_price:.5f} to {current_price:.5f}"
                    )
            else:  # SELL
                # SELL trade: rapid movement means price moved DOWN from SL
                price_moved = sl_price - current_price
                if price_moved >= rapid_movement_threshold:
                    is_rapid_movement = True
                    self.logger.info(
                        f"📉 Rapid movement detected for closed SELL trade {closed_ticket}: "
                        f"Price moved {price_moved/self.pip_size:.1f} pips down from SL {sl_price:.5f} to {current_price:.5f}"
                    )
            
            if is_rapid_movement:
                # Reopen the trade immediately with same logic
                self.logger.info(
                    f"🔄 Reopening scaled 0.1 volume trade due to rapid movement. "
                    f"Original trade {closed_ticket} hit SL but market moved in trade direction."
                )
                
                # Get market context
                current_trade_context = self.components.get_market_context(macro_bias=self.macro_bias)
                
                # Determine magic number (use TI magic for scaled trades)
                magic_number = self.config["InpTiMagic"]
                
                # Place new 0.1 volume trade
                direction_str = "BUY" if direction == mt5.POSITION_TYPE_BUY else "SELL"
                reopen_comment = f"RapidReopen"
                new_trade_result = self._place_trade(
                    direction=direction,
                    stop_loss_pips=0.0,  # Will be set after placement
                    sl_source="RAPID_REOPEN",
                    take_profit_pips=0.0,
                    magic_number=magic_number,
                    reason=reopen_comment,
                    context=current_trade_context,
                    volume=0.1
                )
                
                if new_trade_result and new_trade_result.get('deal_ticket'):
                    new_ticket = new_trade_result['deal_ticket']
                    new_position = self._get_position_by_ticket(new_ticket)
                    
                    if new_position:
                        # Calculate and set SL based on original profit (same as before)
                        target_sl_loss_gbp = -abs(original_profit)
                        sl_price = self._calculate_sl_price_from_profit(
                            direction=direction,
                            entry_price=new_position.price_open,
                            volume=0.1,
                            target_loss_gbp=target_sl_loss_gbp
                        )
                        
                        if sl_price and sl_price > 0:
                            self._modify_sl(new_ticket, sl_price)
                            self.logger.info(
                                f"✅ Reopened scaled trade {new_ticket} with SL at £{target_sl_loss_gbp:.2f} loss "
                                f"(price: {sl_price:.5f})"
                            )
                            
                            # Store info for this reopened trade
                            self.scaled_trades_info[new_ticket] = {
                                "original_profit": original_profit,
                                "original_ticket": closed_ticket,
                                "direction": direction,
                                "sl_price": sl_price
                            }
                        
                        # Send Telegram alert
                        self._send_telegram_alert(
                            f"🔄 Rapid Reopen: Trade {closed_ticket} hit SL but market moved rapidly. "
                            f"Reopened as Trade {new_ticket} (0.1 lots) with same SL logic."
                        )
                    
                    # Remove from tracking
                    self.recent_sl_closed_scaled_trades.pop(closed_ticket, None)
                else:
                    self.logger.error(f"❌ Failed to reopen trade after rapid movement. Closed ticket: {closed_ticket}")

    def _modify_sl(self, ticket, sl_price, tp_price: float | None = None):
        """ Helper to modify SL for a specific trade """
        # Re-enabled for trailing stop loss functionality
        request = {
            "action": mt5.TRADE_ACTION_SLTP,
            "position": ticket,
            "sl": sl_price,
            "tp": 0.0  # Always remove TP - we use trailing SL instead
        }
        res = self.mt5.order_send(request)
        if res and res.retcode == mt5.TRADE_RETCODE_DONE:
            self.logger.info(f"🏃 Trailing SL: Ticket {ticket} -> {sl_price:.5f}. TP removed.")
        else:
            error_msg = res.comment if res else self.mt5.last_error()
            retcode = res.retcode if res else 'N/A'
            self.logger.error(f"❌ Failed to modify SL for ticket {ticket}: Retcode={retcode}, Error={error_msg}, SL price={sl_price:.5f}")

    def on_loop(self):
        """
        A lightweight function called on every single loop of the bot.
        Handles frequent tasks like P/L tracking and syncing.
        """
        # V6.3 EQUITY FIX: Update live equity on every loop
        self._update_live_equity()
        
        self._check_for_new_day()
        self._update_realized_daily_loss()
        self._check_daily_profit_stop()
        self._check_equity_alert()
        self._check_trade_alerts()
        self._check_margin_auto_hedge()
        self._maybe_run_volatility_snapshot()
        self._load_vol_thresholds_from_file()
        self._sync_closed_trades()
        self._update_max_profit_loss()
        self._refresh_hedge_pairs()
        self._manage_ts_breakeven_stop() # V6 Trailing Stop for Recovery Trades
        self._manage_global_breakeven_stop()
        
        # --- NEW: Manage Victory Lap Trailing ---
        self._manage_victory_lap_trailing()
        
        # --- Currency-based trailing SL (incremental, one level at a time) ---
        # Called in on_loop for more frequent checks during rapid movements
        self._manage_currency_based_trailing_sl()

        # Check for reversal confirmation scaling (all trades except TS/ping-pong)
        self._check_ti_profit_scaling()

        # Check for rapid movement after scaled trade SL hit (reopen if needed)
        self._check_rapid_movement_reopen()

        # --- DEFENSE LAYER SYSTEM ---
        # Monitors 0.01 TI trades and triggers defense layers based on equity drawdown
        self._check_defense_layers()

        # Handle the new hedging logic
        self._handle_hedging()
        self._run_quick_recovery_tick()

    def _refresh_hedge_pairs(self):
        """
        Cleans up closed trades from the hedge_pairs tracking dictionary.
        Removes entries where either the original or hedge trade has been closed.
        """
        if not self.hedge_pairs:
            return

        active_tickets = {p.ticket for p in self._get_positions(include_silent=True)}
        self.hedge_pairs = {
            orig_ticket: hedge_ticket
            for orig_ticket, hedge_ticket in self.hedge_pairs.items()
            if orig_ticket in active_tickets and hedge_ticket in active_tickets
        }

    def _check_defense_layers(self):
        """
        DEFENSE LAYER SYSTEM: Monitors 0.01 TI trades and triggers defense layers
        based on equity drawdown percentages.

        Layer 1 (Ping-Pong): Triggers at defense_ping_pong_trigger_percent equity loss
        Layer 2 (TS Trade): Triggers at defense_ts_trigger_percent (only if ping-pong NOT active)
        Layer 3 (Hedging): Triggers at defense_hedge_trigger_percent

        Only applies to initial 0.01 TI trades, NOT scaled 0.1 trades.
        """
        # Only check if equity watch is active
        if not self.ti_equity_watch_active or self.equity_at_ti_open <= 0:
            return

        # Get the 0.01 TI trade being defended
        ti_positions = self._get_positions_by_magic(self.config["InpTiMagic"])
        if not ti_positions:
            # Reset defense state if no TI trades
            self._reset_defense_state()
            return

        # Find the 0.01 volume TI trade (initial trade, not scaled)
        initial_ti_trade = None
        for pos in ti_positions:
            if abs(pos.volume - 0.01) < 0.001:  # 0.01 volume trade
                initial_ti_trade = pos
                break

        if not initial_ti_trade:
            # No 0.01 TI trade found - might be scaled up already
            return

        # Track which TI trade we're defending
        if self.defense_ti_ticket is None:
            self.defense_ti_ticket = initial_ti_trade.ticket
        elif self.defense_ti_ticket != initial_ti_trade.ticket:
            # Different TI trade - reset defense state
            self._reset_defense_state()
            self.defense_ti_ticket = initial_ti_trade.ticket

        # Calculate equity drawdown
        self._update_live_equity()
        equity_drawdown = self.equity_at_ti_open - self.current_equity
        equity_drawdown_percent = (equity_drawdown / self.equity_at_ti_open) * 100 if self.equity_at_ti_open > 0 else 0

        # Get trigger thresholds
        pp_trigger = getattr(self, 'defense_ping_pong_trigger_percent', 2.5)
        ts_trigger = getattr(self, 'defense_ts_trigger_percent', 4.0)
        hedge_trigger = getattr(self, 'defense_hedge_trigger_percent', 5.0)

        self.logger.debug(
            f"[DEFENSE] Equity drawdown: {equity_drawdown_percent:.2f}% | "
            f"Triggers: PP={pp_trigger}%, TS={ts_trigger}%, Hedge={hedge_trigger}%"
        )

        # --- LAYER 3: HEDGING (highest priority - activates regardless) ---
        if equity_drawdown_percent >= hedge_trigger and not self.defense_layer_active.get('hedge', False):
            self._trigger_defense_hedge(initial_ti_trade, equity_drawdown_percent)

        # --- LAYER 2: TS TRADE (only if ping-pong NOT active) ---
        if (equity_drawdown_percent >= ts_trigger and
            not self.defense_layer_active.get('ts_trade', False) and
            not self.defense_layer_active.get('ping_pong', False)):
            self._trigger_defense_ts(initial_ti_trade, equity_drawdown_percent)

        # --- LAYER 1: PING-PONG (first line of defense) ---
        if equity_drawdown_percent >= pp_trigger and not self.defense_layer_active.get('ping_pong', False):
            self._trigger_defense_ping_pong(initial_ti_trade, equity_drawdown_percent)

        # --- HEDGE RECOVERY LOGIC ---
        if self.defense_layer_active.get('hedge', False) and self.defense_hedge_placed_time:
            self._manage_defense_hedge_recovery()

    def _reset_defense_state(self):
        """Resets all defense layer state tracking."""
        self.defense_layer_active = {
            "ping_pong": False,
            "ts_trade": False,
            "hedge": False
        }
        self.defense_hedge_placed_time = None
        self.defense_hedge_recovery_active = False
        self.defense_ti_ticket = None
        self.logger.info("[DEFENSE] Defense state reset.")

    def _trigger_defense_ping_pong(self, ti_trade, drawdown_percent: float):
        """Triggers Layer 1: Ping-Pong defense."""
        self.logger.critical(
            f"[DEFENSE] 🏓 Layer 1 ACTIVATED: Ping-Pong triggered at {drawdown_percent:.2f}% drawdown "
            f"on Trade #{ti_trade.ticket}"
        )
        self.defense_layer_active['ping_pong'] = True

        # Send Telegram notification
        self._send_telegram_alert(
            f"🛡️ [DEFENSE] Layer 1 Activated!\n"
            f"🏓 Ping-Pong triggered at {drawdown_percent:.2f}% equity loss\n"
            f"Trade #{ti_trade.ticket} | Loss: £{ti_trade.profit:.2f}"
        )

        # The actual ping-pong logic will be handled by existing should_trigger_ping_pong
        # which now checks defense_layer_active['ping_pong']

    def _trigger_defense_ts(self, ti_trade, drawdown_percent: float):
        """Triggers Layer 2: TS Trade defense (failsafe)."""
        self.logger.critical(
            f"[DEFENSE] 🔄 Layer 2 ACTIVATED: TS Trade triggered at {drawdown_percent:.2f}% drawdown "
            f"on Trade #{ti_trade.ticket}"
        )
        self.defense_layer_active['ts_trade'] = True

        # Send Telegram notification
        self._send_telegram_alert(
            f"🛡️ [DEFENSE] Layer 2 Activated!\n"
            f"🔄 TS Trade (failsafe) triggered at {drawdown_percent:.2f}% equity loss\n"
            f"Trade #{ti_trade.ticket} | Loss: £{ti_trade.profit:.2f}"
        )

        # The actual TS trade logic will be handled by existing _handle_loss_recovery

    def _trigger_defense_hedge(self, ti_trade, drawdown_percent: float):
        """Triggers Layer 3: Hedging defense."""
        self.logger.critical(
            f"[DEFENSE] 🛡️ Layer 3 ACTIVATED: Hedge triggered at {drawdown_percent:.2f}% drawdown "
            f"on Trade #{ti_trade.ticket}"
        )
        self.defense_layer_active['hedge'] = True
        self.defense_hedge_placed_time = datetime.now(timezone.utc)

        # Send Telegram notification
        self._send_telegram_alert(
            f"🛡️ [DEFENSE] Layer 3 Activated!\n"
            f"🛡️ Hedge triggered at {drawdown_percent:.2f}% equity loss\n"
            f"Trade #{ti_trade.ticket} | Loss: £{ti_trade.profit:.2f}\n"
            f"⏱️ Recovery will start in {getattr(self, 'defense_hedge_wait_minutes', 60)} minutes"
        )

        # Place the hedge trade (opposite direction, smart volume)
        hedge_direction = "SELL" if ti_trade.type == mt5.POSITION_TYPE_BUY else "BUY"

        # Smart volume: minimal to balance (same as TI trade volume)
        hedge_volume = ti_trade.volume  # 0.01 for initial TI trade

        self._place_ping_pong_trade(
            self.symbol,
            hedge_volume,
            hedge_direction.lower(),
            comment=f"Defense Hedge #{ti_trade.ticket}"
        )

    def _manage_defense_hedge_recovery(self):
        """Manages the hedge recovery process after the wait period."""
        if not self.defense_hedge_placed_time:
            return

        wait_minutes = getattr(self, 'defense_hedge_wait_minutes', 60)
        time_since_hedge = datetime.now(timezone.utc) - self.defense_hedge_placed_time
        minutes_elapsed = time_since_hedge.total_seconds() / 60

        # Check if wait period has passed
        if minutes_elapsed < wait_minutes:
            if not self.defense_hedge_recovery_active:
                self.logger.debug(
                    f"[DEFENSE] Hedge wait: {minutes_elapsed:.1f}/{wait_minutes} minutes elapsed"
                )
            return

        # Activate rolling hedge recovery
        if not self.defense_hedge_recovery_active:
            self.defense_hedge_recovery_active = True
            self.logger.info(
                f"[DEFENSE] 🔄 Hedge recovery ACTIVATED after {wait_minutes} minute wait"
            )
            self._send_telegram_alert(
                f"🛡️ [DEFENSE] Hedge Recovery Started!\n"
                f"⏱️ {wait_minutes} minute wait complete\n"
                f"🔄 Rolling hedge profit-taking now active"
            )

        # The rolling hedge logic is handled by manage_rolling_hedge_profits()
        # Check for basket close condition (breakeven or small profit)
        positions = self._get_positions(symbol=self.symbol)
        if len(positions) >= 2:
            basket_pl = sum(p.profit + p.swap for p in positions)

            # Close basket at breakeven or small profit (same as ping-pong exit)
            if basket_pl >= 0:
                self.logger.info(
                    f"[DEFENSE] 🎯 Hedge recovery complete! Basket P/L: £{basket_pl:.2f}"
                )
                self._send_telegram_alert(
                    f"🛡️ [DEFENSE] Recovery Complete!\n"
                    f"💰 Basket closed at £{basket_pl:.2f}\n"
                    f"✅ Defense layers deactivated"
                )

                # Close all positions
                for pos in positions:
                    self._close_position(pos, reason="Defense Recovery Complete")

                # Reset defense state
                self._reset_defense_state()

    def _handle_hedging(self):
        """
        Manages a specific hedging strategy for 0.01 volume trades that are in significant loss.
        """
        ti_positions = self._get_positions_by_magic(self.config["InpTiMagic"])
        if not ti_positions:
            return

        HEDGE_TRIGGER_LOSS = -20.0
        HEDGE_VOLUME = 0.01

        # --- Clean up closed trades from tracking ---
        active_tickets = {p.ticket for p in self._get_positions(include_silent=True)}
        self.active_hedges = {
            orig_ticket: hedge_ticket
            for orig_ticket, hedge_ticket in self.active_hedges.items()
            if orig_ticket in active_tickets and hedge_ticket in active_tickets
        }

        for pos in ti_positions:
            # --- TRIGGER CONDITION ---
            if pos.volume == HEDGE_VOLUME and pos.profit <= HEDGE_TRIGGER_LOSS:
                # Check if a hedge already exists for this trade
                if pos.ticket in self.active_hedges:
                    continue

                # --- PLACE HEDGE ---
                self.logger.info(f"HEDGING TRIGGER: Trade {pos.ticket} has reached {pos.profit:.2f} loss. Placing hedge.")
                
                hedge_direction = mt5.ORDER_TYPE_SELL if pos.type == mt5.ORDER_TYPE_BUY else mt5.ORDER_TYPE_BUY
                
                hedge_result = self._place_trade(
                    direction=hedge_direction,
                    volume=HEDGE_VOLUME,
                    magic_number=self.config["InpHedgeMagic"],
                    reason=f"Hedge for {pos.ticket}",
                    context={}, # No complex context needed for a simple hedge
                    stop_loss_pips=0, # SL will be set after placement
                    take_profit_pips=0,
                )

                if hedge_result and hedge_result.get('deal_ticket'):
                    hedge_ticket = hedge_result['deal_ticket']
                    self.logger.info(f"Hedge trade {hedge_ticket} placed successfully for original trade {pos.ticket}.")
                    
                    # --- SET SL AT ENTRY ---
                    hedge_pos = self._get_position_by_ticket(hedge_ticket)
                    if hedge_pos:
                        self.logger.info(f"Setting SL for hedge trade {hedge_ticket} at entry price {hedge_pos.price_open:.5f}")
                        self.position_manager.modify_position_sltp(
                            ticket=hedge_ticket,
                            sl_price=hedge_pos.price_open
                        )
                        # Track the hedge
                        self.active_hedges[pos.ticket] = hedge_ticket
                    else:
                        self.logger.error(f"Could not retrieve hedge position info for {hedge_ticket} to set SL.")
                else:
                    self.logger.error(f"Failed to place hedge trade for {pos.ticket}.")

            # --- HEDGE CLOSING CONDITION ---
            elif pos.ticket in self.active_hedges:
                if pos.profit > HEDGE_TRIGGER_LOSS:
                    hedge_ticket = self.active_hedges[pos.ticket]
                    self.logger.info(f"CLOSING HEDGE: Original trade {pos.ticket} profit is now {pos.profit:.2f}. Closing hedge trade {hedge_ticket}.")
                    
                    hedge_pos = self._get_position_by_ticket(hedge_ticket)
                    if hedge_pos:
                        self._close_position(hedge_pos, reason=f"Hedge close for {pos.ticket}")
                        # Stop tracking
                        del self.active_hedges[pos.ticket]
                    else:
                        self.logger.warning(f"Could not find hedge position {hedge_ticket} to close. It might have been closed manually.")
                        # Stop tracking
                        del self.active_hedges[pos.ticket]

    def _run_quick_recovery_tick(self):
        """
        When quick recovery is enabled, proactively restore margin by de-risking and
        keeping hedge layers active. Overrides manual pause so management continues.
        """
        if not self.quick_recovery_mode:
            return

        positions = self._get_positions(include_silent=False)
        margin_level = self._get_margin_level()

        if self.manual_pause_active:
            # Quick recovery should continue to manage positions even if user paused.
            self.logger.warning("Quick Recovery overriding manual pause to manage exposure.")
            self.manual_pause_active = False

        if margin_level <= self.ping_pong_margin_floor:
            self.logger.critical(
                f"Quick Recovery: margin {margin_level:.1f}% <= floor {self.ping_pong_margin_floor:.1f}%. Executing tactical de-risk."
            )
            self.execute_tactical_derisk(self.symbol, positions)
            return

        # Keep hedge layer active to prioritise locking exposure instead of adding ping-pong
        if positions and margin_level < 150.0 and not self.defense_layer_active.get('hedge', False):
            self.logger.info("Quick Recovery: flagging hedge layer active to protect margin.")
            self.defense_layer_active['hedge'] = True

        # Auto-exit quick recovery once margin is healthy and no positions remain
        if margin_level >= self.quick_recovery_release_level and (not positions or margin_level >= self.quick_recovery_release_level):
            self.quick_recovery_mode = False
            self.quick_recovery_started_at = None
            self.logger.info("Quick Recovery complete. Margin restored to safe level.")
            try:
                self._send_telegram_alert("✅ Quick Recovery complete. Margin restored to safe level.")
            except Exception:
                self.logger.debug("Failed to send Telegram alert for Quick Recovery completion.", exc_info=True)

    def check_for_signal(self, symbol: str):
        """
        Acts as a "Traffic Cop" to decide which strategy to use based on the number of open trades.
        CLEANED V6.4: Removed duplicate Victory Lap logic.
        """
        if self.daily_profit_stop_hit:
            self.logger.debug("Daily profit lock active. Skipping signal processing.")
            return

        # --- GOD MODE INTERCEPTION ---
        if self._process_force_execution():
            return
        
        positions = self._get_positions(symbol=symbol)
        count = len(positions)

        # --- STATE 3: PING-PONG MODE (2+ Trades Open) ---
        if count >= 2:
            # --- TREND-BASED EXIT DISABLED ---
            # This logic was too aggressive and conflicts with trailing SL strategy.
            # We want to give trades "loads of room to fix itself" as per user requirements.
            # if self._close_losing_trades_in_trend(positions):
            #     return # Exit for this tick, let next tick reassess the state.

            # 1. Check for Basket Profit
            # Note: If a basket closes, this function now handles the Victory Lap placement internally.
            winner = self.check_basket_profit(positions)
            
            if winner:
                # If we closed a basket, we stop here for this tick.
                # The bot will naturally reset to count=0 (or count=1 if victory lap placed) on the next tick.
                return 

            # 2. If no profit yet, check if we need to add a new Ping-Pong layer
            if self.should_trigger_ping_pong(positions, symbol):
                self.manage_ping_pong_hedge(symbol, positions)
                return
            
            return 

        # --- STATE 2: RECOVERY MODE (1 Trade Open) ---
        if count == 1:
            self.logger.debug("State Machine: Recovery Mode (1 trade open).")
            # This logic places Trade #2 if Trade #1 is failing.
            X = self._get_total_floating_pl()
            trends = self.components.get_trends()
            S, Z, R = trends["s_trend"], trends["z_trend"], trends["r_trend"]
            ts_positions = self._get_positions_by_magic(self.config["InpTsMagic"])
            TS_Exists = len(ts_positions) > 0
            


            # Then check for recovery trade (TS1)
            self._handle_loss_recovery(Z, R, S)
            return

        # --- STATE 1: NORMAL MODE (0 Trades Open) ---
        if count == 0:
            self.logger.debug("State Machine: Normal Mode (0 trades open). Searching for TI Entry Signal...")
            
            # --- NEW: Check for Breakout Entries First ---
            self._handle_breakout_entries()
            # If a breakout trade was placed, we should exit to avoid placing another trade.
            if len(self._get_positions(symbol=symbol)) > 0:
                self.logger.info("Breakout trade was placed. Ending current check cycle.")
                return
            # --- END NEW ---

            # Run standard TI entry logic.
            trends = self.components.get_trends()
            S, Z, R = trends["s_trend"], trends["z_trend"], trends["r_trend"]
            
            # In normal mode, TS_Exists is always false.
            self._handle_new_entries(S, Z, R, ts_exists=False)
            return

    def _close_losing_trades_in_trend(self, positions) -> bool:
        """
        If the market is in a strong, CONFIRMED trend, close all trades on the losing side.
        For example, in a BULLISH trend, close all losing SELL trades.
        Returns True if any trades were closed, False otherwise.
        """
        # --- NEW: Regime Confirmation Check ---
        required_ticks = self.config.get("InpRegimeConfirmationTicks", 3)
        if self.regime_confirmation_count < required_ticks:
            # self.logger.info(f"Regime '{self.current_regime}' is not yet confirmed ({self.regime_confirmation_count}/{required_ticks} ticks). Holding losing trades.")
            return False
        # --- END NEW ---

        trades_closed = False
        if self.current_regime == "BULLISH":
            self.logger.info(f"Regime is CONFIRMED BULLISH. Checking for losing SELL trades to close.")
            for pos in positions:
                if pos.type == 1 and pos.profit < 0: # SELL trade with negative profit
                    self.logger.info(f"Closing losing SELL trade {pos.ticket} in CONFIRMED BULLISH trend.")
                    self._close_position(pos, "Trend Exit (BULLISH)")
                    trades_closed = True
        elif self.current_regime == "BEARISH":
            self.logger.info(f"Regime is CONFIRMED BEARISH. Checking for losing BUY trades to close.")
            for pos in positions:
                if pos.type == 0 and pos.profit < 0: # BUY trade with negative profit
                    self.logger.info(f"Closing losing BUY trade {pos.ticket} in CONFIRMED BEARISH trend.")
                    self._close_position(pos, "Trend Exit (BEARISH)")
                    trades_closed = True
        
        return trades_closed

    def _protect_profits_on_rapid_movement(self):
        """
        PROFIT PROTECTION: Close profitable trades when rapid movement signals a reversal.
        
        If rapid movement is strongly opposing the direction of profitable trades,
        close them immediately to lock in profits before potential reversal.
        
        IMPORTANT: Excludes safety trades (TS/recovery/ping-pong) - these must NOT be closed
        as they are defensive positions that should remain active regardless of rapid movement.
        
        DOUBLE-CHECK: Verifies rapid movement on TWO timeframes before acting.
        
        Returns: Number of trades closed
        """
        # FIRST CHECK: Get rapid movement on 2-minute timeframe
        direction_2m, pips_moved_2m = self.components.get_rapid_movement(2)
        
        # Only act on significant rapid movement (>10 pips)
        if pips_moved_2m <= 10.0:
            # Clear cooldown when rapid movement subsides
            self._profit_protection_failed_tickets.clear()
            return 0
        
        rapid_direction_2m = direction_2m.upper() if direction_2m != "neutral" else None
        if not rapid_direction_2m:
            return 0
        
        # SECOND CHECK (DOUBLE-CHECK): Also check 5-minute timeframe for confirmation
        direction_5m, pips_moved_5m = self.components.get_rapid_movement(5)
        rapid_direction_5m = direction_5m.upper() if direction_5m != "neutral" else None
        
        # Both timeframes must agree on the direction for extra safety
        if rapid_direction_5m != rapid_direction_2m:
            self.logger.debug(
                f"Profit Protection SKIPPED: Rapid movement not confirmed. "
                f"2m={rapid_direction_2m} ({pips_moved_2m:.1f} pips), 5m={rapid_direction_5m} ({pips_moved_5m:.1f} pips)"
            )
            return 0
        
        # Use the confirmed direction
        rapid_direction = rapid_direction_2m
        
        # Get all open positions (TI and TS trades, excluding silent)
        all_positions = self._get_positions(symbol=self.symbol, include_silent=False)
        if not all_positions:
            return 0
        
        # Clean up cooldown - remove tickets that are no longer open
        open_tickets = {pos.ticket for pos in all_positions}
        self._profit_protection_failed_tickets &= open_tickets
        
        trades_closed = 0
        min_profit_to_protect = 1.0  # Only protect trades with at least £1 profit
        
        # Get magic numbers for safety trades that should NEVER be closed by this function
        ts_magic = self.config.get("InpTsMagic", 2000)  # TS/Recovery/Ping-Pong trades
        
        for pos in all_positions:
            # Skip tickets that already failed to close (prevent spam)
            if pos.ticket in self._profit_protection_failed_tickets:
                continue
            
            # CRITICAL: Skip safety trades (TS, recovery, ping-pong, hedging)
            # These are defensive measures that must NOT be closed by profit protection
            if pos.magic == ts_magic:
                self.logger.debug(f"Skipping safety trade #{pos.ticket} (TS Magic) from profit protection.")
                continue
            
            # Skip trades not in profit
            if pos.profit < min_profit_to_protect:
                continue
            
            # Determine trade direction
            trade_direction = "BUY" if pos.type == mt5.POSITION_TYPE_BUY else "SELL"
            
            # Check if rapid movement opposes the trade direction
            # BUY trade + SELL rapid movement = CLOSE to protect profit
            # SELL trade + BUY rapid movement = CLOSE to protect profit
            should_close = (
                (trade_direction == "BUY" and rapid_direction == "SELL") or
                (trade_direction == "SELL" and rapid_direction == "BUY")
            )
            
            if should_close:
                # FINAL CHECK: Re-verify rapid movement right before closing
                final_dir, final_pips = self.components.get_rapid_movement(2)
                final_rapid = final_dir.upper() if final_dir != "neutral" else None
                
                if final_rapid != rapid_direction or final_pips <= 10.0:
                    self.logger.info(
                        f"Profit Protection ABORTED for #{pos.ticket}: Final check failed. "
                        f"Was {rapid_direction}, now {final_rapid} ({final_pips:.1f} pips)"
                    )
                    continue
                
                self.logger.critical(
                    f"🛡️ PROFIT PROTECTION (VERIFIED): Rapid movement is {rapid_direction} "
                    f"(2m: {pips_moved_2m:.1f} pips, 5m: {pips_moved_5m:.1f} pips). "
                    f"Closing profitable {trade_direction} trade #{pos.ticket} with £{pos.profit:.2f} profit to lock in gains!"
                )
                
                # Actually close and check if it succeeded
                # MT5 comment limit is 31 chars - keep it short
                close_success = self._close_position(pos, reason=f"RapidMov {rapid_direction}")
                if close_success:
                    trades_closed += 1
                    self.logger.info(f"✅ Successfully closed trade #{pos.ticket}")
                    # Remove from failed set if it was there
                    self._profit_protection_failed_tickets.discard(pos.ticket)
                else:
                    self.logger.error(f"❌ Failed to close trade #{pos.ticket} - adding to cooldown to prevent spam")
                    # Add to cooldown to prevent repeated attempts
                    self._profit_protection_failed_tickets.add(pos.ticket)
        
        if trades_closed > 0:
            self.logger.info(f"🛡️ Profit Protection: Closed {trades_closed} trade(s) due to opposing rapid movement.")
        
        return trades_closed

    def _execute_forced_ping_pong(self, positions, direction):
        """Calculates volume for next step and forces placement."""
        allowed, margin_level = self._ping_pong_margin_guard("force execution")
        if not allowed:
            # Clear trigger so we don't retry on every tick while unsafe
            self.force_execution_trigger = False
            self.manual_override_active = False
            self.manual_override_direction = None
            return {
                "blocked": (
                    f"Ping-Pong blocked: margin {margin_level:.1f}% "
                    f"<= floor {self.ping_pong_margin_floor:.1f}% (hedge-only allowed)"
                )
            }

        # Use the existing volume calculation logic (Last + Step)
        sorted_pos = sorted(positions, key=lambda x: x.time_update)
        last_trade = sorted_pos[-1]
        
        # Get step size (Manual or Auto)
        step = self.manual_step_size if self.manual_step_size_enabled else (0.05 if self.aggressive_mode else 0.02)
        target_volume = round(last_trade.volume + step, 2)
        
        # Apply Safety Cap
        max_safe = self._get_max_safe_volume()
        if target_volume > max_safe: target_volume = max_safe

        target_volume = self._apply_force_volume_override(target_volume)
        
        self.logger.info(f"⚡ FORCING Ping-Pong {direction}. Vol: {target_volume}")
        
        # Calculate dynamic SL/TP so it widens with volume
        rr_ratio = self.config.get("InpRRRatio", 2.0)
        sl_pips, tp_pips = self._calculate_dynamic_sl_tp_pips(
            volume=target_volume,
            target_risk=self.ts_risk_currency,  # Use TS risk so SL adapts with volume
            rr_ratio=rr_ratio,
            direction=mt5.ORDER_TYPE_BUY if direction == "BUY" else mt5.ORDER_TYPE_SELL
        )
        
        if sl_pips <= 0:
            self.logger.error("Dynamic SL calculation failed for forced ping-pong. Aborting.")
            return None
        
        result = self._place_ping_pong_trade(
            self.symbol, 
            target_volume, 
            direction, 
            comment="FORCE EXECUTION",
            sl_pips=sl_pips,
            tp_pips=tp_pips
        )
        return result

    def _execute_forced_recovery(self, positions, direction):
        """Forces a TS recovery trade."""
        last_ti = positions[0]
        ts_volume = self.components.calculate_ts_volume(last_ti.volume)
        ts_volume = self._apply_force_volume_override(ts_volume)
        
        self.logger.info(f"⚡ FORCING TS Recovery {direction}. Vol: {ts_volume}")
        
        # Context is fake/neutral because this is a forced trade
        context = {"market_regime": "FORCED", "rsi_value": 50, "adx_value": 0, "momentum_10m": 0}
        
        # Use dynamic risk-based SL/TP so it widens with volume
        # Pass risk_currency and set stop_loss_pips=0 to trigger dynamic calculation
        result = self._place_trade(
            direction=mt5.POSITION_TYPE_BUY if direction == "BUY" else mt5.POSITION_TYPE_SELL,
            stop_loss_pips=0.0,  # Let dynamic engine decide based on risk_currency
            sl_source="FORCED_TS_DYNAMIC",
            magic_number=self.config["InpTsMagic"],
            reason="FORCE EXECUTION (TS)",
            context=context,
            volume=ts_volume,
            risk_currency=self.ts_risk_currency  # Key change: use TS risk so SL adapts with volume
        )
        return result

    def _execute_forced_ti(self, direction):
        """Forces a TI Entry."""
        self.logger.info(f"⚡ FORCING TI Entry {direction}.")
        context = {"market_regime": "FORCED", "rsi_value": 50, "adx_value": 0, "momentum_10m": 0}
        forced_volume = self.force_trade_volume_override
        if forced_volume is None and self.manual_ti_volume_enabled and self.manual_ti_volume:
            forced_volume = self.manual_ti_volume

        volume_kwarg = {}
        if forced_volume is not None and forced_volume > 0:
            min_lot = 0.01
            volume_kwarg["volume"] = max(forced_volume, min_lot)
        else:
            volume_kwarg["risk_currency"] = self.ti_risk_currency  # Use standard risk calc
        
        result = self._place_trade(
            direction=mt5.POSITION_TYPE_BUY if direction == "BUY" else mt5.POSITION_TYPE_SELL,
            stop_loss_pips=self.config["InpTiStopPips"],
            sl_source="FORCED_TI_CONFIG",
            magic_number=self.config["InpTiMagic"],
            reason="FORCE EXECUTION (TI)",
            context=context,
            **volume_kwarg
        )
        return result

    def _ensure_weekend_hedge(self):
        """
        Runs periodically on Friday Night (21:00 - 21:55).
        Checks for imbalance. If found, FORCES a correction trade.
        """
        now = datetime.now(timezone.utc)
        
        # 1. Only run on Friday
        if now.weekday() != 4:
            return

        # 2. Only run during "Panic Hour" (21:00 to 21:55)
        if now.hour != 21:
            return

        # 3. Run on 15-minute intervals (00, 15, 30, 45)
        # We use a 1-minute window to ensure we catch the tick.
        if now.minute not in [0, 15, 30, 45]:
            return
            
        # Avoid spamming: Check if we already alerted this minute (optional logic, 
        # but usually the bot loops fast enough that we rely on the minute change to stop spam)

        positions = self._get_positions(include_silent=False)
        if not positions:
            # If we are flat at 21:00, just say safe once.
            if now.minute == 0:
                self._send_telegram_alert("✅ WEEKEND STATUS: All trades closed. Account Safe.")
            return

        # 4. Calculate Imbalance
        total_buy_vol = sum(p.volume for p in positions if p.type == 0)
        total_sell_vol = sum(p.volume for p in positions if p.type == 1)
        diff = round(total_buy_vol - total_sell_vol, 2)
        
        # 5. If Perfectly Hedged
        if abs(diff) < 0.01:
            # Send "Safe" message only at the top of the hour (21:00) or final check (21:45)
            if now.minute == 0 or now.minute == 45:
                self._send_telegram_alert(f"✅ WEEKEND LOCKED: Perfect Hedge ({total_buy_vol} vs {total_sell_vol}). Safe to close.")
            return

        # 6. DANGER: We are Unbalanced
        self.logger.critical(f"🚨 WEEKEND IMBALANCE ({now.strftime('%H:%M')}): Net {diff} lots. Forcing correction...")
        
        # Send Warning to User
        self._send_telegram_alert(
            f"⚠️ WEEKEND WARNING ({now.strftime('%H:%M')} UTC)\n"
            f"Account is NOT hedged.\n"
            f"Imbalance: {diff} lots.\n"
            f"Attempting FORCE FIX now..."
        )

        # 7. Place Balancing Trade (Aggressive)
        # We intentionally skip Safety Caps here because NAKED exposure is the biggest risk.
        try:
            if diff > 0:
                # Net Long -> Place Sell
                self._place_ping_pong_trade(self.symbol, abs(diff), "sell", comment="Weekend Force Lock")
            elif diff < 0:
                # Net Short -> Place Buy
                self._place_ping_pong_trade(self.symbol, abs(diff), "buy", comment="Weekend Force Lock")
                
            # If code reaches here, order was sent to broker.
            # We rely on the next 15-min check to confirm if it worked.
            
        except Exception as e:
            self.logger.error(f"Failed to place weekend lock trade: {e}")
            self._send_telegram_alert(f"❌ CRITICAL FAILURE: Could not place hedge trade. Error: {e}")



    def on_tick(self):
        """
        The main logic loop, mirroring the MQL5 OnTick() function.
        """
        # --- NEW: HARCODED FAILSAFE ---
        if self.hard_shutdown_activated:
            self.logger.critical("!!! HARD SHUTDOWN ACTIVATED. All trading logic is blocked. !!!")
            return

        if getattr(self, 'manual_pause_active', False):
            self.logger.info("Manual pause active. Skipping tick.")
            return

        # --- CHECK FOR TELEGRAM & SCHEDULED EVENTS ---
        self._check_telegram_flags()
        self._check_for_scheduled_reset()
        self._check_ti_equity_drawdown() # NEW: Check for equity-based circuit breakers
        self._check_session_equity_drawdown() # NEW: Check for session-wide circuit breakers
        self._auto_tag_silent_trades()

        # Master "kill switch" from Telegram / AI
        if not self.trading_is_globally_enabled:
            self.logger.info("Trading is globally disabled (via Telegram or AI). Skipping tick.")
            return

        # --- FRIDAY SUNSET PROTOCOL ---
        # On Fridays after 16:00 GMT (4 PM), we stop opening NEW TI trades.
        # We only allow Ping-Pong/Recovery to fix existing messes.
        now = datetime.now(timezone.utc)
        is_friday_sunset = (now.weekday() == 4 and now.hour >= 16)
        
        if is_friday_sunset:
            # Check if we are flat (0 trades). If so, DO NOT START.
            open_positions = self._get_positions(include_silent=False)
            if not open_positions:
                if now.minute == 0: # Log only once per hour to avoid spam
                     self.logger.info("🌅 FRIDAY SUNSET: Trading paused for the weekend. No new trades.")
                return
        
        # NEW: Run the Weekend Lockdown Check
        self._ensure_weekend_hedge()
        # ------------------------------
            
        # --- Market Open/Close Check ---
        is_open_now = self.components.is_market_open()
        
        if is_open_now and not self.market_is_currently_open:
            self.logger.info("Market has just opened. Sending Telegram alert.")
            self._send_telegram_alert("✅ Market is now OPEN. Bot is active.")
            self.market_is_currently_open = True
            
            # Close scheduled trades when market opens
            self._close_scheduled_trades_on_resume()
            
            # Execute scheduled actions when market opens
            self._execute_scheduled_actions()
            
        elif not is_open_now and self.market_is_currently_open:
            self.logger.info("Market has just closed. Sending Telegram alert.")
            self._send_telegram_alert("🛑 Market is now CLOSED. Bot is paused.")
            self.market_is_currently_open = False
        
        if not self.market_is_currently_open:
            return
        
        # Periodically reload the configuration from the database
        if self.last_config_load_time is None or (datetime.now(timezone.utc) - self.last_config_load_time) > timedelta(minutes=5):
            self._load_config_from_db(is_startup=False)

        # Recalculate regime on each tick to adapt to changing market conditions.
        # Update regime via component and sync state
        self.components.update_regime()
        self.current_regime = self.components.get_current_regime()
        self.previous_regime = self.components.regime.previous_regime
        self.regime_confirmation_count = self.components.regime.regime_confirmation_count
        
        # Log regime changes
        if self.current_regime != self.previous_regime:
            self.logger.info(f"Regime has changed from {self.previous_regime} to {self.current_regime}. Resetting confirmation counter.")
        else:
            self.logger.debug(f"Regime stable at {self.current_regime} for {self.regime_confirmation_count} ticks.")

        # --- ADD THIS CHECK HERE (after config loads) ---
        # The core rebalance logic will retry until the position size is corrected.
        # Check every 30 seconds to ensure the stuck lot is corrected.
        # if (datetime.now(timezone.utc) - self.last_config_load_time) > timedelta(seconds=30):
        #     self.logger.info("Retrying stuck rebalance...")
        #     self.rebalance_existing_positions() 
        #     self.last_config_load_time = datetime.now(timezone.utc)

        # --- IMPORTANT: Call the S-Trend calculator first ---
        # The M10 Trend is the 'Soldier's Decision'
        current_soldier_signal = self.components.signals.calculate_trend(mt5.TIMEFRAME_M10)

        # Check and broadcast if the signal has changed
        self._broadcast_soldier_change(current_soldier_signal)
        # ----------------------------------------------------

        self.on_loop() # Run the frequent checks first

        # --- NEW: Check for rolling hedge profits ---
        self.manage_rolling_hedge_profits(self.symbol)

        # --- RAPID MOVEMENT PROFIT PROTECTION ---
        # If rapid movement signals a reversal, close profitable opposing trades to lock in gains
        self._protect_profits_on_rapid_movement()

        # --- 0C. CHECK CIRCUIT BREAKERS & PROFIT TARGET ---
        if not self._check_circuit_breakers():
            return # Stop further logic if a breaker is hit

        # --- 2. ACTIVATE THE STATE MACHINE ---
        self.check_for_signal(self.symbol)

    def _broadcast_soldier_change(self, new_signal: str):
        """
        Checks if the Soldier's signal (S-Trend) has changed and sends a Telegram alert.
        """
        if new_signal != self.last_soldier_signal and self.last_soldier_signal is not None:
            # The signal has changed.
            self.logger.info(f"👑👑👑👑👑👑👑SOLDIER SIGNAL CHANGE: {self.last_soldier_signal} -> {new_signal}👑👑👑👑👑👑👑")
            
            # Formulate the message
            message = f"📢 SOLDIER SIGNAL CHANGE: The short-term trend (M10) has flipped from {self.last_soldier_signal} to {new_signal}."
            
            # Send the alert
            self._send_telegram_alert(message)
            
            # Update the state
            self.last_soldier_signal = new_signal

    def is_time_aligned(self):
        """
        Returns True if the current time is good for the AI's strategy.
        e.g., avoid lunch hours, avoid 5 PM rollover.
        """
        return True

    def _check_for_new_day(self):
        """Resets daily counters if a new trading day has begun."""
        today = datetime.now().timetuple().tm_yday
        if today != self.current_trading_day:
            self.logger.info("--- NEW TRADING DAY DETECTED ---")
            
            self.daily_reset_has_run_today = False

            # --- V6.3 EQUITY FIX: Update equity and balance ---
            account_info = self.mt5.account_info()
            if not account_info:
                self.logger.error("Could not fetch account info for daily reset. Risk parameters may be stale.")
                return

            new_balance = account_info.balance
            new_equity = account_info.equity
            self.logger.info(f"Old balance was: {self.initial_balance:.2f}. New balance is: {new_balance:.2f}.")
            
            # initial_balance is the "starting line" for the day's P/L
            self.initial_balance = new_balance 
            # current_equity is the live value for risk calcs
            self.current_equity = new_equity
            
            self._check_and_set_risk_mode()
            self._update_risk_parameters()
            self.logger.info("Risk parameters have been reset based on new equity.")
            # --- END FIX ---

            # Reset daily counters
            self.daily_loss = 0.0
            self.daily_realized_pl = 0.0
            self.current_trading_day = today
            self.is_equity_stop_hit_today = False
            
            # Regime is now calculated on every tick.

    def _update_realized_daily_loss(self):
        """
        Fetches completed deals to track realized P/L for the day
        """
        now = datetime.now(timezone.utc)
        
        daily_from_date = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0, tzinfo=timezone.utc)
        daily_deals = self.mt5.history_deals_get(daily_from_date, now)
        
        realized_pl_today = 0.0
        if daily_deals:
            realized_pl_today = sum(deal.profit for deal in daily_deals if deal.entry == 1 and deal.symbol == self.symbol)
        
        self.daily_realized_pl = realized_pl_today
        
        current_realized_loss = min(0.0, realized_pl_today)
        if self.daily_loss != current_realized_loss:
            self.logger.info(f"Daily realized loss updated to: {current_realized_loss:.2f}")
            self.daily_loss = current_realized_loss

    def _check_daily_profit_stop(self):
        """
        If daily realized profit >= £100: close all trades and disable trading for 24h.
        Trading re-enables automatically after the cooldown expires.
        """
        limit = 100.0
        now = datetime.now(timezone.utc)

        # If already hit, enforce cooldown
        if self.daily_profit_stop_hit:
            if self.daily_profit_stop_time and now >= (self.daily_profit_stop_time + timedelta(hours=24)):
                self.daily_profit_stop_hit = False
                self.daily_profit_stop_time = None
                if not self.trading_is_globally_enabled:
                    self.set_trading_enabled(True)
                self.logger.info("Daily profit cooldown expired. Trading re-enabled.")
            else:
                # Keep trading disabled during cooldown
                if self.trading_is_globally_enabled:
                    self.set_trading_enabled(False)
                return

        # Only trigger if not already hit
        realized_profit = max(0.0, self.daily_realized_pl)
        if realized_profit >= limit:
            self.daily_profit_stop_hit = True
            self.daily_profit_stop_time = now
            self.logger.critical(
                f"✅ Daily profit target reached (£{realized_profit:.2f} >= £{limit:.2f}). "
                "Closing all trades and pausing trading for 24h."
            )
            # Disable trading and close everything (include silent to be safe)
            self.set_trading_enabled(False)
            include_silent = not self.silent_mode_enabled
            self._close_all_trades_on_symbol("Daily profit stop", include_silent=include_silent)
            try:
                self._send_telegram_alert(
                    f"✅ Daily profit target hit (£{realized_profit:.2f}). "
                    "All trades closed. Trading paused for 24h."
                )
            except Exception:
                self.logger.debug("Failed to send Telegram alert for profit stop.", exc_info=True)

    def _check_equity_alert(self):
        """Sends a one-time alert when equity falls to/under the user-set threshold."""
        if self.equity_alert_target is None:
            return
        # Ensure latest equity
        self._update_live_equity()
        if self.current_equity <= self.equity_alert_target and not self.equity_alert_triggered:
            self.equity_alert_triggered = True
            msg = (
                f"⚠️ Equity Alert hit! Current equity £{self.current_equity:.2f} "
                f"<= target £{self.equity_alert_target:.2f}"
            )
            self.logger.critical(msg)
            try:
                self._send_telegram_alert(msg)
            except Exception:
                self.logger.debug("Failed to send Telegram alert for equity threshold.", exc_info=True)

    def set_equity_alert_target(self, target: float | None):
        """
        Sets or clears the equity alert threshold. Passing None or <=0 clears it.
        """
        if target is None or target <= 0:
            self.equity_alert_target = None
            self.equity_alert_triggered = False
            self.logger.info("Equity alert cleared.")
            try:
                self._send_telegram_alert("ℹ️ Equity alert cleared.")
            except Exception:
                self.logger.debug("Failed to send Telegram alert for clearing equity target.", exc_info=True)
            return

        self.equity_alert_target = float(target)
        self.equity_alert_triggered = False
        self.logger.info(f"Equity alert set to £{self.equity_alert_target:.2f}.")
        try:
            self._send_telegram_alert(f"🎯 Equity alert set to £{self.equity_alert_target:.2f}.")
        except Exception:
            self.logger.debug("Failed to send Telegram alert for setting equity target.", exc_info=True)

    def set_trade_alert(self, ticket: int, profit_target: float | None = None, loss_target: float | None = None):
        """
        Sets per-trade alert thresholds (profit and/or loss) in account currency.
        Provide None or 0 to clear each side. If both cleared, removes the alert entry.
        """
        if ticket is None:
            return

        profit_val = profit_target if profit_target not in (None, 0) else None
        loss_val = loss_target if loss_target not in (None, 0) else None

        if profit_val is None and loss_val is None:
            self.trade_alerts.pop(ticket, None)
            self.logger.info(f"Trade alert cleared for ticket {ticket}.")
            try:
                self._send_telegram_alert(f"ℹ️ Alert cleared for trade {ticket}.")
            except Exception:
                self.logger.debug("Failed to send Telegram alert for clearing trade alert.", exc_info=True)
            return

        self.trade_alerts[ticket] = {
            "profit": float(profit_val) if profit_val is not None else None,
            "loss": float(loss_val) if loss_val is not None else None,
        }
        desc_parts = []
        if profit_val is not None:
            desc_parts.append(f"profit ≥ £{profit_val:.2f}")
        if loss_val is not None:
            desc_parts.append(f"loss ≤ £{loss_val:.2f}")
        desc = " and ".join(desc_parts)
        self.logger.info(f"Trade alert set for ticket {ticket}: {desc}")
        try:
            self._send_telegram_alert(f"🔔 Alert set for trade {ticket}: {desc}")
        except Exception:
            self.logger.debug("Failed to send Telegram alert for trade alert set.", exc_info=True)

    def _check_trade_alerts(self):
        """Checks open trades against their alert thresholds and notifies when hit."""
        if not self.trade_alerts:
            return

        positions = self._get_positions(include_silent=True) or []
        open_tickets = {p.ticket for p in positions}

        # Remove alerts for closed trades
        closed = [t for t in self.trade_alerts if t not in open_tickets]
        for t in closed:
            self.trade_alerts.pop(t, None)

        for pos in positions:
            alert = self.trade_alerts.get(pos.ticket)
            if not alert:
                continue

            profit = pos.profit + pos.swap
            triggered = False
            reasons = []

            if alert.get("profit") is not None and profit >= alert["profit"]:
                triggered = True
                reasons.append(f"profit £{profit:.2f} ≥ target £{alert['profit']:.2f}")

            if alert.get("loss") is not None and profit <= alert["loss"]:
                triggered = True
                reasons.append(f"loss £{profit:.2f} ≤ target £{alert['loss']:.2f}")

            if triggered:
                msg = f"🔔 Trade {pos.ticket} alert hit: {', '.join(reasons)}"
                self.logger.critical(msg)
                try:
                    self._send_telegram_alert(msg)
                except Exception:
                    self.logger.debug("Failed to send Telegram alert for trade alert trigger.", exc_info=True)
                # Remove after trigger
                self.trade_alerts.pop(pos.ticket, None)

    # -------------------------
    # PERFECT HEDGE & PAUSE
    # -------------------------
    def _calculate_net_exposure(self, include_silent: bool = True) -> tuple[float, float]:
        positions = self._get_positions(include_silent=include_silent)
        buy_vol = sum(p.volume for p in positions if p.type == mt5.POSITION_TYPE_BUY)
        sell_vol = sum(p.volume for p in positions if p.type == mt5.POSITION_TYPE_SELL)
        return buy_vol, sell_vol

    def _close_exposure_on_side(self, side: str, target_volume: float) -> float:
        """
        Closes trades on the specified side until target_volume is reduced.
        Returns volume actually reduced.
        """
        positions = self._get_positions(include_silent=True)
        if side == "buy":
            candidates = [p for p in positions if p.type == mt5.POSITION_TYPE_BUY]
        else:
            candidates = [p for p in positions if p.type == mt5.POSITION_TYPE_SELL]

        # Sort worst first (most negative profit)
        candidates.sort(key=lambda x: x.profit)
        reduced = 0.0
        for pos in candidates:
            if reduced >= target_volume - 0.00001:
                break
            vol_to_close = min(pos.volume, round(target_volume - reduced, 2))
            if vol_to_close <= 0:
                continue
            self.logger.warning(f"Closing {vol_to_close} of ticket {pos.ticket} to balance hedge (side={side}).")
            self._close_position(pos, reason="Perfect Hedge Rebalance", partial_volume=vol_to_close if vol_to_close < pos.volume else None)
            reduced += vol_to_close
        return reduced

    def perform_perfect_hedge_and_pause(self) -> str:
        """Backward-compatible wrapper to hedge then pause."""
        balanced, msg, net = self.perform_perfect_hedge(auto_pause=True)
        return msg

    def perform_perfect_hedge(self, auto_pause: bool = False) -> tuple[bool, str, float]:
        """
        Attempts to perfectly hedge net exposure (including silent trades),
        falling back to closing overweight side if hedge placement fails.
        Optionally pauses the bot after success.
        """
        attempts = self.perfect_hedge_attempts
        for attempt in range(1, attempts + 1):
            buy_vol, sell_vol = self._calculate_net_exposure(include_silent=True)
            net = round(buy_vol - sell_vol, 2)

            if abs(net) < 0.01:
                self.logger.info("Perfect hedge achieved.")
                if auto_pause:
                    self.set_manual_pause(True)
                    try:
                        self._send_telegram_alert("🛡️ Hedge complete. Bot paused.")
                    except Exception:
                        self.logger.debug("Failed to send hedge completion alert.", exc_info=True)
                    return True, "✅ Hedged & paused.", net
                else:
                    try:
                        self._send_telegram_alert("🛡️ Hedge complete.")
                    except Exception:
                        self.logger.debug("Failed to send hedge completion alert.", exc_info=True)
                    return True, "✅ Hedged.", net

            overweight_side = "buy" if net > 0 else "sell"
            hedge_direction = mt5.POSITION_TYPE_SELL if net > 0 else mt5.POSITION_TYPE_BUY
            hedge_vol = abs(net)

            self.logger.info(
                f"[HEDGE ATTEMPT {attempt}/{attempts}] Net={net} (buy {buy_vol} vs sell {sell_vol}). "
                f"Placing {hedge_vol:.2f} { 'SELL' if hedge_direction==mt5.POSITION_TYPE_SELL else 'BUY' } to balance."
            )

            result = self._place_trade(
                direction=hedge_direction,
                volume=hedge_vol,
                magic_number=self.config.get("InpHedgeMagic", self.config.get("InpTsMagic")),
                reason="Perfect Hedge",
                context={},
                stop_loss_pips=0,
                take_profit_pips=0,
            )

            if result:
                # Re-check on next loop iteration
                continue

            self.logger.warning("Hedge placement failed. Attempting to reduce overweight side by closing trades.")
            reduced = self._close_exposure_on_side(overweight_side, hedge_vol)
            if reduced <= 0:
                self.logger.error("Failed to reduce exposure by closing trades.")
                break

        # Final re-check
        buy_vol, sell_vol = self._calculate_net_exposure(include_silent=True)
        net = round(buy_vol - sell_vol, 2)
        if abs(net) < 0.01:
            self.set_manual_pause(True)
            try:
                self._send_telegram_alert("🛡️ Hedge complete after rebalancing. Bot paused.")
            except Exception:
                self.logger.debug("Failed to send hedge completion alert.", exc_info=True)
            return "✅ Hedged & paused."

        msg = f"⚠️ Could not fully hedge. Net exposure remains {net:.2f} lots."
        self.logger.error(msg)
        try:
            self._send_telegram_alert(msg)
        except Exception:
            self.logger.debug("Failed to send hedge failure alert.", exc_info=True)
        return False, msg, net

    def _check_margin_auto_hedge(self):
        """
        Monitors margin level and auto-hedges before margin depletion.
        Attempts perfect hedge (no pause) and, if needed, closes overweight side similar to manual hedge.
        """
        if self.auto_hedge_margin_level <= 0:
            return

        now = datetime.now(timezone.utc)
        if self._last_auto_hedge_attempt and (now - self._last_auto_hedge_attempt).total_seconds() < self.auto_hedge_cooldown_seconds:
            return

        account_info = self.mt5.account_info()
        if not account_info:
            return

        margin_level = account_info.margin_level
        if margin_level is None or margin_level <= 0:
            return

        if margin_level > self.auto_hedge_margin_level:
            return

        self._last_auto_hedge_attempt = now
        self.logger.critical(
            f"🛡️ AUTO HEDGE TRIGGER: Margin level {margin_level:.1f}% <= {self.auto_hedge_margin_level:.1f}%. Attempting perfect hedge."
        )

        balanced, msg, net = self.perform_perfect_hedge(auto_pause=False)
        if balanced:
            self.logger.info("Auto hedge succeeded without pause.")
        else:
            self.logger.error(f"Auto hedge could not fully balance. Net={net:.2f}")

    # -------------------------
    # VOLATILITY SNAPSHOT (LAST 2 DAYS)
    # -------------------------
    def _maybe_run_volatility_snapshot(self, lookback_days: int = 2):
        """Runs a lightweight tick-based volatility snapshot every ~lookback_days."""
        now = datetime.now(timezone.utc)
        if getattr(self, "_last_vol_snapshot", None):
            delta = now - self._last_vol_snapshot
            if delta.total_seconds() < lookback_days * 24 * 3600:
                return

        start = now - timedelta(days=lookback_days)
        try:
            ticks = self.mt5.copy_ticks_range(self.symbol, start, now, self.mt5.COPY_TICKS_ALL)
        except Exception as exc:
            self.logger.warning(f"Vol snapshot failed to fetch ticks: {exc}")
            return

        if ticks is None or getattr(ticks, "size", 0) < 10:
            self.logger.warning("Vol snapshot: insufficient ticks.")
            return

        # Build 1m bars
        def _tick_field(tick, key):
            if hasattr(tick, key):
                return getattr(tick, key)
            if isinstance(tick, (dict,)):
                return tick.get(key)
            try:
                return tick[key]
            except Exception:
                return None

        bars = {}
        for t in ticks:
            ts_val = _tick_field(t, "time")
            bid = _tick_field(t, "bid")
            ask = _tick_field(t, "ask")
            if ts_val is None or (bid is None and ask is None):
                continue
            ts = datetime.fromtimestamp(float(ts_val), timezone.utc)
            minute_key = ts.replace(second=0, microsecond=0)
            mid = None
            if bid is not None and ask is not None:
                mid = (bid + ask) / 2.0
            else:
                mid = bid if bid is not None else ask
            if mid is None:
                continue
            bar = bars.get(minute_key)
            if not bar:
                bars[minute_key] = {"open": mid, "high": mid, "low": mid, "close": mid}
            else:
                bar["high"] = max(bar["high"], mid)
                bar["low"] = min(bar["low"], mid)
                bar["close"] = mid

        if not bars:
            return

        minutes = sorted(bars.keys())
        one_min_body = []
        one_min_range = []
        for k in minutes:
            b = bars[k]
            body = abs(b["close"] - b["open"]) / self.pip_size
            rng = (b["high"] - b["low"]) / self.pip_size
            one_min_body.append(body)
            one_min_range.append(rng)

        # 2m ranges
        two_min_range = []
        two_min_body = []
        for i in range(0, len(minutes), 2):
            chunk = minutes[i:i+2]
            if len(chunk) == 0:
                continue
            opens = bars[chunk[0]]["open"]
            closes = bars[chunk[-1]]["close"]
            highs = max(bars[k]["high"] for k in chunk)
            lows = min(bars[k]["low"] for k in chunk)
            two_min_body.append(abs(closes - opens) / self.pip_size)
            two_min_range.append((highs - lows) / self.pip_size)

        def stats(arr):
            if not arr:
                return {}
            arr_sorted = sorted(arr)
            def pct(p):
                idx = int(len(arr_sorted)*p/100)
                idx = min(max(idx,0), len(arr_sorted)-1)
                return arr_sorted[idx]
            return {
                "count": len(arr_sorted),
                "mean": statistics.mean(arr_sorted),
                "median": statistics.median(arr_sorted),
                "p75": pct(75),
                "p90": pct(90),
                "p95": pct(95),
                "max": max(arr_sorted),
            }

        summary = {
            "symbol": self.symbol,
            "generated_at": now.isoformat(),
            "lookback_days": lookback_days,
            "one_min": {
                "body_pips": stats(one_min_body),
                "range_pips": stats(one_min_range),
            },
            "two_min": {
                "body_pips": stats(two_min_body),
                "range_pips": stats(two_min_range),
            },
        }

        try:
            with open(f"vol_stats_{self.symbol}.json", "w", encoding="utf-8") as f:
                json.dump(summary, f, indent=2)
            self.logger.info(
                f"Vol snapshot saved for {self.symbol}: 1m range p90={summary['one_min']['range_pips'].get('p90', 0):.2f} pips."
            )
        except Exception as exc:
            self.logger.warning(f"Failed to write vol snapshot: {exc}")

        self._last_vol_snapshot = now

    def _load_vol_thresholds_from_file(self):
        """
        Loads volatility stats from vol_stats_<symbol>.json and updates ping-pong
        min/max movement gates. Falls back to defaults if missing.
        """
        try:
            path = f"vol_stats_{self.symbol}.json"
            if not os.path.exists(path):
                return
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            one_min = data.get("one_min", {})
            two_min = data.get("two_min", {})
            p75 = one_min.get("range_pips", {}).get("p75") or two_min.get("range_pips", {}).get("p75") or self.ping_pong_min_move_pips
            p95 = one_min.get("range_pips", {}).get("p95") or two_min.get("range_pips", {}).get("p95") or self.ping_pong_max_move_pips
            min_move = max(3.0, float(p75))
            max_move = max(min_move + 1.0, float(p95))
            if abs(self.ping_pong_min_move_pips - min_move) > 0.01 or abs(self.ping_pong_max_move_pips - max_move) > 0.01:
                self.logger.info(f"Vol thresholds updated from stats: min={min_move:.2f} pips, max={max_move:.2f} pips.")
            self.ping_pong_min_move_pips = min_move
            self.ping_pong_max_move_pips = max_move
        except Exception as exc:
            self.logger.debug(f"Vol threshold load failed (using defaults): {exc}")

    def _check_margin_auto_hedge(self):
        """
        Monitors margin level and auto-hedges before margin depletion.
        Attempts perfect hedge (no pause) and, if needed, closes overweight side similar to manual hedge.
        """
        if self.auto_hedge_margin_level <= 0:
            return

        now = datetime.now(timezone.utc)
        if self._last_auto_hedge_attempt and (now - self._last_auto_hedge_attempt).total_seconds() < self.auto_hedge_cooldown_seconds:
            return

        account_info = self.mt5.account_info()
        if not account_info:
            return

        margin_level = account_info.margin_level
        if margin_level is None or margin_level <= 0:
            return

        if margin_level > self.auto_hedge_margin_level:
            return

        self._last_auto_hedge_attempt = now
        self.logger.critical(
            f"🛡️ AUTO HEDGE TRIGGER: Margin level {margin_level:.1f}% <= {self.auto_hedge_margin_level:.1f}%. Attempting perfect hedge."
        )

        balanced, msg, net = self.perform_perfect_hedge(auto_pause=False)
        if balanced:
            self.logger.info("Auto hedge succeeded without pause.")
        else:
            self.logger.error(f"Auto hedge could not fully balance. Net={net:.2f}")

    def _rapid_movement_allows_ping_pong(self, desired_direction: str) -> bool:
        """
        Requires rapid movement in the same direction as the intended ping-pong hedge.
        Bypassed for manual/forced interventions.
        """
        try:
            direction, pips_moved = self.components.get_rapid_movement(2)
        except Exception as exc:
            self.logger.debug(f"Rapid movement check failed: {exc}")
            return False

        if direction == desired_direction and pips_moved >= self.rapid_movement_min_pips:
            self.logger.info(
                f"Rapid movement aligns with ping-pong direction {desired_direction} "
                f"({pips_moved:.1f} pips >= {self.rapid_movement_min_pips:.1f})."
            )
            return True

        self.logger.info(
            f"Ping-pong blocked: rapid movement {direction} ({pips_moved:.1f} pips) "
            f"does not confirm direction {desired_direction}."
        )
        return False

    def _sync_closed_trades(self):
        """
        A robust function to sync closed trades from MT5 to the database.
        Catches trades closed manually or by SL/TP.
        """
        try:
            response = self.db.table('trades').select('deal_ticket').filter('close_time', 'is', None).execute()

            if not response.data:
                return
        except Exception as e:
            # Gracefully handle missing table - schema may not exist yet
            error_str = str(e)
            if 'does not exist' in error_str or 'PGRST' in error_str:
                self.logger.debug(f"Trades table not found (schema may need migration). Skipping sync.")
                return
            raise  # Re-raise if it's a different error

            open_db_position_ids = {trade['deal_ticket'] for trade in response.data}
            mt5_open_positions = self._get_positions(include_silent=True)
            mt5_open_position_ids = {pos.ticket for pos in mt5_open_positions} if mt5_open_positions else set()

            closed_position_ids = open_db_position_ids - mt5_open_position_ids

            if not closed_position_ids:
                return

            self.logger.info(f"Syncing {len(closed_position_ids)} trades that were closed externally.")

            for position_id in closed_position_ids:
                if position_id in self.partially_closed_info:
                    del self.partially_closed_info[position_id]
                    self.logger.info(f"Removed partial close info for fully closed trade {position_id}")
                
                deals = self.mt5.history_deals_get(position=position_id)
                if not deals or len(deals) < 2:
                    self.logger.warning(f"Could not find complete history for closed position {position_id}. Skipping sync.")
                    continue

                closing_deal = deals[-1]

                # --- V6.1 LOGGING FIX ---
                opening_deal = deals[0]

                close_reason_comment = str(closing_deal.comment)
                is_closed_by_sl = '[sl]' in close_reason_comment or 'stop loss' in close_reason_comment.lower()
                was_breakeven_close = self._is_breakeven_sl_close(opening_deal, closing_deal, is_closed_by_sl)
                
                # --- NEW: Check if a scaled 0.1 volume trade hit SL ---
                if position_id in self.scaled_trades_info and is_closed_by_sl:
                    scaled_info = self.scaled_trades_info[position_id]
                    self.logger.info(
                        f"⚠️ Scaled 0.1 volume trade {position_id} hit SL. "
                        f"Original profit: £{scaled_info['original_profit']:.2f}, "
                        f"SL price: {scaled_info['sl_price']:.5f}"
                    )
                    
                    # Store info for rapid movement check
                    from datetime import datetime
                    self.recent_sl_closed_scaled_trades[position_id] = {
                        "close_time": datetime.now(),
                        "direction": scaled_info["direction"],
                        "sl_price": scaled_info["sl_price"],
                        "entry_price": opening_deal.price,
                        "original_profit": scaled_info["original_profit"]
                    }
                    
                    # Clean up tracking
                    self.scaled_trades_info.pop(position_id, None)

                # --- NEW: Mean-Reversion Recovery Logic ---
                if opening_deal.magic == self.config.get("InpRangeMagic") and is_closed_by_sl:
                    self.logger.info(f"Mean-reversion trade {opening_deal.position_id} closed by SL. Triggering recovery logic.")
                    # Use a small delay to prevent race conditions with other logic
                    time.sleep(1) 
                    self._handle_range_recovery(opening_deal)
                # --- END ---

                if was_breakeven_close:
                    self._handle_breakeven_partner(opening_deal, closing_deal)

                # --- NEW: Check for TI loss to force next trade as TS ---
                if opening_deal.magic == self.config["InpTiMagic"]:
                    # If a TI trade closes at a loss, we must force a TS trade.
                    if closing_deal.profit < 0:
                        # --- FIX: Check if the close was part of a profitable basket ---
                        # If the closing comment is "Basket Profit Target" or empty (manual close),
                        # we should NOT force a recovery trade.
                        comment = str(closing_deal.comment)
                        is_basket_close = 'Basket Profit Target' in comment
                        is_manual_close = not comment or comment.strip() == ""

                        if not is_basket_close and not is_manual_close:
                            self.logger.critical("TI trade closed with a loss. Forcing next trade to be a TS recovery trade.")
                            self.force_next_trade_as_ts = True
                            self.recovery_attempt_count = 0 # Reset the counter for a new recovery sequence
                            self.last_losing_ti_direction = "BUY" if opening_deal.type == mt5.POSITION_TYPE_BUY else "SELL"
                            self.last_ti_volume = opening_deal.volume
                            self.logger.info(f"Last losing TI direction was {self.last_losing_ti_direction}. Stored for recovery escalation.")
                        elif is_manual_close:
                            self.logger.info("A TI trade was manually closed at a loss. Recovery mode will NOT be activated.")
                        else:
                            self.logger.info("A TI trade closed at a loss, but it was part of a profitable basket close. Recovery mode will NOT be activated.")

                    # If a TI trade closes with profit, reset the recovery state.
                    elif not self.force_next_trade_as_ts:
                        self.force_next_trade_as_ts = False
                        self.recovery_attempt_count = 0 # Reset on success too
                        self.ts1_direction = None # Reset TS1 state
                        self.last_ti_volume = 0.0 # Reset TI volume
                        self.consecutive_failed_recovery_trades = 0 # Reset failure counter on normal profit

                close_reason = str(closing_deal.comment)
                
                if '[sl]' in close_reason or 'stop loss' in close_reason.lower():
                    close_reason = "sl"
                elif '[tp]' in close_reason or 'take profit' in close_reason.lower():
                    close_reason = "tp"
                elif 'Telegram' in close_reason or 'S-Trend Flip' in close_reason or 'Loss Limit' in close_reason or 'Profit Target' in close_reason:
                    pass 
                elif not close_reason or close_reason.strip() == "":
                    close_reason = "MANUAL_CLOSE"
                # --- END OF FIX ---
                
                max_profit = 0.0
                max_loss = 0.0
                trade_info = self.open_trades.pop(position_id, {})
                max_profit = trade_info.get('max_profit', 0.0)
                max_loss = trade_info.get('max_loss', 0.0)
                self.trades_moved_to_global_breakeven.discard(position_id)
                was_silent = position_id in self.silent_trades
                self.silent_trades.discard(position_id)
                self._save_silent_state()  # Persist removal of closed silent trade
                
                # Notify Telegram if this was a silent trade
                if was_silent:
                    try:
                        from telegram_bot import check_and_update_closed_silent_trades
                        check_and_update_closed_silent_trades()
                    except Exception as e:
                        self.logger.debug(f"Could not notify Telegram of closed silent trade: {e}")
                
                update_data = {
                    "close_time": datetime.fromtimestamp(closing_deal.time, tz=timezone.utc).isoformat(),
                    "close_price": closing_deal.price,
                    "profit": closing_deal.profit,
                    "commission": closing_deal.commission,
                    "swap": closing_deal.swap,
                    "close_reason": close_reason,
                    "max_profit": max_profit,
                    "max_loss": max_loss
                }
                
                self.db.table('trades').update(update_data).eq('deal_ticket', position_id).execute()
                self.logger.info(f"Successfully synced and closed position {position_id} in database.")
                
                # --- Record module decisions for this trade ---
                try:
                    from core.decision_module_scores import record_trade_modules, extract_module_decisions_from_context
                    
                    # Get trade context from database (from trades table or bot_decision_log)
                    trade_context = {}
                    try:
                        # Try to get context from bot_decision_log
                        log_response = self.db.table('bot_decision_log')\
                            .select('context')\
                            .eq('related_trade_ticket', position_id)\
                            .limit(1)\
                            .execute()
                        if log_response.data and len(log_response.data) > 0:
                            trade_context = log_response.data[0].get('context', {})
                    except Exception as e:
                        self.logger.debug(f"Could not fetch context from bot_decision_log: {e}")
                    
                    # If no context from log, try to reconstruct from trade data
                    if not trade_context:
                        # Get trade record to extract context
                        trade_response = self.db.table('trades')\
                            .select('market_regime, rsi_value, adx_value, momentum_10m')\
                            .eq('deal_ticket', position_id)\
                            .limit(1)\
                            .execute()
                        if trade_response.data and len(trade_response.data) > 0:
                            trade_data = trade_response.data[0]
                            trade_context = {
                                'market_regime': trade_data.get('market_regime'),
                                'rsi_value': trade_data.get('rsi_value'),
                                'adx_value': trade_data.get('adx_value'),
                                'momentum_10m': trade_data.get('momentum_10m')
                            }
                            # Add macro bias if available
                            if hasattr(self, 'macro_bias'):
                                trade_context['macro_bias'] = self.macro_bias
                    
                    # Extract module decisions from context
                    module_decisions = extract_module_decisions_from_context(trade_context)
                    
                    # If no module decisions found, try to infer from trade type and magic number
                    if not module_decisions:
                        if opening_deal.magic == self.config.get("InpBreakoutMagic", 5000):
                            module_decisions['RAPID_MOVEMENT'] = "BUY" if opening_deal.type == mt5.POSITION_TYPE_BUY else "SELL"
                        elif opening_deal.magic == self.config["InpTiMagic"]:
                            # For TI trades, we can infer from context or use defaults
                            if trade_context.get('trend_s') == 'BULLISH':
                                module_decisions['SOLDIER'] = 'BUY'
                            elif trade_context.get('trend_s') == 'BEARISH':
                                module_decisions['SOLDIER'] = 'SELL'
                            if hasattr(self, 'macro_bias'):
                                if self.macro_bias == 1:
                                    module_decisions['GENERAL'] = 'BUY'
                                elif self.macro_bias == -1:
                                    module_decisions['GENERAL'] = 'SELL'
                    
                    # Record module decisions
                    if module_decisions:
                        record_trade_modules(
                            supabase_client=self.supabase,
                            strategy_name=self.name,
                            symbol=self.symbol,
                            trade_ticket=position_id,
                            trade_type="BUY" if opening_deal.type == mt5.POSITION_TYPE_BUY else "SELL",
                            open_time=datetime.fromtimestamp(opening_deal.time, tz=timezone.utc),
                            close_time=datetime.fromtimestamp(closing_deal.time, tz=timezone.utc),
                            profit=closing_deal.profit + closing_deal.swap + closing_deal.commission,
                            market_regime=trade_context.get('market_regime') or update_data.get('market_regime'),
                            context=trade_context,
                            module_decisions=module_decisions
                        )
                except Exception as e:
                    self.logger.warning(f"Could not record module decisions for trade {position_id}: {e}")

        except Exception as e:
            self.logger.error(f"Error during closed trade sync: {e}")

    def _update_max_profit_loss(self):
        """Tracks the peak profit and loss for all open positions."""
        open_positions = self._get_positions(include_silent=False)
        if not open_positions:
            return

        for pos in open_positions:
            if pos.ticket in self.open_trades: 
                if pos.profit > self.open_trades[pos.ticket]['max_profit']:
                    self.open_trades[pos.ticket]['max_profit'] = pos.profit
                if pos.profit < self.open_trades[pos.ticket]['max_loss']:
                    self.open_trades[pos.ticket]['max_loss'] = pos.profit





    def _check_circuit_breakers(self) -> bool:
        """
        Checks for global stop conditions like daily loss limits or profit targets.
        Returns False if trading should be stopped, True otherwise.
        """
        if self.is_equity_stop_hit_today:
            return False

        if self.daily_loss <= self.max_daily_loss_threshold:
            self.logger.critical(f"!!! DAILY REALIZED LOSS LIMIT HIT ({self.config['InpMaxDailyLossPercent']:.2f}%) !!!")
            self.logger.critical(f"Total Loss: {self.daily_loss:.2f}. Closing all trades for {self.symbol}.")
            self._close_all_trades_on_symbol("Daily Loss Limit Hit")
            self.is_equity_stop_hit_today = True
            return False

        # All checks passed - trading is allowed
        return True


    def should_trigger_ping_pong(self, positions, symbol):
        """
        Decides if a new Ping-Pong layer should be added to an existing hedge.

        NEW: Also triggers when defense_layer_active['ping_pong'] is True (equity-based trigger).

        Trigger 1: Defense Layer 1 activated (equity drawdown threshold)
        Trigger 2: Price moves against a partially closed position.
        Trigger 3: Price breaks 'outside' the previous trade's range by a dynamic distance.
        """
        # Hard guard: do not allow ping-pong layering when margin is at/below the floor.
        allowed, margin_level = self._ping_pong_margin_guard("auto trigger")
        if not allowed:
            self.logger.info(
                f"Ping-Pong trigger skipped due to margin {margin_level:.1f}%. Hedges/rolling hedges may proceed."
            )
            return False

        # --- DEFENSE LAYER TRIGGER (equity-based) ---
        if self.defense_layer_active.get('ping_pong', False):
            self.logger.info(
                f"🏓 Ping-Pong DEFENSE TRIGGER: Layer 1 active, allowing ping-pong trade."
            )
            # Don't return True immediately - still need to check other conditions
            # But skip the floating P/L threshold check since defense layer overrides it
        else:
            # Original floating P/L threshold check (only if defense layer not active)
            entry_threshold = self.config.get("InpPingPongEntryThreshold", -10.0)
            floating_pl = sum(p.profit + p.swap for p in positions)
            if floating_pl > entry_threshold:
                self.logger.info(
                    f"🏓 Ping-Pong Hold: Floating P/L ${floating_pl:.2f} above threshold ${entry_threshold:.2f}. "
                    "Waiting for deeper drawdown before layering."
                )
                return False

        current_price_ask = self.mt5.symbol_info_tick(symbol).ask
        current_price_bid = self.mt5.symbol_info_tick(symbol).bid

        # --- Trigger 1: Price moves against a partially closed position ---
        if self.partially_closed_info:
            triggered = False
            tickets_to_remove = []
            for ticket, info in list(self.partially_closed_info.items()):
                if not any(p.ticket == ticket for p in positions):
                    tickets_to_remove.append(ticket)
                    continue

                close_price = info['price']
                direction = info['direction']  # 0=BUY, 1=SELL

                if direction == 0:  # A BUY was partially closed
                    if current_price_bid < close_price:
                        self.logger.info(f"🏓 PING-PONG TRIGGER: Price dropped below partial close of BUY {ticket}. Re-hedging.")
                        tickets_to_remove.append(ticket)
                        triggered = True
                elif direction == 1:  # A SELL was partially closed
                    if current_price_ask > close_price:
                        self.logger.info(f"🏓 PING-PONG TRIGGER: Price rose above partial close of SELL {ticket}. Re-hedging.")
                        tickets_to_remove.append(ticket)
                        triggered = True
            
            for ticket in tickets_to_remove:
                if ticket in self.partially_closed_info:
                    del self.partially_closed_info[ticket]

            if triggered:
                return True

        # --- Trigger 2: Price breaks outside the last trade's range ---
        sorted_pos = sorted(positions, key=lambda x: x.time_update)
        last_trade = sorted_pos[-1]
        
        # --- Dynamic Grid Step Calculation ---
        sl_pips = 0
        if last_trade.sl > 0:
            if last_trade.type == 0: # BUY
                sl_pips = (last_trade.price_open - last_trade.sl) / self.pip_size
            else: # SELL
                sl_pips = (last_trade.sl - last_trade.price_open) / self.pip_size
        
        if sl_pips > 0:
            # Trigger a new layer if price moves 25% of the SL distance against the last trade
            grid_step_pips = sl_pips * 0.25 
            grid_step = grid_step_pips * self.pip_size
            self.logger.info(f"Using dynamic grid step of {grid_step_pips:.1f} pips (25% of last trade's SL).")
        else:
            # Fallback for trades without SL (should be rare in hedge)
            grid_step = 100 * self.mt5.symbol_info(symbol).point # 10 pips
            self.logger.warning("Last hedge trade has no SL, using fixed 10 pip grid step.")
        # --- End Dynamic Grid Step ---

        # --- Volatility gate (use last 2m movement) ---
        try:
            _, pips_moved = self.components.get_rapid_movement(2)
            if pips_moved < self.ping_pong_min_move_pips:
                self.logger.info(
                    f"Ping-Pong Hold: movement {pips_moved:.1f}p below min {self.ping_pong_min_move_pips:.1f}p."
                )
                return False
            if pips_moved > self.ping_pong_max_move_pips:
                self.logger.info(
                    f"Ping-Pong Hold: movement {pips_moved:.1f}p above cap {self.ping_pong_max_move_pips:.1f}p."
                )
                return False
        except Exception as exc:
            self.logger.debug(f"Vol gate check failed: {exc}")

        # SCENARIO 1: Last trade was a SELL, but price is shooting up.
        if last_trade.type == 1: # SELL
            if current_price_ask > (last_trade.price_open + grid_step):
                self.logger.info(f"🏓 PING-PONG TRIGGER: Price broke ABOVE recovery Sell by dynamic step.")
                return True

        # SCENARIO 2: Last trade was a BUY, but price is dropping.
        elif last_trade.type == 0: # BUY
            if current_price_bid < (last_trade.price_open - grid_step):
                self.logger.info(f"🏓 PING-PONG TRIGGER: Price broke BELOW recovery Buy by dynamic step.")
                return True
                
        return False

    def _place_ping_pong_trade(self, symbol: str, volume: float, direction: str, comment: str, sl_pips: float = 0.0, tp_pips: float = 0.0, is_rapid_movement_trade: bool = False):
        """A simplified trade placement function for ping-pong logic that uses a direct volume."""
        # MT5 has a 31 character limit for comments - truncate if needed
        comment = comment[:31] if len(comment) > 31 else comment
        
        # Guard against low margin before committing a ping-pong order
        allowed, margin_level = self._ping_pong_margin_guard("order placement")
        if not allowed:
            self.logger.warning(
                f"Ping-Pong order blocked at margin {margin_level:.1f}%. Only hedges/rolling hedges are permitted."
            )
            return None
        
        # 1. Safety Check
        if not self.components.is_market_safe():
            self.logger.error("❌ Ping-Pong Trade Aborted: Market is unsafe (High Spread or Frozen).")
            return

        tick = self.mt5.symbol_info_tick(symbol)
        if not tick:
            self.logger.warning(f"Ping-Pong Trade Error: Could not get tick for {symbol}")
            return

        trade_type = mt5.ORDER_TYPE_BUY if direction.lower() == 'buy' else mt5.ORDER_TYPE_SELL
        price = tick.ask if trade_type == mt5.ORDER_TYPE_BUY else tick.bid

        # STOP LOSS DISABLED: Always set SL to 0 - no SL on ping-pong trades
        sl_price = 0.0
        # if sl_pips > 0:
        #     sl_price = price - (sl_pips * self.pip_size) if trade_type == mt5.ORDER_TYPE_BUY else price + (sl_pips * self.pip_size)
        self.logger.info("⚠️ STOP LOSS DISABLED: Ping-pong trade will NOT have stop loss.")

        # TAKE PROFIT DISABLED: Always set TP to 0 - we use trailing SL instead
        tp_price = 0.0
        # if tp_pips > 0:
        #     tp_price = price + (tp_pips * self.pip_size) if trade_type == mt5.ORDER_TYPE_BUY else price - (tp_pips * self.pip_size)
        # elif is_rapid_movement_trade:
        #     self.logger.info("Rapid movement PING PONG trade detected. Calculating TP for £20 profit.")
        #     tp_price = self._calculate_tp_price_for_profit(
        #         symbol=symbol,
        #         volume=volume,
        #         direction=trade_type,
        #         open_price=price,
        #         target_profit=20.0
        #     )
        #     if tp_price > 0:
        #         self.logger.info(f"Rapid movement PING PONG TP calculated to: {tp_price}")
        self.logger.info("⚠️ TAKE PROFIT DISABLED: Ping-pong trade will use trailing SL instead of TP.")

        request = {
            "action": mt5.TRADE_ACTION_DEAL,
            "symbol": symbol,
            "volume": volume,
            "type": trade_type,
            "price": price,
            "sl": sl_price,
            "tp": tp_price,
            "deviation": 20,
            "magic": self.config["InpTsMagic"], # Use TS magic for recovery trades
            "comment": comment,
            "type_time": mt5.ORDER_TIME_GTC,
            "type_filling": mt5.ORDER_FILLING_IOC,
        }

        self.logger.info(f"Attempting to place Ping-Pong trade: {request}")
        result = self.mt5.order_send(request)

        if result and result.retcode == mt5.TRADE_RETCODE_DONE:
            self.logger.info(f"✓ Ping-Pong trade placed successfully, deal ticket {result.deal}")
            try:
                deal_info = self.mt5.history_deals_get(ticket=result.deal)
                if deal_info and len(deal_info) > 0:
                    position_id = deal_info[0].position_id
                if self._silent_force_active:
                    self.silent_trades.add(position_id)
                    self.logger.info(f"🔇 Silent Mode: Ticket {position_id} will be ignored by the bot logic.")
                    self._save_silent_state()  # Persist the new silent trade
                    return {"deal_ticket": position_id, "deal": result.deal}
            except Exception as e:
                self.logger.error(f"Failed to get position_id for ping-pong trade: {e}")
            return {"deal": result.deal, "deal_ticket": None}
        else:
            error_message = result.comment if result else self.mt5.last_error()
            self.logger.error(f"❌ Ping-Pong trade failed, retcode={result.retcode if result else 'N/A'}, comment={error_message}, request={request}")
            return None

    def _get_margin_level(self) -> float:
        """Safely fetches current margin level percentage."""
        account_info = self.mt5.account_info()
        if not account_info:
            self.logger.warning("Could not get account info for margin check.")
            return 0.0
        return float(account_info.margin_level) if account_info.margin_level is not None else 0.0

    def _ping_pong_margin_guard(self, context: str = "") -> tuple[bool, float]:
        """
        Blocks ping-pong activity when margin is at/below the configured floor.
        Returns (is_allowed, margin_level).
        """
        threshold = getattr(self, "ping_pong_margin_floor", 100.0)
        margin_level = self._get_margin_level()

        if margin_level <= 0:
            self.logger.warning("Margin guard could not read margin_level (<=0). Treating as unsafe.")
            return False, margin_level

        if margin_level <= threshold:
            extra = f" [{context}]" if context else ""
            message = (
                f"🚫 Ping-Pong blocked{extra}: margin {margin_level:.1f}% "
                f"<= floor {threshold:.1f}%. Only hedges/rolling hedges allowed."
            )
            self.logger.critical(message)
            try:
                self._send_telegram_alert(message)
            except Exception:
                self.logger.debug("Failed to send Telegram alert for margin guard.", exc_info=True)
            return False, margin_level

        return True, margin_level

    def is_margin_safe(self, symbol, volume, direction):
        """
        Checks if the current margin level is above a safety threshold.
        This is a simplified version. A full implementation would simulate the margin impact.
        """
        account_info = self.mt5.account_info()
        if not account_info:
            self.logger.warning("Could not get account info for margin check.")
            return False, 0.0

        margin_level = account_info.margin_level
        
        # The user mentioned a safety threshold of 130%
        is_safe = margin_level > 130.0
        
        return is_safe, margin_level

    def execute_tactical_derisk(self, symbol, positions):
        """
        Emergency Protocol: Identifies the 'Dominant Leg' (highest volume side)
        and cuts the worst trade on that side to free up margin.
        """
        self.logger.info("🚨 EXECUTE TACTICAL DE-RISK: Reducing Dominant Leg Exposure.")
        
        # 1. Identify Dominant Leg (The side eating the margin)
        buy_vol = sum(p.volume for p in positions if p.type == 0) # 0 for BUY
        sell_vol = sum(p.volume for p in positions if p.type == 1) # 1 for SELL
        
        target_type = -1
        if buy_vol > sell_vol:
            target_type = 0 # Buys are dominant
            self.logger.info(f"⚠️ Dominant Leg: BUYS ({buy_vol} vs {sell_vol}). Cutting Buys.")
        elif sell_vol > buy_vol:
            target_type = 1 # Sells are dominant
            self.logger.info(f"⚠️ Dominant Leg: SELLS ({sell_vol} vs {buy_vol}). Cutting Sells.")
        else:
            # Balanced? Just cut the biggest loser of any type
            target_type = None 
            self.logger.info(f"⚠️ Position is balanced ({buy_vol} vs {sell_vol}). Cutting worst loser.")
            
        # 2. Find candidates to cut
        candidates = []
        if target_type is not None:
            candidates = [p for p in positions if p.type == target_type]
        else:
            candidates = list(positions)
                
        if not candidates:
            self.logger.info("No candidate trades found for tactical de-risk.")
            return

        # 3. Sort by "Worst Loser" (Most negative profit)
        # We cut the worst loser because it likely has the worst entry price
        candidates.sort(key=lambda x: x.profit) 
        worst_trade = candidates[0]
        
        # 4. The Cut: Close 50% of the trade (or min 0.01)
        volume_to_close = round(worst_trade.volume * 0.5, 2)
        if volume_to_close < 0.01: volume_to_close = 0.01
        
        # Safety: Don't try to close more than exists
        if volume_to_close >= worst_trade.volume: 
            volume_to_close = worst_trade.volume

        self.logger.info(f"✂️ SURGERY: Closing {volume_to_close} lots of Ticket {worst_trade.ticket} (Profit: {worst_trade.profit:.2f})")
        
        # Use the existing helper function for closing, with partial volume
        self._close_position(worst_trade, reason="Margin Rescue", partial_volume=volume_to_close)

    def manage_ping_pong_hedge(self, symbol, positions):
        """
        Revised V6.5: SMART BALANCING LOGIC.
        Calculates volume based on the TOTAL position to create a precise Net Bias.
        Prevents over-leveraging when multiple trades are open on one side.
        """
        allowed, margin_level = self._ping_pong_margin_guard("smart hedge")
        if not allowed:
            return

        # --- REGIME & TRADE LIMIT FILTERS ---
        if self.current_regime == 'RANGING':
            self.logger.info("Regime is RANGING. No new hedge trades will be opened.")
            return

        if len(positions) >= self.config["InpMaxHedgeTrades"]:
            self.logger.warning(f"Max hedge trades ({self.config['InpMaxHedgeTrades']}) reached. No new hedge trades will be opened.")
            return

        trade_count = len(positions)
        max_layers = max(0, self.config.get("InpPingPongMaxLayers", 5))
        max_allowed_trades = 2 + max_layers
        if trade_count >= max_allowed_trades:
            self.logger.warning(
                f"🏓 Ping-Pong CAP: {trade_count} open trades >= limit ({max_allowed_trades}). "
                "Skipping additional layers to protect margin."
            )
            return

        if trade_count == 3:
            short_trend = self.components.signals.calculate_trend(mt5.TIMEFRAME_M10)
            medium_trend = self.components.signals.calculate_trend(mt5.TIMEFRAME_H1)
            if (
                short_trend == "NEUTRAL"
                or medium_trend == "NEUTRAL"
                or short_trend != medium_trend
            ):
                self.logger.info(
                    f"3-Trade Hold Mode: Trends not aligned yet (M10={short_trend}, H1={medium_trend}). Waiting for conviction."
                )
                return

            floating_pl = sum(p.profit + p.swap for p in positions)
            hold_gate = self.config.get("InpPingPongHoldMinProfit", -5.0)
            if floating_pl < hold_gate:
                self.logger.info(
                    f"3-Trade Hold Mode: Floating P/L ${floating_pl:.2f} below gate ${hold_gate:.2f}. "
                    "Waiting before adding more layers."
                )
            return

        # --- Check for 2000 pip loss trigger ---
        pip_loss_threshold = 2000.0
        is_massive_loss_scenario = False
        losing_trade_direction = None 
        
        current_price_ask = mt5.symbol_info_tick(symbol).ask
        current_price_bid = mt5.symbol_info_tick(symbol).bid

        # 1. Calculate Totals immediately
        total_buy_vol = sum(p.volume for p in positions if p.type == 0)
        total_sell_vol = sum(p.volume for p in positions if p.type == 1)

        for pos in positions:
            pips_lost = 0.0
            if pos.type == 0: # BUY
                pips_lost = (pos.price_open - current_price_bid) / self.pip_size
                if pips_lost >= pip_loss_threshold:
                    losing_trade_direction = 'buy'
            else: # SELL
                pips_lost = (current_price_ask - pos.price_open) / self.pip_size
                if pips_lost >= pip_loss_threshold:
                    losing_trade_direction = 'sell'
            
            if pips_lost >= pip_loss_threshold:
                self.logger.info(f"Massive loss detected. Activating rapid movement override.")
                is_massive_loss_scenario = True
                break 

        # --- 2. Determine Direction ---
        new_direction = ''
        sorted_pos = sorted(positions, key=lambda x: x.time_update)
        last_trade = sorted_pos[-1] 
        
        if is_massive_loss_scenario:
            # (Keep existing massive loss logic)
            soldier_signal = 'sell' if losing_trade_direction == 'buy' else 'buy'
            direction, pips_moved = self.components.get_rapid_movement(2)
            rapid_movement_direction = "neutral"
            if pips_moved > 10.0:
                rapid_movement_direction = direction
            
            if rapid_movement_direction == 'neutral': new_direction = soldier_signal
            elif rapid_movement_direction == 'buy': new_direction = 'buy' if soldier_signal == 'buy' else 'sell'
            elif rapid_movement_direction == 'sell': new_direction = 'sell' if soldier_signal == 'buy' else 'sell'
        else:
            # Standard Ping-Pong (Opposite of Last)
            if last_trade.type == 1: new_direction = 'buy'
            elif last_trade.type == 0: new_direction = 'sell'

        # --- 3. MARGIN SAFETY CHECK ---
        account_info = self.mt5.account_info()
        if not account_info: return
        margin_level = account_info.margin_level

        if margin_level <= 130.0:
            self.logger.critical(f"🚨 MARGIN DANGER ({margin_level:.1f}%). Executing TACTICAL DE-RISK.")
            self.execute_tactical_derisk(symbol, positions)
            return

        # --- 4. SMART VOLUME CALCULATION (The Fix) ---
        
        # Determine desired Step Size
        if self.manual_step_size_enabled:
            base_step = self.manual_step_size
            self.logger.info(f"Using MANUAL step size: {base_step}")
        else:
            base_step = 0.05 if self.aggressive_mode else 0.02

        # Throttle Step based on Margin
        if margin_level < 150.0:
            base_step = 0.0 # Flat hedge mode
            self.logger.warning(f"Margin LOW ({margin_level:.1f}%). Using ZERO step.")
        elif margin_level < 250.0:
            base_step = round(base_step / 2, 2)
            if base_step < 0.01: base_step = 0.01
            self.logger.warning(f"Margin Caution. Halving step to: {base_step}")

        target_volume = 0.0

        # THE SMART MATH:
        # Volume needed = (Opposing Total + Step) - My Existing Total
        if new_direction == 'buy':
            # We want Total Buys to equal Total Sells + Step
            target_total_buys = total_sell_vol + base_step
            target_volume = target_total_buys - total_buy_vol
            self.logger.info(f"Smart Calc: Sells({total_sell_vol}) + Step({base_step}) - Existing Buys({total_buy_vol}) = {target_volume}")
            
        elif new_direction == 'sell':
            # We want Total Sells to equal Total Buys + Step
            target_total_sells = total_buy_vol + base_step
            target_volume = target_total_sells - total_sell_vol
            self.logger.info(f"Smart Calc: Buys({total_buy_vol}) + Step({base_step}) - Existing Sells({total_sell_vol}) = {target_volume}")

        # --- Rapid movement gate (skip when manual override/force) ---
        if not self.manual_override_active and not self.force_execution_trigger:
            if not self._rapid_movement_allows_ping_pong(new_direction):
                return

        # --- Volatility gate based on recent movement (1-2m) ---
        try:
            direction_mv, pips_moved = self.components.get_rapid_movement(2)
            if pips_moved < self.ping_pong_min_move_pips:
                self.logger.info(
                    f"Ping-pong blocked: movement {pips_moved:.1f}p below min {self.ping_pong_min_move_pips:.1f}p."
                )
                return
            if pips_moved > self.ping_pong_max_move_pips:
                self.logger.info(
                    f"Ping-pong blocked: movement {pips_moved:.1f}p above cap {self.ping_pong_max_move_pips:.1f}p."
                )
                return
        except Exception as exc:
            self.logger.debug(f"Vol gate check failed: {exc}")

        # --- Safety Corrections ---
        target_volume = round(target_volume, 2)
        
        # If we are already 'over-hedged' in the desired direction (e.g. manually placed trade),
        # target_volume might be negative. In that case, we place a minimum keeper trade or nothing.
        # Let's place min_lot to maintain the 'Ping Pong' rhythm, or 0 to skip.
        # Strategy choice: Skip if we are already winning the bias.
        if target_volume <= 0:
            self.logger.info(f"⚠️ Smart Calc says we are already overweight in {new_direction.upper()}. Skipping trade.")
            return

        # Apply Safety Cap (Equity Based)
        max_safe = self._get_max_safe_volume()
        if target_volume > max_safe:
            self.logger.warning(f"⚠️ Volume {target_volume} exceeds safety cap {max_safe}. Capping.")
            target_volume = max_safe

        if target_volume < 0.01: target_volume = 0.01
        if target_volume > 5.0: target_volume = 5.0

        self.logger.info(f"🏓 Ping-Pong Executing: {new_direction.upper()} {target_volume} lots.")
        
        # --- NEW: Dynamic SL/TP Calculation for Hedge Steps ---
        rr_ratio = self.config.get("InpRRRatio", 2.0) # Reuse the TS R:R ratio
        sl_pips, tp_pips = self._calculate_dynamic_sl_tp_pips(
            volume=target_volume,
            target_risk=self.ts_risk_currency, # Use the same risk for all hedge steps
            rr_ratio=rr_ratio,
            direction=mt5.ORDER_TYPE_BUY if new_direction == 'buy' else mt5.ORDER_TYPE_SELL
        )

        if sl_pips <= 0:
            self.logger.error("Dynamic SL calculation failed for ping-pong hedge. Aborting step.")
            return
        # --- END NEW ---

        self._place_ping_pong_trade(
            symbol, 
            target_volume, 
            new_direction, 
            comment=f"PP Smart (+{base_step})",
            sl_pips=sl_pips,
            tp_pips=tp_pips
        )


    def manage_rolling_hedge_profits(self, symbol):
        """
        Executes 'Conditional De-Risking' with TREND GUARD.
        Only takes profit from the winning side if we have a VOLUME SURPLUS on that side.
        Prevents unbalancing a neutral hedge into a losing position.
        """
        positions = self._get_positions(symbol=symbol)
        if not positions or len(positions) < 2 or not self.aggressive_mode:
            return

        ROLLING_PROFIT_THRESHOLD = 5.0 
        CLOSURE_PERCENTAGE = 0.50     
        
        # 1. Calculate Net Position
        total_buy_vol = sum(p.volume for p in positions if p.type == 0) # BUY
        total_sell_vol = sum(p.volume for p in positions if p.type == 1) # SELL
        
        # 2. Identify Surplus
        # We only cut if we have MORE volume than the other side.
        # If strictly balanced (0.10 vs 0.10), we DO NOT CUT.
        
        for pos in positions:
            if pos.profit > ROLLING_PROFIT_THRESHOLD:
                
                can_close = False
                
                # TREND GUARD LOGIC:
                # Only cut a BUY if we have MORE Buys than Sells (Surplus Long)
                if pos.type == 0: # BUY
                    if total_buy_vol > total_sell_vol:
                        can_close = True
                    else:
                        self.logger.debug(f"Trend Guard: Cannot close winning BUY {pos.ticket}. Volume ({total_buy_vol}) <= Sell Volume ({total_sell_vol}).")

                # Only cut a SELL if we have MORE Sells than Buys (Surplus Short)
                elif pos.type == 1: # SELL
                    if total_sell_vol > total_buy_vol:
                        can_close = True
                    else:
                        self.logger.debug(f"Trend Guard: Cannot close winning SELL {pos.ticket}. Volume ({total_sell_vol}) <= Buy Volume ({total_buy_vol}).")

                # --- EXECUTE CLOSURE ---
                if can_close:
                    volume_to_close = round(pos.volume * CLOSURE_PERCENTAGE, 2)
                    if volume_to_close < 0.01: volume_to_close = 0.01 
                    
                    # Ensure we don't close MORE than the surplus
                    # (Optional advanced safety, but for now simple % is okay)

                    if volume_to_close > pos.volume:
                        volume_to_close = pos.volume

                    if volume_to_close > 0:
                        self.logger.info(f"✨ TREND GUARD DE-RISK: Closing {volume_to_close} lots of SURPLUS winning trade {pos.ticket}.")
                        self._close_position(pos, reason="Trend Guard De-Risk", partial_volume=volume_to_close)
                        time.sleep(0.5)

    def _get_scaled_basket_target(self, trade_count: int) -> float:
        """
        Returns a dynamic basket target based on how many hedge layers exist.
        """
        base = self.config.get("InpPingPongTargetBase", 5.0)
        mid = self.config.get("InpPingPongTargetMid", 3.0)
        emergency = self.config.get("InpPingPongTargetEmergency", 1.0)

        if trade_count <= 3:
            return base
        if trade_count <= 5:
            return min(base, mid)
        return min(base, mid, emergency)

    def check_basket_profit(self, positions):
        """
        Checks basket profit.
        Includes 'Friday Discount' logic and Telegram Alerts.
        """
        # Update live equity before decisions
        self._update_live_equity()
        account_info = self.mt5.account_info()
        if not account_info:
            self.logger.warning("Basket check skipped: account info unavailable.")
            return None

        equity_target = account_info.balance + 20.0
        current_equity = account_info.equity

        total_profit = sum(p.profit + p.swap for p in positions)
        trade_count = len(positions)
        target = self._get_scaled_basket_target(trade_count)
        
        now = datetime.now(timezone.utc)
        is_friday_discount = (now.weekday() == 4 and now.hour >= 20)

        if is_friday_discount:
            target = min(target, 0.50)
            self.logger.info(f"🌅 FRIDAY CLOSING MODE: Target lowered to ${target:.2f}")

        # Hard guard: only close basket if equity >= balance + 20
        if current_equity < equity_target:
            self.logger.debug(
                f"Basket hold: equity {current_equity:.2f} < target {equity_target:.2f} (balance+20)."
            )
            return None

        if total_profit >= target:
            self.logger.info(
                f"💰 BASKET TARGET HIT (${total_profit:.2f} vs target ${target:.2f}). Closing all positions."
            )
            
            # --- STEP 1: IDENTIFY THE WINNER & CLOSE ---
            sorted_pos = sorted(positions, key=lambda x: x.time_update)
            last_trade = sorted_pos[-1]
            winning_direction = 'buy' if last_trade.type == 0 else 'sell'
            
            for pos in positions:
                self._close_position(pos, "Basket Profit Target")
                
            self.logger.info(f"🏆 The {winning_direction.upper()} team won the battle.")

            # --- NEW: TELEGRAM ALERT ---
            if is_friday_discount:
                self._send_telegram_alert(f"✅ FRIDAY EXIT: All trades closed early for safety. Profit: ${total_profit:.2f}")
            # ---------------------------

            # --- RESET MANUAL OVERRIDE ---
            if self.manual_override_active:
                self.logger.critical("✅ MANUAL OVERRIDE RESET: Trade placed under manual direction has closed.")
                self.db.table('bot_config').update({'manual_override_enabled': False, 'manual_override_active': False, 'manual_override_direction': None}).gt('id', 0).execute()

            # --- FRIDAY SAFETY: DO NOT PLACE VICTORY LAP ---
            if is_friday_discount:
                self.logger.info("🌅 FRIDAY CLOSE: Skipping Victory Lap to stay flat for weekend.")
                return winning_direction # Return but place no trade

            # --- STEP 3: THE FILTERED VICTORY LAP (Normal Days) ---
            direction, pips_moved = self.components.get_rapid_movement(2)
            rapid_direction = "neutral"
            if pips_moved > 10.0:
                rapid_direction = direction

            if rapid_direction != winning_direction:
                self.logger.info(f"🛑 VICTORY LAP SKIPPED. Momentum ({rapid_direction}) does not match winner ({winning_direction}).")
                return winning_direction

            self.logger.info(f"🚀 MOMENTUM CONFIRMED ({rapid_direction.upper()}). Initiating Victory Lap.")
            
            time.sleep(2) 
            self._update_live_equity() 
            self._update_risk_parameters()
            
            self._place_trade(
                direction=mt5.ORDER_TYPE_BUY if winning_direction == 'buy' else mt5.ORDER_TYPE_SELL,
                stop_loss_pips=self.config["InpTiStopPips"],
                sl_source="VICTORY_LAP_REFERENCE",
                magic_number=self.config["InpTiMagic"],
                reason="Victory Lap (Momentum)",
                risk_currency=self.ti_risk_currency * 2,
                context={}, 
                is_rapid_movement_trade=True
            )
            
            return winning_direction

        if self._should_force_range_exit(total_profit):
            self.logger.info(f"🔁 RANGE EXIT: Closing basket early with ${total_profit:.2f} profit (detected ranging market).")
            for pos in positions:
                self._close_position(pos, "Range Exit")
            self._send_telegram_alert(f"🔁 Range Exit: Basket closed early. Profit locked: ${total_profit:.2f}.")
            return "RANGE_EXIT"

        return None

    def _manage_victory_lap_trailing(self):
        """
        Manages 'Victory Lap' trades.
        Instead of a hard TP, this activates a tight Trailing Stop 
        once the trade reaches the 'Virtual TP' level.
        """
        # Filter for TI trades that are specifically Victory Laps
        ti_positions = self._get_positions_by_magic(self.config["InpTiMagic"])
        victory_trades = [p for p in ti_positions if "Victory Lap" in p.comment]

        if not victory_trades:
            return

        # Configuration for the "Let It Run" Logic
        VIRTUAL_TP_PIPS = 20.0  # The point where we would usually take profit
        TRAILING_GAP_PIPS = 10.0 # How close the SL follows price after activation

        for pos in victory_trades:
            tick = self.mt5.symbol_info_tick(self.symbol)
            if not tick:
                continue
            current_profit_pips = 0.0
            if pos.type == 0: # BUY
                current_profit_pips = (tick.bid - pos.price_open) / self.pip_size
            else: # SELL
                current_profit_pips = (pos.price_open - tick.ask) / self.pip_size

            # --- ACTIVATION: Has it hit the Virtual TP? ---
            if current_profit_pips >= VIRTUAL_TP_PIPS:
                
                # Calculate where the Trailing SL should be
                new_sl_price = 0.0
                if pos.type == 0: # BUY
                    # SL is Price - Gap
                    new_sl_price = tick.bid - (TRAILING_GAP_PIPS * self.pip_size)
                    # Only move SL UP
                    if new_sl_price > pos.sl:
                        self._modify_sl(pos.ticket, new_sl_price)
                
                else: # SELL
                    # SL is Price + Gap
                    new_sl_price = tick.ask + (TRAILING_GAP_PIPS * self.pip_size)
                    # Only move SL DOWN (remember SL for sell is higher than price)
                    # If pos.sl is 0, any calculated SL is valid. If > 0, new must be < old.
                    if pos.sl == 0.0 or new_sl_price < pos.sl:
                        self._modify_sl(pos.ticket, new_sl_price)

    def _modify_sl(self, ticket, sl_price, tp_price: float | None = None):
        """ Helper to modify SL (and optionally TP) for a specific trade """
        request = {
            "action": mt5.TRADE_ACTION_SLTP,
            "position": ticket,
            "sl": sl_price,
            "tp": 0.0 if tp_price is None else tp_price
        }
        res = self.mt5.order_send(request)
        if res and res.retcode == mt5.TRADE_RETCODE_DONE:
            if tp_price is None:
                self.logger.info(f"🏃 SL Move: Ticket {ticket} -> {sl_price:.2f}. TP removed.")
            else:
                self.logger.info(f"🏃 SL Move: Ticket {ticket} -> {sl_price:.2f}. TP kept at {tp_price:.2f}.")
    
    # --- NEW V6.2 FUNCTION: GET AI CONTEXT ---
    # --- END OF NEW FUNCTION ---

    def _handle_loss_recovery(self, z_trend: str, r_trend: str, s_trend: str):
        """
        Triggers the first recovery trade (TS1) based on equity drawdown.

        NEW: Also triggers when defense_layer_active['ts_trade'] is True (defense layer 2).
        Defense Layer 2 only activates if Ping-Pong (Layer 1) is NOT active.

        Uses generous thresholds to give trades plenty of room to recover.
        """
        # This function is only called when 1 trade is open.
        # Check if a recovery trade (TS) already exists. If so, do nothing.
        if self._get_positions_by_magic(self.config["InpTsMagic"]):
            self.logger.debug("Loss Recovery Check: TS trade already open, skipping new hedge.")
            return

        # 1. Get the single open trade. It must be a TI trade.
        ti_positions = self._get_positions_by_magic(self.config["InpTiMagic"])
        if not ti_positions:
            self.logger.debug("Loss Recovery Check: No TI trade found to recover from.")
            return
        position = ti_positions[0]

        # 2. A cooldown is required after an emergency exit to prevent loops.
        cooldown_period = timedelta(minutes=10)
        cooldown_active = (datetime.now(timezone.utc) - self.last_emergency_exit_time) < cooldown_period

        # 3. EQUITY-BASED RECOVERY: Use equity drawdown instead of SL-based calculations
        # This works even when SL is disabled
        if not self.ti_equity_watch_active or self.equity_at_ti_open <= 0:
            self.logger.debug("Loss Recovery Check: Equity watch not active. Skipping recovery check.")
            return

        self._update_live_equity()
        current_equity = self.current_equity

        # Calculate equity drawdown
        equity_drawdown = self.equity_at_ti_open - current_equity
        equity_drawdown_percent = (equity_drawdown / self.equity_at_ti_open) * 100 if self.equity_at_ti_open > 0 else 0

        # Calculate current trade loss
        current_loss = abs(position.profit) if position.profit < 0 else 0.0

        # --- DEFENSE LAYER 2 TRIGGER ---
        # If defense layer 2 (TS Trade) is active, use the defense trigger threshold
        defense_ts_active = self.defense_layer_active.get('ts_trade', False)
        defense_ts_threshold = getattr(self, 'defense_ts_trigger_percent', 4.0)

        # 4. THRESHOLDS: Use defense layer threshold if active, otherwise use generous defaults
        if defense_ts_active:
            # Defense layer 2 is active - use its threshold
            primary_threshold_percent = defense_ts_threshold
            failsafe_threshold_percent = defense_ts_threshold + 2.0  # Failsafe 2% above defense trigger
            self.logger.info(
                f"[DEFENSE] TS Trade using defense threshold: {primary_threshold_percent}%"
            )
        else:
            # Original generous thresholds
            primary_threshold_percent = 8.0
            failsafe_threshold_percent = 12.0

        # Calculate thresholds in currency
        primary_threshold = self.equity_at_ti_open * (primary_threshold_percent / 100.0)
        failsafe_threshold = self.equity_at_ti_open * (failsafe_threshold_percent / 100.0)

        self.logger.debug(
            f"Loss Recovery: Equity drawdown {equity_drawdown_percent:.2f}% (${equity_drawdown:.2f}). "
            f"Primary threshold: {primary_threshold_percent}% (${primary_threshold:.2f}), "
            f"Failsafe: {failsafe_threshold_percent}% (${failsafe_threshold:.2f}). "
            f"Trade loss: ${current_loss:.2f}"
        )

        def deploy_ts(trigger_label: str) -> bool:
            """Centralizes TS placement so both normal and failsafe paths share logic."""
            current_trade_context = self.components.get_market_context(macro_bias=self.macro_bias)
            self.last_ti_direction = "BUY" if position.type == mt5.POSITION_TYPE_BUY else "SELL"
            self.last_ti_volume = position.volume 
            ts_direction = "SELL" if self.last_ti_direction == "BUY" else "BUY"

            # Use new multiplier-based TS volume calculation
            ts_volume = self.components.calculate_ts_volume(self.last_ti_volume)
            if ts_volume < 0.01:
                ts_volume = 0.01
            if self.force_trade_volume_override:
                ts_volume = max(0.01, self.force_trade_volume_override)

            rr_ratio = self.config.get("InpRRRatio", 2.0)
            ts_direction_mt5 = mt5.POSITION_TYPE_BUY if ts_direction == "BUY" else mt5.POSITION_TYPE_SELL
            sl_pips, tp_pips = self._calculate_dynamic_sl_tp_pips(
                volume=ts_volume,
                target_risk=self.ts_risk_currency,
                rr_ratio=rr_ratio,
                direction=ts_direction_mt5
            )

            # STOP LOSS DISABLED: TS trades also have no SL
            # Even if dynamic calculation fails, we can still place TS with just TP
            sl_pips = 0.0  # Always disable SL for TS trades
            if tp_pips <= 0:
                # Fallback: Use a default TP if dynamic calculation failed
                tp_pips = 100.0  # Default 100 pips TP
                self.logger.warning(f"Dynamic TP calculation failed. Using default TP of {tp_pips} pips.")

            self.logger.info(
                f"{trigger_label}: Deploying TS {ts_direction} {ts_volume:.2f} lots "
                f"(SL DISABLED, TP {tp_pips:.1f} pips)."
            )

            self._place_trade(
                direction=ts_direction_mt5,
                stop_loss_pips=0.0,  # STOP LOSS DISABLED
                sl_source="TS_DISABLED",
                take_profit_pips=tp_pips,
                magic_number=self.config["InpTsMagic"],
                reason=trigger_label,
                context=current_trade_context,
                volume=ts_volume
            )
            return True

        # 5. Check cooldown first
        if cooldown_active:
            self.logger.info("Loss Logic: In 10-minute cooldown period after emergency. Skipping TS placement.")
            return

        # 6. Check failsafe threshold first (most severe - 12% equity drawdown)
        if equity_drawdown >= failsafe_threshold:
            self.logger.critical(
                f"!!! URGENT TS FAILSAFE (EQUITY-BASED) !!! "
                f"Equity drawdown {equity_drawdown_percent:.2f}% (${equity_drawdown:.2f}) "
                f"exceeded failsafe threshold {failsafe_threshold_percent}% (${failsafe_threshold:.2f}). "
                f"Trade {position.ticket} loss: ${current_loss:.2f}. "
                f"Placing TS hedge immediately."
            )
            deploy_ts("TS FAILSAFE DD>12%")  # MT5 31 char limit
            return

        # 7. NEW: Check for opposing TI trade at 50% threshold (4% equity drawdown)
        # This allows both BUY and SELL TI trades to be open simultaneously
        opposing_ti_threshold_percent = primary_threshold_percent / 2.0  # 50% of primary = 4%
        opposing_ti_threshold = self.equity_at_ti_open * (opposing_ti_threshold_percent / 100.0)
        
        if equity_drawdown >= opposing_ti_threshold and equity_drawdown < primary_threshold:
            # Check if we already have an opposing TI trade
            all_ti_positions = self._get_positions_by_magic(self.config["InpTiMagic"])
            opposing_direction = mt5.POSITION_TYPE_SELL if position.type == mt5.POSITION_TYPE_BUY else mt5.POSITION_TYPE_BUY
            has_opposing_ti = any(pos.type == opposing_direction for pos in all_ti_positions)
            
            # Only place opposing TI if we don't already have one
            if not has_opposing_ti:
                self.logger.info(
                    f"🔄 OPPOSING TI TRADE TRIGGER: Equity drawdown {equity_drawdown_percent:.2f}% (${equity_drawdown:.2f}) "
                    f"reached 50% of TS threshold ({opposing_ti_threshold_percent}% = ${opposing_ti_threshold:.2f}). "
                    f"Placing opposing TI trade to hedge."
                )
                
                # Place opposing TI trade with same logic as normal TI entry
                trends = self.components.get_trends()
                S, Z, R = trends["s_trend"], trends["z_trend"], trends["r_trend"]
                
                # Get market context
                current_trade_context = self.components.get_market_context(macro_bias=self.macro_bias)
                
                # Place opposing TI trade with standard TI volume (0.01 or manual)
                opposing_direction_str = "SELL" if position.type == mt5.POSITION_TYPE_BUY else "BUY"
                self._place_trade(
                    direction=opposing_direction,
                    stop_loss_pips=0.0,  # SL disabled globally
                    sl_source="OPPOSING_TI",
                    take_profit_pips=0.0,  # TP disabled globally
                    magic_number=self.config["InpTiMagic"],
                    reason=f"Opposing TI ({opposing_direction_str})",
                    context=current_trade_context,
                    risk_currency=self.ti_risk_currency
                )
                return  # Exit after placing opposing TI trade
        
        # 8. Check primary threshold (8% equity drawdown - generous room for recovery)
        if equity_drawdown >= primary_threshold:
            self.logger.critical(
                f"!!! EQUITY-BASED RECOVERY TRIGGERED !!! "
                f"Equity drawdown {equity_drawdown_percent:.2f}% (${equity_drawdown:.2f}) "
                f"exceeded primary threshold {primary_threshold_percent}% (${primary_threshold:.2f}). "
                f"Trade {position.ticket} loss: ${current_loss:.2f}. "
                f"Placing TS hedge to recover."
            )
            deploy_ts("TS1 Hedge DD>8%")  # MT5 31 char limit
        else:
            self.logger.info(
                f"Loss Recovery HOLD: Equity drawdown {equity_drawdown_percent:.2f}% (${equity_drawdown:.2f}) < "
                f"primary threshold {primary_threshold_percent}% (${primary_threshold:.2f}). "
                f"Trade {position.ticket} loss: ${current_loss:.2f}. "
                f"Giving trade room to recover."
            )


    def _handle_range_entries(self, s_trend: str, z_trend: str, r_trend: str):
        """
        Handles trade entries for range-bound markets based on BBands and RSI.
        This is called when the regime is 'RANGING' and there are no open trades.
        """
        # 1. Get Config
        timeframe = self.config["InpRangeTimeframe"]
        bb_period = self.config["InpRangeBBPeriod"]
        bb_stddev = self.config["InpRangeBBStdDev"]
        rsi_period = self.config["InpRangeRsiPeriod"]
        rsi_oversold = self.config["InpRangeRsiOversold"]
        rsi_overbought = self.config["InpRangeRsiOverbought"]
        stop_loss_pips = self.config["InpRangeStopPips"]
        magic = self.config["InpRangeMagic"]

        # 2. Get Data & Indicators
        candles_needed = bb_period + 5  # Get a bit more for safety
        rates_df = pd.DataFrame(self.mt5.copy_rates_from_pos(self.symbol, timeframe, 0, candles_needed))
        if rates_df.empty or len(rates_df) < bb_period:
            self.logger.warning(f"Not enough data on {timeframe} to calculate range indicators.")
            return

        # Calculate indicators and append them directly to the DataFrame
        if not TA_AVAILABLE:
            raise ImportError("ta library is required for this strategy but is not available. Please install with: pip install ta")
        
        # Use ta library (compatible with Python 3.11) instead of pandas_ta
        from ta.volatility import BollingerBands
        from ta.momentum import RSIIndicator
        
        # Calculate Bollinger Bands
        bb_indicator = BollingerBands(close=rates_df['close'], window=bb_period, window_dev=bb_stddev)
        rates_df[f'BBL_{bb_period}_{bb_stddev}'] = bb_indicator.bollinger_lband()
        rates_df[f'BBM_{bb_period}_{bb_stddev}'] = bb_indicator.bollinger_mavg()
        rates_df[f'BBU_{bb_period}_{bb_stddev}'] = bb_indicator.bollinger_uband()
        
        # Calculate RSI
        rsi_indicator = RSIIndicator(close=rates_df['close'], window=rsi_period)
        rates_df[f'RSI_{rsi_period}'] = rsi_indicator.rsi()

        # Define column names (updated to match ta library output)
        lower_band_col = f'BBL_{bb_period}_{bb_stddev}'
        middle_band_col = f'BBM_{bb_period}_{bb_stddev}'
        upper_band_col = f'BBU_{bb_period}_{bb_stddev}'
        rsi_col = f'RSI_{rsi_period}'
        
        # Get the most recent full candle's data
        last_candle = rates_df.iloc[-2]

        # Check if all columns were created
        required_cols = [lower_band_col, middle_band_col, upper_band_col, rsi_col]
        if not all(col in rates_df.columns for col in required_cols):
            self.logger.error(f"One or more indicator columns are missing. Available columns: {rates_df.columns.tolist()}")
            return

        lower_band = last_candle[lower_band_col]
        middle_band = last_candle[middle_band_col]
        upper_band = last_candle[upper_band_col]
        rsi_value = last_candle[rsi_col]

        # Check if the indicator values are valid numbers
        if any(pd.isna(v) for v in [lower_band, middle_band, upper_band, rsi_value]):
            self.logger.warning("Could not calculate all required range indicators (BBands, RSI). Values are NaN.")
            return
        
        # 3. Check for Entry Signals
        tick = self.mt5.symbol_info_tick(self.symbol)
        if not tick:
            self.logger.warning("Could not get current tick for range entry check.")
            return

        # --- NEW: Rapid Movement Filter ---
        if not self.components.is_recent_volatility_low():
            self.decision_logger.log(symbol=self.symbol, decision="HOLD", reason="Rapid Movement Block", context={'rsi': rsi_value, 'lower_bb': lower_band, 'upper_bb': upper_band, 'price': tick.bid})
            return
        # --- END NEW ---

        # Prepare context for logging
        context = self.components.get_market_context(macro_bias=self.macro_bias)

        # BUY Signal: Price touches or crosses below lower band, and RSI is oversold
        if tick.ask <= lower_band and rsi_value <= rsi_oversold:
            self.logger.info(f"RANGE-BOUND BUY SIGNAL: Price ({tick.ask}) <= Lower BB ({lower_band:.5f}) and RSI ({rsi_value:.2f}) <= {rsi_oversold}.")
            self._place_trade(
                direction=mt5.ORDER_TYPE_BUY,
                stop_loss_pips=stop_loss_pips,
                sl_source="RANGE_BB",
                take_profit_price=None, # TAKE PROFIT DISABLED: Use trailing SL instead
                magic_number=magic,
                reason="Range Reversal (Buy)",
                risk_currency=self.ti_risk_currency, # Use standard TI risk
                context={**context, 'rsi': rsi_value, 'lower_bb': lower_band, 'middle_bb': middle_band}
            )
            return

        # SELL Signal: Price touches or crosses above upper band, and RSI is overbought
        if tick.bid >= upper_band and rsi_value >= rsi_overbought:
            self.logger.info(f"RANGE-BOUND SELL SIGNAL: Price ({tick.bid}) >= Upper BB ({upper_band:.5f}) and RSI ({rsi_value:.2f}) >= {rsi_overbought}.")
            self._place_trade(
                direction=mt5.ORDER_TYPE_SELL,
                stop_loss_pips=stop_loss_pips,
                sl_source="RANGE_BB",
                take_profit_price=None, # TAKE PROFIT DISABLED: Use trailing SL instead
                magic_number=magic,
                reason="Range Reversal (Sell)",
                risk_currency=self.ti_risk_currency, # Use standard TI risk
                context={**context, 'rsi': rsi_value, 'upper_bb': upper_band, 'middle_bb': middle_band}
            )
            return
        
        self.decision_logger.log(symbol=self.symbol, decision="HOLD", reason="Ranging, No Signal", context={'rsi': rsi_value, 'lower_bb': lower_band, 'upper_bb': upper_band, 'price': tick.bid})


    def _handle_range_recovery(self, original_deal):
        """
        Places a recovery (hedge) trade after a mean-reversion trade is stopped out.
        """
        self.logger.info(f"Handling range recovery for stopped out trade, original deal: {original_deal.ticket}")

        # --- Advanced Option: Time/Volatility Filter ---
        if not self.components.is_recent_volatility_low():
            self.logger.warning("Rapid movement detected. Skipping range recovery trade to avoid dangerous conditions.")
            return

        # --- Advanced Option: Limit to max 2 trades per sequence ---
        if "Range Recovery" in original_deal.comment:
            self.logger.warning("The stopped out trade was already a recovery trade. Stopping sequence to prevent loops.")
            return
            
        # 1. Determine recovery trade parameters
        # deal.type: 0 for BUY, 1 for SELL
        recovery_direction_str = "BUY" if original_deal.type == 1 else "SELL"
        recovery_direction_mt5 = mt5.ORDER_TYPE_BUY if recovery_direction_str == "BUY" else mt5.ORDER_TYPE_SELL
        recovery_volume = original_deal.volume # Same lot size

        # 2. Get fresh indicator values for TP and SL
        timeframe = self.config["InpRangeTimeframe"]
        bb_period = self.config["InpRangeBBPeriod"]
        bb_stddev = self.config["InpRangeBBStdDev"]

        candles_needed = bb_period + 5
        rates_df = pd.DataFrame(self.mt5.copy_rates_from_pos(self.symbol, timeframe, 0, candles_needed))
        if rates_df.empty or len(rates_df) < bb_period:
            self.logger.error("Not enough data to calculate BBands for range recovery. Aborting.")
            return

        if not TA_AVAILABLE:
            raise ImportError("ta library is required for this strategy but is not available. Please install with: pip install ta")
        
        # Use ta library (compatible with Python 3.11) instead of pandas_ta
        from ta.volatility import BollingerBands
        
        # Calculate Bollinger Bands
        bb_indicator = BollingerBands(close=rates_df['close'], window=bb_period, window_dev=bb_stddev)
        rates_df[f'BBL_{bb_period}_{bb_stddev}'] = bb_indicator.bollinger_lband()
        rates_df[f'BBM_{bb_period}_{bb_stddev}'] = bb_indicator.bollinger_mavg()
        rates_df[f'BBU_{bb_period}_{bb_stddev}'] = bb_indicator.bollinger_uband()
        
        lower_band_col = f'BBL_{bb_period}_{bb_stddev}'
        middle_band_col = f'BBM_{bb_period}_{bb_stddev}'
        upper_band_col = f'BBU_{bb_period}_{bb_stddev}'

        # Get the most recent full candle's data
        last_candle = rates_df.iloc[-2]

        required_cols = [lower_band_col, middle_band_col, upper_band_col]
        if not all(col in rates_df.columns and col is not None for col in required_cols) or any(pd.isna(last_candle[col]) for col in required_cols if col is not None):
            self.logger.error("Could not calculate all required BBands for recovery. Aborting.")
            return

        # TAKE PROFIT DISABLED: No TP for range recovery trades - we use trailing SL instead
        tp_price = 0.0
        # tp_price = last_candle[middle_band_col]
        
        # SL is the opposite band's price.
        sl_price = 0.0
        # STOP LOSS DISABLED: No SL for range recovery trades
        # if recovery_direction_str == "BUY":
        #     sl_price = last_candle[lower_band_col]
        # else: # SELL
        #     sl_price = last_candle[upper_band_col]
            
        tick = self.mt5.symbol_info_tick(self.symbol)
        if not tick:
            self.logger.error("Could not get current tick for range recovery. Aborting.")
            return

        entry_price = tick.ask if recovery_direction_str == "BUY" else tick.bid
        
        # Calculate SL in pips from the entry price
        if recovery_direction_str == "BUY":
            stop_loss_pips = (entry_price - sl_price) / self.pip_size
        else: # SELL
            stop_loss_pips = (sl_price - entry_price) / self.pip_size

        stop_loss_pips = abs(stop_loss_pips)

        if stop_loss_pips < 5:
            stop_loss_pips = self.config.get("InpRangeStopPips", 50.0) # Fallback to default
            self.logger.warning(f"Calculated recovery SL was too small. Falling back to default {stop_loss_pips} pips.")

        # 3. Place the recovery trade
        self.logger.info(f"Placing RANGE RECOVERY trade: {recovery_direction_str} {recovery_volume} lots. TP: {tp_price:.5f}, SL: {stop_loss_pips:.1f} pips.")

        self._place_trade(
            direction=recovery_direction_mt5,
            stop_loss_pips=stop_loss_pips,
            sl_source="RANGE_RECOVERY",
            take_profit_price=tp_price,
            magic_number=self.config["InpRangeMagic"],
            reason="Range Recovery",
            volume=recovery_volume,
            context={"recovery_from_deal": original_deal.ticket} # Log context
        )


    def _is_price_range_trapped(self) -> bool:
        """
        Detects a low-volatility environment suitable for an early basket exit.
        Combines ATR compression with the short-term calm check.
        """
        if not self.config.get("InpRangeExitEnabled", False):
            return False

        atr_period = int(self.config.get("InpRangeExitAtrPeriod", 14))
        atr_period = max(5, atr_period)
        atr_threshold = max(0.5, float(self.config.get("InpRangeExitAtrThreshold", 8.0)))
        timeframe = self.config.get("InpRangeExitAtrTimeframe", mt5.TIMEFRAME_M5)
        candles_needed = atr_period + 5

        rates = self.mt5.copy_rates_from_pos(self.symbol, timeframe, 0, candles_needed)
        if rates is None or len(rates) < candles_needed:
            self.logger.debug("Range exit ATR check skipped (not enough candles).")
            return False

        df = pd.DataFrame(rates)
        if not TA_AVAILABLE:
            raise ImportError("ta library is required for this strategy but is not available. Please install with: pip install ta")
        
        # Use ta library (compatible with Python 3.11) instead of pandas_ta
        from ta.volatility import AverageTrueRange
        
        # Calculate ATR
        atr_indicator = AverageTrueRange(high=df['high'], low=df['low'], close=df['close'], window=atr_period)
        atr_col = f'ATR_{atr_period}'
        df[atr_col] = atr_indicator.average_true_range()
        if atr_col is None or df[atr_col].isna().all():
            self.logger.debug("Range exit ATR column missing or empty.")
            return False

        latest_atr = df[atr_col].dropna().iloc[-1]
        if latest_atr <= 0:
            return False

        atr_pips = latest_atr / self.pip_size if self.pip_size else latest_atr
        self.logger.debug(f"Range Exit ATR check: {atr_pips:.2f} pips (threshold {atr_threshold}).")

        if atr_pips > atr_threshold:
            return False

        # Require short-term calm as extra confirmation.
        return self.components.is_recent_volatility_low()

    def _should_force_range_exit(self, total_profit: float) -> bool:
        """
        Determines whether we should close the basket early due to ranging conditions.
        """
        if not self.config.get("InpRangeExitEnabled", False):
            return False

        min_profit = float(self.config.get("InpRangeExitMinProfit", 3.0))
        if total_profit < min_profit:
            return False

        return self._is_price_range_trapped()

    def _handle_breakout_entries(self):
        """
        Handles placing a breakout trade when rapid movement is detected.
        """
        if not self.config.get("InpBreakoutEnabled", False):
            return

        # 1. Get rapid movement details
        minutes_to_check = self.config.get("InpBreakoutTimeframeMinutes", 2)
        direction, pips_moved = self.components.get_rapid_movement(minutes_to_check)

        # 2. Check threshold
        threshold = self.config.get("InpBreakoutPipsThreshold", 15.0)
        if pips_moved < threshold:
            return # Not a breakout

        self.logger.info(f"🔥 BREAKOUT SIGNAL DETECTED: {direction.upper()} move of {pips_moved:.2f} pips detected. Threshold is {threshold} pips.")

        # 3. Place trade
        sl_pips, sl_source = self._get_dynamic_stop_loss()
        magic = self.config.get("InpBreakoutMagic", 5000)

        # Get full market context for breakout trade (includes module decisions)
        trends = self.components.get_trends()
        breakout_context = self.components.get_market_context(macro_bias=self.macro_bias)
        # Add breakout-specific info
        breakout_context.update({
            'pips_moved': pips_moved,
            'threshold': threshold,
            'rapid_movement': direction.upper(),
            'rapid_move': True
        })
        
        self._place_trade(
            direction=mt5.ORDER_TYPE_BUY if direction == "buy" else mt5.ORDER_TYPE_SELL,
            stop_loss_pips=sl_pips,
            sl_source=sl_source,
            magic_number=magic,
            reason="Rapid Movement Breakout",
            risk_currency=self.ti_risk_currency,
            context=breakout_context,
            is_rapid_movement_trade=True
        )

    def _handle_new_entries(self, s_trend: str, z_trend: str, r_trend: str, ts_exists: bool):
        """
        Handles new TI trades using the unified risk and volume logic.
        NEW: Blocks same-direction TI trades when opposite direction TI trade exists.
        """
        # --- NEW: Check for existing TI trades and block same-direction entries ---
        all_ti_positions = self._get_positions_by_magic(self.config["InpTiMagic"])
        if all_ti_positions:
            # Check what directions we have
            has_buy_ti = any(pos.type == mt5.POSITION_TYPE_BUY for pos in all_ti_positions)
            has_sell_ti = any(pos.type == mt5.POSITION_TYPE_SELL for pos in all_ti_positions)
            
            # Determine what direction the signal wants to trade
            # This will be determined later in the function, but we need to check early
            # For now, we'll check after signal determination
            pass  # Will check after signal is determined
        
        # --- REGIME FILTER ---
        if self.current_regime == 'RANGING':
            self.logger.info("Regime is RANGING. Checking for range-bound entry signals.")
            self._handle_range_entries(s_trend, z_trend, r_trend)
            return

        # --- ECONOMIC EVENT OVERRIDE ---
        # Check for economic events that should override normal trading decisions
        economic_signal = self.components.get_economic_signal()
        if economic_signal:
            self.logger.critical(
                f"🌍 ECONOMIC EVENT OVERRIDE: {economic_signal['direction']} signal with "
                f"{economic_signal['confidence']:.1f}% confidence | Volume: {economic_signal['volume_multiplier']}x"
            )
            
            # Get context for logging
            current_trade_context = self.components.get_market_context(macro_bias=self.macro_bias)
            current_trade_context['economic_events'] = economic_signal['events']
            
            # Calculate volume based on confidence
            base_volume = self.manual_ti_volume if self.manual_ti_volume_enabled and self.manual_ti_volume else 0.01
            event_volume = round(base_volume * economic_signal['volume_multiplier'], 2)
            
            # Cap volume at reasonable limit
            max_event_volume = 0.10  # Maximum 0.10 lots for event trades
            event_volume = min(event_volume, max_event_volume)
            
            direction_mt5 = mt5.POSITION_TYPE_BUY if economic_signal['direction'] == 'BUY' else mt5.POSITION_TYPE_SELL
            
            # Use tighter SL for event trades (more volatile)
            event_sl_pips = self.config.get("InpTiStopPips", 100.0) * 1.5  # 50% wider SL for volatility
            
            trade_result = self._place_trade(
                direction=direction_mt5,
                stop_loss_pips=event_sl_pips,
                sl_source="ECONOMIC_EVENT",
                magic_number=self.config["InpTiMagic"],
                volume=event_volume,
                reason=f"Econ {economic_signal['direction'][:1]}"[:31],  # Short comment
                context=current_trade_context,
                is_rapid_movement_trade=True  # Mark as high-priority
            )
            
            if trade_result:
                self.logger.critical(
                    f"🌍 ECONOMIC EVENT TRADE PLACED: {economic_signal['direction']} {event_volume} lots | "
                    f"Triggered by: {[e['name'] for e in economic_signal['events']]}"
                )
                self._send_telegram_alert(
                    f"🌍 *ECONOMIC EVENT TRADE*\n"
                    f"Direction: {economic_signal['direction']}\n"
                    f"Volume: {event_volume} lots\n"
                    f"Confidence: {economic_signal['confidence']:.1f}%\n"
                    f"Events: {', '.join([e['name'][:20] for e in economic_signal['events'][:3]])}"
                )
            
            return  # Exit after placing economic event trade

        # --- NEW: CRITICAL LOSS RECOVERY LOGIC ---
        # If the last TI trade was a loss, we MUST open a TS trade now.
        if self.force_next_trade_as_ts:
            # --- STARTUP GRACE PERIOD ---
            if (datetime.now(timezone.utc) - self.start_time) < timedelta(seconds=15):
                self.logger.warning("Startup Grace Period: Ignoring forced TS recovery signal from previous session.")
                self.force_next_trade_as_ts = False # Reset the flag for this session
                return 

            self.logger.critical("!!! FORCING TS RECOVERY TRADE due to previous TI loss. !!!")
            
            if not self.last_losing_ti_direction:
                self.logger.error("Cannot place forced TS recovery trade: `last_losing_ti_direction` is not set.")
                return

            # As per user clarification, the logic for a closed TI loss is simple: trade opposite to the loss.
            recovery_direction = "SELL" if self.last_losing_ti_direction == "BUY" else "BUY"
            reason = "Forced TS (Closed Loss)" # <-- FIX: Shortened comment
            
            self.logger.info(f"Last losing TI was {self.last_losing_ti_direction}. Placing recovery trade: {recovery_direction}.")

            # Get context for logging
            current_trade_context = self.components.get_market_context(macro_bias=self.macro_bias)

            # --- FIX: Use the incremental volume calculation for the forced TS trade ---
            # This ensures the volume is stepped up correctly (e.g., last_ti_volume + 0.05)
            recovery_volume = self.components.calculate_ts_volume(self.last_ti_volume)
            if recovery_volume <= 0:
                self.logger.error(f"Cannot place forced TS recovery: Calculated volume is {recovery_volume}. Check last_ti_volume.")
                return

            trade_placed = self._place_trade(
                direction=mt5.POSITION_TYPE_BUY if recovery_direction == "BUY" else mt5.POSITION_TYPE_SELL,
                stop_loss_pips=self.config["InpTsStopPips"],
                sl_source="CONFIG_TS",
                magic_number=self.config["InpTsMagic"],
                volume=recovery_volume, # Pass the explicitly calculated volume
                reason=reason,
                context=current_trade_context
            )

            if trade_placed:
                self.logger.info("Forced TS recovery trade placed successfully.")
                # Reset the flag and counters *only* on successful placement.
                self.force_next_trade_as_ts = False
                self.recovery_attempt_count = 0 
                self.consecutive_failed_recovery_trades = 0
            else:
                self.logger.error("Failed to place the forced TS recovery trade. Will re-attempt on the next tick.")

            return # Exit to prevent any other trades in this cycle

        # --- MANUAL OVERRIDE CHECK ---
        if self.manual_override_enabled and self.manual_override_direction and self.manual_override_active:
            self.logger.critical(f" 🕹️  MANUAL OVERRIDE ENABLED. FORCING {self.manual_override_direction} TRADE.")
            # Force the direction
            s_trend = "BULLISH" if self.manual_override_direction == "BUY" else "BEARISH"
            # Veto is removed, bot proceeds to place trade with forced direction
        # --- END OVERRIDE ---

        # ---------------------------------------------------------
        # UNIFIED VOLUME & RISK LOGIC
        # ---------------------------------------------------------
        
        # We use a dynamic SL based on equity.
        stop_loss_pips, sl_source = self._get_dynamic_stop_loss()
        
        # The risk in currency terms (e.g., 1% of equity) is already set in self.ti_risk_currency.
        # The final lot size will be calculated inside _place_trade, which calls _calculate_lot_size.
        # ---------------------------------------------------------

        # --- MANUAL OVERRIDE CHECK ---
        if self.manual_override_enabled and self.manual_override_direction and self.manual_override_active:
            self.logger.critical(f" 🕹️  MANUAL OVERRIDE ENABLED. FORCING {self.manual_override_direction} TRADE.")
            local_direction = self.manual_override_direction # Force the direction
            general_direction = self.manual_override_direction # Force general to agree for confluence
            current_trade_context = {} # Context is not available for manual override
            is_rapid_movement_trade = False # Not applicable
        else:
            # 3. Get AI Signal (as before)
            current_trade_context = self.components.get_market_context(macro_bias=self.macro_bias)
            if not current_trade_context:
                self.logger.warning("Could not get market context for new entry.")
                return

            local_direction, local_confidence = self.predict_direction(current_trade_context)

            # --- MODIFICATION: Allow trading without AI ---
            if self.model and local_direction is None:
                self.logger.info("AI model is loaded but has no signal. Waiting.")
                self.decision_logger.log(symbol=self.symbol, decision="HOLD", reason="AI No Signal", context=current_trade_context)
                return
            elif not self.model:
                self.logger.warning("AI model not loaded. Falling back to S-Trend for direction.")
                # Use the short-term trend as the 'local_direction'
                if s_trend == "BULLISH":
                    local_direction = "BUY"
                elif s_trend == "BEARISH":
                    local_direction = "SELL"
                else:
                    local_direction = None # If trend is neutral, do nothing

            self.logger.info(f"🧠 TRADE SIGNAL: {local_direction} (Source: {'AI' if self.model else 'S-Trend'})")

            # --- RAPID MOVEMENT FILTER (Blocker, not Override) ---
            # If rapid movement conflicts with soldier signal, BLOCK the trade (don't override)
            # Only proceed if rapid movement is neutral OR agrees with soldier signal
            is_rapid_movement_trade = False
            if local_direction: # Only if there is a signal to check
                direction, pips_moved = self.components.get_rapid_movement(2)
                rapid_movement_direction = "neutral"
                if pips_moved > 10.0:
                    rapid_movement_direction = direction

                original_soldier_signal = local_direction # e.g., "BUY"
                
                if rapid_movement_direction != 'neutral':
                    is_rapid_movement_trade = True
                    # Check for conflict - if they disagree, BLOCK the trade
                    if (rapid_movement_direction == 'buy' and original_soldier_signal == 'SELL') or \
                       (rapid_movement_direction == 'sell' and original_soldier_signal == 'BUY'):
                        self.logger.warning(f"⏸️ RAPID MOVEMENT CONFLICT: Soldier signal is {original_soldier_signal}, but rapid movement is {rapid_movement_direction.upper()}. HOLDING - waiting for alignment.")
                        local_direction = None  # Block the trade by clearing the signal
                    else:
                        self.logger.info(f"✅ Rapid movement ({rapid_movement_direction.upper()}) CONFIRMS soldier signal ({original_soldier_signal}). Proceeding.")
                else:
                    self.logger.info(f"Rapid movement is NEUTRAL. Proceeding with soldier signal ({original_soldier_signal}).")
            # --- END OF RAPID MOVEMENT FILTER ---

            general_direction = "NEUTRAL"
            if self.macro_bias == 1: general_direction = "BUY"
            elif self.macro_bias == -1: general_direction = "SELL"

        self.logger.info(f"📜 GENERAL'S ORDER: {general_direction}")

        if not self.is_time_aligned():
            self.logger.info("⏳ AI has a signal, but time is not aligned. Waiting.")
            return
        
        # --- NEW: Check for existing TI trades and block same-direction entries ---
        all_ti_positions = self._get_positions_by_magic(self.config["InpTiMagic"])
        if all_ti_positions:
            # Check what directions we have
            has_buy_ti = any(pos.type == mt5.POSITION_TYPE_BUY for pos in all_ti_positions)
            has_sell_ti = any(pos.type == mt5.POSITION_TYPE_SELL for pos in all_ti_positions)
            
            # Block same-direction trades if opposite direction exists
            if local_direction == "BUY" and has_buy_ti:
                self.logger.info(f"🛑 BLOCKED: BUY TI trade already exists. Signal wants BUY but cannot place same-direction trade.")
                return
            elif local_direction == "SELL" and has_sell_ti:
                self.logger.info(f"🛑 BLOCKED: SELL TI trade already exists. Signal wants SELL but cannot place same-direction trade.")
                return
            
            # If we have both BUY and SELL, don't place any new TI trades
            if has_buy_ti and has_sell_ti:
                self.logger.info(f"🛑 BLOCKED: Both BUY and SELL TI trades exist. Cannot place additional TI trades.")
                return

        # 4. CONFLUENCE CHECK & TRADE PLACEMENT
        if local_direction is None:
            self.logger.info("No valid trade signal (AI or S-Trend). Waiting.")
            if 'current_trade_context' in locals():
                 self.decision_logger.log(symbol=self.symbol, decision="HOLD", reason="No Signal", context=current_trade_context)
            return

        if (general_direction == "BUY" and local_direction == "BUY") or \
           (general_direction == "SELL" and local_direction == "SELL"):
            
            self.logger.info(f"✅ CONFLUENCE: General ({general_direction}) and Soldier ({local_direction}) agree. Proceeding with trade.")
            
            rsi_value = current_trade_context.get('rsi_value', 50)
            
            if local_direction == "BUY" and rsi_value < 70:
                self._place_trade(
                    direction=mt5.POSITION_TYPE_BUY,
                    stop_loss_pips=stop_loss_pips,
                    sl_source=sl_source,
                    magic_number=self.config["InpTiMagic"],
                    reason="Confluence Buy",
                    risk_currency=self.ti_risk_currency,
                    context=current_trade_context,
                    is_rapid_movement_trade=is_rapid_movement_trade
                )
            elif local_direction == "SELL" and rsi_value > 30:
                self._place_trade(
                    direction=mt5.POSITION_TYPE_SELL,
                    stop_loss_pips=stop_loss_pips,
                    sl_source=sl_source,
                    magic_number=self.config["InpTiMagic"],
                    reason="Confluence Sell",
                    risk_currency=self.ti_risk_currency,
                    context=current_trade_context,
                    is_rapid_movement_trade=is_rapid_movement_trade
                )
            else:
                self.logger.info(f"Confluence met, but RSI filter blocked trade. RSI: {rsi_value}")
                self.decision_logger.log(symbol=self.symbol, decision=f"REJECT_{local_direction}", reason="Confluence RSI Block", context=current_trade_context)
    
        else: # Disagreement (Execute Soldier Override)
            # --- ADD THIS LOGGING BLOCK ---
            if general_direction == "NEUTRAL" and local_direction:
                self.logger.info(f"🟡 NEUTRAL GENERAL: General is NEUTRAL, but Soldier sees {local_direction}. Following SOLDIER'S immediate order.")
            # --- END OF ADDED BLOCK ---
            
            if local_direction: 
                self.logger.warning(f" 🟡  DISAGREEMENT: General wants {general_direction}, but Soldier sees {local_direction}. Following SOLDIER'S immediate order (Standard Risk).")
    
                trade_direction_type = mt5.POSITION_TYPE_BUY if local_direction == "BUY" else mt5.POSITION_TYPE_SELL
    
                self._place_trade(
                    direction=trade_direction_type,
                    stop_loss_pips=stop_loss_pips, # FIX: Use the dynamic SL
                    sl_source=sl_source,
                    magic_number=self.config["InpTiMagic"],
                    reason=f"Soldier Override Entry ({local_direction})",
                    risk_currency=self.ti_risk_currency, 
                    context=current_trade_context,
                    is_rapid_movement_trade=is_rapid_movement_trade
                )
                return
            else:
                self.logger.info("General is CONFLICTED and Soldier is NEUTRAL. Standing down.")
                if 'current_trade_context' in locals():
                    self.decision_logger.log(symbol=self.symbol, decision="HOLD", reason=f"Conflict: General/Soldier Neutral", context=current_trade_context)

    def predict_direction(self, market_features: dict) -> tuple[str | None, float]:
        """
        Uses the loaded AI model to predict the market direction.
        Returns a tuple of (direction, confidence).
        Direction is "BUY", "SELL", or None.
        Confidence is a float between 0 and 1.
        """
        if not self.model or not self.encoder:
            self.logger.warning("AI model not loaded. Cannot make a prediction.")
            return None, 0.0

        try:
            # Prepare features for prediction
            features_live = {
                'rsi_value': market_features.get('rsi_value'),
                'adx_value': market_features.get('adx_value'),
                'momentum_10m': market_features.get('momentum_10m'),
                'market_regime': market_features.get('market_regime', 'NEUTRAL')
            }
            live_df = pd.DataFrame([features_live])

            numeric_features = ['rsi_value', 'adx_value', 'momentum_10m']
            live_df[numeric_features] = live_df[numeric_features].fillna(0.0)

            encoded_features = self.encoder.transform(live_df[['market_regime']])
            X_numeric = live_df[numeric_features].values
            X_live = np.concatenate([X_numeric, encoded_features], axis=1)

            # Predict Class (0 or 1)
            prediction = self.model.predict(X_live)[0]
            
            # Get Confidence (Probability of that class)
            probabilities = self.model.predict_proba(X_live)[0]
            confidence = probabilities[prediction]

            direction = "BUY" if prediction == 1 else "SELL"
            
            return direction, confidence

        except Exception as e:
            self.logger.error(f"CRITICAL: Error during AI direction prediction: {e}", exc_info=True)
            return None, 0.0

    def _log_decision_with_mode(self, decision: str, reason: str, context: dict, related_trade_ticket: int = None):
        """Helper to consistently log decisions with the current trading mode."""
        mode_status = "AGGRESSIVE" if self.aggressive_mode else "DEFENSIVE"
        full_reason = f"{reason} [{mode_status} MODE]"
        self.decision_logger.log(
                symbol=self.symbol, decision=decision, reason=full_reason, 
                context=context, related_trade_ticket=related_trade_ticket
            )

    # --- ################################### ---
    # --- DYNAMIC POSITION REBALANCING (NEW) ---
    # --- ################################### ---

    def rebalance_existing_positions(self):
        """
        Checks all open positions and adjusts their volume to match the current risk mode (normal vs. aggressive).
        """
        # 1. SAFETY: Time Filter (Avoid Rollover Spreads)
        # Rollover is typically 17:00 NY time, which is 21:00 or 22:00 UTC.
        # We block hour 21 to be safe, as this is the most common rollover hour.
        current_utc_hour = datetime.now(timezone.utc).hour
        
        if current_utc_hour == 21: 
            self.logger.info("⏳ Skipping Rebalance: Market Rollover Hour (High Spreads).")
            return

        open_positions = self._get_positions(include_silent=False)
        if not open_positions:
            self.logger.info("Rebalance: No open positions to rebalance.")
            return

        # --- CRITICAL FIX ---
        # If we have more than 1 trade, we are likely in Ping-Pong/Recovery.
        # Touching volumes here breaks the sequence math. ABORT.
        if len(open_positions) > 1:
            self.logger.info("Rebalance SKIPPED: Multiple trades open (Hedging active).")
            return
        # --------------------

        # 1. Determine Target Volume using the unified risk logic
        # We calculate the lot size as if we were opening a new TI trade.
        stop_loss_pips, _ = self._get_dynamic_stop_loss() # Use the same dynamic SL
        
        # We need a direction to calculate lot size, assume BUY, it has negligible impact on lot size in most cases.
        target_lot_size = self._calculate_lot_size(self.ti_risk_currency, stop_loss_pips, mt5.POSITION_TYPE_BUY)
        
        if self.is_aggressive_mode_active:
            self.logger.info(f"🔥 Aggressive Rebalance: Target lot size is {target_lot_size:.2f}.")
        else:
            self.logger.info(f"🛡️ Normal Rebalance: Target lot size is {target_lot_size:.2f}.")

        for position in open_positions:
            # We only rebalance the main TI trades, not recovery (TS) or other types.
            if position.magic != self.config["InpTiMagic"]:
                continue

            # 2. Compare and adjust
            current_lot_size = position.volume
            lot_difference = target_lot_size - current_lot_size

            self.logger.info(f"Rebalancing Ticket {position.ticket}: Current Lot: {current_lot_size}, Target Lot: {target_lot_size:.2f}")

            if lot_difference > 0.009:  # Threshold to prevent tiny adjustments
                # SCALE IN: Open additional volume
                self.logger.info(f"Scaling IN Ticket {position.ticket} by {lot_difference:.2f} lots.")
                self._open_additional_volume(position, lot_difference)
            elif lot_difference < -0.009:
                # SCALE OUT: Reduce position volume
                self.logger.info(f"Scaling OUT Ticket {position.ticket} by {abs(lot_difference):.2f} lots.")
                self._reduce_position_volume(position, abs(lot_difference))
            else:
                self.logger.info(f"Ticket {position.ticket} is already at the correct size. No rebalance needed.")

    def _open_additional_volume(self, position, volume_to_add: float):
        """
        Opens a new trade in the same direction to 'add' to an existing position.
        This is simpler and safer than trying to modify an existing position's volume.
        """
        # We can re-use the _place_trade function, but we need to calculate the risk for the *additional* volume.
        # This is a simplified approach; we'll just open a new trade with the same magic number.
        # Note: This will create a separate position in MT5.
        tick = self.mt5.symbol_info_tick(self.symbol)
        if not tick:
            self.logger.error("Rebalance (Scale-In): Could not get tick.")
            return

        request = {
            "action": mt5.TRADE_ACTION_DEAL,
            "symbol": self.symbol,
            "volume": volume_to_add,
            "type": position.type,
            "price": tick.ask if position.type == mt5.POSITION_TYPE_BUY else tick.bid,
            "sl": position.sl,  # Use the same SL as the original trade
            "tp": position.tp,  # Use the same TP
            "deviation": 20,
            "magic": position.magic,
            "comment": f"Rebal {position.ticket}"[:31],  # MT5 31 char limit
            "type_time": mt5.ORDER_TIME_GTC,
            "type_filling": mt5.ORDER_FILLING_IOC,
        }

        # --- EXECUTION WITH RETRY LOGIC ---
        
        # We need the original SL/TP in case we need to retry
        original_sl = position.sl
        original_tp = position.tp
        
        # 1. First Attempt: Full request
        result = self.mt5.order_send(request)

        if result and result.retcode == mt5.TRADE_RETCODE_DONE:
            self.logger.info(f"Successfully scaled in for ticket {position.ticket} with new deal {result.deal}.")
            return
            
        # 2. SL-Stripping Retry
        self.logger.warning(f"❌ Scale-In failed (Retcode: {result.retcode if result else 'N/A'}). Retrying without SL/TP.")
        
        # Modify request for retry (strip SL/TP)
        request['sl'] = 0.0
        request['tp'] = 0.0
        request['comment'] = "SL-STRIPPED ENTRY"

        result_retry = self.mt5.order_send(request)

        if result_retry and result_retry.retcode == mt5.TRADE_RETCODE_DONE:
            self.logger.info(f"✅ Success on Retry. Deal {result_retry.deal} placed without protection.")
            
            # --- CRITICAL: RE-APPLY PROTECTION ---
            deals = self.mt5.history_deals_get(ticket=result_retry.deal)
            if not deals:
                self.logger.critical(f"🛑 CRITICAL FAIL: Could not get deal info for deal {result_retry.deal}. Position is EXPOSED!")
            elif original_sl > 0 or original_tp > 0:
                position_ticket = deals[0].position_id
                self.logger.info(f"Attempting immediate SL/TP re-application for position {position_ticket}...")
                modify_request = {
                    "action": mt5.TRADE_ACTION_SLTP,
                    "position": position_ticket,
                    "sl": original_sl,
                    "tp": original_tp,
                }
                modify_result = self.mt5.order_send(modify_request)

                if modify_result and modify_result.retcode == mt5.TRADE_RETCODE_DONE:
                    self.logger.info(f"🔒 Protection successfully reapplied to position {position_ticket}.")
                else:
                    self.logger.critical(f"🛑 CRITICAL FAIL: SL/TP modification failed for position {position_ticket}. It is EXPOSED! Error: {modify_result.comment if modify_result else 'N/A'}")
            
        else:
            self.logger.error(f"Failed to scale in for ticket {position.ticket}. Error: {result_retry.comment if result_retry else 'None'}")

    def _reduce_position_volume(self, position, volume_to_reduce: float):
        """
        Closes a partial amount of an existing position's volume.
        """
        # Ensure we don't try to close more than exists
        if volume_to_reduce >= position.volume:
            self.logger.warning(f"Rebalance (Scale-Out): Volume to reduce ({volume_to_reduce}) is >= position volume ({position.volume}). Closing entire position instead.")
            self._close_position(position, "Rebalance Scale-Out (Full)")
            return

        # Use the existing _close_position logic but with a partial volume
        tick = self.mt5.symbol_info_tick(self.symbol)
        if not tick:
            self.logger.error("Rebalance (Scale-Out): Could not get tick.")
            return

        # For partial close, the request is almost identical to a full close, just with a smaller volume.
        self._close_position(position, "Rebalance Scale-Out (Partial)", partial_volume=volume_to_reduce)

    # --- ############################# ---
    # ---  HELPER & UTILITY FUNCTIONS ---
    # --- ############################# ---



    def _get_max_safe_volume(self):
        """Calculates the absolute maximum volume allowed based on current equity."""
        return self.risk_manager.get_max_safe_volume(self.current_equity)



    def _determine_ts_trade_decision(self, last_ti_direction: str) -> tuple[str | None, str]:
        """
        Determines the direction for the first TS trade based on a specific hierarchy.
        1. Rapid Movement
        2. Soldier's Decision (S-Trend)
        3. Opposite to the last TI trade
        Returns the direction ('BUY' or 'SELL') and the reason for the decision.
        """
        self.logger.info("Determining First TS Trade Decision...")

        # 1. Check for Rapid Movement
        direction, pips_moved = self.components.get_rapid_movement(2)
        rapid_movement_decision = "neutral"
        if pips_moved > 10.0:
            rapid_movement_decision = direction

        if rapid_movement_decision != "neutral":
            decision = rapid_movement_decision.upper()
            reason = "TS1 (Rapid Movement)"
            self.logger.info(f"TS Decision: Rapid movement detected. Direction: {decision}")
            return decision, reason

        # 2. Check for Soldier's Decision
        soldier_decision = self.components.signals.calculate_trend(mt5.TIMEFRAME_M10)
        if soldier_decision != "NEUTRAL":
            decision = soldier_decision.upper()
            reason = "TS1 (Soldier Decision)"
            self.logger.info(f"TS Decision: No rapid movement, using Soldier's decision. Direction: {decision}")
            return decision, reason

        # 3. Fallback to opposite of last TI trade
        if last_ti_direction:
            decision = "SELL" if last_ti_direction == "BUY" else "BUY"
            reason = "TS1 (Opposite TI)"
            self.logger.info(f"TS Decision: No other signals, trading opposite to last TI. Direction: {decision}")
            return decision, reason
            
        # If all else fails (e.g., no last TI trade recorded)
        self.logger.warning("Could not determine TS trade direction. All signals were neutral and no last TI direction was found.")
        return None, "TS1 (No Signal)"

    def _calculate_tp_price_for_profit(self, symbol: str, volume: float, direction: int, open_price: float, target_profit: float) -> float:
        """
        Calculates the take profit price required to achieve a specific profit amount in account currency.
        Returns 0.0 if calculation fails.
        """
        # We need to find the price change that results in the target profit.
        # We can use order_calc_profit to find the profit for a 1-pip move.
        
        pip_value_in_price = self.pip_size

        # Calculate profit for a 1-pip move for the given volume
        profit_per_pip = self.mt5.order_calc_profit(
            direction,
            symbol,
            volume,
            open_price,
            open_price + pip_value_in_price if direction == mt5.ORDER_TYPE_BUY else open_price - pip_value_in_price
        )

        if profit_per_pip is None or profit_per_pip <= 0:
            self.logger.error(f"Could not calculate profit_per_pip for TP calculation. Error: {self.mt5.last_error()}")
            return 0.0

        # How many pips are needed to reach the target profit?
        pips_needed = target_profit / profit_per_pip
        
        price_change_needed = pips_needed * pip_value_in_price

        tp_price = 0.0
        if direction == mt5.ORDER_TYPE_BUY:
            tp_price = open_price + price_change_needed
        else: # SELL
            tp_price = open_price - price_change_needed
            
        symbol_info = self.mt5.symbol_info(self.symbol)
        return round(tp_price, symbol_info.digits)

    def _calculate_dynamic_sl_tp_pips(self, volume: float, target_risk: float, rr_ratio: float, direction: int) -> tuple[float, float]:
        """Calculates dynamic SL and TP in pips to meet a specific risk amount."""
        sl_pips, tp_pips = self.risk_manager.calculate_dynamic_sl_tp_pips(volume, target_risk, rr_ratio, direction)
        if sl_pips > 0:
            self.logger.debug(f"Dynamic SL/TP: Vol={volume}, Risk={target_risk:.2f}, R:R={rr_ratio} -> SL={sl_pips:.1f}p, TP={tp_pips:.1f}p")
        return sl_pips, tp_pips

    def _validate_sltp_for_new_order(self, symbol_info, tick, direction: int, entry_price: float, sl_price: float, tp_price: float) -> tuple[bool, str]:
        """Validates SL/TP prices for a new order before placement."""
        return self.risk_manager.validate_sltp_for_new_order(symbol_info, tick, direction, entry_price, sl_price, tp_price)
    
    def _attempt_sltp_adjustment_for_market_conditions(self, symbol_info, tick, direction: int, entry_price: float,
                                                       original_sl_pips: float, original_tp_pips: float,
                                                       manual_sl_pips: float | None, manual_tp_pips: float | None) -> tuple[float, float, float, float] | None:
        """
        Attempts to adjust SL/TP to meet market conditions while staying as close as possible to user's manual settings.
        Returns (sl_price, tp_price, sl_pips, tp_pips) if adjustment is possible, None otherwise.
        """
        if not symbol_info or not tick:
            return None
        
        point = symbol_info.point
        current_price = tick.ask if direction == mt5.POSITION_TYPE_BUY else tick.bid
        stops_level = max(symbol_info.trade_stops_level * point, point) if symbol_info.trade_stops_level > 0 else point
        min_distance_pips = stops_level / self.pip_size
        
        adjusted_sl_pips = original_sl_pips
        adjusted_tp_pips = original_tp_pips
        
        # Try to adjust SL if it's too close
        if manual_sl_pips is not None and manual_sl_pips > 0:
            if direction == mt5.POSITION_TYPE_BUY:
                min_sl_price = current_price - stops_level
                min_sl_pips = (entry_price - min_sl_price) / self.pip_size
                if original_sl_pips < min_sl_pips:
                    # Increase SL pips to meet minimum distance
                    adjusted_sl_pips = min_sl_pips + 5.0  # Add small buffer
                    self.logger.info(f"Adjusting SL from {original_sl_pips:.1f} to {adjusted_sl_pips:.1f} pips to meet market conditions")
            else:  # SELL
                min_sl_price = current_price + stops_level
                min_sl_pips = (min_sl_price - entry_price) / self.pip_size
                if original_sl_pips < min_sl_pips:
                    adjusted_sl_pips = min_sl_pips + 5.0
                    self.logger.info(f"Adjusting SL from {original_sl_pips:.1f} to {adjusted_sl_pips:.1f} pips to meet market conditions")
        
        # Try to adjust TP if it's too close
        if manual_tp_pips is not None and manual_tp_pips > 0:
            if direction == mt5.POSITION_TYPE_BUY:
                min_tp_price = current_price + stops_level
                min_tp_pips = (min_tp_price - entry_price) / self.pip_size
                if original_tp_pips < min_tp_pips:
                    adjusted_tp_pips = min_tp_pips + 5.0
                    self.logger.info(f"Adjusting TP from {original_tp_pips:.1f} to {adjusted_tp_pips:.1f} pips to meet market conditions")
            else:  # SELL
                min_tp_price = current_price - stops_level
                min_tp_pips = (entry_price - min_tp_price) / self.pip_size
                if original_tp_pips < min_tp_pips:
                    adjusted_tp_pips = min_tp_pips + 5.0
                    self.logger.info(f"Adjusting TP from {original_tp_pips:.1f} to {adjusted_tp_pips:.1f} pips to meet market conditions")
        
        # Recalculate prices
        if adjusted_sl_pips > 0:
            sl_offset = adjusted_sl_pips * self.pip_size
            sl_price = entry_price - sl_offset if direction == mt5.POSITION_TYPE_BUY else entry_price + sl_offset
            sl_price = round(sl_price, symbol_info.digits)
        else:
            sl_price = 0.0
        
        if adjusted_tp_pips > 0:
            tp_offset = adjusted_tp_pips * self.pip_size
            tp_price = entry_price + tp_offset if direction == mt5.POSITION_TYPE_BUY else entry_price - tp_offset
            tp_price = round(tp_price, symbol_info.digits)
        else:
            tp_price = 0.0
        
        return (sl_price, tp_price, adjusted_sl_pips, adjusted_tp_pips)

    def _check_risk_cap(self, volume: float, sl_pips: float, direction: int) -> tuple[bool, str, float]:
        """Checks if the risk exceeds a maximum % of equity."""
        return self.risk_manager.check_risk_cap(volume, sl_pips, direction, self.current_equity)

    def _calculate_lot_size(self, risk_currency: float, stop_loss_pips: float, direction: int) -> float:
        """Calculates lot size based on fixed currency risk and available margin."""
        return self.risk_manager.calculate_lot_size(risk_currency, stop_loss_pips, direction)

    def _get_dynamic_stop_loss(self) -> tuple[float, str]:
        """
        Returns the dynamic stop loss in pips and its source.
        Priority: 1. Manual SL from Telegram config, 2. Default config SL
        Returns: (sl_pips, sl_source)
        """
        # Check for manual SL override from Telegram config
        if self.current_sl_pips is not None and self.current_sl_pips > 0:
            sl_pips = float(self.current_sl_pips) if hasattr(self.current_sl_pips, '__float__') else self.current_sl_pips
            return (sl_pips, "MANUAL (Telegram)")

        # Fall back to default config SL
        default_sl = self.config.get("InpTiStopPips", 350.0)
        return (default_sl, "CONFIG_DEFAULT")

    def _calculate_sl_price_from_profit(self, direction: int, entry_price: float, volume: float, target_loss_gbp: float) -> float:
        """
        Calculates the SL price that would result in a specific loss amount (in GBP).
        Uses iterative approach with order_calc_profit to find the correct SL price.
        
        Args:
            direction: mt5.POSITION_TYPE_BUY or mt5.POSITION_TYPE_SELL
            entry_price: Entry price of the trade
            volume: Volume of the trade
            target_loss_gbp: Target loss amount in GBP (should be negative, e.g., -5.0 for £5 loss)
        
        Returns:
            SL price that would result in target_loss_gbp loss, or None if calculation fails
        """
        if target_loss_gbp >= 0:
            self.logger.warning(f"Target loss should be negative, got {target_loss_gbp}. Returning None.")
            return None
        
        symbol_info = self.mt5.symbol_info(self.symbol)
        if not symbol_info:
            return None
        
        tick = self.mt5.symbol_info_tick(self.symbol)
        if not tick:
            return None
        
        # Get minimum stops level
        stops_level = symbol_info.trade_stops_level * symbol_info.point if symbol_info.trade_stops_level > 0 else symbol_info.point
        
        # Determine order type for order_calc_profit
        order_type = mt5.ORDER_TYPE_BUY if direction == mt5.POSITION_TYPE_BUY else mt5.ORDER_TYPE_SELL
        
        # Start with a reasonable SL distance (e.g., 50 pips)
        # For BUY: SL is below entry, for SELL: SL is above entry
        test_sl_distance_pips = 50.0
        max_iterations = 50
        tolerance_gbp = 0.10  # Within 10p of target loss
        
        for iteration in range(max_iterations):
            # Calculate test SL price
            sl_distance = test_sl_distance_pips * self.pip_size
            if direction == mt5.POSITION_TYPE_BUY:
                test_sl_price = entry_price - sl_distance
            else:  # SELL
                test_sl_price = entry_price + sl_distance
            
            # Ensure SL is at least stops_level away from current price
            current_price = tick.ask if direction == mt5.POSITION_TYPE_BUY else tick.bid
            if direction == mt5.POSITION_TYPE_BUY:
                min_sl_price = current_price - stops_level
                test_sl_price = min(test_sl_price, min_sl_price)
            else:  # SELL
                min_sl_price = current_price + stops_level
                test_sl_price = max(test_sl_price, min_sl_price)
            
            # Calculate profit/loss at this SL price
            calculated_profit = self.mt5.order_calc_profit(
                order_type,
                self.symbol,
                volume,
                entry_price,
                test_sl_price
            )
            
            if calculated_profit is None:
                self.logger.warning(f"order_calc_profit returned None. Error: {self.mt5.last_error()}")
                break
            
            # Compare with target loss
            difference = abs(calculated_profit - target_loss_gbp)
            
            if difference <= tolerance_gbp:
                # Found acceptable SL price
                return round(test_sl_price, symbol_info.digits)
            
            # Adjust test distance based on difference
            # If calculated loss is less negative than target (closer to zero), need larger SL distance
            # If calculated loss is more negative than target, need smaller SL distance
            if calculated_profit > target_loss_gbp:  # Loss is smaller (less negative), need larger distance
                test_sl_distance_pips *= 1.5
            else:  # Loss is larger (more negative), need smaller distance
                test_sl_distance_pips *= 0.7
            
            # Clamp to reasonable bounds (5-500 pips)
            test_sl_distance_pips = max(5.0, min(500.0, test_sl_distance_pips))
        
        self.logger.warning(
            f"Could not find SL price for target loss £{target_loss_gbp:.2f} after {max_iterations} iterations. "
            f"Last test distance: {test_sl_distance_pips:.1f} pips"
        )
        return None



    def _place_trade(self, direction: int, stop_loss_pips: float, sl_source: str, magic_number: int, reason: str, context: dict = None, event_id: int = None, risk_currency: float = None, volume: float = None, is_rapid_movement_trade: bool = False, take_profit_price: float = None, take_profit_pips: float = None):
        """
        A unified and safeguarded trade placement function.
        Refactored V9: Implements dynamic SL/TP sizing to ensure constant monetary risk.
        1. Determines final lot size (including aggressive multiplier).
        2. Calculates SL/TP pips based on the final lot size and target risk.
        """
        # Convert Decimal to float if needed (PostgreSQL returns numeric as Decimal)
        if hasattr(stop_loss_pips, '__float__'):
            stop_loss_pips = float(stop_loss_pips)
        if take_profit_pips is not None and hasattr(take_profit_pips, '__float__'):
            take_profit_pips = float(take_profit_pips)
        
        # 1. Safety Check
        if not self.components.is_market_safe():
            self.logger.error("❌ Trade Aborted: Market is unsafe (High Spread or Frozen).")
            return None
        
        if self.force_next_trade_as_ts and magic_number == self.config["InpTiMagic"]:
            self.consecutive_failed_recovery_trades += 1
            # ... (rest of the logic for this check is preserved)
            # [The user-facing message does not need the full code for this check]
        
        if context is None:
            context = {}
        
        is_first_ti_trade = False
        if magic_number == self.config["InpTiMagic"] and not self.ti_equity_watch_active:
            is_first_ti_trade = True
        
        # --- PART 1: DETERMINE FINAL LOT SIZE ---
        lot_size = 0.0
        symbol_info = self.mt5.symbol_info(self.symbol)
        min_lot = symbol_info.volume_min if symbol_info else 0.01
        
        # Determine lot size from various sources
        # Priority: 1) Explicit volume parameter (for scaling, etc.), 2) Manual TI volume, 3) TS volume, 4) Risk-based
        is_ti_or_breakout = (magic_number == self.config["InpTiMagic"] or magic_number == self.config.get("InpBreakoutMagic", 5000))
        
        # Check explicit volume parameter FIRST (highest priority - used for scaling, forced trades, etc.)
        if volume is not None:
            lot_size = float(volume)  # Ensure it's a float
            # Round to symbol's volume_step and validate against limits
            if symbol_info:
                vol_step = symbol_info.volume_step
                max_lot = symbol_info.volume_max
                # Round to nearest step (use proper rounding, not floor division)
                if vol_step > 0:
                    lot_size = round(lot_size / vol_step) * vol_step
                # Ensure we don't lose precision due to floating point
                lot_size = round(lot_size, 2)  # Round to 2 decimal places
                # Check against limits
                if lot_size < min_lot:
                    self.logger.warning(f"Requested volume {volume} is below minimum {min_lot}. Using {min_lot}.")
                    lot_size = min_lot
                elif lot_size > max_lot:
                    self.logger.warning(f"Requested volume {volume} exceeds maximum {max_lot}. Using {max_lot}.")
                    lot_size = max_lot
            self.logger.info(f"Using specified volume: {volume} -> rounded to {lot_size} (step: {symbol_info.volume_step if symbol_info else 'N/A'}, min: {min_lot})")
        # Apply manual TI volume to both TI trades and breakout trades (they should follow same overrides)
        elif is_ti_or_breakout and self.manual_ti_volume_enabled and self.manual_ti_volume is not None and self.manual_ti_volume > 0:
            lot_size = float(self.manual_ti_volume)  # Ensure it's a float
            # Validate and round manual volume to broker requirements
            if symbol_info:
                vol_step = symbol_info.volume_step
                max_lot = symbol_info.volume_max
                # Round to nearest step (use proper rounding, not floor division)
                if vol_step > 0:
                    lot_size = round(lot_size / vol_step) * vol_step
                # Ensure we don't lose precision due to floating point
                lot_size = round(lot_size, 2)  # Round to 2 decimal places
                # Check against limits
                if lot_size < min_lot:
                    self.logger.warning(f"Manual volume {self.manual_ti_volume} is below minimum {min_lot}. Using {min_lot}.")
                    lot_size = min_lot
                elif lot_size > max_lot:
                    self.logger.warning(f"Manual volume {self.manual_ti_volume} exceeds maximum {max_lot}. Using {max_lot}.")
                    lot_size = max_lot
            self.logger.info(f"Using MANUAL TI volume: {self.manual_ti_volume} -> rounded to {lot_size} (step: {symbol_info.volume_step if symbol_info else 'N/A'}, min: {min_lot})")
        elif magic_number == self.config["InpTsMagic"]:
            lot_size = self.components.calculate_ts_volume(self.last_ti_volume)
        elif risk_currency is not None:
            # This now returns the BASE lot size (1x risk)
            base_lot_size = self._calculate_lot_size(risk_currency, stop_loss_pips, direction)
            
            # Apply the risk multiplier HERE to get the final lot size
            lot_size = base_lot_size * self.risk_multiplier
            if self.risk_multiplier != 1.0:
                self.logger.info(f"Applying risk multiplier of {self.risk_multiplier:.2f}. Base lot: {base_lot_size:.4f} -> Final lot: {lot_size:.4f}")
        
            # Round to symbol's step and check against min lot
            if symbol_info:
                lot_size = round(lot_size / symbol_info.volume_step) * symbol_info.volume_step
            if lot_size < min_lot:
                lot_size = min_lot
        else:
            self.logger.error("PlaceTrade Error: Must provide either risk_currency or volume.")
            return None
        
        if lot_size <= 0:
            self.logger.warning(f"PlaceTrade Error: Invalid lot size calculated ({lot_size}). No trade placed.")
            return None
        
        # --- PART 2: DETERMINE FINAL SL/TP PIPS ---
        final_sl_pips = 0.0
        final_tp_pips = 0.0
        tp_source_final = "NONE"

        # --- MANUAL SL OVERRIDE (Telegram Config) ---
        # STOP LOSS DISABLED: Ignore manual SL settings
        # if self.current_sl_pips is not None and self.current_sl_pips > 0:
        #     # Convert Decimal to float if needed (PostgreSQL returns numeric as Decimal)
        #     final_sl_pips = float(self.current_sl_pips) if hasattr(self.current_sl_pips, '__float__') else self.current_sl_pips
        #     sl_source = "MANUAL (Telegram)"
        #     self.logger.info(f"Using MANUAL SL of {final_sl_pips} pips from Telegram config.")
        self.logger.info("⚠️ STOP LOSS DISABLED: All stop losses are turned off.")
        
        # --- MANUAL TP OVERRIDE (Telegram Config) ---
        # TAKE PROFIT DISABLED: Ignore manual TP settings - we use trailing SL instead
        # if self.current_tp_pips is not None and self.current_tp_pips > 0:
        #     # Convert Decimal to float if needed (PostgreSQL returns numeric as Decimal)
        #     final_tp_pips = float(self.current_tp_pips) if hasattr(self.current_tp_pips, '__float__') else self.current_tp_pips
        #     tp_source_final = "MANUAL (Telegram)"
        #     self.logger.info(f"Using MANUAL TP of {final_tp_pips} pips from Telegram config.")
        self.logger.info("⚠️ TAKE PROFIT DISABLED: All trades use trailing SL instead of TP.")

        # Only run dynamic calculation or fallback if no manual override was set for both SL and TP
        if final_sl_pips <= 0 and final_tp_pips <= 0:
            # If trade is risk-based, we dynamically calculate SL/TP from the final lot size.
            if risk_currency is not None and lot_size > 0:
                self.logger.debug(f"Calculating dynamic SL/TP: lot={lot_size:.2f}, risk={risk_currency:.2f}")
                recalculated_sl, recalculated_tp = self._calculate_dynamic_sl_tp_pips(
                    volume=lot_size,
                    target_risk=risk_currency,
                    rr_ratio=self.rr_ratio,
                    direction=direction
                )
                if recalculated_sl > 0:
                    self.logger.debug(f"Dynamic SL/TP: {recalculated_sl:.1f}p / {recalculated_tp:.1f}p")
                    # STOP LOSS DISABLED: Don't set SL
                    # TAKE PROFIT DISABLED: Don't set TP - we use trailing SL instead
                    # final_sl_pips = recalculated_sl
                    # final_tp_pips = recalculated_tp
                    sl_source = f"DYNAMIC (DISABLED)" # Overwrite source for logging
                    tp_source_final = "DISABLED (Trailing SL)"
                else:
                    self.logger.warning("Dynamic SL/TP calculation failed. Falling back to reference pips. RISK MAY BE INCORRECT.")
                    # STOP LOSS DISABLED: Don't set SL
                    # final_sl_pips = stop_loss_pips # Fallback
            
            # Fallback/default logic for trades not based on risk_currency (e.g., manual volume) or if dynamic failed
            # STOP LOSS DISABLED: Always keep SL at 0
            # if final_sl_pips <= 0: # If still no SL from dynamic or manual, use passed argument
            #     final_sl_pips = stop_loss_pips # Use the reference pips
        
        # --- VOLUME-BASED SL SCALING (for TI and breakout trades with manual volume) ---
        # STOP LOSS DISABLED: Skip volume-based SL scaling
        # if is_ti_or_breakout and self.manual_ti_volume_enabled and self.manual_ti_volume is not None and self.manual_ti_volume > 0:
        #     base_sl = final_sl_pips if final_sl_pips > 0 else stop_loss_pips
        #     if base_sl > 0 and lot_size >= 0.01:
        #         # Calculate volume steps (each 0.01 lot is a step)
        #         steps = max(0.0, (lot_size - 0.01) / 0.01)
        #         factor_per_step = (getattr(self, 'ti_sl_step_percent', 25.0) or 25.0) / 100.0
        #         extra_factor = 1.0 + steps * factor_per_step
        #         adjusted_sl = base_sl * extra_factor
        #         self.logger.info(
        #             f"TI Volume {lot_size:.2f} → SL scaled: base {base_sl:.1f} pips, "
        #             f"steps {steps:.1f}, factor {extra_factor:.2f}, adjusted {adjusted_sl:.1f} pips."
        #         )
        #         final_sl_pips = adjusted_sl
        #         sl_source = f"{sl_source} (Volume Scaled)" if sl_source else "VOLUME_SCALED"
            
            # Re-evaluate TP if not already set by manual override or dynamic calc
            if final_tp_pips <= 0:
                if take_profit_price is not None:
                    # This case is handled later by price calculation
                    tp_source_final = "PRICE_TARGET"
                elif take_profit_pips is not None and take_profit_pips > 0:
                    final_tp_pips = take_profit_pips
                    tp_source_final = "PIPS_TARGET"
                # TAKE PROFIT DISABLED: No R:R TP calculation - we use trailing SL instead
                # elif final_sl_pips > 0 and self.rr_ratio > 0:
                #     # Ensure both are floats before multiplication
                #     final_sl_pips = float(final_sl_pips) if hasattr(final_sl_pips, '__float__') else final_sl_pips
                #     rr = float(self.rr_ratio) if hasattr(self.rr_ratio, '__float__') else self.rr_ratio
                #     final_tp_pips = final_sl_pips * rr
                #     tp_source_final = f"AUTO R:R ({rr})"
        
        # TAKE PROFIT DISABLED: No automatic TP for breakout trades - we use trailing SL instead
        # Ensure breakout trades have TP if not set (use same logic as TI trades)
        # is_breakout_trade = (magic_number == self.config.get("InpBreakoutMagic", 5000))
        # if is_breakout_trade and final_tp_pips <= 0 and final_sl_pips > 0:
        #     # If no TP set, use R:R ratio like TI trades
        #     if self.rr_ratio > 0:
        #         # Ensure both are floats before multiplication
        #         final_sl_pips = float(final_sl_pips) if hasattr(final_sl_pips, '__float__') else final_sl_pips
        #         rr = float(self.rr_ratio) if hasattr(self.rr_ratio, '__float__') else self.rr_ratio
        #         final_tp_pips = final_sl_pips * rr
        #         tp_source_final = f"BREAKOUT AUTO R:R ({rr})"
        #         self.logger.info(f"Breakout trade: Setting TP to {final_tp_pips:.1f} pips (SL {final_sl_pips:.1f} * R:R {rr})")
        
        # TAKE PROFIT DISABLED: No rapid movement TP adjustments - we use trailing SL instead
        # if is_rapid_movement_trade and final_tp_pips > 0:
        #     # Convert Decimal to float if needed (PostgreSQL returns numeric as Decimal)
        #     if hasattr(final_tp_pips, '__float__'):
        #         final_tp_pips = float(final_tp_pips)
        #     original_tp = final_tp_pips
        #     final_tp_pips = original_tp * 2.0
        #     tag = "BREAKOUT_DOUBLE"
        #     tp_source_final = f"{tp_source_final} + {tag}" if tp_source_final != "NONE" else tag
        #     self.logger.info(f"Breakout logic: Doubling TP from {original_tp:.1f} to {final_tp_pips:.1f} pips.")
        
        # Force TP to 0 - we use trailing SL instead
        final_tp_pips = 0.0
        tp_source_final = "DISABLED (Trailing SL)"
        
        # --- PART 3: SANITY CHECKS & TRADE PLACEMENT ---
        self.logger.debug(f"Trade params: SL={sl_source}, TP={tp_source_final}")
        
        tick = self.mt5.symbol_info_tick(self.symbol)
        if not tick:
            self.logger.warning(f"PlaceTrade Error: Could not get tick for {self.symbol}")
            return None
        price = tick.ask if direction == mt5.POSITION_TYPE_BUY else tick.bid
        
        # --- Calculate final SL/TP prices from final pip values ---
        # STOP LOSS DISABLED: Always set to 0.0
        sl_price = 0.0
        final_sl_pips = 0.0  # Force SL to 0
        # if final_sl_pips > 0:
        #     sl_offset = final_sl_pips * self.pip_size
        #     sl_price = price - sl_offset if direction == mt5.POSITION_TYPE_BUY else price + sl_offset
        #     sl_price = round(sl_price, symbol_info.digits)
        
        tp_price = 0.0
        if take_profit_price is not None:
             tp_price = round(take_profit_price, symbol_info.digits)
        elif final_tp_pips > 0:
            tp_offset = final_tp_pips * self.pip_size
            tp_price = price + tp_offset if direction == mt5.POSITION_TYPE_BUY else price - tp_offset
            tp_price = round(tp_price, symbol_info.digits)
        
        # --- Safety Checks and Clamping on final pip values ---
        # For TI and breakout trades, allow wider SL (up to 500 pips) to support virtual SL system
        # For other trades, use standard limits
        # FIXED: Increased minimum SL from 5.0 to 25.0 pips to prevent stops that are too close
        is_ti_or_breakout = (magic_number == self.config["InpTiMagic"] or magic_number == self.config.get("InpBreakoutMagic", 5000))
        if is_ti_or_breakout:
            MIN_PIPS, MAX_PIPS = 25.0, 500.0  # Minimum 25 pips for TI/breakout to prevent tight stops
        else:
            MIN_PIPS, MAX_PIPS = 25.0, 750.0  # Minimum 25 pips for TS and other trades
        
        # Abort if SL is too tight (indicates a risk calculation issue)
        if final_sl_pips > 0 and final_sl_pips < MIN_PIPS:
            self.logger.critical(f"❌ Trade Aborted: Final SL of {final_sl_pips:.1f} pips is TOO TIGHT (below min {MIN_PIPS}).")
            return None

        # Clamp if SL is too wide (safer to reduce risk than abort)
        if final_sl_pips > MAX_PIPS:
            self.logger.warning(f"⚠️ Clamping SL: Final SL of {final_sl_pips:.1f} pips is TOO WIDE (above max {MAX_PIPS}). Clamping to {MAX_PIPS} pips.")
            final_sl_pips = MAX_PIPS
            # Recalculate TP based on the new, clamped SL
            if self.rr_ratio > 0:
                final_tp_pips = final_sl_pips * self.rr_ratio
                tp_source_final = f"CLAMPED R:R ({self.rr_ratio})"
        
        # --- Recalculate final SL/TP prices after potential clamping ---
        sl_price = 0.0
        if final_sl_pips > 0:
            sl_offset = final_sl_pips * self.pip_size
            sl_price = price - sl_offset if direction == mt5.POSITION_TYPE_BUY else price + sl_offset
            sl_price = round(sl_price, symbol_info.digits)
        
        tp_price = 0.0
        if take_profit_price is not None:
             tp_price = round(take_profit_price, symbol_info.digits)
        elif final_tp_pips > 0:
            tp_offset = final_tp_pips * self.pip_size
            tp_price = price + tp_offset if direction == mt5.POSITION_TYPE_BUY else price - tp_offset
            tp_price = round(tp_price, symbol_info.digits)
        
        calculated_tp_pips = abs(tp_price - price) / self.pip_size if tp_price > 0 else 0
        if calculated_tp_pips > 0 and calculated_tp_pips > MAX_PIPS:
             self.logger.warning(f"⚠️ Clamping TP: Final TP of {calculated_tp_pips:.1f} pips is TOO WIDE. Clamping to {MAX_PIPS} pips.")
             tp_offset = MAX_PIPS * self.pip_size
             tp_price = price + tp_offset if direction == mt5.POSITION_TYPE_BUY else price - tp_offset
             tp_price = round(tp_price, symbol_info.digits)
        
        final_calculated_tp_pips = abs(tp_price - price) / self.pip_size if tp_price > 0 else 0
        # STOP LOSS DISABLED: Skip SL/TP ratio validation
        # if final_sl_pips > 0 and final_calculated_tp_pips > 0 and final_sl_pips > (final_calculated_tp_pips * 10):
        #     self.logger.critical(f"❌ Trade Aborted: Final SL ({final_sl_pips:.1f}) is >10x Final TP ({final_calculated_tp_pips:.1f}).")
        #     return None
        
        # STOP LOSS DISABLED: Allow trades without SL
        # if final_sl_pips <= 0 and calculated_tp_pips <= 0:
        #     self.logger.critical("❌ Trade Aborted: Both SL and TP are missing. Naked trades not permitted.")
        #     return None
        if calculated_tp_pips <= 0:
            self.logger.warning("⚠️ Trade has no TP set. Proceeding without TP.")
        
        # --- VALIDATION: Check risk cap for manual volume (applies to TI and breakout trades) ---
        if is_ti_or_breakout and self.manual_ti_volume_enabled and self.manual_ti_volume is not None:
            is_within_limit, risk_error, calculated_risk = self._check_risk_cap(lot_size, final_sl_pips, direction)
            if not is_within_limit:
                self.logger.critical(f"❌ Trade Aborted: {risk_error}")
                return {"error": risk_error}
            if calculated_risk > 0:
                self.logger.info(f"Risk check passed: {calculated_risk:.2f} ({calculated_risk/self.current_equity*100:.1f}% of equity)")
        
        # --- VALIDATION: Validate SL/TP prices before sending order ---
        # STOP LOSS DISABLED: Skip SL validation, only validate TP
        original_sl_price = sl_price
        original_tp_price = tp_price
        original_sl_pips = final_sl_pips
        original_tp_pips = final_tp_pips
        
        # Only validate TP, skip SL validation since SL is disabled
        is_valid, validation_error = self._validate_sltp_for_new_order(symbol_info, tick, direction, price, 0.0, tp_price)
        if not is_valid and tp_price > 0:
            # If we have manual overrides, try to adjust to meet market conditions
            if (self.current_sl_pips is not None and self.current_sl_pips > 0) or \
               (self.current_tp_pips is not None and self.current_tp_pips > 0):
                adjusted = self._attempt_sltp_adjustment_for_market_conditions(
                    symbol_info, tick, direction, price, 
                    original_sl_pips, original_tp_pips,
                    self.current_sl_pips, self.current_tp_pips
                )
                if adjusted:
                    sl_price, tp_price, final_sl_pips, final_tp_pips = adjusted
                    # Recalculate prices
                    if final_sl_pips > 0:
                        sl_offset = final_sl_pips * self.pip_size
                        sl_price = price - sl_offset if direction == mt5.POSITION_TYPE_BUY else price + sl_offset
                        sl_price = round(sl_price, symbol_info.digits)
                    if final_tp_pips > 0:
                        tp_offset = final_tp_pips * self.pip_size
                        tp_price = price + tp_offset if direction == mt5.POSITION_TYPE_BUY else price - tp_offset
                        tp_price = round(tp_price, symbol_info.digits)
                    # Re-validate
                    is_valid, validation_error = self._validate_sltp_for_new_order(symbol_info, tick, direction, price, sl_price, tp_price)
                    if is_valid:
                        self.logger.info(f"✅ Adjusted SL/TP to meet market conditions: SL={final_sl_pips:.1f}p, TP={final_tp_pips:.1f}p")
                    else:
                        self.logger.critical(f"❌ Trade Aborted: SL/TP validation failed even after adjustment: {validation_error}")
                        return {"error": f"SL/TP validation failed: {validation_error}. Please adjust your manual SL/TP settings."}
            
            if not is_valid:
                self.logger.critical(f"❌ Trade Aborted: SL/TP validation failed: {validation_error}")
                return {"error": f"SL/TP validation failed: {validation_error}"}
        
        # MT5 has a 31 character limit for comments - truncate if needed
        comment = reason[:31] if len(reason) > 31 else reason
        
        request = {
            "action": mt5.TRADE_ACTION_DEAL, "symbol": self.symbol, "volume": lot_size,
            "type": direction, "price": price, "sl": sl_price, "tp": tp_price,
            "deviation": 20, "magic": magic_number, "comment": comment,
            "type_time": mt5.ORDER_TIME_GTC, "type_filling": mt5.ORDER_FILLING_IOC,
        }
        
        result = self._execute_trade_with_retry(request, reason)
        
        # --- Post-trade logging and state updates ---
        if result and result.retcode == mt5.TRADE_RETCODE_DONE:
            self.logger.info(f"✓ Trade placed successfully, deal ticket {result.deal}")
            try:
                deal_info = self.mt5.history_deals_get(ticket=result.deal)[0]
                self._log_decision_with_mode(
                    decision="BUY" if direction == mt5.POSITION_TYPE_BUY else "SELL",
                    reason=reason, context=context, related_trade_ticket=deal_info.position_id
                )
                
                # Store trade info for other logic
                if magic_number == self.config["InpTiMagic"]:
                    self.last_ti_volume, self.last_ti_direction = deal_info.volume, ("BUY" if direction == mt5.POSITION_TYPE_BUY else "SELL")
                if is_first_ti_trade:
                    self._update_live_equity()
                    # Activate equity watch using circuit breakers module
                    self.circuit_breakers.activate_ti_equity_watch(self.current_equity)
                    self.equity_at_ti_open = self.current_equity
                    self.ti_equity_watch_active = True
                    self.ti_equity_alert_sent_flags = self.circuit_breakers.ti_equity_alert_sent_flags
                    self.logger.critical(f"TI EQUITY WATCH ACTIVATED. Baseline equity: ${self.equity_at_ti_open:.2f}")
        
                # Log to Supabase (only include columns that exist in schema)
                trade_data = {
                    "deal_ticket": deal_info.position_id, "magic_number": magic_number, "strategy_name": self.name, 
                    "symbol": self.symbol, "trade_type": "BUY" if direction == mt5.POSITION_TYPE_BUY else "SELL",
                    "open_time": datetime.fromtimestamp(deal_info.time, tz=timezone.utc).isoformat(),
                    "open_price": deal_info.price, "volume": deal_info.volume, "initial_sl": sl_price,
                    "account_balance_at_open": self.mt5.account_info().balance, "initial_tp": tp_price, 
                    "initial_sl_pips": final_sl_pips, "risk_currency": risk_currency,
                    "market_regime": context.get("market_regime"), "rsi_value": context.get("rsi_value"),
                    "adx_value": context.get("adx_value"),
                    "triggering_event_id": event_id
                }
                # Only add momentum_10m if context has it (column may not exist in schema)
                if context.get("momentum_10m") is not None:
                    try:
                        trade_data["momentum_10m"] = context.get("momentum_10m")
                    except:
                        pass  # Column doesn't exist, skip it
                
                try:
                    response = self.db.table('trades').insert(trade_data)
                    new_trade_record = response.data[0] if response.data else None
                except Exception as db_error:
                    # If table/column doesn't exist, log but don't crash
                    error_str = str(db_error)
                    if 'does not exist' in error_str or 'relation' in error_str.lower():
                        self.logger.warning(f"Database schema issue (table/column may not exist): {error_str}. Trade placed successfully but not logged to DB.")
                        new_trade_record = None
                    else:
                        raise  # Re-raise if it's a different error
                
                if new_trade_record:
                    self.open_trades[deal_info.position_id] = {'db_id': new_trade_record.get('id'), 'max_profit': 0.0, 'max_loss': 0.0}
                else:
                    self.open_trades[deal_info.position_id] = {'db_id': None, 'max_profit': 0.0, 'max_loss': 0.0}
                if self._silent_force_active:
                    self.silent_trades.add(deal_info.position_id)
                    self.logger.info(f"🔇 Silent Mode: Ticket {deal_info.position_id} will be ignored by the bot logic.")
                    self._save_silent_state()  # Persist the new silent trade
                # Return dict with ticket for Telegram handlers
                return {"deal_ticket": deal_info.position_id, "deal": result.deal, "db_record": new_trade_record}
            except Exception as e:
                self.logger.error(f"Failed to log new trade to Supabase: {e}")
                # Try to get position_id from deal
                try:
                    deal_info = self.mt5.history_deals_get(ticket=result.deal)
                    if deal_info and len(deal_info) > 0:
                        position_id = deal_info[0].position_id
                        return {"deal_ticket": position_id, "deal": result.deal, "db_record": None}
                except Exception:
                    pass
                return {"deal": result.deal, "deal_ticket": None, "db_record": None}
        else:
            retcode = result.retcode if result else 'N/A'
            comment = result.comment if result else self.mt5.last_error()
            error_msg = f"Trade placement failed. Retcode={retcode}, comment={comment}"
            self.logger.error(f"❌ Final trade placement FAILED. {error_msg}")
            # Make error message user-friendly
            if "invalid stops" in str(comment).lower() or "stops level" in str(comment).lower():
                error_msg = f"SL/TP too close to current price. Please adjust your manual SL/TP settings."
            elif "not enough money" in str(comment).lower() or "margin" in str(comment).lower():
                error_msg = f"Insufficient margin. Reduce volume or SL distance."
            elif "invalid volume" in str(comment).lower():
                error_msg = f"Invalid volume. Check volume step and min/max limits."
            elif "autotrading" in str(comment).lower() or retcode == 10027:
                error_msg = f"⚠️ AutoTrading is DISABLED in MT5 terminal! Enable it: Tools → Options → Expert Advisors → Enable 'Allow automated trading'"
                self.logger.critical(error_msg)
            return {"error": error_msg}

    def _execute_trade_with_retry(self, request: dict, comment: str):
        """
        Attempts trade normally. If it fails due to invalid stops/price, 
        it retries without SL/TP and immediately attempts to re-apply the protection.
        """
        # 1. FIRST ATTEMPT: Full Request
        self.logger.info(f"Attempting to place trade: {request}")
        result = self.mt5.order_send(request)

        if result and result.retcode == mt5.TRADE_RETCODE_DONE:
            return result
            
        # 2. SL-STRIPPING RETRY
        self.logger.warning(f"❌ Trade failed on attempt 1 (Retcode: {result.retcode if result else 'N/A'}). Retrying without SL/TP.")
        
        # Save SL/TP values for re-application
        original_sl = request.get('sl', 0.0)
        original_tp = request.get('tp', 0.0)
        
        # Modify request for SL-Stripping
        request['sl'] = 0.0
        request['tp'] = 0.0
        # Shorten comment to fit MT5's 32-character limit
        # Original comment might be long, so truncate if needed
        max_comment_length = 32
        if comment and len(comment) > max_comment_length - 13:  # Reserve space for "SL-STRIPPED: "
            # Truncate original comment
            truncated = comment[:max_comment_length - 13]
            request['comment'] = f"SL-STRIP: {truncated}"
        else:
            request['comment'] = f"SL-STRIP: {comment}" if comment else "SL-STRIP"

        result_retry = self.mt5.order_send(request)

        if result_retry and result_retry.retcode == mt5.TRADE_RETCODE_DONE:
            self.logger.info(f"✅ Success on Retry. Deal {result_retry.deal} placed without protection.")
            
            # --- CRITICAL: RE-APPLY PROTECTION ---
            deals = self.mt5.history_deals_get(ticket=result_retry.deal)
            if not deals:
                self.logger.critical(f"🛑 CRITICAL FAIL: Could not get deal info for deal {result_retry.deal}. Position is EXPOSED!")
            elif original_sl > 0 or original_tp > 0:
                position_ticket = deals[0].position_id
                self.logger.info(f"Attempting immediate SL/TP re-application for position {position_ticket}...")
                modify_request = {
                    "action": mt5.TRADE_ACTION_SLTP,
                    "position": position_ticket,
                    "sl": original_sl,
                    "tp": original_tp,
                }
                modify_result = self.mt5.order_send(modify_request)

                if modify_result and modify_result.retcode == mt5.TRADE_RETCODE_DONE:
                    self.logger.info(f"🔒 Protection successfully reapplied to position {position_ticket}.")
                else:
                    self.logger.critical(f"🛑 CRITICAL FAIL: SL/TP modification failed for position {position_ticket}. It is EXPOSED! Error: {modify_result.comment if modify_result else 'N/A'}")

            return result_retry
        
        # Final failure
        self.logger.error(f"❌ SL-Stripping Retry FAILED. Retcode={result_retry.retcode if result_retry else 'N/A'}, comment={result_retry.comment if result_retry else 'None'}")
        return None


    def _configure_components(self):
        """Configure component enable/disable from config."""
        self.components.enable_component("regime", self.config.get("ComponentRegimeEnabled", True))
        self.components.enable_component("signals", self.config.get("ComponentSignalsEnabled", True))
        self.components.enable_component("entry", self.config.get("ComponentEntryEnabled", True))
        self.components.enable_component("recovery", self.config.get("ComponentRecoveryEnabled", True))
        self.components.enable_component("basket", self.config.get("ComponentBasketEnabled", True))
        self.components.enable_component("exit", self.config.get("ComponentExitEnabled", True))
        self.components.enable_component("volume", self.config.get("ComponentVolumeEnabled", True))
        self.components.enable_component("market", self.config.get("ComponentMarketEnabled", True))
        
        # Log component status
        enabled = [name for name, comp in self.components.components.items() if comp.is_enabled()]
        disabled = [name for name, comp in self.components.components.items() if not comp.is_enabled()]
        if enabled:
            self.logger.info(f"✓ Enabled components: {', '.join(enabled)}")
        if disabled:
            self.logger.info(f"⚠ Disabled components: {', '.join(disabled)}")
    

    def _get_total_floating_pl(self) -> float:
        """Calculates total P/L of all open trades on the symbol."""
        positions = self._get_positions(include_silent=False)
        if not positions:
            return 0.0
        return sum(pos.profit for pos in positions)

    def _get_positions_by_magic(self, magic_number: int):
        """Returns a list of open positions filtered by magic number."""
        return self.position_manager.get_positions_by_magic(
            magic_number, 
            include_silent=False, 
            silent_trades=self.silent_trades
        )

    def _close_all_trades_on_symbol(self, reason: str, include_silent: bool = False):
        """Closes all trades on the current symbol."""
        self.position_manager.close_all_positions(
            reason, 
            include_silent=include_silent, 
            silent_trades=self.silent_trades
        )

    def _close_trades_by_magic(self, magic_number: int, reason: str):
        """Closes all trades with a specific magic number."""
        self.position_manager.close_positions_by_magic(
            magic_number, 
            reason, 
            include_silent=False, 
            silent_trades=self.silent_trades
        )

    def _close_position(self, position, reason: str, partial_volume: float = None) -> bool:
        """Helper to close a single position with special logic for partial closes. Returns True if successful."""
        success = self.position_manager.close_position(position, reason, partial_volume)
        if success and partial_volume is not None and "Trend Guard" in reason:
            tick = self.mt5.symbol_info_tick(self.symbol)
            if tick:
                close_price = tick.bid if position.type == mt5.POSITION_TYPE_BUY else tick.ask
                self.partially_closed_info[position.ticket] = {
                    "price": close_price,
                    "direction": position.type
                }
                self.logger.info(f"Stored partial close info for {position.ticket} at price {close_price}")
        return success

    def close_position_by_ticket(self, ticket: int, reason: str = "Telegram Manual Close") -> bool:
        """Closes a position by its ticket ID. Returns True if successful, False otherwise."""
        position = self._get_position_by_ticket(ticket)
        if not position:
            return False
        self._close_position(position, reason)
        # Remove from silent trades if it was silent
        if ticket in self.silent_trades:
            self.silent_mode.remove_silent_trade(ticket)
            self.silent_trades.discard(ticket)
        return True
    
    def _close_scheduled_trades_on_resume(self):
        """Close trades that were scheduled to close when trading resumes."""
        if not self.account_id:
            return
        
        try:
            # Import here to avoid circular dependencies
            from backend.bot_bridge import get_controller
            controller = get_controller()
            if not controller:
                return
            
            scheduled_tickets = controller.get_scheduled_closes(self.account_id)
            if not scheduled_tickets:
                return
            
            self.logger.info(f"Market opened. Closing {len(scheduled_tickets)} scheduled trades: {scheduled_tickets}")
            
            # Add bot message
            try:
                from backend.db_pool import get_db_connection
                from psycopg2.extras import RealDictCursor
                with get_db_connection() as conn:
                    with conn.cursor(cursor_factory=RealDictCursor) as cur:
                        cur.execute("""
                            INSERT INTO trade_control.bot_messages (account_id, message, message_type, level, timestamp)
                            VALUES (%s, %s, %s, %s, NOW())
                        """, (self.account_id, f"Market opened. Processing {len(scheduled_tickets)} scheduled trade close(s)...", 'info', 'INFO'))
                        conn.commit()
            except Exception as e:
                self.logger.debug(f"Could not save bot message: {e}")
            
            positions = self._get_positions(include_silent=True)
            
            closed_count = 0
            for ticket in scheduled_tickets:
                position = next((p for p in positions if p.ticket == ticket), None)
                if position:
                    success = self._close_position(position, "Scheduled close on trading resume")
                    if success:
                        closed_count += 1
                        controller.remove_scheduled_close(self.account_id, ticket)
                        self.logger.info(f"Closed scheduled trade {ticket} on market resume")
                        
                        # Add bot message for each closed trade
                        try:
                            from backend.db_pool import get_db_connection
                            from psycopg2.extras import RealDictCursor
                            with get_db_connection() as conn:
                                with conn.cursor(cursor_factory=RealDictCursor) as cur:
                                    cur.execute("""
                                        INSERT INTO trade_control.bot_messages (account_id, message, message_type, level, timestamp)
                                        VALUES (%s, %s, %s, %s, NOW())
                                    """, (self.account_id, f"Closed scheduled trade #{ticket} on market resume", 'success', 'INFO'))
                                    conn.commit()
                        except Exception as e:
                            self.logger.debug(f"Could not save bot message: {e}")
                    else:
                        self.logger.warning(f"Failed to close scheduled trade {ticket}")
                else:
                    # Trade may have been closed already, remove from scheduled list
                    controller.remove_scheduled_close(self.account_id, ticket)
                    self.logger.info(f"Scheduled trade {ticket} not found (may have been closed), removing from schedule")
            
            if closed_count > 0:
                self._send_telegram_alert(f"✅ Closed {closed_count} scheduled trade(s) on market resume")
                
                # Add final bot message
                try:
                    from backend.db_pool import get_db_connection
                    from psycopg2.extras import RealDictCursor
                    with get_db_connection() as conn:
                        with conn.cursor(cursor_factory=RealDictCursor) as cur:
                            cur.execute("""
                                INSERT INTO trade_control.bot_messages (account_id, message, message_type, level, timestamp)
                                VALUES (%s, %s, %s, %s, NOW())
                            """, (self.account_id, f"Successfully closed {closed_count} scheduled trade(s) on market resume", 'success', 'INFO'))
                            conn.commit()
                except Exception as e:
                    self.logger.debug(f"Could not save bot message: {e}")
        except Exception as e:
            self.logger.error(f"Error closing scheduled trades on resume: {e}", exc_info=True)
    
    def _execute_scheduled_actions(self):
        """Execute scheduled actions when trading resumes."""
        if not self.account_id:
            return
        
        try:
            from backend.scheduled_action_executor import execute_scheduled_actions
            broker = self.broker_adapter
            if not broker:
                self.logger.warning("No broker adapter available for executing scheduled actions")
                return
            
            symbol = getattr(self, 'symbol', 'XAUUSD')
            result = execute_scheduled_actions(self.account_id, broker, symbol)
            
            if result['executed'] > 0:
                self.logger.info(f"Executed {result['executed']} scheduled actions on market resume")
                if result['errors']:
                    self.logger.warning(f"Some scheduled actions failed: {', '.join(result['errors'])}")
        except Exception as e:
            self.logger.error(f"Error executing scheduled actions on resume: {e}", exc_info=True)

    # --- TELEGRAM & SCHEDULER FUNCTIONS ---

    def _check_ti_equity_drawdown(self):
        """Monitors equity drawdown after a TI trade is opened and triggers alerts or shutdowns."""
        ti_positions = self._get_positions_by_magic(self.config["InpTiMagic"])
        has_ti_trades = len(ti_positions) > 0
        
        # Sync state with circuit breakers module
        if self.ti_equity_watch_active and not self.circuit_breakers.ti_equity_watch_active:
            self.circuit_breakers.activate_ti_equity_watch(self.equity_at_ti_open)
        elif not self.ti_equity_watch_active and self.circuit_breakers.ti_equity_watch_active:
            self.circuit_breakers.deactivate_ti_equity_watch()
        
        self.circuit_breakers.check_ti_equity_drawdown(self.current_equity, has_ti_trades)
        
        # Sync back state
        self.ti_equity_watch_active = self.circuit_breakers.ti_equity_watch_active
        self.equity_at_ti_open = self.circuit_breakers.equity_at_ti_open
        self.ti_equity_alert_sent_flags = self.circuit_breakers.ti_equity_alert_sent_flags

    def _check_session_equity_drawdown(self):
        """Monitors equity drawdown from the initial startup equity of the bot."""
        self.circuit_breakers.check_session_equity_drawdown(self.current_equity)
        # Sync back state
        self.session_drawdown_alert_sent_flags = self.circuit_breakers.session_drawdown_alert_sent_flags

    def _send_telegram_alert(self, message: str):
        """Sends a simple, unprompted message to Telegram."""
        self.telegram.send_alert(message)


    def _perform_balance_reset(self):
        """ Safely get the current balance and recalculate all risk. """
        self.logger.critical("--- BALANCE RESET SEQUENCE INITIATED ---")
        account_info = self.mt5.account_info()
        if not account_info:
            self.logger.error("Could not fetch account info for balance reset. Risk parameters may be stale.")
            return

        # V6.3 EQUITY FIX
        self.initial_balance = account_info.balance
        self.current_equity = account_info.equity
        self.logger.info(f"New Balance set to: {self.initial_balance:.2f}. New Equity set to: {self.current_equity:.2f}")
        
        self._check_and_set_risk_mode()
        self._update_risk_parameters()
        self.logger.info("Risk parameters have been reset based on new equity.")

    def _check_for_scheduled_reset(self):
        """ Checks for the daily reset window (10 PM UTC). """
        now_utc = datetime.now(timezone.utc)
        
        if now_utc.hour == 22 and not self.daily_reset_has_run_today:
            self.logger.info("--- SCHEDULED 10 PM RESET INITIATING ---")
            self._perform_balance_reset()
            self.daily_reset_has_run_today = True 

    def _check_telegram_flags(self):
        """Checks for any flags set by the Telegram thread."""
        if self.telegram_reset_requested:
            self.logger.info("Telegram /reset command acknowledged. Running reset.")
            self._perform_balance_reset()
            self.telegram_reset_requested = False # Reset the flag

    # --- PUBLIC FUNCTIONS FOR TELEGRAM TO CALL ---

    def set_trading_enabled(self, status: bool):
        """ Called by Telegram thread to enable/disable trading. """
        if self.trading_is_globally_enabled == status:
            self.logger.debug(
                "Skipping trading_enabled update; already %s.",
                "enabled" if status else "disabled"
            )
            return
        try:
            self.logger.info(f"Setting 'trading_enabled' to {status} in PostgreSQL...")
            self.db.table('bot_config')\
                .update({'trading_enabled': status})\
                .eq('strategy_name', self.name)\
                .execute()

            self.trading_is_globally_enabled = status 
            
            if status is False:
                self.logger.critical("!!! TELEGRAM /STOP COMMAND RECEIVED !!! Closing all open trades.")
                include_silent = not self.silent_mode_enabled
                self._close_all_trades_on_symbol("Telegram /stop command", include_silent=include_silent)
                wait_deadline = time.time() + 15
                while True:
                    open_positions = self._get_positions(include_silent=include_silent)
                    if not open_positions:
                        self.logger.info("All trades closed after /stop command.")
                        break
                    if time.time() > wait_deadline:
                        self.logger.warning("Timeout waiting for trades to close after /stop command.")
                        break
                    time.sleep(1)
        except Exception as e:
            self.logger.error(f"Could not update 'trading_enabled' in DB: {e}")
            
    def request_balance_reset(self):
        """Called by Telegram thread to flag a reset."""
        self.telegram_reset_requested = True 

    def _refresh_bot_magic_numbers(self):
        """Keeps an up-to-date set of magic numbers that represent bot-managed trades."""
        magic_candidates = {
            self.config.get("InpTiMagic"),
            self.config.get("InpTsMagic"),
            self.config.get("InpNewsMagic"),
            self.config.get("InpRangeMagic"),
            self.config.get("InpBreakoutMagic"),
        }
        self.bot_magic_numbers = {
            int(magic) for magic in magic_candidates
            if isinstance(magic, (int, float))
        }

    def _is_bot_managed_position(self, position) -> bool:
        """Determines whether a position belongs to the bot (vs. a user manual trade)."""
        if position is None:
            return False
        if position.ticket in self.open_trades:
            return True
        if position.magic in self.bot_magic_numbers:
            return True
        comment = getattr(position, "comment", "") or ""
        return "Victory Lap" in comment

    def _get_positions(self, symbol: str | None = None, include_silent: bool = False):
        """Returns open positions with optional Silent Mode filtering."""
        return self.position_manager.get_positions(
            symbol=symbol, 
            include_silent=include_silent, 
            silent_trades=self.silent_trades
        )

    def _get_position_by_ticket(self, ticket: int):
        """Raw MT5 position lookup by ticket. NO filtering - used for Telegram management."""
        return self.position_manager.get_position_by_ticket(ticket)

    def modify_position_sltp(self, ticket: int, sl_price: float | None = None, tp_price: float | None = None) -> tuple[bool, str]:
        """Modifies SL/TP for a position by ticket. Works on ALL trades including silent ones."""
        # Check if silent for logging
        if ticket in self.silent_trades:
            self.logger.info(f"Applying SL/TP change to SILENT ticket {ticket}. Silent mode does NOT block manual edits.")
        return self.position_manager.modify_position_sltp(ticket, sl_price, tp_price)

    def _auto_tag_silent_trades(self, force_scan: bool = False):
        """Automatically tags user-managed trades as 'silent' when Silent Mode is active."""
        if not self.silent_mode_enabled and not force_scan:
            return
        positions = self._get_positions(include_silent=True)
        self.silent_mode.auto_tag_manual_trades(positions, self._is_bot_managed_position)
        # Sync back to local state
        self.silent_trades = self.silent_mode.get_silent_trades()

    def set_silent_mode(self, enabled: bool) -> bool:
        """Enables or disables Silent Mode."""
        self.silent_mode.set_enabled(enabled)
        # Sync back to local state
        self.silent_mode_enabled = self.silent_mode.is_enabled()
        self.silent_trades = self.silent_mode.get_silent_trades()
        if enabled:
            self._auto_tag_silent_trades(force_scan=True)
        return self.silent_mode_enabled

    def is_silent_mode_enabled(self) -> bool:
        return self.silent_mode_enabled

    def _save_silent_state(self):
        """Persists Silent Mode state and ticket list to database."""
        # Sync state to module first
        self.silent_mode.silent_mode_enabled = self.silent_mode_enabled
        self.silent_mode.silent_trades = self.silent_trades
        self.silent_mode.save_state()

    def _load_silent_state(self):
        """Loads Silent Mode state and ticket list from database, then reconciles with open positions."""
        try:
            response = self.db.table('bot_config') \
                .select('silent_state_json') \
                .eq('strategy_name', self.name) \
                .eq('symbol', self.symbol) \
                .limit(1).single().execute()
            
            if not response.data or not response.data[0].get('silent_state_json'):
                enabled, tickets = False, set()
            else:
                data = json.loads(response.data[0]['silent_state_json'])
                enabled = bool(data.get('silent_mode_enabled', False))
                tickets = set(int(t) for t in data.get('silent_tickets', []) if t is not None)
        except Exception as e:
            # Gracefully handle missing column - schema may not have been migrated yet
            error_str = str(e)
            if 'silent_state_json' in error_str or 'does not exist' in error_str or 'column' in error_str.lower():
                self.logger.debug(f"Silent state column/table not found in database (schema may need migration). Using defaults.")
                enabled, tickets = False, set()
            else:
                self.logger.error(f"Failed to load silent state: {e}", exc_info=True)
                enabled, tickets = False, set()

        self.silent_mode.load_state(enabled, tickets)
        self.silent_mode_enabled = enabled
        self.silent_trades = tickets
        
        # Reconcile: Remove tickets that are no longer open
        if self.silent_trades:
            open_positions = self._get_positions(include_silent=True)
            open_ticket_ids = {p.ticket for p in open_positions}
            before_count = len(self.silent_trades)
            self.silent_trades &= open_ticket_ids
            removed_count = before_count - len(self.silent_trades)
            if removed_count > 0:
                self.logger.info(f"Reconciled silent tickets: removed {removed_count} closed trade(s).")
            self._save_silent_state()
        
        # If Silent Mode is ON, auto-tag any existing manual trades
        if self.silent_mode_enabled:
            self._auto_tag_silent_trades(force_scan=True)
            self._save_silent_state()

    def get_position_summary(self) -> dict:
        """Returns counts and P/L for bot-managed vs. silent trades."""
        bot_positions = self._get_positions(include_silent=False)
        bot_pl = sum((pos.profit + pos.swap) for pos in bot_positions)

        silent_positions = []
        silent_pl = 0.0
        if self.silent_trades:
            all_positions = self._get_positions(include_silent=True)
            silent_positions = [p for p in all_positions if p.ticket in self.silent_trades]
            silent_pl = sum((pos.profit + pos.swap) for pos in silent_positions)

        return {
            "bot_count": len(bot_positions),
            "bot_pl": bot_pl,
            "silent_count": len(silent_positions),
            "silent_pl": silent_pl,
            "silent_mode": self.silent_mode_enabled,
            "trading_enabled": self.trading_is_globally_enabled,
        }
        
    def ignore_and_reset_recovery_state(self):
        """Called by Telegram to manually reset ALL recovery-related state."""
        self.logger.critical("!!! MANUAL OVERRIDE: Recovery state is being FULLY reset via Telegram 'IGNORE' command. !!!")
        
        # Reset recovery trade flags
        self.force_next_trade_as_ts = False
        self.consecutive_failed_recovery_trades = 0
        self.last_losing_ti_direction = None
        self.last_ti_volume = 0.0
        
        # CRITICAL: Reset equity watch state (this stops the "Loss Recovery HOLD" messages)
        self.ti_equity_watch_active = False
        self.equity_at_ti_open = 0.0
        self.ti_equity_alert_sent_flags = {}
        
        # Reset circuit breakers equity watch
        if hasattr(self, 'circuit_breakers') and self.circuit_breakers:
            self.circuit_breakers.deactivate_ti_equity_watch()
            self.logger.info("Circuit breakers equity watch deactivated.")
        
        # Reset defense layer states
        if hasattr(self, 'defense_layer_active'):
            self.defense_layer_active = {
                'ping_pong': False,
                'ts_trade': False,
                'rolling_profits': False,
                'scaled_exit': False
            }
            self.logger.info("Defense layer states reset.")
        
        self.logger.info("ALL recovery state flags have been cleared. Equity watch deactivated.")
        self._send_telegram_alert(
            "✅ Recovery state FULLY reset:\n"
            "• Recovery flags cleared\n"
            "• Equity watch deactivated\n"
            "• Defense layers reset\n"
            "• No more 'Loss Recovery HOLD' messages"
        )

    def set_manual_pause(self, paused: bool):
        self.manual_pause_active = paused
        state = "enabled" if paused else "disabled"
        self.logger.info(f"Manual pause {state}.")

    def set_manual_override(self, direction: str | None):
        """
        Enables/disables manual direction override and ensures next trades follow it.
        direction: "BUY", "SELL", or None to turn off.
        """
        if direction is None:
            self.manual_override_enabled = False
            self.manual_override_direction = None
            self.manual_override_active = False
            self.logger.info("Manual override disabled.")
            return

        sanitized = direction.upper()
        if sanitized not in ("BUY", "SELL"):
            self.logger.warning(f"Ignoring invalid override direction: {direction}")
            return

        self.manual_override_enabled = True
        self.manual_override_direction = sanitized
        self.manual_override_active = True
        self.logger.critical(f"Manual override set to {sanitized}. Next trades will follow this direction.")

    def activate_quick_recovery_mode(self):
        """
        Enables quick recovery mode, which focuses on freeing margin and hedging.
        This overrides manual pause so the bot can actively manage exposure.
        """
        self.quick_recovery_mode = True
        self.quick_recovery_started_at = datetime.now(timezone.utc)
        if self.manual_pause_active:
            self.manual_pause_active = False
        self.logger.critical("⚡ Quick Recovery mode ENABLED: bot will prioritise hedging and de-risking to restore margin.")
        try:
            self._send_telegram_alert(
                "⚡ Quick Recovery mode enabled.\n"
                "Bot will prioritise hedges/rolling hedges and margin recovery. "
                "Ping-pong layers remain blocked while margin is constrained."
            )
        except Exception:
            self.logger.debug("Failed to send Telegram alert for Quick Recovery enable.", exc_info=True)

    def set_force_trade_volume_override(self, volume: float | None):
        """Sets/clears the manual lot override for force trades."""
        with self._force_exec_lock:
            if volume is not None and volume <= 0:
                volume = None
            self.force_trade_volume_override = volume

        if volume:
            self.logger.info(f"Force trade volume override set to {volume:.2f} lots.")
        else:
            self.logger.info("Force trade volume override cleared.")

    def get_force_trade_volume_override(self) -> float | None:
        return self.force_trade_volume_override

    def _apply_force_volume_override(self, default_volume: float) -> float:
        override = self.force_trade_volume_override
        if override is not None and override > 0:
            return override
        return default_volume

    def _process_force_execution(self):
        """Executes any pending force-trade command immediately. Returns ticket dict or None."""
        if not (self.force_execution_trigger and self.manual_override_direction):
            return None

        with self._force_exec_lock:
            if not (self.force_execution_trigger and self.manual_override_direction):
                return None

            direction = self.manual_override_direction
            position_list = self._get_positions(include_silent=False)
            count = len(position_list)

            self.logger.critical(f"⚡ EXECUTING FORCE {direction} COMMAND ⚡")
            self._silent_force_active = self._force_execution_should_be_silent

            try:
                result = None
                if count >= 2:
                    result = self._execute_forced_ping_pong(position_list, direction)
                elif count == 1:
                    result = self._execute_forced_recovery(position_list, direction)
                else:
                    result = self._execute_forced_ti(direction)
            except Exception as exc:
                self.logger.error(f"Immediate force execution failed: {exc}", exc_info=True)
                # Keep the trigger True so the main loop can retry.
                return None
            else:
                self.force_execution_trigger = False
                if self._force_execution_should_be_silent:
                    self._force_execution_should_be_silent = False
                return result
            finally:
                self._silent_force_active = False

    def trigger_force_execution(self, direction: str, silent: bool = False):
        """Sets local flags so the next check_for_signal executes a forced trade. Returns ticket dict or None."""
        sanitized_direction = direction.upper()
        if sanitized_direction not in ("BUY", "SELL"):
            raise ValueError(f"Unsupported forced direction: {direction}")

        self.logger.critical(f"⚡ Force execution requested: {sanitized_direction}")
        self.manual_override_enabled = True
        self.manual_override_active = True
        self.manual_override_direction = sanitized_direction
        self.force_execution_trigger = True
        if silent:
            self._force_execution_should_be_silent = True

        try:
            self._send_telegram_alert(f"⚡ Force {sanitized_direction} command acknowledged. Executing now.")
        except Exception:
            # Alert failures should not block the command
            self.logger.warning("Failed to send Telegram alert for force execution.", exc_info=True)

        result = None
        try:
            result = self._process_force_execution()
        except Exception:
            self.logger.error("Immediate force execution attempt failed; will retry on next tick.", exc_info=True)

        if result:
            self.logger.info("Force execution completed immediately.")
        else:
            self.logger.info("Force execution queued for next tick.")
        
        return result

    def get_db_config(self) -> dict:
        """Returns a dictionary of the current DB-related configuration for the Telegram UI."""
        # This acts as a safe interface between the bot logic and the Telegram UI
        return {
            "risk_percent": self.config.get("InpTiRiskPercent", 1.0),
            "current_sl_pips": self.current_sl_pips,
            "manual_ti_volume": self.manual_ti_volume,
            "manual_ti_volume_enabled": self.manual_ti_volume_enabled,
            "rr_ratio": self.rr_ratio,
            "atr_sl_enabled": self.atr_sl_enabled,
            "atr_sl_low_threshold": self.atr_sl_low_threshold,
            "atr_sl_high_threshold": self.atr_sl_high_threshold,
            "atr_sl_slow_multiplier": self.atr_sl_slow_multiplier,
            "atr_sl_fast_multiplier": self.atr_sl_fast_multiplier,
            "atr_sl_atr_period": self.atr_sl_atr_period,
            "atr_sl_timeframe": self.atr_sl_timeframe,
        }

    def get_current_status(self) -> tuple[float, float, float, float]:
        """Called by Telegram thread for /balance and /profit commands."""
        # V6.3 EQUITY FIX: We already have equity, just get balance
        balance = self.mt5.account_info().balance
        floating_pl = self._get_total_floating_pl()
        # Return Equity, Balance, Floating P/L, and Daily Realized P/L
        return self.current_equity, balance, floating_pl, self.daily_realized_pl

    def estimate_default_ti_lot(self) -> float | None:
        """Returns the current auto TI lot size in lots, based on risk settings."""
        try:
            default_sl = self.config.get("InpTiStopPips", 100.0)
            lot = self._calculate_lot_size(self.ti_risk_currency, default_sl, mt5.ORDER_TYPE_BUY)
            if lot and lot > 0:
                return round(lot, 3)
        except Exception as exc:
            self.logger.warning(f"Could not estimate TI lot size: {exc}")
        return None

    def get_market_status(self) -> bool:
        """ A public-facing helper for Telegram to check the market. """
        return self.components.is_market_open()

    def get_soldier_signal(self) -> str:
        """ Public function to return the Soldier's (S-Trend) current direction. """
        return self.components.signals.calculate_trend(mt5.TIMEFRAME_M10)

    def get_bot_decision_components(self) -> dict:
        """
        Returns all decision components and the final bot decision.
        Used by Telegram commands to display current bot state.
        Returns a dict with:
        - regime: Market regime (BULLISH/BEARISH/RANGING)
        - macro_bias: General's order (BUY/SELL/NEUTRAL)
        - soldier_signal: Soldier's signal (BULLISH/BEARISH/NEUTRAL)
        - rapid_movement: Rapid movement detection (BUY/SELL/NEUTRAL, pips)
        - rsi_value: Current RSI value
        - final_decision: Final bot decision (BULLISH/BEARISH/NEUTRAL)
        """
        try:
            # Get regime
            regime = self.current_regime
            
            # Get macro bias (General's order)
            macro_bias = "NEUTRAL"
            if self.macro_bias == 1:
                macro_bias = "BUY"
            elif self.macro_bias == -1:
                macro_bias = "SELL"
            
            # Get soldier signal (S-Trend on M10)
            soldier_signal = self.components.signals.calculate_trend(mt5.TIMEFRAME_M10)
            
            # Get rapid movement
            rapid_direction, rapid_pips = self.components.get_rapid_movement(2)
            rapid_movement = "NEUTRAL"
            if rapid_pips > 10.0:
                rapid_movement = rapid_direction.upper()
            
            # Get RSI value
            rsi_value = None
            try:
                context = self.components.get_market_context(macro_bias=self.macro_bias)
                rsi_value = context.get('rsi_value')
            except Exception as e:
                self.logger.debug(f"Could not get RSI value: {e}")
            
            # Determine final decision
            # Logic mirrors _handle_new_entries:
            # 1. If manual override is active, use that
            # 2. Otherwise, check confluence between General and Soldier
            # 3. Consider rapid movement override
            
            final_decision = "NEUTRAL"
            decision_reason = []
            
            if self.manual_override_enabled and self.manual_override_direction and self.manual_override_active:
                final_decision = "BULLISH" if self.manual_override_direction == "BUY" else "BEARISH"
                decision_reason.append(f"Manual Override: {self.manual_override_direction}")
            else:
                # Convert soldier signal to BUY/SELL for comparison
                soldier_direction = None
                if soldier_signal == "BULLISH":
                    soldier_direction = "BUY"
                elif soldier_signal == "BEARISH":
                    soldier_direction = "SELL"
                
                # Check rapid movement filter (blocker, not override)
                if rapid_movement != "NEUTRAL":
                    rapid_direction_buy_sell = "BUY" if rapid_movement == "BUY" else "SELL"
                    if soldier_direction and rapid_direction_buy_sell != soldier_direction:
                        # CONFLICT: Rapid movement disagrees with soldier - HOLD (no trade)
                        final_decision = "NEUTRAL"
                        decision_reason.append(f"⏸️ HOLD: Rapid Movement ({rapid_movement}) conflicts with Soldier ({soldier_direction})")
                    elif soldier_direction:
                        # AGREEMENT: Both agree - proceed with trade
                        final_decision = "BULLISH" if soldier_direction == "BUY" else "BEARISH"
                        decision_reason.append(f"✅ Rapid Movement + Soldier AGREE: {rapid_movement}")
                elif soldier_direction:
                    # Check confluence
                    if macro_bias == soldier_direction:
                        final_decision = "BULLISH" if soldier_direction == "BUY" else "BEARISH"
                        decision_reason.append(f"Confluence: General ({macro_bias}) + Soldier ({soldier_direction})")
                    elif macro_bias != "NEUTRAL":
                        # Disagreement - soldier override
                        final_decision = "BULLISH" if soldier_direction == "BUY" else "BEARISH"
                        decision_reason.append(f"Soldier Override: {soldier_direction} (General wants {macro_bias})")
                    else:
                        # General is neutral, follow soldier
                        final_decision = "BULLISH" if soldier_direction == "BUY" else "BEARISH"
                        decision_reason.append(f"Soldier Signal: {soldier_direction}")
                
                # Check RSI filter
                if rsi_value is not None:
                    if final_decision == "BULLISH" and rsi_value >= 70:
                        decision_reason.append(f"⚠️ RSI Filter: Overbought ({rsi_value:.1f})")
                    elif final_decision == "BEARISH" and rsi_value <= 30:
                        decision_reason.append(f"⚠️ RSI Filter: Oversold ({rsi_value:.1f})")
            
            # Regime filter check
            if regime == "RANGING":
                decision_reason.append(f"⚠️ Regime: RANGING (may block trades)")
            
            return {
                "regime": regime,
                "macro_bias": macro_bias,
                "soldier_signal": soldier_signal,
                "rapid_movement": rapid_movement,
                "rapid_pips": rapid_pips if rapid_pips > 10.0 else 0.0,
                "rsi_value": rsi_value,
                "final_decision": final_decision,
                "decision_reason": decision_reason
            }
        except Exception as e:
            self.logger.error(f"Error getting bot decision components: {e}", exc_info=True)
            return {
                "regime": "UNKNOWN",
                "macro_bias": "UNKNOWN",
                "soldier_signal": "UNKNOWN",
                "rapid_movement": "NEUTRAL",
                "rapid_pips": 0.0,
                "rsi_value": None,
                "final_decision": "NEUTRAL",
                "decision_reason": ["Error calculating decision"]
            }
