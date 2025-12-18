# Chart Axes Always Visible Fix

## Problem
- X-axis (time) and Y-axis (price) sometimes not visible on small charts
- When chart is resized or in different browser sizes, axes could be cut off
- Both fullscreen and non-fullscreen charts affected

## Root Cause
- Minimum chart dimensions too small (300px x 250px)
- No enforcement of minimum dimensions in Chart component
- Chart library not explicitly configured to always show axes

## Solution

### 1. Increased Minimum Chart Dimensions

**CSS Changes** (`styles.css`):

#### Chart Wrapper (Lines 1123-1136)
```css
/* OLD */
min-width: 300px;
min-height: 250px;

/* NEW */
min-width: 400px; /* Increased to ensure axes are always visible */
min-height: 300px; /* Increased to ensure time axis is visible */
```

#### Chart Content (Lines 1224-1237)
```css
/* OLD */
.chart-content {
  min-height: 200px;
}

/* NEW */
.chart-content {
  min-height: 250px; /* Ensure enough space for time axis */
  min-width: 350px; /* Ensure enough space for price axis */
}

.chart-content > div {
  min-width: 350px; /* Ensure chart canvas respects minimum width */
  min-height: 250px; /* Ensure chart canvas respects minimum height */
}
```

### 2. Enforced Minimum Dimensions in Chart Component

**JavaScript Changes** (`Chart.jsx`):

#### Initial Chart Creation (Lines 81-94)
```javascript
// Enforce minimum dimensions to ensure axes are always visible
const MIN_WIDTH = 350
const MIN_HEIGHT = 250

const width = Math.max(container.clientWidth || 800, MIN_WIDTH)
const height = Math.max(container.clientHeight || 400, MIN_HEIGHT)
```

#### Resize Handler (Lines 337-354)
```javascript
const handleResize = () => {
  // Enforce minimum dimensions to ensure axes are always visible
  const MIN_WIDTH = 350
  const MIN_HEIGHT = 250
  
  const width = Math.max(chartContainerRef.current.clientWidth, MIN_WIDTH)
  const height = Math.max(chartContainerRef.current.clientHeight, MIN_HEIGHT)
  
  chartRef.current.applyOptions({ width, height })
}
```

### 3. Explicit Axis Visibility Configuration

**Chart Options** (`Chart.jsx` Lines 114-138):
```javascript
timeScale: {
  visible: true, // Ensure time axis is always visible
  timeVisible: true,
  borderVisible: true,
  fixLeftEdge: false,
  fixRightEdge: false,
}

rightPriceScale: {
  visible: true, // Ensure price axis is always visible
  alignLabels: true,
  borderVisible: true,
  autoScale: true,
}
```

## Minimum Dimensions Summary

| Element | Minimum Width | Minimum Height |
|---------|--------------|----------------|
| Chart Wrapper | 400px | 300px |
| Chart Content | 350px | 250px |
| Chart Canvas | 350px | 250px |
| JavaScript Enforcement | 350px | 250px |

## Results

### Before ❌
- Axes could be cut off on small charts
- Time axis sometimes hidden
- Price axis sometimes not visible
- Inconsistent behavior across sizes

### After ✅
- **X-axis (time) always visible** - minimum 250px height
- **Y-axis (price) always visible** - minimum 350px width
- Works in fullscreen and non-fullscreen
- Works regardless of browser window size
- Consistent, predictable behavior

## Files Modified

1. **`frontend/src/styles.css`**
   - Lines 1123-1136: Increased chart wrapper minimums
   - Lines 1224-1237: Added chart content minimums

2. **`frontend/src/components/Chart.jsx`**
   - Lines 81-94: Enforced minimums on init
   - Lines 337-354: Enforced minimums on resize
   - Lines 114-138: Explicit axis visibility

## Testing Scenarios

✅ **Small Chart**: Axes visible even at minimum size
✅ **Large Chart**: Axes visible and properly scaled
✅ **Fullscreen**: Axes visible regardless of browser size
✅ **Browser Maximized**: Axes visible
✅ **Browser Windowed**: Axes visible
✅ **Resize**: Axes remain visible during resize

## Technical Details

### Why 350px x 250px?
- **350px width**: Enough for price axis (60-80px) + meaningful chart data
- **250px height**: Enough for time axis (30-40px) + meaningful price range

### Enforcement Layers
1. **CSS**: `min-width` and `min-height` on wrapper and content
2. **JavaScript**: `Math.max()` enforcement in Chart component
3. **Library**: Explicit `visible: true` on axis options

This triple-layer approach ensures axes are **always visible** no matter what! 🎯

