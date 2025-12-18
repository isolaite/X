# Auto-Reconnect Feature - Accounts Reconnect on Backend Restart

## Problem Solved

**Before:** When the backend restarted, previously connected accounts would NOT automatically reconnect. Users had to manually disconnect and reconnect each time the backend restarted.

**After:** When the backend starts up, it automatically reconnects all previously connected accounts by creating AccountListeners for them.

## Implementation

### Startup Event Handler
**File:** `backend/app.py` (lines 51-121)

Added auto-reconnect logic to the `startup_event()` function:

```python
@app.on_event("startup")
async def startup_event():
    # ... database pool initialization ...
    
    # Auto-reconnect previously connected accounts
    if db_password:
        try:
            logger.info("Checking for previously connected accounts to auto-reconnect...")
            with get_db_connection() as conn:
                with conn.cursor(cursor_factory=RealDictCursor) as cur:
                    # Get all accounts that have credentials saved
                    cur.execute("""
                        SELECT id, broker_type, mt5_login, ctrader_account_id
                        FROM trade_control.accounts
                        WHERE (broker_type = 'mt5' AND mt5_login IS NOT NULL)
                           OR (broker_type = 'ctrader' AND ctrader_account_id IS NOT NULL)
                        ORDER BY updated_at DESC
                    """)
                    accounts = cur.fetchall()
                    
                    if accounts:
                        logger.info(f"Found {len(accounts)} previously connected accounts, reconnecting...")
                        account_manager = AccountManager()
                        
                        for account in accounts:
                            account_id = account['id']
                            logger.info(f"Auto-reconnecting account: {account_id}")
                            
                            # Connect account for manual trading (creates AccountListener)
                            result = account_manager.connect_account_for_manual_trading(account_id, None)
                            
                            if result and result.get('ok'):
                                logger.info(f"✅ Auto-reconnected account: {account_id}")
```

## How It Works

### On Backend Startup:
1. Database connection pool initializes
2. Query database for all accounts with saved credentials
3. For each account found:
   - Call `account_manager.connect_account_for_manual_trading()`
   - This creates an MT5Connector or CTraderConnector
   - Connects to the broker
   - Creates an AccountListener
   - Registers AccountListener in bot_bridge
   - Starts AccountListener thread

### Result:
- ✅ All previously connected accounts are automatically reconnected
- ✅ AccountListeners created for each account
- ✅ Charts work immediately
- ✅ Manual trading works immediately
- ❌ Bots are NOT started (strategy not running)

## Expected Logs on Startup

### ✅ GOOD (what you should see):
```
Database connection pool initialized
Checking for previously connected accounts to auto-reconnect...
Found 1 previously connected accounts, reconnecting...
Auto-reconnecting account: admin (mt5)
AccountConnector-admin - INFO - Successfully connected to MT5 account admin
AccountListener - INFO - AccountListener created for admin (no strategy logic)
AccountListener - INFO - AccountListener admin started (connection alive, no strategy)
✅ Auto-reconnected account: admin
Application startup complete
```

### ❌ BAD (what you should NOT see):
```
No previously connected accounts found  ← Means no accounts in database
Failed to auto-reconnect account: admin  ← Connection failed
MT5 disconnected  ← Connection test killed it
```

## Benefits

### Before (Manual Reconnect Required):
1. Backend restarts
2. User opens UI
3. Sees "No broker connected" errors
4. Has to click "Disconnect" then "Connect"
5. Charts finally load

### After (Auto-Reconnect):
1. Backend restarts
2. Accounts automatically reconnect
3. User opens UI
4. Charts already working
5. Manual trading already working
6. No manual intervention needed

## Testing

### Test 1: Fresh Start
1. Start backend (no accounts connected)
2. Connect an account via UI
3. Verify AccountListener created
4. Restart backend
5. **Expected:** Account auto-reconnects on startup

### Test 2: Multiple Accounts
1. Connect 3 different accounts
2. Restart backend
3. **Expected:** All 3 accounts auto-reconnect

### Test 3: Bot Was Running
1. Connect account
2. Click START (bot running)
3. Restart backend
4. **Expected:** Account reconnects as AccountListener (bot NOT started)
5. User must click START again to activate bot

## Important Notes

### 1. Only Accounts with Saved Credentials
Auto-reconnect only works for accounts that have credentials saved in the database:
- MT5: `mt5_login` and `mt5_password` must be set
- cTrader: `ctrader_account_id` and `ctrader_password` must be set

### 2. Bots Do NOT Auto-Start
Even if a bot was running before the restart, it will NOT automatically start after restart. This is intentional for safety:
- Account reconnects as AccountListener (no strategy)
- User must explicitly click START to activate bot
- Prevents unexpected automated trading after restart

### 3. Connection Failures
If an account fails to reconnect (e.g., MT5 not running, wrong credentials):
- Error is logged but doesn't stop startup
- Other accounts continue to reconnect
- User can manually reconnect failed accounts later

### 4. Database Required
Auto-reconnect requires database to be configured:
- `DB_PASSWORD` must be set in `.env`
- Accounts must be saved in `trade_control.accounts` table
- Without database, auto-reconnect is skipped

## Troubleshooting

### Issue: "No previously connected accounts found"
**Cause:** No accounts in database with credentials
**Solution:** Connect an account via UI first

### Issue: "Failed to auto-reconnect account"
**Possible Causes:**
1. MT5 terminal not running
2. Wrong credentials
3. Network issue
4. Broker server down

**Solution:** Check MT5 is running and logged in, then manually reconnect

### Issue: Account reconnects but charts don't load
**Cause:** Connection test might be disconnecting MT5
**Solution:** This should be fixed by disabling connection test (see FIXES_FOR_CONNECTION_ISSUES.md)

## Files Modified

1. **backend/app.py** (lines 51-121)
   - Added auto-reconnect logic to `startup_event()`

2. **backend/account_manager.py** (no changes needed)
   - Already supports `user=None` parameter for auto-reconnect

## Related Features

- **AccountListener** - Maintains connection without strategy
- **Manual Trading** - Works immediately after auto-reconnect
- **START/STOP** - User must click START to activate bot after restart

