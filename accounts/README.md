# Account Logic Files

This directory contains account-specific trading logic files. Each account has its own folder with a logic file.

## Adapting Account Files from PRINCESS_LIVE

When copying account files from PRINCESS_LIVE, you need to make these key changes:

### 1. Change Constructor Signature

**Before (PRINCESS_LIVE):**
```python
def __init__(self, mt5_connection, symbol: str, config: dict, logger, db_manager: PostgresManager, decision_logger, telegram_token: str, telegram_chat_id: str):
    self.mt5 = mt5_connection
```

**After (Manipulai):**
```python
from core.broker_adapter import BrokerAdapter

def __init__(self, broker_adapter: BrokerAdapter, symbol: str, config: dict, logger, db_manager: PostgresManager, decision_logger, telegram_token: str, telegram_chat_id: str):
    self.broker = broker_adapter  # or self.broker_adapter
```

### 2. Update Core Module Initialization

**Before:**
```python
from core.risk_manager import RiskManager
from core.position_manager import PositionManager

self.risk_manager = RiskManager(mt5_connection, symbol, self.pip_size, logger)
self.position_manager = PositionManager(mt5_connection, symbol, logger)
```

**After:**
```python
from core.risk_manager import RiskManager
from core.position_manager import PositionManager

self.risk_manager = RiskManager(broker_adapter, symbol, self.pip_size, logger)
self.position_manager = PositionManager(broker_adapter, symbol, logger)
```

### 3. Update Strategy Component Manager

**Before:**
```python
from strategy_components.component_manager import StrategyComponentManager

self.components = StrategyComponentManager(mt5_connection, symbol, config, logger, db_manager)
```

**After:**
```python
from strategy_components.component_manager import StrategyComponentManager

self.components = StrategyComponentManager(broker_adapter, symbol, config, logger, db_manager)
```

### 4. Replace MT5 Calls with Broker Adapter

**Common replacements:**

- `self.mt5.account_info()` → `self.broker.get_account_info()`
- `self.mt5.symbol_info(symbol)` → `self.broker.get_symbol_info(symbol)`
- `self.mt5.symbol_info_tick(symbol)` → `self.broker.get_tick(symbol)`
- `self.mt5.copy_rates_from_pos(symbol, timeframe, 0, count)` → `self.broker.get_rates(symbol, timeframe, count)`
- `self.mt5.positions_get(symbol=symbol)` → `self.broker.get_positions(symbol=symbol)`
- `self.mt5.order_send(request)` → `self.broker.place_order(...)` or `self.broker.close_position(...)`

### 5. Update Timeframe Constants

**Before:**
```python
rates = self.mt5.copy_rates_from_pos(self.symbol, mt5.TIMEFRAME_M5, 0, 100)
```

**After:**
```python
timeframe = self.broker.get_timeframe_constant("M5")
rates = self.broker.get_rates(self.symbol, timeframe, 100)
```

### 6. Update Order Direction

**Before:**
```python
direction = mt5.POSITION_TYPE_BUY  # or mt5.ORDER_TYPE_BUY
```

**After:**
```python
from core.broker_adapter import OrderDirection
direction = OrderDirection.BUY
```

### 7. Update Config Defaults

Replace MT5 timeframe constants in DEFAULT_CONFIG:

**Before:**
```python
"InpRegimeTimeframe": mt5.TIMEFRAME_D1,
"AtrSlTimeframe": mt5.TIMEFRAME_M5,
```

**After:**
```python
"InpRegimeTimeframe": "D1",  # String format, converted by broker adapter
"AtrSlTimeframe": "M5",
```

## Example Structure

```
accounts/
  account_52635956/
    52635956.py  # Logic file
    __init__.py
    RUN.bat      # Optional: Windows batch file to run
```

## Running an Account

```bash
python strategy_runner.py --logic 52635956 --env .env.52635956 --symbol XAUUSD
```

The strategy_runner will:
1. Load the .env file with broker credentials
2. Create appropriate broker adapter (cTrader or MT5)
3. Load the account logic file
4. Initialize the bot with broker adapter
5. Register with backend for API control

