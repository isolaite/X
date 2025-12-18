# Strategy Logic Separation - Complete Implementation

## 🎯 Problem Solved

**Before:** When user connected an account, the bot would immediately start running `strategy.py` logic, placing automated trades.

**After:** 
- **Connect Account** → Full broker connection with live data, charts, trades, history - **NO strategy logic**
- **Click START** → Strategy logic from `strategy.py` activates and begins automated trading
- **Click STOP** → Strategy logic stops, but connection remains for manual trading and charts

## 🏗️ Architecture

### Two-Tier System

#### 1. **AccountListener** (Connection Without Strategy)
**File:** `backend/account_listener.py`

- Lightweight wrapper around broker connection
- Maintains connection alive with heartbeat
- Provides access to:
  - Live charts and price data
  - Account balance, equity, margin
  - Open positions and trade history
  - Manual trading capabilities
- **Does NOT run any strategy logic**
- **Does NOT call `on_loop()` or `on_tick()`**

#### 2. **BotRunner** (Connection WITH Strategy)
**File:** `backend/bot_runner.py`

- Full bot with strategy logic
- Loads `strategy.py` (or custom strategy path)
- Runs `on_loop()` and `on_tick()` methods
- Executes automated trading decisions
- Only created when user clicks START

### State Transitions

```
User Connects Account
    ↓
AccountListener Created
    ↓ (broker connected, no strategy)
Charts Available ✅
Manual Trading Available ✅
Automated Trading ❌
    ↓
User Clicks START
    ↓
AccountListener → BotRunner
    ↓ (strategy.py loaded)
Charts Available ✅
Manual Trading Available ✅
Automated Trading ✅ (strategy running)
    ↓
User Clicks STOP
    ↓
BotRunner → AccountListener
    ↓ (strategy stopped, connection maintained)
Charts Available ✅
Manual Trading Available ✅
Automated Trading ❌
```

## 📝 Implementation Details

### 1. Account Connection Flow
**File:** `backend/account_manager.py` (lines 74-112)

When user connects account:
1. Create MT5Connector or CTraderConnector
2. Connect to broker
3. Create **AccountListener** (not BotRunner)
4. Register AccountListener in bot_bridge
5. Start AccountListener thread
6. Return success message

**Result:** User sees charts and can trade manually immediately, but no strategy runs.

### 2. START Endpoint
**File:** `backend/app.py` `BotController.start()` (lines 816-975)

When user clicks START:
1. Check if AccountListener exists
2. If yes: Stop AccountListener, get broker from it
3. Create **BotRunner** with broker and strategy_path
4. BotRunner loads `strategy.py` in `_load_strategy()`
5. Register BotRunner in bot_bridge (replaces AccountListener)
6. Start BotRunner thread
7. Enable trading

**Result:** Strategy logic from `strategy.py` now runs `on_loop()` and `on_tick()`.

### 3. STOP Endpoint
**File:** `backend/app.py` `BotController.stop()` (lines 999-1055)

When user clicks STOP:
1. Check if BotRunner exists
2. If yes: Stop BotRunner, get broker from it
3. Create **AccountListener** with broker
4. Register AccountListener in bot_bridge (replaces BotRunner)
5. Start AccountListener thread

**Result:** Strategy stops, but connection maintained for charts and manual trading.

### 4. Endpoint Compatibility
**File:** `backend/app.py`

All endpoints work with both AccountListener and BotRunner:
- **Charts:** `/api/accounts/{account_id}/candles` - Works with both
- **WebSocket:** `/api/ws/{account_id}/prices` - Works with both
- **Trades:** `/api/accounts/{account_id}/trades` - Works with both
- **Manual Trading:** `/api/accounts/{account_id}/buy`, `/sell`, `/close_all` - Works with both
- **Account Status:** `/api/accounts/{account_id}` - Shows correct bot_running status

Both classes have compatible attributes:
- `broker_adapter` - Broker connection
- `trading_is_globally_enabled` - Trading flag
- `manual_pause_active` - Pause flag
- `silent_trades` - Silent trade tracking

## 🔑 Key Differences

| Feature | AccountListener | BotRunner |
|---------|----------------|-----------|
| **Purpose** | Maintain connection | Run strategy logic |
| **Strategy Loaded** | ❌ No | ✅ Yes (`strategy.py`) |
| **on_loop() Called** | ❌ No | ✅ Yes (every second) |
| **on_tick() Called** | ❌ No | ✅ Yes (every second) |
| **Automated Trading** | ❌ No | ✅ Yes |
| **Manual Trading** | ✅ Yes | ✅ Yes |
| **Charts** | ✅ Yes | ✅ Yes |
| **Trade History** | ✅ Yes | ✅ Yes |
| **Heartbeat Interval** | 60 seconds | 30 seconds |
| **Loop Sleep** | 5 seconds | 1 second |

## 📂 Files Modified

1. **`backend/account_listener.py`** - NEW FILE
   - AccountListener class implementation

2. **`backend/account_manager.py`** (lines 74-112)
   - Updated to create AccountListener on connect

3. **`backend/app.py`**
   - `BotController.start()` (lines 816-975) - Replace AccountListener with BotRunner
   - `BotController.stop()` (lines 999-1055) - Replace BotRunner with AccountListener

4. **`backend/bot_runner.py`** - NO CHANGES
   - Already had strategy loading logic

## ✅ Testing Checklist

- [ ] Connect MT5 account → AccountListener created
- [ ] After connect → Charts appear immediately
- [ ] After connect → Manual buy/sell works
- [ ] After connect → No strategy.py logic runs
- [ ] After connect → No on_loop() or on_tick() calls
- [ ] Click START → BotRunner replaces AccountListener
- [ ] After START → strategy.py loads
- [ ] After START → on_loop() and on_tick() run every second
- [ ] After START → Automated trades execute
- [ ] Click STOP → AccountListener replaces BotRunner
- [ ] After STOP → Charts still work
- [ ] After STOP → Manual trading still works
- [ ] After STOP → No strategy logic runs

## 🚀 Benefits

✅ **Immediate Data Access** - Charts and data available as soon as account connects
✅ **Manual Trading Ready** - Trade manually without starting bot
✅ **Clear Separation** - Connection ≠ Automation
✅ **User Control** - Explicit START required for strategy
✅ **Persistent Connection** - STOP doesn't disconnect, just stops strategy
✅ **Resource Efficient** - AccountListener uses less CPU (5s sleep vs 1s)
✅ **Clean Architecture** - Single responsibility principle

## 🔍 How to Verify

### Check Logs
```
# On Connect:
AccountListener created for ACCOUNT_ID (no strategy logic)
AccountListener ACCOUNT_ID started (connection alive, no strategy)

# On START:
Replacing AccountListener with BotRunner for ACCOUNT_ID
BotRunner ACCOUNT_ID loop started
Bot ACCOUNT_ID strategy loaded successfully
✅ BotRunner started for ACCOUNT_ID - strategy.py logic is now active

# On STOP:
Stopping BotRunner for ACCOUNT_ID and replacing with AccountListener
✅ Replaced BotRunner with AccountListener for ACCOUNT_ID - connection maintained, strategy stopped
```

### Check Bot Bridge
```python
from backend.bot_bridge import get_bot
bot = get_bot("ACCOUNT_ID")
print(type(bot).__name__)  # "AccountListener" or "BotRunner"
```

## 📌 Important Notes

1. **Strategy Path**: BotRunner tries to load strategy from:
   - Database `strategy_path` column (if exists)
   - Root `strategy.py`
   - `PRINCESS_LIVE/accounts/{account_id}/{account_id}.py`

2. **Broker Reuse**: When transitioning AccountListener ↔ BotRunner, the broker connection is reused (not recreated)

3. **Database Flag**: `trading_enabled` in database reflects actual strategy state:
   - `false` = AccountListener (no strategy)
   - `true` = BotRunner (strategy running)

4. **Backward Compatible**: All existing endpoints work with both AccountListener and BotRunner

