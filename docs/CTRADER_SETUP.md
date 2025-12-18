# cTrader Open API Setup

## Installation Issue

The `ctrader-open-api` package requires Visual C++ Build Tools on Windows, which is causing installation failures.

## Solution Options

### Option 1: Install Visual C++ Build Tools (Recommended for Full Functionality)

1. Download and install Microsoft C++ Build Tools:
   - Visit: https://visualstudio.microsoft.com/visual-cpp-build-tools/
   - Download "Build Tools for Visual Studio"
   - Install with "C++ build tools" workload

2. Then install the package:
   ```powershell
   pip install ctrader-open-api
   ```

### Option 2: Use MT5 Accounts Instead (Quick Workaround)

If you have MT5 accounts, you can use those instead:
- MT5 adapter is already working
- No additional dependencies needed
- Just connect your MT5 accounts in the UI

### Option 3: Manual Balance Entry (Temporary)

For now, the system will:
- Save your cTrader credentials
- Show connection as "simulated"
- Allow you to manually update balance/equity in the database

## Current Status

- ✅ Credentials are being saved to database
- ✅ Connection is simulated (allows UI to work)
- ❌ Real-time balance/equity fetching requires `ctrader-open-api` package
- ❌ Actual trading requires `ctrader-open-api` package

## Once ctrader-open-api is Installed

The adapter will automatically:
1. Import the correct package: `from ctrader_open_api import Client, Protobuf, ...`
2. Authenticate using OAuth (requires `CTRADER_CLIENT_ID` and `CTRADER_CLIENT_SECRET` in `.env`)
3. Fetch real-time balance and equity from your account
4. Enable actual trading

## Environment Variables Needed

Add to your `.env` file:
```
CTRADER_CLIENT_ID=your_client_id
CTRADER_CLIENT_SECRET=your_client_secret
CTRADER_ACCESS_TOKEN=your_access_token  # Optional, can be obtained via OAuth flow
```

## Testing Connection

Once installed, restart the backend and check logs for:
- `"ctrader_open_api imported successfully"`
- `"Connected to cTrader via Open API"`
- `"Fetched cTrader account info: balance=XXX, equity=XXX"`

