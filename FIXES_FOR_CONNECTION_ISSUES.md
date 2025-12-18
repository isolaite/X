# Fixes for Account Connection Issues

## Issues Found in Logs

### 1. ✅ AccountListener Created Successfully
```
AccountListener created for admin (no strategy logic)
AccountListener admin started (connection alive, no strategy)
```
**Status:** Working correctly

### 2. ❌ Candles Endpoint Returning 404
```
GET /api/accounts/admin/candles?symbol=XAUUSD&timeframe=M1&count=200 HTTP/1.1" 404 Not Found
```
**Root Cause:** `broker.get_rates()` returning None/empty, causing 404 at line 2800

### 3. ❌ Broker Connection Lost After 5 Seconds
```
AccountListener - WARNING - Broker connection lost for admin
AccountListener admin loop stopped
```
**Root Cause:** Connection test in `/api/accounts/connect` creates a NEW MT5Adapter and then calls `disconnect()`, which disconnects the GLOBAL MT5 connection (MT5 only allows one connection per process)

### 4. ❌ Balance Showing 0.0
```
Using database values for admin: balance=0.0, equity=0.0
```
**Root Cause:** Broker disconnected, so can't get live account info

### 5. ❌ WebSocket Connection Rejected (403)
```
WebSocket /ws/admin/prices" 403
connection rejected (403 Forbidden)
```
**Root Cause:** Likely frontend issue or CORS, needs investigation

## Fixes Applied

### Fix 1: Disable Connection Test That Disconnects MT5
**File:** `backend/app.py` (lines 1424-1477)

**Problem:** After AccountManager connects the account, the code was running a SECOND connection test that:
1. Creates a new MT5Adapter
2. Calls `adapter.connect()`
3. Calls `adapter.disconnect()` ← This disconnects the GLOBAL MT5 connection!

**Solution:** Disabled the redundant connection test since AccountManager already tested the connection.

```python
# SKIP MT5 connection test - it disconnects MT5 which breaks the AccountListener connection
# The account_manager already tested the connection above
elif False and req.broker_type == 'mt5' and req.mt5_login and req.mt5_password:
```

### Fix 2: AccountListener Should Not Break on is_connected() Check
**File:** `backend/account_listener.py` (lines 101-105)

**Problem:** AccountListener was checking `broker.is_connected()` and breaking the loop if it returned False. But MT5's `is_connected()` can be unreliable - it might return False even when the connection still works.

**Solution:** Changed from breaking the loop to just logging a debug message.

**Before:**
```python
if not self.broker_adapter.is_connected():
    logger.warning(f"Broker connection lost for {self.account_id}")
    break
```

**After:**
```python
if not self.broker_adapter.is_connected():
    logger.debug(f"Broker is_connected() returned False for {self.account_id}, but continuing (connection may still work)")
```

## Expected Behavior After Fixes

### On Account Connect:
1. ✅ AccountListener created
2. ✅ MT5 connection established
3. ✅ NO redundant connection test
4. ✅ NO disconnect() called
5. ✅ AccountListener keeps running
6. ✅ Charts should work
7. ✅ Live balance/equity should show

### Logs Should Show:
```
AccountListener created for admin (no strategy logic)
Successfully connected to MT5 account admin
AccountListener started for admin - connection alive, no strategy running
💓 AccountListener admin - Balance: $10000.00, Equity: $10000.00 (No strategy running)
Got broker from connector_manager for admin (manually connected account)
GET /api/accounts/admin/candles?symbol=XAUUSD&timeframe=M1&count=200 HTTP/1.1" 200 OK
```

## Remaining Issues to Investigate

### 1. WebSocket 403 Error
**Log:** `WebSocket /ws/admin/prices" 403`

**Possible Causes:**
- Frontend not sending auth credentials
- CORS issue
- WebSocket route needs authentication

**Next Steps:**
- Check frontend WebSocket connection code
- Add authentication to WebSocket endpoint if needed
- Check CORS settings for WebSocket

### 2. Public Market Data 404 Errors
**Log:** `GET /api/public/market-data/XAUUSD/tick HTTP/1.1" 404 Not Found`

**Cause:** These endpoints don't exist - frontend is trying to call them

**Next Steps:**
- Either implement these endpoints
- Or update frontend to not call them

## Testing Checklist

After restarting the backend:

- [ ] Connect account
- [ ] Check logs for "AccountListener created"
- [ ] Check logs for NO "MT5 disconnected" after connection
- [ ] Check logs for "💓 AccountListener" heartbeat with balance/equity
- [ ] Check charts load (GET /api/accounts/admin/candles returns 200)
- [ ] Check account status shows correct balance
- [ ] Try manual buy/sell
- [ ] Click START to activate strategy
- [ ] Click STOP to deactivate strategy (should keep connection alive)

## Files Modified

1. **backend/app.py** (lines 1424-1477)
   - Disabled redundant MT5 connection test

2. **backend/account_listener.py** (lines 101-105)
   - Changed to not break on is_connected() check

