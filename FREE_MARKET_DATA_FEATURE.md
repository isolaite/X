# Free Market Data Feature - Charts Without Account Connection

## Overview

Users can now view live charts and price data **without connecting a trading account**. The system uses Yahoo Finance (via yfinance library) to provide free real-time market data.

## Features

### ✅ What Works Without Account Connection

1. **Live Price Ticks** - Current bid/ask prices for major symbols
2. **Historical Candles** - Chart data for all timeframes (M1, M5, M15, M30, H1, H4, D1, W1, MN1)
3. **Multiple Symbols** - Forex pairs, Gold, Crypto (XAUUSD, EURUSD, BTCUSD, etc.)
4. **No Authentication Required** - Public endpoints accessible without login

## Implementation

### 1. Market Data Service
**File:** `backend/market_data_service.py`

Provides free market data from Yahoo Finance:
- Symbol mapping (XAUUSD → GC=F, EURUSD → EURUSD=X, etc.)
- Timeframe conversion (M1 → 1m, H1 → 1h, etc.)
- Tick data with estimated bid/ask spread
- Historical candles with OHLCV data
- 1-second caching for tick data

### 2. Public API Endpoints
**File:** `backend/app.py` (lines 3781-3833)

#### GET /api/public/market-data/{symbol}/tick
Get current price for a symbol.

**Example:**
```bash
curl http://localhost:8081/api/public/market-data/XAUUSD/tick
```

**Response:**
```json
{
  "symbol": "XAUUSD",
  "bid": 4367.9816,
  "ask": 4368.4184,
  "time": "2025-12-18T01:15:30.123456",
  "source": "yahoo_finance"
}
```

#### GET /api/public/market-data/{symbol}/candles
Get historical candles for a symbol.

**Parameters:**
- `symbol`: Trading symbol (XAUUSD, EURUSD, etc.)
- `timeframe`: M1, M5, M15, M30, H1, H4, D1, W1, MN1 (default: M1)
- `count`: Number of candles (default: 200)

**Example:**
```bash
curl "http://localhost:8081/api/public/market-data/XAUUSD/candles?timeframe=H1&count=24"
```

**Response:**
```json
{
  "candles": [
    {
      "time": "2025-12-17T23:00:00",
      "open": 4365.50,
      "high": 4370.00,
      "low": 4363.00,
      "close": 4368.50,
      "volume": 12345
    },
    ...
  ]
}
```

## Supported Symbols

### Forex Pairs
- EURUSD → EURUSD=X
- GBPUSD → GBPUSD=X
- USDJPY → USDJPY=X
- USDCHF → USDCHF=X
- AUDUSD → AUDUSD=X
- USDCAD → USDCAD=X
- NZDUSD → NZDUSD=X

### Commodities
- XAUUSD → GC=F (Gold Futures)

### Crypto
- BTCUSD → BTC-USD
- ETHUSD → ETH-USD

## Timeframes

| MT5 Style | Yahoo Finance | Description |
|-----------|---------------|-------------|
| M1 | 1m | 1 minute |
| M5 | 5m | 5 minutes |
| M15 | 15m | 15 minutes |
| M30 | 30m | 30 minutes |
| H1 | 1h | 1 hour |
| H4 | 4h | 4 hours |
| D1 | 1d | 1 day |
| W1 | 1wk | 1 week |
| MN1 | 1mo | 1 month |

## Installation

The feature requires the `yfinance` library:

```bash
pip install yfinance
```

**Already installed!** ✅

## Testing

Run the test script to verify functionality:

```bash
python scripts/test_market_data.py
```

**Expected output:**
```
Market data service available: True

=== Testing Tick Data ===
Fetching tick for XAUUSD...
  ✅ Bid: 4367.9816, Ask: 4368.4184

Fetching tick for EURUSD...
  ✅ Bid: 1.1746, Ask: 1.1747

=== Testing Candle Data ===
Fetching candles for XAUUSD (M1, 10 candles)...
  ✅ Got 10 candles
  Last candle: O=4368.60, H=4369.30, L=4367.50, C=4368.50
```

## Benefits

### Before (Account Required)
- ❌ Must connect MT5/cTrader account to see charts
- ❌ 404 errors if no account connected
- ❌ Can't demo the platform without credentials

### After (Free Data Available)
- ✅ View charts without any account
- ✅ Demo the platform immediately
- ✅ No 404 errors on public endpoints
- ✅ Fallback when account disconnected

## Frontend Integration

The frontend should:

1. **Try account-specific endpoint first** (if account connected)
   ```
   GET /api/accounts/{account_id}/candles
   ```

2. **Fallback to public endpoint** (if no account or 404)
   ```
   GET /api/public/market-data/{symbol}/candles
   ```

This ensures:
- Best data quality when account connected (real broker data)
- Graceful fallback when no account (free Yahoo Finance data)
- No 404 errors for users

## Limitations

### Data Quality
- **Bid/Ask Spread**: Estimated (0.01% of price), not real broker spread
- **Update Frequency**: ~1 second cache, not tick-by-tick
- **Historical Data**: Limited by Yahoo Finance availability
  - Minute data: Last 7 days
  - Hourly data: Last 60 days
  - Daily data: Last 1 year
  - Weekly data: Last 2 years
  - Monthly data: Last 5 years

### Symbol Coverage
- Only symbols mapped in `SYMBOL_MAP` are supported
- Some exotic pairs may not be available
- Data quality varies by symbol

## Future Enhancements

1. **Add more symbols** - Expand SYMBOL_MAP
2. **Multiple data sources** - Add Alpha Vantage, Twelve Data as fallbacks
3. **WebSocket support** - Real-time streaming for public data
4. **Data quality indicator** - Show "Live" vs "Demo" data in UI
5. **Caching layer** - Redis cache for better performance

## Files Created/Modified

### Created:
1. `backend/market_data_service.py` - Market data service
2. `scripts/test_market_data.py` - Test script

### Modified:
1. `backend/app.py` - Added public endpoints (lines 3781-3833)

## Dependencies

- `yfinance>=0.2.66` - Yahoo Finance API wrapper
- `pandas>=1.3.0` - Data manipulation (installed with yfinance)

## Summary

✅ **Users can now view charts without connecting any trading account!**
✅ **No more 404 errors on market data endpoints!**
✅ **Free, real-time data from Yahoo Finance!**

