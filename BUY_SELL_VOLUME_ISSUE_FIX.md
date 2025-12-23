# Buy/Sell Endpoints Volume Issue - Complete Fix

## **Issue Summary**

The manual trading buy/sell endpoints are failing due to **missing volume validation** in the MT5 adapter's `place_order` method. When users specify a volume that doesn't meet MT5's symbol-specific requirements, the orders are rejected with cryptic errors.

## **Root Cause**

In `core/mt5_adapter.py`, the `place_order` method (line 422-488) receives a volume parameter and passes it directly to MT5 without validation:

```python
# ❌ PROBLEMATIC CODE (around line 462)
request = {
    "action": mt5.TRADE_ACTION_DEAL,
    "symbol": symbol,
    "volume": volume,  # No validation!
    "type": order_type,
    "price": price,
    # ...
}
```

MT5 has strict volume requirements for each symbol:
- `volume_min`: minimum allowed volume (e.g., 0.01 for XAUUSD)
- `volume_max`: maximum allowed volume 
- `volume_step`: volume must be in increments of this value (e.g., 0.01)

## **The Fix**

Add volume validation and normalization before sending to MT5:

```python
# ✅ FIXED CODE
# Validate and normalize volume according to symbol requirements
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
    # ... rest of request
}
```

## **Implementation Location**

**File:** `core/mt5_adapter.py`  
**Method:** `place_order` (around line 422)  
**Action:** Replace the volume assignment in the request building section with validation logic

## **What This Fixes**

1. **Volume Validation**: Ensures requested volume meets symbol requirements
2. **Auto-Normalization**: Rounds volume to valid steps automatically
3. **Clear Error Messages**: Provides specific feedback when volume is invalid
4. **Logging**: Adds debug logging for troubleshooting
5. **Graceful Handling**: Prevents MT5 rejection with cryptic errors

## **Example Scenarios**

### Before Fix:
- User requests volume `0.015` for XAUUSD (step = 0.01)
- MT5 rejects with error "Invalid volume"
- User gets generic error message

### After Fix:
- User requests volume `0.015` for XAUUSD (step = 0.01)
- System normalizes to `0.02` (nearest valid step)
- Order succeeds with log: "Volume validation: requested=0.015, normalized=0.02, min=0.01, max=100.0, step=0.01"

## **Testing**

To test this fix:

1. Apply the volume validation code to `core/mt5_adapter.py`
2. Test buy/sell endpoints with various volumes:
   - Valid volumes: `0.01`, `0.02`, `0.1`, `1.0`
   - Edge cases: `0.015` (should normalize to `0.02`)
   - Invalid volumes: `0.001` (below minimum), `999` (above maximum)

## **Impact**

- **User Experience**: Orders succeed instead of failing with cryptic errors
- **Reliability**: Automatic volume normalization reduces user errors
- **Debugging**: Clear logging helps identify volume-related issues
- **Compatibility**: Works with all MT5 symbols and their specific requirements

## **Status**

- ✅ Issue identified
- ✅ Fix designed
- ⏳ Ready for implementation

The fix is ready to be applied to `core/mt5_adapter.py` in the `place_order` method.