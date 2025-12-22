# Order Flow Volume Implementation

## Current Status: Broker Volume Only (MT5 & cTrader)

Finage API has been **removed** due to cost. The system now uses **broker-provided volume data only**.

---

## Volume Sources

### **MT5 Accounts**
- **Source**: `mt5.copy_rates_from_pos()` - Real MT5 bar data
- **Volume Type**: 
  - `real_volume` for stocks/futures (actual traded size)
  - `tick_volume` for forex/CFDs (tick count per bar)
- **How it works**:
  - Background thread polls MT5 every 100ms
  - Extracts volume from current 1-minute bar
  - Distributes volume proportionally across ticks based on direction
  - Aggregates by price level for footprint chart

**Volume Formula:**
```python
bar_volume = real_volume if real_volume > 0 else tick_volume
tick_volume = bar_volume / tick_count_in_bar
```

### **cTrader Accounts**
- **Source**: Tick counting from `ProtoOASpotEvent`
- **Volume Type**: Simple tick count (1 per tick)
- **How it works**:
  - Receives spot events from cTrader Open API
  - Each price update = 1 volume unit
  - Aggregates by price level and direction
  - Can be enhanced with `ProtoOATrendbar` for real tick volume

**Volume Formula:**
```python
tick_volume = 1  # Simple counting
```

---

## Data Accuracy

| Broker | Volume Type | Accuracy | Notes |
|--------|-------------|----------|-------|
| **MT5** | tick_volume | ✅ Good | Standard MT5 volume indicator |
| **MT5** | real_volume | ✅ High | Only for stocks/futures |
| **cTrader** | tick_count | ⚠️ Basic | Simple counting, can be improved |

---

## Footprint Chart Data Structure

Each minute contains:
```json
{
  "time": 1703260800,
  "open": 2650.50,
  "high": 2651.00,
  "low": 2650.25,
  "close": 2650.75,
  "buy_volume": 150,
  "sell_volume": 120,
  "price_levels": {
    "2650.50": {"bid_vol": 30, "ask_vol": 45},
    "2650.75": {"bid_vol": 25, "ask_vol": 50},
    "2651.00": {"bid_vol": 20, "ask_vol": 55}
  }
}
```

**Key Points:**
- `buy_volume` / `sell_volume`: Total volume classified by tick direction
- `price_levels`: Bid/ask volume at each specific price
- Volume is **real MT5 volume** for MT5 accounts
- Volume is **tick count** for cTrader accounts

---

## Future Enhancements (Optional)

### **1. cTrader Trend Bars**
Subscribe to `ProtoOAGetTrendbarsRes` to get actual tick volume per bar:
```python
# In cTrader adapter
def _handle_trendbar(self, trendbar_msg):
    bar_volume = trendbar_msg.volume  # Real tick volume from cTrader
```

### **2. Finage API (If Budget Allows)**
- Real traded volume for forex/CFDs
- More accurate than tick counting
- Requires paid API subscription

### **3. CoinAPI for Crypto**
- Real exchange volume for crypto pairs
- Tick-by-tick trade data
- Requires API subscription

---

## Configuration

No configuration needed - volume source is automatically selected based on broker:
- **MT5 connected** → Uses MT5 volume
- **cTrader connected** → Uses tick counting

---

## Troubleshooting

### Order Flow chart shows "Waiting for tick data"
**Causes:**
1. Broker not connected
2. Symbol not subscribed
3. No price updates from broker

**Solutions:**
1. Check broker connection in Accounts section
2. Wait 1-2 minutes for data to accumulate
3. Check backend logs for errors

### Volume numbers seem low
**For cTrader:** This is normal - using tick counting (1 per tick)
**For MT5:** Check if symbol has real_volume (stocks/futures) or tick_volume (forex)

---

## Technical Details

### MT5 Tick Collection Thread
- **Poll Rate**: 100ms
- **Data Source**: `mt5.copy_rates_from_pos(symbol, TIMEFRAME_M1, 0, 1)`
- **Volume Extraction**: `bar['tick_volume']` or `bar['real_volume']`
- **Auto-start**: Triggered when `get_footprint_data()` is called

### cTrader Spot Events
- **Data Source**: `ProtoOASpotEvent` messages
- **Subscription**: `ProtoOASubscribeSpotsReq` per symbol
- **Auto-subscribe**: Triggered when `get_footprint_data()` is called
- **Volume**: 1 per spot event

---

## Files Modified

- `core/mt5_adapter.py` - MT5 volume collection
- `core/ctrader_adapter.py` - cTrader tick counting
- `backend/order_flow_ws.py` - WebSocket streaming
- `frontend/src/components/OrderFlowChart.jsx` - Footprint rendering

---

**Last Updated**: December 22, 2025
**Status**: ✅ Working with broker volume only
