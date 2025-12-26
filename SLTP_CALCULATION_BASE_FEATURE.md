# S/L & T/P Calculation Base Feature

## Overview
Added a new feature that allows users to configure whether right-click S/L and T/P increments are calculated from the **entry price** (default) or the **current profit point** of the open trade.

## User Problem Solved
Previously, when users right-clicked to adjust S/L or T/P by an increment (e.g., +5 or -5), the adjustment was always relative to the entry price. This made it difficult to place T/P or S/L in relation to the actual open trade's profit/loss state, especially when trades were already in profit or significant loss.

Now users can toggle between:
- **Entry Price** (default): Increments are calculated from the trade's entry price
- **Current Profit**: Increments are calculated from the current profit point, making it easier to adjust T/P/S/L relative to the trade's actual status

## Changes Made

### 1. Frontend State Management (Home.jsx)
- Added new state variable: `slTpCalculationBase` 
  - Default: `'entry'`
  - Options: `'entry'` or `'profit'`
  - Persisted to localStorage
  - Syncs with Settings component via custom events

```javascript
const [slTpCalculationBase, setSlTpCalculationBase] = useState(() => {
  const saved = localStorage.getItem('slTpCalculationBase')
  return saved || 'entry'
})
```

- Added event listeners for Settings sync:
  - `slTpCalculationBaseChanged` event
  - `storage` event for cross-tab sync

### 2. Settings UI (Settings.jsx)
- New dropdown setting: "Calculation Base for Quick-increment"
- Location: Settings > S/L & T/P section
- Options:
  - `Entry Price` - Calculate increments from trade entry price
  - `Current Profit` - Calculate increments from current trade profit point

```javascript
<select value={slTpCalculationBase} onChange={(e) => setSlTpCalculationBase(e.target.value)}>
  <option value="entry">Entry Price</option>
  <option value="profit">Current Profit</option>
</select>
```

### 3. Core Logic Updates

#### handleSlTpEdit Function (Currency Mode)
Modified to check `slTpCalculationBase` when calculating S/L/T/P from currency amounts:

```javascript
let basePrice = trade.price_open
if (slTpCalculationBase === 'profit') {
  const currentProfit = parseFloat(trade.profit) || 0
  basePrice = profitToPrice(trade, currentProfit)
}
// Then use basePrice instead of trade.price_open for calculations
```

#### Right-Click Handlers (TP & SL)
Updated 4 right-click context menu handlers to respect `slTpCalculationBase`:

1. **BUY Trade TP Handler** - Currency mode
2. **BUY Trade SL Handler** - Currency mode  
3. **SELL Trade TP Handler** - Currency mode
4. **SELL Trade SL Handler** - Currency mode

Each now:
- Checks `slTpCalculationBase === 'profit'` to determine the base amount
- Uses `profitToPrice()` helper to convert profit amounts to prices
- Calculates increments relative to either entry price or current profit

### 4. Calculation Logic

**Entry Price Mode (default):**
```
New TP for BUY trade = entry_price + increment
New SL for BUY trade = entry_price - increment
```

**Profit Mode:**
```
New TP for BUY trade = current_profit_price + increment
New SL for BUY trade = current_profit_price - increment
```

Where `current_profit_price = profitToPrice(trade, current_profit)`

## Feature Behavior

### Currency Display Mode
When display is set to "Currency (e.g. +5)":
- Right-click TP: Adds increment (default +5) from base
- Right-click SL: Subtracts increment (default -5) from base
- Base is determined by `slTpCalculationBase` setting

### Price Display Mode
When display is set to "Price (absolute)":
- Calculation base affects the starting point for new S/L/T/P
- If S/L/T/P already exists: increments stack
- If S/L/T/P doesn't exist: starts from base (entry or profit)

## Default Values
- **Increment Amount**: 5 (configurable in Settings)
- **Calculation Base**: Entry Price (configurable in Settings)
- TP increment: +5
- SL increment: -5

## LocalStorage Keys
- `slTpIncrement` - The increment amount
- `slTpCalculationBase` - The calculation base ('entry' or 'profit')
- `slTpDisplayMode` - The display mode ('currency' or 'price')

## Event System
- `slTpCalculationBaseChanged` - Fired when user changes setting in Settings
- Settings component → Home component (via window event)
- Syncs across browser tabs (via storage event)

## Files Modified
1. **frontend/src/components/Home.jsx**
   - Added state for `slTpCalculationBase`
   - Updated event listeners
   - Modified `handleSlTpEdit()` to use calculation base
   - Updated 4 right-click handlers for S/L and T/P

2. **frontend/src/components/Settings.jsx**
   - Added state for `slTpCalculationBase`
   - Added effect to persist setting and dispatch events
   - Added new dropdown UI in S/L & T/P section

## Testing
To test this feature:

1. Open Settings and navigate to S/L & T/P section
2. Ensure "Calculation Base for Quick-increment" is visible
3. Default should be "Entry Price"
4. Switch to "Current Profit" and save
5. Open a trade with some profit/loss
6. Right-click on TP button - should increment from current profit point
7. Right-click on SL button - should decrement from current profit point
8. Switch back to "Entry Price" in settings
9. Right-click on TP button - should increment from entry price
10. Verify setting persists after page refresh (localStorage)

## UX Benefits
- **Traders in profit**: Can easily set T/P above current profit with +5 increments
- **Traders in loss**: Can easily set S/L below current loss point with -5 increments  
- **Quick adjustments**: No need to manually calculate based on entry price
- **Flexibility**: Users can switch between modes based on their trading style
