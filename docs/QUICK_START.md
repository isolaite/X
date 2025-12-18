# Manipulai Quick Start Guide

## Prerequisites

- Python 3.11+ (see [INSTALL_PYTHON.md](INSTALL_PYTHON.md))
- Node.js 16+ (see [INSTALL_NODEJS.md](INSTALL_NODEJS.md))
- PostgreSQL (optional, for database features)
- cTrader account (demo or live)

**Note:** This is for the NEW Manipulai app (cTrader-based), not PRINCESS_LIVE (MT5-based)

## Installation

### 1. Backend Setup

```bash
cd backend
pip install -r requirements.txt
```

### 2. Frontend Setup

```bash
cd frontend
npm install
```

### 3. Environment Configuration

Create `.env` file in project root:

```bash
# API Authentication
MANIPULAI_USER=admin
MANIPULAI_PASS=changeme

# Broker Configuration
BROKER_TYPE=ctrader

# cTrader Configuration
# Demo Account (for testing)
CTRADER_ACCOUNT_ID=9726908
CTRADER_PASSWORD=5XJ!SIez81DsYh
CTRADER_SERVER=cTrader demo

# Live Account (IC Markets) - uncomment when ready
# CTRADER_ACCOUNT_ID=2225005
# CTRADER_PASSWORD=your_live_password
# CTRADER_SERVER=ICMarketsSC-cTrader02

# Database (if using)
DB_NAME=manipulai
DB_USER=postgres
DB_PASS=your_password
DB_HOST=localhost
DB_PORT=5432

# Strategy Configuration
STRATEGY_ID=manipulai-demo
SYMBOL=XAUUSD

# Backend API
MANIPULAI_API_ENABLE=1
MANIPULAI_API_HOST=0.0.0.0
MANIPULAI_API_PORT=8080
```

Create `.env` file in `frontend/`:

```bash
VITE_API_URL=http://localhost:8080
```

## Running

### Option 1: Use XADXAI.ps1 (Recommended - Starts Everything)

From project root:

```powershell
.\XADXAI.ps1
```

This will:
- Check and start PostgreSQL
- Create database if needed
- Start PgBouncer (if installed)
- Start Backend API (port 8081)
- Start Frontend UI (port 5173)

### Option 2: Manual Start

**Start Backend:**
```bash
cd backend
python -m uvicorn app:app --host 0.0.0.0 --port 8080
```

**Start Frontend:**
```bash
cd frontend
npm run dev
```

**Run Trading Bot:**
```bash
# From project root
python strategy_runner.py --logic accounts/YOUR_ACCOUNT/YOUR_ACCOUNT --env .env --symbol XAUUSD
```

Or use the batch script:
```batch
scripts\start_manipulai_trading.bat YOUR_ACCOUNT XAUUSD .env
```

## Accessing the UI

1. Open browser: http://localhost:5173 (or 8081 if using XADXAI.ps1)
2. Login with credentials from `.env` (default: admin/changeme)
3. Select account from dropdown
4. Use controls to start/stop/pause bot
5. View trades and charts

## Current Status

✅ **Ready:**
- Project structure
- Broker adapter pattern
- All core modules adapted
- All strategy components adapted
- Backend API complete
- Frontend UI complete
- MT5 adapter (for migration/testing)

⏳ **Needs Implementation:**
- CTrader adapter (OpenApiPy integration) - **Primary broker for Manipulai**
- Account logic file adaptation (from PRINCESS_LIVE format)
- Chart library integration

## Important Notes

- **Manipulai uses cTrader**, not MT5 (unlike PRINCESS_LIVE)
- Account files from PRINCESS_LIVE need adaptation
- MT5 adapter is available for migration/testing only
- Production should use cTrader adapter

## Troubleshooting

### Backend won't start
- Check if port 8080/8081 is available
- Verify all dependencies installed: `pip install -r backend/requirements.txt`
- Check Python version: `python --version` (should be 3.11+)

### Frontend won't start
- Check if port 5173 is available
- Verify Node.js installed: `node --version`
- Install dependencies: `npm install`
- See [TROUBLESHOOTING.md](TROUBLESHOOTING.md) for npm issues

### Bot won't connect
- Verify broker credentials in `.env`
- Check CTrader adapter implementation
- Test connection manually (see [IMPLEMENTATION_GUIDE.md](IMPLEMENTATION_GUIDE.md))

### No accounts showing
- Ensure bot is running (`strategy_runner.py`)
- Check bot registered with backend (check logs)
- Verify account_id matches between bot and UI

## Next Steps

1. **Implement CTrader Adapter** (see [IMPLEMENTATION_GUIDE.md](IMPLEMENTATION_GUIDE.md))
2. **Copy and adapt account file** (see `accounts/README.md`)
3. **Test with demo account**
4. **Integrate charting library** (TradingView Lightweight Charts)

## Support

- See [IMPLEMENTATION_GUIDE.md](IMPLEMENTATION_GUIDE.md) for detailed implementation steps
- See `accounts/README.md` for account file adaptation guide
- See [TROUBLESHOOTING.md](TROUBLESHOOTING.md) for common issues

