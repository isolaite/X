"""
Patch to fix volume validation issue in MT5 adapter's place_order method.
This addresses the issue where volume is not validated against symbol requirements.
"""

def apply_volume_validation_fix():
    """
    This function contains the fix that needs to be applied to core/mt5_adapter.py
    in the place_order method around line 422.
    
    The issue: volume parameter is passed directly to MT5 without validation
    The fix: Add volume validation and normalization before sending to MT5
    """
    
    # Original problematic code (around line 462):
    """
    # Build request
    request = {
        "action": mt5.TRADE_ACTION_DEAL,
        "symbol": symbol,
        "volume": volume,  # ❌ No validation!
        "type": order_type,
        "price": price,
        "deviation": 20,
        "magic": magic or 0,
        "comment": comment,
        "type_time": mt5.ORDER_TIME_GTC,
        "type_filling": mt5.ORDER_FILLING_IOC,
    }
    """
    
    # Fixed code to replace the above:
    """
    # ✅ FIX: Validate and normalize volume according to symbol requirements
    volume_min = symbol_info.volume_min
    volume_max = symbol_info.volume_max
    volume_step = symbol_info.volume_step
    
    # Validate volume is within acceptable range
    if volume < volume_min:
        return OrderResult(success=False, error=f"Volume {volume} is below minimum {volume_min} for {symbol}")
    if volume > volume_max:
        return OrderResult(success=False, error=f"Volume {volume} exceeds maximum {volume_max} for {symbol}")
    
    # Normalize volume to nearest valid step
    normalized_volume = round(volume / volume_step) * volume_step
    
    # Ensure we don't exceed max after normalization
    if normalized_volume > volume_max:
        normalized_volume = volume_max
    
    # Ensure we don't go below min after normalization
    if normalized_volume < volume_min:
        normalized_volume = volume_min
    
    self.logger.info(f"Volume validation: requested={volume}, normalized={normalized_volume}, min={volume_min}, max={volume_max}, step={volume_step}")
    
    # Build request with normalized volume
    request = {
        "action": mt5.TRADE_ACTION_DEAL,
        "symbol": symbol,
        "volume": normalized_volume,  # ✅ Use normalized volume
        "type": order_type,
        "price": price,
        "deviation": 20,
        "magic": magic or 0,
        "comment": comment,
        "type_time": mt5.ORDER_TIME_GTC,
        "type_filling": mt5.ORDER_FILLING_IOC,
    }
    """
    
    print("Volume validation fix needs to be applied to core/mt5_adapter.py")
    print("Location: place_order method, around line 422")
    print("Issue: Volume passed to MT5 without validation against symbol requirements")
    print("Fix: Add volume validation and normalization before MT5 order_send")

if __name__ == "__main__":
    apply_volume_validation_fix()