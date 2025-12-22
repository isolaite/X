# Manual Edit Instructions for TP/SL Input Field Removal

Due to duplicate sections in the files, automated edits keep failing. Here are the exact manual steps:

## File: Home.jsx

### Section 1: First TP Button (around line 1397-1405)

**Find:**
```javascript
onClick={(e) => {
  e.stopPropagation()
  // Only handle left-click
  if (e.button === 2 || e.which === 3) return
  setEditingSlTp(prev => ({
    ...prev,
    [trade.ticket]: { field: 'tp', value: '' }
  }))
}}
```

**Replace with:**
```javascript
onClick={async (e) => {
  e.stopPropagation()
  e.preventDefault()
  if (e.button === 2 || e.which === 3) return
  await handleSlTpEdit(trade, 'tp', -5, isTradingLive, true)
}}
```

### Section 2: First TP onContextMenu (around line 1406-1449)

**Find the entire onContextMenu block that has:**
- `const priceIncrement = getPriceEquivalent(trade, 5)`
- Lots of if/else logic
- `await handleSlTpEdit(trade, 'tp', newTp.toFixed(2), isTradingLive, true)`

**Replace entire block with:**
```javascript
onContextMenu={async (e) => {
  e.preventDefault()
  e.stopPropagation()
  await handleSlTpEdit(trade, 'tp', 5, isTradingLive, true)
  return false
}}
```

### Section 3: First SL Button onClick (search for SL version)

**Find:**
```javascript
onClick={(e) => {
  e.stopPropagation()
  // Only handle left-click
  if (e.button === 2 || e.which === 3) return
  setEditingSlTp(prev => ({
    ...prev,
    [trade.ticket]: { field: 'sl', value: '' }
  }))
}}
```

**Replace with:**
```javascript
onClick={async (e) => {
  e.stopPropagation()
  e.preventDefault()
  if (e.button === 2 || e.which === 3) return
  await handleSlTpEdit(trade, 'sl', -5, isTradingLive, true)
}}
```

### Section 4: First SL onContextMenu

**Find the SL onContextMenu block with:**
- `const priceDecrement = getPriceEquivalent(trade, 5)`
- Logic for currentSl
- `await handleSlTpEdit(trade, 'sl', newSl.toFixed(2), isTradingLive, true)`

**Replace entire block with:**
```javascript
onContextMenu={async (e) => {
  e.preventDefault()
  e.stopPropagation()
  await handleSlTpEdit(trade, 'sl', 5, isTradingLive, true)
  return false
}}
```

### Repeat for Second TP/SL Section

Around line 1816-1900, there's a second identical set of TP/SL buttons. Apply the same changes.

## File: Messages.jsx

Apply the exact same changes to Messages.jsx - it has the same structure.

## Optional: Remove Input Fields

If you also want to remove the input field conditionals:

**Find sections like:**
```javascript
{editingSlTp[trade.ticket]?.field === 'tp' ? (
  <input ... />
) : (
  <button>...</button>
)}
```

**Replace with just:**
```javascript
<button>...</button>
```

## Summary

For each TP and SL button (4 total in Home.jsx, 4 in Messages.jsx):
1. Change `onClick` to send `-5` instead of opening input
2. Change `onContextMenu` to send `5` instead of calculating price
3. Optionally remove input field conditionals

The backend is ready and will handle the `+5` / `-5` values correctly.
