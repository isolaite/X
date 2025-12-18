"""
Risk management module - handles all risk calculations and validations.
Adapted to use BrokerAdapter instead of direct MT5 calls.
"""
import math
import logging
from typing import Tuple, Optional
from core.broker_adapter import BrokerAdapter, OrderDirection


class RiskManager:
    """Manages risk calculations and validations."""
    
    def __init__(self, broker: BrokerAdapter, symbol: str, pip_size: float, logger: logging.Logger):
        self.broker = broker
        self.symbol = symbol
        self.pip_size = pip_size
        self.logger = logger
    
    def calculate_lot_size(self, risk_currency: float, stop_loss_pips: float, direction: OrderDirection) -> float:
        """Calculate lot size based on fixed currency risk and available margin."""
        # Convert Decimal to float if needed
        if hasattr(stop_loss_pips, '__float__'):
            stop_loss_pips = float(stop_loss_pips)
        
        symbol_info = self.broker.get_symbol_info(self.symbol)
        if not symbol_info:
            self.logger.error(f"Could not get symbol info for {self.symbol}")
            return 0.0
        
        tick = self.broker.get_tick(self.symbol)
        if not tick:
            self.logger.error("Could not get tick for lot calculation.")
            return 0.0
        
        price = tick.ask if direction == OrderDirection.BUY else tick.bid
        
        # Calculate loss for 1 lot at the given SL distance
        sl_price = price - (stop_loss_pips * self.pip_size) if direction == OrderDirection.BUY else price + (stop_loss_pips * self.pip_size)
        loss_for_one_lot = self.broker.calculate_profit(self.symbol, direction, 1.0, price, sl_price)
        
        if loss_for_one_lot == 0:
            self.logger.error(f"Profit calculation failed. S/L pips: {stop_loss_pips}.")
            return 0.0
        
        loss_for_one_lot = abs(loss_for_one_lot)
        if loss_for_one_lot == 0:
            return 0.0
        
        lot_size_by_risk = risk_currency / loss_for_one_lot
        
        # Calculate by margin
        margin_per_lot = self.broker.calculate_margin(self.symbol, direction, 1.0, price)
        
        if margin_per_lot <= 0:
            self.logger.error(f"Margin calculation failed.")
            return 0.0
        
        account_info = self.broker.get_account_info()
        free_margin = account_info.margin_free * 0.95 if account_info else 0.0
        lot_size_by_margin = free_margin / margin_per_lot
        
        final_lot_size = min(lot_size_by_risk, lot_size_by_margin)
        
        vol_step = symbol_info.volume_step
        min_lot = symbol_info.volume_min
        
        final_lot_size = (final_lot_size // vol_step) * vol_step
        
        if final_lot_size < min_lot:
            final_lot_size = min_lot
        
        return round(final_lot_size, 2)
    
    def calculate_dynamic_sl_tp_pips(self, volume: float, target_risk: float, 
                                    rr_ratio: float, direction: OrderDirection) -> Tuple[float, float]:
        """Calculate dynamic SL and TP in pips to meet a specific risk amount."""
        # Convert Decimal to float if needed
        if hasattr(target_risk, '__float__'):
            target_risk = float(target_risk)
        if hasattr(rr_ratio, '__float__'):
            rr_ratio = float(rr_ratio)
        
        symbol_info = self.broker.get_symbol_info(self.symbol)
        tick = self.broker.get_tick(self.symbol)
        if not symbol_info or not tick:
            self.logger.error("Cannot calculate dynamic pips: missing symbol info or tick.")
            return 0.0, 0.0
        
        open_price = tick.ask if direction == OrderDirection.BUY else tick.bid
        pip_price_move = self.pip_size
        
        # Calculate loss per pip
        sl_price_for_1_pip = open_price - pip_price_move if direction == OrderDirection.BUY else open_price + pip_price_move
        
        loss_per_pip = self.broker.calculate_profit(
            self.symbol,
            direction,
            volume,
            open_price,
            sl_price_for_1_pip
        )
        
        if loss_per_pip == 0:
            self.logger.error("Profit calculation failed for pip value calculation.")
            return 0.0, 0.0
        
        pip_value = abs(loss_per_pip)
        if pip_value <= 0:
            return 0.0, 0.0
        
        sl_pips = target_risk / pip_value
        tp_pips = sl_pips * rr_ratio
        
        return sl_pips, tp_pips
    
    def check_risk_cap(self, volume: float, sl_pips: float, direction: OrderDirection, 
                     current_equity: float) -> Tuple[bool, str, float]:
        """Check if risk exceeds maximum % of equity."""
        # Convert Decimal to float if needed
        if hasattr(sl_pips, '__float__'):
            sl_pips = float(sl_pips)
        
        if volume <= 0 or sl_pips <= 0:
            return True, "", 0.0
        
        try:
            tick = self.broker.get_tick(self.symbol)
            if not tick:
                return True, "", 0.0
            
            price = tick.ask if direction == OrderDirection.BUY else tick.bid
            sl_offset = sl_pips * self.pip_size
            sl_price = price - sl_offset if direction == OrderDirection.BUY else price + sl_offset
            
            risk_currency = self.broker.calculate_profit(self.symbol, direction, volume, price, sl_price)
            
            if risk_currency == 0:
                return True, "", 0.0
            
            risk_currency = abs(risk_currency)
            max_risk_percent = 10.0
            max_risk_currency = current_equity * (max_risk_percent / 100.0)
            
            if risk_currency > max_risk_currency:
                risk_percent = (risk_currency / current_equity * 100.0) if current_equity > 0 else 0.0
                error_msg = (
                    f"Risk too high: {risk_currency:.2f} ({risk_percent:.1f}% of equity). "
                    f"Maximum allowed: {max_risk_currency:.2f} ({max_risk_percent}% of equity)."
                )
                return False, error_msg, risk_currency
            
            return True, "", risk_currency
        except Exception as e:
            self.logger.warning(f"Could not calculate risk cap: {e}")
            return True, "", 0.0
    
    def get_max_safe_volume(self, current_equity: float) -> float:
        """Calculate maximum safe volume based on equity."""
        max_vol = math.floor(current_equity / 35) * 0.01
        if max_vol < 0.01:
            max_vol = 0.01
        return max_vol
    
    def validate_sltp_for_new_order(self, symbol_info, tick, direction: OrderDirection, 
                                   entry_price: float, sl_price: float, 
                                   tp_price: float) -> Tuple[bool, str]:
        """Validate SL/TP prices for a new order."""
        if not symbol_info or not tick:
            return False, "Could not get symbol info or tick"
        
        point = symbol_info.point
        current_price = tick.ask if direction == OrderDirection.BUY else tick.bid
        stops_level = max(symbol_info.trade_stops_level * point, point) if symbol_info.trade_stops_level > 0 else point
        
        # Validate SL
        if sl_price > 0:
            if direction == OrderDirection.BUY:
                if sl_price >= entry_price:
                    return False, f"SL must be below entry price ({entry_price:.2f}) for BUY trades."
                if sl_price >= (current_price - stops_level):
                    min_sl = current_price - stops_level
                    return False, f"SL too close to current price. Minimum SL: {min_sl:.2f}"
            else:  # SELL
                if sl_price <= entry_price:
                    return False, f"SL must be above entry price ({entry_price:.2f}) for SELL trades."
                if sl_price <= (current_price + stops_level):
                    min_sl = current_price + stops_level
                    return False, f"SL too close to current price. Minimum SL: {min_sl:.2f}"
        
        # Validate TP
        if tp_price > 0:
            if direction == OrderDirection.BUY:
                if tp_price <= entry_price:
                    return False, f"TP must be above entry price ({entry_price:.2f}) for BUY trades."
                if tp_price <= (current_price + stops_level):
                    min_tp = current_price + stops_level
                    return False, f"TP too close to current price. Minimum TP: {min_tp:.2f}"
            else:  # SELL
                if tp_price >= entry_price:
                    return False, f"TP must be below entry price ({entry_price:.2f}) for SELL trades."
                if tp_price >= (current_price - stops_level):
                    min_tp = current_price - stops_level
                    return False, f"TP too close to current price. Minimum TP: {min_tp:.2f}"
        
        return True, ""

