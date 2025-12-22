# Instructions to Remove TP/SL Input Fields

The files have duplicate sections making automated edits difficult. Here's what needs to be changed:

## Files to Edit
1. `frontend/src/components/Home.jsx`
2. `frontend/src/components/Messages.jsx`

## Changes Needed (Apply to BOTH files)

### For TP Button (appears twice in each file)

**Find this onClick handler:**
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
  // Left-click: subtract -5 from TP
  await handleSlTpEdit(trade, 'tp', -5, isTradingLive, true)
}}
```

**Find this onContextMenu handler (for TP):**
```javascript
onContextMenu={async (e) => {
  e.preventDefault()
  e.stopPropagation()
  // Increment TP by $5 (or price equivalent)
  const priceIncrement = getPriceEquivalent(trade, 5)
  // ... lots of calculation code ...
  await handleSlTpEdit(trade, 'tp', newTp.toFixed(2), isTradingLive, true)
  return false
}}
```

**Replace with:**
```javascript
onContextMenu={async (e) => {
  e.preventDefault()
  e.stopPropagation()
  // Right-click: add +5 to TP
  await handleSlTpEdit(trade, 'tp', 5, isTradingLive, true)
  return false
}}
```

### For SL Button (appears twice in each file)

**Find this onClick handler:**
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
  // Left-click: subtract -5 from SL
  await handleSlTpEdit(trade, 'sl', -5, isTradingLive, true)
}}
```

**Find this onContextMenu handler (for SL):**
```javascript
onContextMenu={async (e) => {
  e.preventDefault()
  e.stopPropagation()
  // Decrement SL by $5 (or price equivalent) - make it more negative
  const priceDecrement = getPriceEquivalent(trade, 5)
  // ... lots of calculation code ...
  await handleSlTpEdit(trade, 'sl', newSl.toFixed(2), isTradingLive, true)
  return false
}}
```

**Replace with:**
```javascript
onContextMenu={async (e) => {
  e.preventDefault()
  e.stopPropagation()
  // Right-click: add +5 to SL
  await handleSlTpEdit(trade, 'sl', 5, isTradingLive, true)
  return false
}}
```

### Remove Input Field Conditionals

**Find sections like this (for both TP and SL):**
```javascript
{editingSlTp[trade.ticket]?.field === 'tp' ? (
  <input
    type="text"
    className="trade-sl-tp-input"
    // ... lots of input props ...
  />
) : (
  <button
    // ... button code ...
  </button>
)}
```

**Replace with just the button:**
```javascript
<button
  // ... button code ...
</button>
```

## Summary
- Remove all `{editingSlTp[trade.ticket]?.field === 'tp' ? ( <input... /> ) : ( <button> )}` conditionals
- Keep only the `<button>` part
- Update `onClick` handlers to send `-5`
- Update `onContextMenu` handlers to send `+5`
- Do this for BOTH TP and SL sections
- Do this in BOTH Home.jsx and Messages.jsx files

This will:
- Remove input fields completely
- Left-click = -5 adjustment
- Right-click = +5 adjustment
- Backend handles the rest
