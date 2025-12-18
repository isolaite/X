# Testing Guide - Account Connection Flow

## Current Status

Looking at your logs, the account **has NOT been connected yet**. The system is showing:

```
No bot found for 'admin'. Registered accounts: []
MT5 broker creation/connection failed for account admin
```

This is expected behavior - you need to **connect the account first**.

## Step-by-Step Testing

### Step 1: Make Sure MT5 is Running
1. Open MetaTrader 5 terminal
2. Log in to your demo account (52613400)
3. Make sure it's connected (bottom right should show connection status)

### Step 2: Connect Account in XadXAI UI
1. Go to the account settings/connection page in XadXAI
2. Enter your MT5 credentials:
   - Login: 52613400
   - Password: [your password]
   - Server: ICMarkets-Demo
   - Path: C:\Program Files\MetaTrader 5 IC Markets Global
3. **Click "Connect" button**

### Step 3: Watch the Logs

After clicking "Connect", you should see:

```
✅ GOOD LOGS:
AccountConnector-admin - INFO - Successfully connected to MT5 account admin
AccountListener - INFO - AccountListener created for admin (no strategy logic)
AccountListener - INFO - AccountListener admin started (connection alive, no strategy)
AccountManager - INFO - AccountListener started for admin - connection alive, no strategy running
```

You should **NOT** see:
```
❌ BAD LOGS:
MT5 disconnected  ← This means connection test killed the connection
Broker connection lost for admin  ← This means AccountListener stopped
```

### Step 4: Verify Charts Work

After connecting, the UI should:
- ✅ Show live balance/equity (not 0.0)
- ✅ Display charts with candle data
- ✅ Show open positions
- ✅ Show trade history

Logs should show:
```
✅ GOOD LOGS:
Got broker from connector_manager for admin (manually connected account)
GET /api/accounts/admin/candles HTTP/1.1" 200 OK  ← Not 404 or 503!
💓 AccountListener admin - Balance: $10000.00, Equity: $10000.00
```

### Step 5: Test Manual Trading

Without clicking START:
1. Try to place a manual BUY order
2. Try to place a manual SELL order
3. Try to close positions

This should work because AccountListener provides broker access.

### Step 6: Test Bot START

1. Click "START" button
2. Watch logs for:
```
✅ GOOD LOGS:
Replacing AccountListener with BotRunner for admin
BotRunner admin loop started
Bot admin strategy loaded successfully
✅ BotRunner started for admin - strategy.py logic is now active
```

Now the bot strategy should be running and making automated trades.

### Step 7: Test Bot STOP

1. Click "STOP" button
2. Watch logs for:
```
✅ GOOD LOGS:
Stopping BotRunner for admin and replacing with AccountListener
✅ Replaced BotRunner with AccountListener for admin - connection maintained, strategy stopped
```

Charts and manual trading should still work.

## Current Issue Analysis

From your logs, I see:

### ❌ Problem: Account Not Connected
```
No bot found for 'admin'. Registered accounts: []
```

**Solution:** Click "Connect" button in UI

### ❌ Problem: MT5 Broker Creation Failing
```
MT5 broker creation/connection failed for account admin
```

**Possible Causes:**
1. MT5 terminal not running
2. MT5 not logged in
3. Wrong credentials
4. Wrong server name
5. Wrong path to MT5

**Solution:** 
1. Make sure MT5 terminal is open and logged in
2. Check credentials are correct
3. Try connecting from UI

### ⚠️ Problem: broker_cache Trying to Create Connection
```
Creating broker for cache_key: mt5_global
```

This is happening because the candles endpoint is trying to create a broker from the cache when no AccountListener exists. This is a fallback mechanism, but it's failing because MT5 isn't connected.

**Solution:** Once you click "Connect" and AccountListener is created, the candles endpoint will use the AccountListener's broker instead of trying to create a new one.

## What Should Happen

### Before Clicking "Connect":
- ❌ No charts
- ❌ No live data
- ❌ Balance shows 0.0
- ❌ 503 errors on candles endpoint
- ✅ This is EXPECTED - account not connected yet

### After Clicking "Connect":
- ✅ AccountListener created
- ✅ Charts load
- ✅ Live balance/equity
- ✅ Manual trading works
- ❌ Bot NOT running (strategy not active)

### After Clicking "START":
- ✅ BotRunner replaces AccountListener
- ✅ Strategy.py loads and runs
- ✅ Automated trading begins
- ✅ Charts still work
- ✅ Manual trading still works

### After Clicking "STOP":
- ✅ AccountListener replaces BotRunner
- ✅ Strategy stops
- ✅ Charts still work
- ✅ Manual trading still works
- ❌ No automated trading

## Next Steps

1. **Make sure MT5 is running and logged in**
2. **Click "Connect" in the UI**
3. **Watch the logs for AccountListener creation**
4. **Verify charts load**
5. **Test manual trading**
6. **Then test START/STOP**

If you still see issues after clicking "Connect", share the logs and I'll help debug further!

