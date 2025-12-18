# Manipulai - Custom Trading Platform

**Manipulai** is a custom trading platform that replaces MT5 desktop application. It connects directly to brokers (cTrader/IC Markets) via API, providing a web-based interface for controlling Python trading bots.

## 🎯 Key Differences from PRINCESS_LIVE

- **PRINCESS_LIVE**: Uses MT5 desktop app + MT5 Python API
- **Manipulai**: Uses cTrader Open API + Custom web UI (no MT5 needed)

## 🏗️ Architecture

```
┌─────────────────┐
│  React Frontend │  (Web UI at app.manipulai.com)
└────────┬────────┘
         │ HTTP/WebSocket
┌────────▼────────┐
│  FastAPI Backend│  (REST API at api.manipulai.com)
└────────┬────────┘
         │
┌────────▼────────┐
│  Trading Bot    │  (Python bot with strategy logic)
└────────┬────────┘
         │
┌────────▼────────┐
│ Broker Adapter  │  (Abstract interface)
└────────┬────────┘
         │
    ┌────┴────┐
    │         │
┌───▼───┐ ┌──▼────┐
│cTrader│ │  MT5  │  (Broker implementations)
└───────┘ └───────┘
```

## 🚀 Quick Start

### 1. Setup Environment

```bash
# Copy example env file
cp .env.example .env

# Edit .env with your cTrader credentials
# For demo account:
# CTRADER_ACCOUNT_ID=9726908
# CTRADER_PASSWORD=5XJ!SIez81DsYh
# CTRADER_SERVER=cTrader demo
```

### 2. Install Dependencies

```bash
# Backend
cd backend
pip install -r requirements.txt

# Frontend
cd ../frontend
npm install
```

### 3. Run Locally

**Backend:**
```bash
cd backend
python -m uvicorn app:app --host 0.0.0.0 --port 8080
```

**Frontend:**
```bash
cd frontend
npm run dev  # http://localhost:5173
```

**Trading Bot:**
```bash
# From project root
python strategy_runner.py --logic accounts/YOUR_ACCOUNT/YOUR_ACCOUNT --env .env --symbol XAUUSD
```

## 📋 Configuration

### Broker Type

Manipulai supports both cTrader and MT5 via broker adapter pattern:

- **cTrader** (Recommended): Set `BROKER_TYPE=ctrader` in `.env`
- **MT5** (Migration/Testing): Set `BROKER_TYPE=mt5` in `.env`

### cTrader Accounts

**Demo Account:**
- Account ID: `9726908`
- Password: `5XJ!SIez81DsYh`
- Server: `cTrader demo`

**Live Account (IC Markets):**
- Account ID: `2225005`
- Server: `ICMarketsSC-cTrader02`

## 🚀 Quick Start (Easiest Method)

**Start everything with one command:**
```powershell
.\XADXAI.ps1
```

This will automatically:
- Check and start PostgreSQL
- Create database if needed
- Start Backend API (port 8081)
- Start Frontend UI (port 5173)

**Stop everything:**
```powershell
.\stopXADXAI.ps1
```

For detailed setup instructions, see [docs/QUICK_START.md](docs/QUICK_START.md)

## 🌐 Deployment

See [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) for complete server setup instructions.

**Quick Deploy:**
1. Copy code to server at `/opt/manipulai`
2. Build frontend: `export VITE_API_URL=https://api.manipulai.com && npm run build`
3. Configure nginx (see [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md))
4. Access at `https://app.manipulai.com`

## 📁 Project Structure

```
manipulai/
├── XADXAI.ps1           # ⭐ Start all services (PostgreSQL, Backend, Frontend)
├── stopXADXAI.ps1       # ⭐ Stop all services
├── backend/              # FastAPI application
│   ├── app.py           # Main API
│   ├── bot_bridge.py    # Bot registry
│   └── scripts/         # Backend utility scripts
├── frontend/            # React application
│   ├── src/
│   └── dist/            # Production build
├── core/                # Core modules
│   ├── broker_adapter.py      # Abstract interface
│   ├── ctrader_adapter.py     # cTrader implementation
│   ├── mt5_adapter.py         # MT5 implementation (migration)
│   └── ...
├── strategy_components/ # Strategy components
├── accounts/            # Account logic files
├── scripts/             # Utility scripts
├── docs/                # 📚 All documentation
├── strategy_runner.py   # Main entry point
└── .env                 # Environment configuration
```

## 🔑 Features

- ✅ Broker-agnostic architecture (cTrader/MT5)
- ✅ Web-based UI (no desktop app needed)
- ✅ Real-time price updates via WebSocket
- ✅ Full bot control (start/stop/pause/force trades)
- ✅ Multi-account support
- ✅ PWA support (installable on mobile)

## 📝 Notes

- **cTrader Adapter**: Currently a stub - needs OpenApiPy implementation
- **MT5 Adapter**: Fully functional - use for migration/testing
- **Account Files**: Need to be adapted from PRINCESS_LIVE format

## 🔄 Migration from PRINCESS_LIVE

1. Copy account logic files from `PRINCESS_LIVE/accounts/`
2. Run adaptation script: `python scripts/adapt_account_file.py`
3. Update `.env` with cTrader credentials
4. Test with demo account first

## 📚 Documentation

All documentation is in the `docs/` folder:

- **[docs/QUICK_START.md](docs/QUICK_START.md)** - Quick start guide
- **[docs/DEPLOYMENT.md](docs/DEPLOYMENT.md)** - Server deployment guide
- **[docs/IMPLEMENTATION_GUIDE.md](docs/IMPLEMENTATION_GUIDE.md)** - Development guide
- **[docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md)** - Common issues and solutions
- **[docs/INSTALL_PYTHON.md](docs/INSTALL_PYTHON.md)** - Python 3.11 installation
- **[docs/INSTALL_NODEJS.md](docs/INSTALL_NODEJS.md)** - Node.js installation
- **[docs/CTRADER_SETUP.md](docs/CTRADER_SETUP.md)** - cTrader API setup
- **[docs/PROGRESS.md](docs/PROGRESS.md)** - Project progress
- **[docs/BEST_PRACTICES.md](docs/BEST_PRACTICES.md)** - Best practices
- **accounts/README.md** - Account file adaptation guide

## 🆘 Support

- Check [docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md) for common issues
- Check [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) for deployment issues
- Check [docs/IMPLEMENTATION_GUIDE.md](docs/IMPLEMENTATION_GUIDE.md) for development
- Check `accounts/README.md` for account file adaptation
