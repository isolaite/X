# Market Data Providers Guide

## Overview

The system supports **4 market data providers** for free real-time and historical data:

1. **Twelve Data** (Primary) - 800 calls/day free
2. **Alpha Vantage** (Fallback) - 25 calls/day free  
3. **Yahoo Finance** (Fallback) - Rate limited
4. **OANDA** (Forex only) - Unlimited free

The system automatically tries providers in order until one succeeds.

---

## Provider Comparison

| Provider | Free Tier | Symbols | API Key Required | Best For |
|----------|-----------|---------|------------------|----------|
| **Twelve Data** | 800 calls/day | Stocks, Forex, Crypto, Commodities | ✅ Yes | Primary use |
| **Alpha Vantage** | 25 calls/day | Stocks, Forex, Crypto | ✅ Yes | Fallback |
| **Yahoo Finance** | Rate limited | Stocks, Forex, Crypto, Commodities | ❌ No | Fallback |
| **OANDA** | Unlimited | Forex only | ❌ No | Forex fallback |

---

## Setup Instructions

### 1. Twelve Data (Recommended Primary)

**Get API Key:**
1. Go to https://twelvedata.com/
2. Sign up for free account
3. Get your API key from dashboard
4. Free tier: 800 API calls/day, 8 calls/minute

**Configure:**
Add to `backend/.env`:
```bash
TWELVE_DATA_API_KEY=your_api_key_here
```

**Supported Symbols:**
- Forex: EUR/USD, GBP/USD, USD/JPY, etc.
- Commodities: XAU/USD (Gold), XAG/USD (Silver)
- Crypto: BTC/USD, ETH/USD
- Stocks: AAPL, GOOGL, etc.

---

### 2. Alpha Vantage (Recommended Fallback)

**Get API Key:**
1. Go to https://www.alphavantage.co/
2. Click "Get Your Free API Key Today"
3. Fill out form (no credit card required)
4. Free tier: 25 API calls/day, 5 calls/minute

**Configure:**
Add to `backend/.env`:
```bash
ALPHA_VANTAGE_API_KEY=your_api_key_here
```

**Supported Symbols:**
- Forex: EUR/USD, GBP/USD, USD/JPY, etc.
- Crypto: BTC, ETH (via DIGITAL_CURRENCY endpoints)
- Stocks: All US stocks

**Note:** Gold (XAUUSD) not directly supported

---

### 3. Yahoo Finance (No Setup Required)

**No API key needed!** Already configured.

**Limitations:**
- Rate limited (varies by IP)
- Can get 429 errors if too many requests
- Less reliable than paid APIs

**Supported Symbols:**
- Forex: EURUSD=X, GBPUSD=X, etc.
- Commodities: GC=F (Gold Futures)
- Crypto: BTC-USD, ETH-USD
- Stocks: All major exchanges

---

### 4. OANDA (Forex Only)

**No API key needed!** Already configured.

**Limitations:**
- Forex pairs only
- Limited historical data on free tier
- Tick data only (no candles in current implementation)

**Supported Symbols:**
- EUR_USD, GBP_USD, USD_JPY, etc.

---

## Configuration File

Add API keys to `backend/.env`:

```bash
# Market Data Providers
TWELVE_DATA_API_KEY=your_twelve_data_key_here
ALPHA_VANTAGE_API_KEY=your_alpha_vantage_key_here

# Optional: Set preferred provider order (comma-separated)
# MARKET_DATA_PROVIDERS=twelve_data,alpha_vantage,yahoo_finance,oanda
```

---

## How It Works

### Automatic Fallback

The system tries providers in this order:
1. **Twelve Data** (if API key configured)
2. **Alpha Vantage** (if API key configured)
3. **Yahoo Finance** (always available)
4. **OANDA** (forex only)

If one provider fails, it automatically tries the next.

### Example Flow

```
User requests XAUUSD chart
  ↓
Try Twelve Data → Success! ✅
  ↓
Return data from Twelve Data
```

```
User requests EURUSD chart
  ↓
Try Twelve Data → Rate limit exceeded ❌
  ↓
Try Alpha Vantage → Success! ✅
  ↓
Return data from Alpha Vantage
```

```
User requests BTCUSD chart
  ↓
Try Twelve Data → No API key ❌
  ↓
Try Alpha Vantage → No API key ❌
  ↓
Try Yahoo Finance → Success! ✅
  ↓
Return data from Yahoo Finance
```

---

## Testing

Test the providers:

```bash
python scripts/test_market_data.py
```

Expected output:
```
Market data service initialized with providers: twelve_data, alpha_vantage, yahoo_finance, oanda

=== Testing Tick Data ===
Fetching tick for XAUUSD...
  ✅ Bid: 2650.12, Ask: 2650.38 (from twelve_data)

Fetching tick for EURUSD...
  ✅ Bid: 1.0850, Ask: 1.0851 (from twelve_data)
```

---

## Switching Providers

### Method 1: Change Priority Order

Edit `backend/market_data_service.py`:

```python
# Change provider order
self.providers = [
    AlphaVantageProvider('alpha_vantage'),  # Try Alpha Vantage first
    TwelveDataProvider('twelve_data'),
    YahooFinanceProvider('yahoo_finance'),
    OANDAProvider('oanda'),
]
```

### Method 2: Disable Providers

Remove API keys from `.env` to disable providers:

```bash
# Disable Twelve Data
# TWELVE_DATA_API_KEY=...

# Disable Alpha Vantage  
# ALPHA_VANTAGE_API_KEY=...
```

---

## Troubleshooting

### "No market data providers available"
**Solution:** Add at least one API key to `.env`

### "429 Too Many Requests"
**Solution:** 
- Wait for rate limit to reset
- Add API keys for Twelve Data or Alpha Vantage
- They have higher rate limits

### "No provider could fetch tick for XAUUSD"
**Solution:**
- Check API keys are valid
- Check internet connection
- Try different symbol (EURUSD)

### Provider not working
**Check logs:**
```
2025-12-18 - Market data service initialized with providers: twelve_data
```

If provider missing from list, check:
1. API key in `.env`
2. Restart backend after adding key

---

## Recommendations

### For Development/Testing
- Use **Yahoo Finance** (no setup)
- Or get free **Twelve Data** key (800 calls/day)

### For Production
- Use **Twelve Data** (primary)
- Add **Alpha Vantage** (fallback)
- Keep **Yahoo Finance** (last resort)

### For High Volume
- Consider paid tiers:
  - Twelve Data: $79/month for 8000 calls/day
  - Alpha Vantage: $49/month for 500 calls/day

---

## Files

- `backend/market_data_providers.py` - Provider implementations
- `backend/market_data_service.py` - Multi-provider service
- `backend/.env` - API key configuration
- `scripts/test_market_data.py` - Test script

