# XADXAI Manual Trading Implementation Guide

## Overview

This guide provides step-by-step instructions to implement manual trading functionality that separates account connection from bot logic. The changes enable users to:

1. **Connect accounts without starting bots automatically**
2. **Trade manually immediately after connection**
3. **View live charts even without account connections**
4. **Have explicit START/STOP control over bot trading**

## Files Created/Modified

### Backend Files Created:
- `core/account_connector.py` - Separates broker connection from bot logic
- `backend/account_manager.py` - Manages manual trading operations
- `backend/manual_trading_routes.py` - FastAPI endpoints for manual trading

### Frontend Files Created:
- `frontend/src/components/StandaloneChart.jsx` - Chart component that works independently
- `frontend/src/components/ManualTradingControls.jsx` - UI for manual trading
- `frontend/src/api_manual_trading.js` - API methods for manual trading

## Step 1: Backend Integration

### 1.1 Add the new files to your project

Copy the following files to your project:
- `core/account_connector.py`
- `backend/account_manager.py`
- `backend/manual_trading_routes.py`

### 1.2 Update app.py to include new routes

Add these imports at the top of `backend/app.py`:

```python
from backend.manual_trading_routes import manual_trading_router
from backend.account_manager import account_manager
```

Add this line before the final `if __name__ == "__main__":` section:

```python
# Add the manual trading router
app.include_router(manual_trading_router)
```

### 1.3 Update the connect account endpoint

Replace the existing `/accounts/connect` endpoint in `app.py` with the one from `manual_trading_routes.py`. This endpoint will:

- Save account credentials to database
- NOT start the bot automatically
- Allow immediate manual trading
- Return clear status indicators

### 1.4 Update bot start logic (Optional)

If you want to modify the existing bot start behavior, update the `BotController.start()` method to ensure it doesn't auto-start bots on account connection.

## Step 2: Frontend Integration

### 2.1 Add new components

Copy these files to your frontend:
- `frontend/src/components/StandaloneChart.jsx`
- `frontend/src/components/ManualTradingControls.jsx`
- `frontend/src/api_manual_trading.js`

### 2.2 Update API methods

Add the methods from `api_manual_trading.js` to your existing `api.js` file:

```javascript
// Add these methods to the existing api object in api.js
manualConnectAccount: async (payload) => {
  try {
    return await request("/manual/accounts/connect", { 
      method: "POST", 
      body: JSON.stringify(payload) 
    })
  } catch (error) {
    console.error("Manual connect account error:", error)
    throw error
  }
},

manualDisconnectAccount: async (accountId) => {
  try {
    return await request(`/manual/accounts/${encodeURIComponent(accountId)}/disconnect`, { 
      method: "DELETE" 
    })
  } catch (error) {
    console.error("Manual disconnect account error:", error)
    throw error
  }
},

// ... add all other methods from api_manual_trading.js
```

### 2.3 Update ConnectAccount component

Modify `frontend/src/components/ConnectAccount.jsx` to use the new endpoint:

Replace line 63:
```javascript
const result = await api.connectAccount(payload)
```

With:
```javascript
const result = await api.manualConnectAccount(payload)
```

Update the success message on line 66:
```javascript
alert(result.message || 'Account connected successfully! You can now trade manually or click START for bot trading.')
```

### 2.4 Update Chart usage

Replace instances of `Chart` component with `StandaloneChart` in components where you want always-available charts:

```javascript
import StandaloneChart from './StandaloneChart'

// Instead of:
<Chart accountId={accountId} symbol={symbol} />

// Use:
<StandaloneChart 
  symbol={symbol} 
  connectedAccountId={accountId}
  showControls={true}
/>
```

### 2.5 Add ManualTradingControls to Home page

Update `frontend/src/components/Home.jsx` to include manual trading controls:

Add import:
```javascript
import ManualTradingControls from './ManualTradingControls'
```

Add in the JSX where you want the manual controls (e.g., in the sidebar):
```javascript
<ManualTradingControls
  accountId={accountId}
  accountInfo={accountInfo}
  onRefresh={() => {
    loadTrades()
    loadAccountInfo()
  }}
  isAccountConnected={accountInfo?.manual_trading?.connected || false}
  isBotRunning={accountInfo?.manual_trading?.bot_running || false}
/>
```

## Step 3: Database Updates (Optional)

If you want to track manual trading status, you can add these columns to your accounts table:

```sql
ALTER TABLE trade_control.accounts 
ADD COLUMN manual_trading_enabled BOOLEAN DEFAULT false,
ADD COLUMN last_manual_connection TIMESTAMP,
ADD COLUMN manual_connection_id VARCHAR(255);
```

## Step 4: Testing the Implementation

### 4.1 Test Account Connection
1. Go to Connect Account
2. Enter account details and connect
3. Verify that:
   - Account is saved to database
   - Bot is NOT started automatically
   - Manual trading controls become available
   - Charts show live data if account is connected

### 4.2 Test Manual Trading
1. After connecting account
2. Use manual trading controls to:
   - Place buy/sell orders
   - Close positions
   - Verify trades appear in the account

### 4.3 Test Bot Start/Stop
1. Click START button in header
2. Verify bot starts trading
3. Click STOP button
4. Verify bot stops but manual trading still works

### 4.4 Test Charts Independence
1. Disconnect all accounts
2. Verify charts still show (with demo data)
3. Connect an account
4. Verify charts switch to live data

## Step 5: Configuration Options

### 5.1 Environment Variables

Add these to your `.env` file:

```bash
# Enable manual trading features
MANUAL_TRADING_ENABLED=true

# Chart settings
STANDALONE_CHARTS_ENABLED=true
DEFAULT_CHART_SYMBOL=XAUUSD

# Broker connection settings
BROKER_CACHE_TTL=300
BROKER_CACHE_MAX=100
```

### 5.2 Feature Flags

You can control features via feature flags:

```javascript
const FEATURES = {
  MANUAL_TRADING: process.env.REACT_APP_MANUAL_TRADING === 'true',
  STANDALONE_CHARTS: process.env.REACT_APP_STANDALONE_CHARTS === 'true',
  AUTO_CONNECT_BROKER: process.env.REACT_APP_AUTO_CONNECT_BROKER === 'true'
}
```

## Step 6: Troubleshooting

### Common Issues

1. **"Account not connected" error**
   - Ensure backend routes are properly integrated
   - Check that manual trading endpoints are accessible

2. **Charts not showing live data**
   - Verify WebSocket connection is working
   - Check that account is properly connected

3. **Manual trades not executing**
   - Ensure broker credentials are correct
   - Check that account connector is working

### Debug Mode

Enable debug logging by setting:

```python
import logging
logging.getLogger("AccountManager").setLevel(logging.DEBUG)
logging.getLogger("AccountConnector").setLevel(logging.DEBUG)
```

## Step 7: Rollback Plan

If you need to rollback:

1. Remove the new backend routes from `app.py`
2. Remove the new components from frontend
3. Restore original `connectAccount` behavior in frontend
4. The system will work as before with bot auto-start

## Benefits of This Implementation

1. **User Control**: Users explicitly control when bots start trading
2. **Immediate Trading**: Manual trading available right after account connection
3. **Always-On Charts**: Charts work regardless of account connection status
4. **Clean Separation**: Clear separation between manual and automated trading
5. **Better UX**: Clear indicators show what's happening at each step
6. **Flexibility**: Users can mix manual and automated trading as needed

## Future Enhancements

1. **Portfolio View**: Show all connected accounts in one view
2. **Advanced Orders**: Support for pending orders, stop losses, take profits
3. **Risk Management**: Position sizing and risk controls for manual trading
4. **Trading History**: Enhanced trade history for manual vs bot trades
5. **Notifications**: Alerts for manual trade executions

This implementation provides a solid foundation for manual trading while maintaining all existing bot functionality.