# Account Connection & Bot Separation - Implementation Summary

## Problem Statement
Previously, when users connected an MT5/cTrader account, the system would immediately start the bot's automated trading logic. This prevented users from:
1. Viewing live charts immediately after connecting
2. Trading manually without the bot interfering
3. Having a "silent mode" where the account is connected but bot is not active

## Solution Overview
We've separated **account connection** from **bot activation**:

### Account Connection (Manual Trading Mode)
- When user connects an account via `/api/accounts/connect`, the account is now connected for **manual trading only**
- Uses `AccountManager.connect_account_for_manual_trading()` which:
  - Creates a connector via `connector_manager` (from `core/account_connector.py`)
  - Establishes broker connection (MT5Adapter or CTraderAdapter)
  - Does NOT start the bot or automated trading logic
  - Sets `trading_enabled = false` in database

### Bot Activation (Automated Trading Mode)
- User must explicitly click **START** button to begin automated trading
- Calls `/api/accounts/{account_id}/start` endpoint
- Creates `BotRunner` instance with strategy logic
- Starts background thread running bot's `on_loop()` and `on_tick()` methods
- Sets `trading_enabled = true` in database

## Key Changes Made

### 1. Updated `/api/accounts/connect` Endpoint
**File:** `backend/app.py` (lines 1276-1501)

- Now uses `AccountManager` to connect account for manual trading
- Returns message: "You can now view live charts and trade manually. Click START to begin automated trading."
- Sets `bot_running: false` in response

### 2. Updated Chart Endpoints
**Files:** `backend/app.py`

#### `/api/accounts/{account_id}/candles` (lines 2533+)
- **PRIORITY 1:** Check `connector_manager` for manually connected accounts
- **PRIORITY 2:** Check running bot
- **PRIORITY 3:** Fallback to database + broker_cache

#### WebSocket `/api/ws/{account_id}/prices` (lines 1982+)
- Same priority order as candles endpoint
- Allows live price updates for manually connected accounts

### 3. Updated Manual Trading Endpoints
**File:** `backend/app.py`

All trading endpoints now work with manually connected accounts:
- `/api/accounts/{account_id}/buy`
- `/api/accounts/{account_id}/sell`
- `/api/accounts/{account_id}/close_all`
- `/api/accounts/{account_id}/close_buys`
- `/api/accounts/{account_id}/close_sells`

#### Updated `BotController.get_broker_for_account()` (lines 191-212)
- **PRIORITY 1:** Check `connector_manager` for manually connected accounts
- **PRIORITY 2:** Check running bot
- **PRIORITY 3:** Create from database (legacy fallback)

### 4. Updated Account Status Endpoint
**File:** `backend/app.py` (lines 373-405)

`BotController.get_status()` now:
- Checks `connector_manager` for manual connection status
- Checks bot registry for bot running status
- Shows `trading_enabled = false` when account is connected but bot not started
- Shows `trading_enabled = true` only when bot is actively running

## Architecture Components

### Core Components
1. **`connector_manager`** (`core/account_connector.py`)
   - Singleton manager for account connections
   - Maintains `MT5Connector` and `CTraderConnector` instances
   - Provides `get_broker_for_account()` to access broker adapters

2. **`AccountManager`** (`backend/account_manager.py`)
   - Handles manual account connections
   - Method: `connect_account_for_manual_trading()`
   - Method: `manual_trade()` for executing trades

3. **`BotController`** (`backend/app.py`)
   - Manages bot lifecycle (start/stop/pause)
   - Updated to check connector_manager before creating new connections
   - Separates connection status from bot status

4. **`BotRunner`** (`backend/bot_runner.py`)
   - Runs strategy logic in background thread
   - Only created when user clicks START
   - Has `trading_is_globally_enabled` flag

## User Flow

### Connecting an Account
1. User fills in account credentials in UI
2. Clicks "Connect" button
3. Backend calls `/api/accounts/connect`
4. Account is connected via `connector_manager`
5. **Charts become available immediately**
6. **Manual trading works immediately**
7. Bot is NOT started (trading_enabled = false)

### Starting Automated Trading
1. User clicks "START" button in UI
2. Backend calls `/api/accounts/{account_id}/start`
3. `BotController.start()` creates `BotRunner` instance
4. Bot loads strategy from `strategy_path`
5. Background thread starts running `on_loop()` and `on_tick()`
6. Bot begins automated trading (trading_enabled = true)

### Stopping Automated Trading
1. User clicks "STOP" button
2. Backend calls `/api/accounts/{account_id}/stop`
3. Bot thread is stopped and removed from registry
4. Account remains connected via `connector_manager`
5. **Charts continue working**
6. **Manual trading continues working**

## Testing Checklist

- [ ] Connect MT5 account → Charts appear immediately
- [ ] Connect MT5 account → Manual buy/sell works immediately
- [ ] Connect account → Bot is NOT running (trading_enabled = false)
- [ ] Click START → Bot starts and begins automated trading
- [ ] Click STOP → Bot stops but charts still work
- [ ] Click STOP → Manual trading still works after bot stopped
- [ ] Reconnect after restart → Account reconnects for manual trading
- [ ] Multiple accounts → Each can be connected/started independently

## Files Modified

1. `backend/app.py` - Main changes to endpoints and BotController
2. `backend/account_manager.py` - Already had manual trading support
3. `core/account_connector.py` - Already had connector_manager
4. No frontend changes needed - existing UI already has START/STOP buttons

## Benefits

✅ Users can view live charts immediately after connecting
✅ Users can trade manually without starting the bot
✅ Bot only runs when explicitly started by user
✅ Clear separation between connection and automation
✅ Account stays connected when bot is stopped
✅ Better user control and transparency

