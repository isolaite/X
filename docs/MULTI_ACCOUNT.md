# Multi-Account Trading Guide

Manipulai supports trading with multiple accounts simultaneously, using both **cTrader** and **MT5** brokers.

## Supported Broker Types

### cTrader Accounts
- ✅ **Full API Control** - Direct connection via cTrader Open API
- ✅ **No Desktop App Required** - Works entirely through the web interface
- ✅ **Demo & Live Accounts** - Support for both account types
- ✅ **More Control** - Full access to all trading operations

**Best for:** Users who want full control without needing desktop software

### MT5 Accounts
- ✅ **Via Desktop App** - Uses MetaTrader 5 desktop application
- ✅ **Demo & Live Accounts** - Support for both account types
- ✅ **Familiar Interface** - Works with existing MT5 setups
- ⚠️ **Requires MT5 Desktop App** - Must have MT5 installed and running

**Best for:** Users who already use MT5 and want to control it via Manipulai web interface

## Adding Accounts

### Step 1: Open Connect Account Dialog

1. Click **"+ Connect Account"** button in the Accounts section or header
2. Select your broker type: **cTrader** or **MT5**

### Step 2: Enter Account Details

#### For cTrader Accounts:
- **Account ID**: Your unique identifier (e.g., `IC_MARKETS_DEMO`)
- **Display Name**: Friendly name (e.g., `IC Markets Demo`)
- **cTrader Account ID**: Your cTrader account number
- **Password**: Your cTrader account password
- **Server**: Server name (e.g., `cTrader-Demo` or `ICMarketsSC-cTrader02`)
- **Client ID/Secret**: (Optional) For Open API access

#### For MT5 Accounts:
- **Account ID**: Your unique identifier (e.g., `MT5_DEMO_52635956`)
- **Display Name**: Friendly name (e.g., `MT5 Demo Account`)
- **MT5 Login**: Your MT5 account number
- **Password**: Your MT5 account password
- **Server**: MT5 server name (e.g., `ICMarkets-Demo`)
- **MT5 Path**: (Optional) Path to MT5 terminal installation

### Step 3: Test Connection (Optional)

Click **"Test Connection"** to verify your credentials before saving.

### Step 4: Connect

Click **"Connect"** to save the account. The account will appear in your accounts list.

## Important Notes for MT5 Accounts

⚠️ **Before using MT5 accounts:**

1. **Install MetaTrader 5** desktop application
2. **Log in to your MT5 account** in the desktop app
3. **Keep MT5 running** while using Manipulai
4. Manipulai connects to the running MT5 app via Python API

**Why this is needed:**
- MT5 doesn't provide direct API access like cTrader
- Manipulai uses the MT5 Python API which requires the desktop app to be running
- This allows you to use Manipulai's web interface to control your MT5 accounts

## Managing Multiple Accounts

### Switching Between Accounts

1. Click the account dropdown in the header
2. Select the account you want to use
3. The interface will update to show that account's data

### Account Status Indicators

Each account shows:
- **Broker Type Badge**: Green for cTrader, Blue for MT5
- **Trading Status**: ON/OFF/PAUSED
- **MT5 Warning**: Shows "Desktop App Required" for MT5 accounts

### Starting Trading

1. Select the account you want to trade with
2. Click **START** button in the header
3. The bot will connect and begin trading

## Account Types Supported

### Demo Accounts
- ✅ cTrader Demo
- ✅ MT5 Demo
- Perfect for testing strategies without risk

### Live Accounts
- ✅ cTrader Live
- ✅ MT5 Live
- Use with caution - real money trading

## Best Practices

1. **Use descriptive account IDs**: Make it easy to identify accounts (e.g., `CTRADER_DEMO`, `MT5_LIVE_52635956`)
2. **Test with demo first**: Always test new setups with demo accounts
3. **Keep MT5 running**: If using MT5 accounts, ensure the desktop app stays running
4. **Monitor all accounts**: Use the account dropdown to check status of all accounts
5. **Separate strategies**: You can run different strategies on different accounts

## Troubleshooting

### MT5 Account Won't Connect

- ✅ Ensure MT5 desktop app is installed
- ✅ Log in to your MT5 account in the desktop app
- ✅ Keep MT5 running while using Manipulai
- ✅ Verify server name matches exactly (case-sensitive)
- ✅ Check that MT5 Python API is installed: `pip install MetaTrader5`

### cTrader Account Won't Connect

- ✅ Verify account ID, password, and server are correct
- ✅ Check that cTrader Open API credentials are valid (if using)
- ✅ Ensure cTrader adapter is properly implemented
- ✅ Test connection using the "Test Connection" button

### Account Not Showing in List

- ✅ Refresh the accounts list
- ✅ Check that account was saved successfully
- ✅ Verify you're logged in with the correct user account
- ✅ Check browser console for errors

## Example Setup

### Scenario: Trading with Both Brokers

1. **Add cTrader Demo Account**
   - Account ID: `CTRADER_DEMO`
   - Type: cTrader
   - Server: `cTrader-Demo`

2. **Add MT5 Live Account**
   - Account ID: `MT5_LIVE_52635956`
   - Type: MT5
   - Server: `ICMarkets-Live`
   - Ensure MT5 desktop app is running and logged in

3. **Switch Between Accounts**
   - Use header dropdown to switch
   - Each account maintains its own state
   - Start/stop trading independently

## API Access

Both account types are accessible via the Manipulai API:

```bash
# List all accounts
GET /accounts

# Get specific account
GET /accounts/{account_id}

# Start trading on account
POST /accounts/{account_id}/start

# Stop trading on account
POST /accounts/{account_id}/stop
```

All accounts are stored in the database and linked to your user account for security.

