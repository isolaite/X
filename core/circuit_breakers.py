"""
Circuit breaker module - handles equity drawdown monitoring and emergency shutdowns.
Separated from logic for reusability.
"""
import logging
from datetime import datetime, timezone
from typing import Dict, Callable


class CircuitBreakers:
    """Manages circuit breakers and equity monitoring."""
    
    def __init__(self, logger: logging.Logger, send_telegram_alert: Callable, 
                 close_all_trades: Callable, set_trading_enabled: Callable):
        self.logger = logger
        self.send_telegram_alert = send_telegram_alert
        self.close_all_trades = close_all_trades
        self.set_trading_enabled = set_trading_enabled
        
        # TI Equity Watch
        self.equity_at_ti_open = 0.0
        self.ti_equity_watch_active = False
        self.ti_equity_alert_sent_flags: Dict[int, bool] = {}
        
        # Session Equity Watch
        self.session_initial_equity = 0.0
        self.session_drawdown_alert_sent_flags: Dict[int, bool] = {70: False, 60: False}
    
    def activate_ti_equity_watch(self, equity: float):
        """Activate equity watch when a TI trade opens."""
        self.equity_at_ti_open = equity
        self.ti_equity_watch_active = True
        self.ti_equity_alert_sent_flags = {25: False, 30: False, 35: False, 40: False}
        self.logger.critical(f"TI EQUITY WATCH ACTIVATED. Baseline equity: ${equity:.2f}")
    
    def deactivate_ti_equity_watch(self):
        """Deactivate equity watch when all TI trades close."""
        self.ti_equity_watch_active = False
        self.equity_at_ti_open = 0.0
        self.logger.critical("TI EQUITY WATCH DEACTIVATED.")
    
    def check_ti_equity_drawdown(self, current_equity: float, has_ti_trades: bool):
        """Check TI equity drawdown and trigger alerts/shutdowns."""
        if not self.ti_equity_watch_active:
            return
        
        if not has_ti_trades:
            self.deactivate_ti_equity_watch()
            return
        
        if self.equity_at_ti_open <= 0:
            return
        
        drawdown = self.equity_at_ti_open - current_equity
        drawdown_percent = (drawdown / self.equity_at_ti_open) * 100 if self.equity_at_ti_open > 0 else 0
        
        thresholds = {
            40: "EMERGENCY SHUTDOWN",
            35: "EMERGENCY SHUTDOWN",
            30: "EMERGENCY SHUTDOWN",
            25: "ALERT"
        }
        
        for percent, action in thresholds.items():
            if drawdown_percent >= percent and not self.ti_equity_alert_sent_flags.get(percent, False):
                message = (
                    f"🚨🚨🚨 EQUITY DRAWDOWN ALERT ({percent}%) 🚨🚨🚨\n\n"
                    f"Equity has dropped by {drawdown_percent:.2f}% from the TI open baseline of ${self.equity_at_ti_open:.2f}.\n"
                    f"Current Equity: ${current_equity:.2f}"
                )
                
                if action == "ALERT":
                    self.logger.warning(f"TI Equity Drawdown Alert: {drawdown_percent:.2f}% has crossed the {percent}% threshold.")
                    self.send_telegram_alert(message)
                elif action == "EMERGENCY SHUTDOWN":
                    self.logger.critical(f"TI EQUITY EMERGENCY SHUTDOWN: {drawdown_percent:.2f}% has crossed the {percent}% threshold.")
                    shutdown_message = f"{message}\n\nAll positions are being closed and trading is being DISABLED."
                    self.send_telegram_alert(shutdown_message)
                    self.close_all_trades(f"TI Equity Drop > {percent}%")
                    self.set_trading_enabled(False)
                    self.deactivate_ti_equity_watch()
                
                self.ti_equity_alert_sent_flags[percent] = True
                break
    
    def set_session_initial_equity(self, equity: float):
        """Set the initial equity for the session."""
        if self.session_initial_equity == 0.0:
            self.session_initial_equity = equity
    
    def check_session_equity_drawdown(self, current_equity: float):
        """Check session-wide equity drawdown."""
        if self.session_initial_equity <= 0:
            return
        
        equity_percentage = (current_equity / self.session_initial_equity) * 100
        
        # 70% Warning Alert
        if equity_percentage <= 70 and not self.session_drawdown_alert_sent_flags[70]:
            message = (
                f"📉 SESSION DRAWDOWN WARNING (70%) 📉\n\n"
                f"Account equity has dropped to {equity_percentage:.2f}% of its starting value.\n\n"
                f"Initial Session Equity: ${self.session_initial_equity:.2f}\n"
                f"Current Equity: ${current_equity:.2f}"
            )
            self.logger.warning("Session equity has dropped below the 70% warning threshold.")
            self.send_telegram_alert(message)
            self.session_drawdown_alert_sent_flags[70] = True
        
        # 60% Emergency Shutdown
        if equity_percentage <= 60 and not self.session_drawdown_alert_sent_flags[60]:
            message = (
                f"🚨🚨🚨 SESSION EMERGENCY SHUTDOWN (60%) 🚨🚨🚨\n\n"
                f"Account equity has dropped to {equity_percentage:.2f}% of its starting value. This is a critical loss.\n\n"
                f"Initial Session Equity: ${self.session_initial_equity:.2f}\n"
                f"Current Equity: ${current_equity:.2f}\n\n"
                f"All positions are being closed and trading is now DISABLED."
            )
            self.logger.critical("SESSION EMERGENCY SHUTDOWN: Equity dropped below 60% of initial. Shutting down.")
            self.send_telegram_alert(message)
            self.close_all_trades("Session Equity Drop > 40%")
            self.set_trading_enabled(False)
            self.session_drawdown_alert_sent_flags[60] = True

