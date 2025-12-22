# Horizontal DOM Widget - Implementation Guide

## Overview
The Horizontal DOM (Depth of Market) widget provides instant visualization of market liquidity (supply & demand) in a compact horizontal format, perfect for scalpers who need quick insights without a vertical ladder.

---

## What It Shows

### 1. **Sell Button (Left)**
- **Price**: Best Bid price (where market sell orders execute)
- **Action**: Click to execute market sell order

### 2. **Buy Button (Right)**
- **Price**: Best Ask price (where market buy orders execute)
- **Action**: Click to execute market buy order

### 3. **Left Blue Bar (Demand/Support)**
- **Value**: Sum of bid volumes from levels 2-11 (next 10 levels below best bid)
- **Meaning**: Buy limit orders waiting below current price
- **Interpretation**: Acts as support - higher numbers = stronger support

### 4. **Center Gray Box (Top of Book)**
- **Left Number (Red)**: Best Ask volume - aggressive sellers at current price
- **Right Number (Blue)**: Best Bid volume - aggressive buyers at current price
- **Ratio**: Shows immediate buying/selling pressure
- **Example**: `35 : 8` means sellers (35) overpowering buyers (8) → downward pressure

### 5. **Right Red Bar (Supply/Resistance)**
- **Value**: Sum of ask volumes from levels 2-11 (next 10 levels above best ask)
- **Meaning**: Sell limit orders waiting above current price
- **Interpretation**: Acts as resistance - higher numbers = stronger resistance

---

## Current Integration

### **Trade Page (Home.jsx)**
✅ **Location**: Below the chart, above the footer
✅ **Features**:
- Full-width display
- Matches chart theme (dark/light)
- Hidden when chart is fullscreen
- Real-time updates every 2 seconds

### **Usage**:
```jsx
<HorizontalDOM
  accountId={accountId}
  symbol="XAUUSD"
  theme="dark"
  compact={false}
/>
```

---

## Data Source

### **Backend WebSocket**
- **Endpoint**: `/api/ws/{account_id}/order_flow?symbol=XAUUSD`
- **Update Frequency**: 2 seconds (optimized for performance)
- **Data Structure**:
```json
{
  "dom": {
    "bids": [
      {"price": 2650.50, "volume": 35},
      {"price": 2650.45, "volume": 20},
      ...
    ],
    "asks": [
      {"price": 2650.55, "volume": 8},
      {"price": 2650.60, "volume": 15},
      ...
    ]
  }
}
```

### **cTrader Integration**
- Uses existing `ProtoOASpotEvent` subscription
- Extracts bid/ask arrays from spot events
- Aggregates depth from levels 2-11

### **MT5 Integration**
- Uses `symbol_info_tick()` for best bid/ask
- Can be enhanced with Level 2 data if available
- Currently shows estimated depth

---

## Component Props

| Prop | Type | Default | Description |
|------|------|---------|-------------|
| `accountId` | string | required | Connected broker account ID |
| `symbol` | string | `'XAUUSD'` | Trading symbol to display |
| `theme` | string | `'dark'` | Theme: 'dark' or 'light' |
| `compact` | boolean | `false` | Compact mode for smaller spaces |

---

## Styling Features

### **Visual Indicators**
- **Blue bars**: Demand/Buy pressure
- **Red bars**: Supply/Sell pressure
- **Dynamic width**: Bars scale based on relative depth
- **Hover effects**: Pulse animation on liquidity bars
- **Tooltips**: Show exact volume on hover

### **Responsive Design**
- Desktop: Horizontal layout
- Mobile: Stacks vertically
- Compact mode: Reduced padding and font sizes

---

## Trading Insights

### **How to Read the Widget**

1. **Imbalanced Liquidity**
   - Blue bar >> Red bar = Strong support, likely bounce
   - Red bar >> Blue bar = Strong resistance, likely rejection

2. **Top of Book Battle**
   - High bid volume (blue number) = Buyers defending price
   - High ask volume (red number) = Sellers defending price
   - Ratio change = Shift in market sentiment

3. **Breakout Potential**
   - Low resistance (small red bar) = Easier to break up
   - Low support (small blue bar) = Easier to break down

### **Example Scenarios**

**Bullish Setup:**
```
Demand: 150 | Supply: 35 : 8 | Supply: 50
```
- Strong support (150)
- Weak resistance (50)
- Buyers dominating top of book (35 vs 8)
- **Action**: Look for long entries

**Bearish Setup:**
```
Demand: 40 | Supply: 8 : 45 | Supply: 180
```
- Weak support (40)
- Strong resistance (180)
- Sellers dominating top of book (45 vs 8)
- **Action**: Look for short entries

---

## Future Enhancements

### **Planned Features**
1. ✅ Add to trade page below chart
2. ⏳ Add as indicator option in chart settings
3. ⏳ Integrate into ChartsView for multi-chart support
4. ⏳ Add click-to-trade functionality on Buy/Sell buttons
5. ⏳ Historical depth tracking and alerts
6. ⏳ Depth imbalance alerts (e.g., "Support 3x stronger than resistance")

### **Advanced Features**
- **Depth Heatmap**: Color-coded depth levels
- **Volume Profile**: Show volume distribution across price levels
- **Cumulative Delta**: Track net buying/selling pressure over time
- **Smart Alerts**: Notify when depth imbalances exceed thresholds

---

## Files Created

1. **`frontend/src/components/HorizontalDOM.jsx`** - Main component
2. **`frontend/src/components/HorizontalDOM.css`** - Styling
3. **`frontend/src/components/Home.jsx`** - Integration (trade page)

---

## Performance

- **WebSocket Updates**: 2 seconds (reduced from 500ms)
- **Rendering**: Only on data changes (no continuous animation)
- **Memory**: Minimal - only stores current DOM snapshot
- **CPU**: Low - simple bar width calculations

---

## Testing

1. **Connect MT5/cTrader account**
2. **Navigate to trade page**
3. **Observe DOM widget below chart**
4. **Verify**:
   - Best bid/ask prices update
   - Top of book volumes change
   - Depth bars scale dynamically
   - Theme matches chart theme

---

**Status**: ✅ Implemented on trade page
**Next**: Add as indicator option for charts page
