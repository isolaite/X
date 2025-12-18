# Manipulai Implementation Guide

## ✅ Completed Components

All strategy components have been adapted to use BrokerAdapter:
- ✅ base_component.py
- ✅ regime_calculator.py
- ✅ signal_generator.py
- ✅ trade_entry.py
- ✅ recovery_logic.py
- ✅ basket_manager.py
- ✅ exit_logic.py
- ✅ volume_calculator.py
- ✅ market_conditions.py
- ✅ component_manager.py

All core modules adapted:
- ✅ risk_manager.py
- ✅ position_manager.py
- ✅ silent_mode.py (no changes needed)
- ✅ circuit_breakers.py (no changes needed)
- ✅ postgres_manager.py (no changes needed)
- ✅ decision_logger.py (no changes needed)

## 🔧 Next Steps: Implementing CTrader Adapter

### Step 1: Install OpenApiPy

```bash
pip install OpenApiPy
```

If OpenApiPy is not available via pip, you may need to:
1. Download from Spotware's official repository
2. Install from source
3. Use alternative cTrader API client

### Step 2: Get cTrader Open API Credentials

1. Go to https://openapi.ctrader.com/
2. Sign in with your cTrader account credentials
3. Register a new application
4. Get:
   - Client ID
   - Client Secret
   - Access Token (or set up OAuth flow)

### Step 3: Implement CTraderAdapter Methods

Open `core/ctrader_adapter.py` and implement each method following the TODO comments.

See [CTRADER_SETUP.md](CTRADER_SETUP.md) for detailed setup instructions.

## Adapting Account Files

### Step 1: Copy Account File

```bash
cp PRINCESS_LIVE/accounts/52635956/52635956.py manipulai/accounts/52635956/52635956.py
```

### Step 2: Run Adaptation Script

```bash
python scripts/adapt_account_file.py \
  ../PRINCESS_LIVE/accounts/52635956/52635956.py \
  accounts/52635956/52635956.py
```

### Step 3: Manual Review

Check the adapted file and ensure:
- Constructor uses `broker_adapter: BrokerAdapter`
- All `self.mt5` replaced with `self.broker`
- Timeframe constants converted to strings
- Order direction uses `OrderDirection.BUY` / `OrderDirection.SELL`

See `accounts/README.md` for detailed adaptation guide.

## Testing

### Test MT5 Adapter

```bash
# Set BROKER_TYPE=mt5 in .env
python strategy_runner.py --logic accounts/52635956/52635956 --env .env --symbol XAUUSD
```

### Test CTrader Adapter (when implemented)

```bash
# Set BROKER_TYPE=ctrader in .env
python strategy_runner.py --logic accounts/52635956/52635956 --env .env --symbol XAUUSD
```

## Chart Integration

### Install TradingView Lightweight Charts

```bash
cd frontend
npm install lightweight-charts
```

### Implement Chart Component

Update `frontend/src/components/Chart.jsx` to use the library. See TradingView documentation for implementation details.

