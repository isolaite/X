# Input Field Fix - Increment Amount Inputs

## Problem
When trying to change the S/L and T/P increment amounts in Settings, the value 0 would get stuck in the input field and could not be removed. This prevented users from modifying these settings.

### Root Cause
The `onChange` handler was using:
```jsx
onChange={(e) => setSlIncrement(parseFloat(e.target.value || 0))}
```

When the user tried to clear the field:
1. User deletes text → `e.target.value` becomes `""`
2. Empty string `""` is falsy, so `("" || 0)` evaluates to `0`
3. `parseFloat(0)` returns `0`
4. State is immediately set to `0`
5. Input displays `0` again
6. User cannot continue typing because state resets after each keystroke

## Solution
Modified both increment inputs (S/L and T/P) in Settings.jsx to properly handle empty strings:

```jsx
onChange={(e) => {
  const val = e.target.value
  setSlIncrement(val === '' ? '' : parseFloat(val))
}}
onBlur={(e) => {
  if (e.target.value === '') {
    setSlIncrement(-5) // Reset to default
  }
}}
```

### How it works:
1. **onChange**: Allows empty strings to pass through temporarily so user can continue typing. Only parses valid numbers.
2. **onBlur**: When user clicks away, if field is empty, resets to default value (-5 for S/L, +5 for T/P)
3. **User flow**:
   - Click field with value "-5"
   - Select all and delete → field now empty, state holds ""
   - Type new value like "-10" → state updates to -10
   - Click away → value persists
   - Click away with empty field → resets to default

## Files Modified
- `frontend/src/components/Settings.jsx`
  - S/L Quick-increment Amount input (line ~363)
  - T/P Quick-increment Amount input (line ~400)

## Notes
- Messages.jsx TP/SL inputs already use `type="text"` so they don't have this issue
- No changes needed to Home.jsx or other components
- Default values: S/L = -5, T/P = +5 (matching original defaults)
