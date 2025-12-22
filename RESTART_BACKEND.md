# Backend Server Restart Required

## The Issue
The Order Flow WebSocket is connecting then immediately closing (code 1006) because the backend server is running **old code** that doesn't have the MT5 tick collection fixes.

## How to Restart Backend

### Step 1: Stop Current Backend
Find the terminal/console running the backend server and press:
```
Ctrl + C
```

Or close the terminal window entirely.

### Step 2: Start Backend Again
Open a new terminal in the project directory and run:

```bash
cd c:\Users\henry\OneDrive\Desktop\XADXAI
python -m uvicorn backend.app:app --host 0.0.0.0 --port 8081 --reload
```

### Step 3: Verify Backend Started
You should see:
```
INFO:     Uvicorn running on http://0.0.0.0:8081
INFO:     Application startup complete
```

### Step 4: Test Order Flow Chart
1. Refresh the frontend page (F5)
2. Right-click any chart → "Order Flow"
3. Wait 1-2 minutes

## What to Look For in Backend Logs

After opening Order Flow chart, you should see:
```
INFO: Auto-subscribing to XAUUSD for footprint data
INFO: Started tick collection thread for MT5
INFO: MT5 Footprint: XAUUSD - 50 ticks, 15 price levels
```

If you see these logs, data is being collected correctly.

## If Still Not Working

Check backend logs for errors like:
- `MT5 not connected`
- `Error in tick collection thread`
- `No broker found for account`

These indicate the MT5 connection issue, not the Order Flow code.

---

**Current Status**: Backend restart required to load MT5 tick collection fixes.
