# Styling Reference Documentation

This file documents the complete styling system used in this application. Use this as a reference when implementing similar styling in other applications.

## Table of Contents

1. [Design Tokens](#design-tokens)
2. [Theme System](#theme-system)
3. [Base Styles & Reset](#base-styles--reset)
4. [Component Styles](#component-styles)
5. [Responsive Design](#responsive-design)
6. [Z-Index Hierarchy](#z-index-hierarchy)
7. [Common Patterns & Utilities](#common-patterns--utilities)

---

## 1. Design Tokens

### Color System

The app uses CSS custom properties (variables) for theming. Colors are organized by purpose: background, text, borders, accents.

**Light Mode Colors:**
- Background: White (#ffffff) with subtle grey variations
- Text: Dark grey (#1f2937) with lighter greys for secondary text
- Borders: Light grey (#e5e7eb)
- Accent: Blue (#3b82f6) - primary action color

**Dark Mode Colors:**
- Background: Black (#000000) with light grey cards (#2a2a2a)
- Text: White (#ffffff) with grey variations
- Borders: Light grey (#4a4a4a)
- Accent: Blue (#3b82f6) - same as light mode

**Color Variables:**
- `--bg-color`: Main background color
- `--bg-secondary`: Secondary background (cards, panels)
- `--bg-tertiary`: Tertiary background (hover states, inputs)
- `--text-color`: Primary text color
- `--text-secondary`: Secondary text color (muted)
- `--text-muted`: Very muted text
- `--border-color`: Default border color
- `--border-hover`: Border color on hover
- `--shadow`: Default shadow color
- `--shadow-hover`: Shadow color on hover
- `--accent-color`: Primary accent color (blue)
- `--accent-hover`: Accent color on hover
- `--card-bg`: Background for cards and containers
- `--input-bg`: Background for input fields
- `--input-border`: Border color for inputs
- `--header-bg`: Background for header bar

### Typography

**Font Family:** `"Inter", "Segoe UI", system-ui, -apple-system, BlinkMacSystemFont, sans-serif`  
**Base Line Height:** `1.5`  
**Base Font Weight:** `400`

**Font Sizes:**
- Headings: 20px-28px (h1), 18px-24px (h2), 14px-16px (h3)
- Body: 14px (default)
- Small: 10px-12px (labels, badges)
- Large: 16px-18px (important values)

**Font Weights:**
- Normal: 400
- Medium: 500
- Semibold: 600
- Bold: 700

### Spacing System

Uses consistent spacing scale:
- **4px**: Very small gaps (icon spacing, tight layouts)
- **8px**: Small gaps (button padding, small margins)
- **12px**: Medium-small gaps (input padding, card spacing)
- **16px**: Medium gaps (section spacing, card margins)
- **20px**: Large gaps (page padding, major sections)
- **24px**: Very large gaps (page headers, major spacing)

**Border Radius:**
- **4px**: Small elements (buttons, badges)
- **6px**: Medium elements (inputs, cards)
- **8px**: Large elements (main cards, containers)
- **12px**: Very large elements (modals, login card)

### Shadows

Subtle shadows for depth:
- Default: `rgba(0, 0, 0, 0.05)` - very subtle
- Hover: `rgba(0, 0, 0, 0.1)` - slightly more visible
- Dark mode: `rgba(0, 0, 0, 0.5)` and `rgba(0, 0, 0, 0.7)`

**Shadow Usage:**
- Cards: `0 1px 2px` or `0 1px 3px`
- Hover states: `0 4px 12px`
- Modals: `0 20px 25px -5px, 0 10px 10px -5px`

---

## 2. Theme System

### Theme Implementation

Theme switching is done via `data-theme` attribute on `<html>` or `<body>`:
- Light mode: `<html data-theme="light">` or no attribute
- Dark mode: `<html data-theme="dark">`

Theme variables are defined in `:root` and `[data-theme="dark"]`. All components use CSS variables, so theme switching is automatic.

**Special Dark Mode Rules:**
- White backgrounds become light grey (#2a2a2a)
- Buttons stay white with black text for visibility
- Blue buttons keep white text
- Cards use light grey instead of white

---

## 3. Base Styles & Reset

### Reset

Standard CSS reset:
- `margin: 0, padding: 0` on all elements
- `box-sizing: border-box` (includes padding/border in width)

### Body

- `min-height: 100vh` (full viewport height)
- `background: var(--bg-color)`
- `color: var(--text-color)`
- Smooth transitions for theme switching

---

## 4. Component Styles

### Buttons

**Base class:** `.btn`

**Variants:**
- `.btn-primary`: Blue background, white text
- `.btn-secondary`: White background, dark text

**Common properties:**
- `padding: 10px 20px`
- `border-radius: 6px`
- `font-size: 14px`
- `font-weight: 500`
- `transition: all 0.2s`
- `cursor: pointer`

**Hover states:**
- Background color change
- Border color change
- Subtle shadow increase

### Inputs

**Base class:** `.input`

**Properties:**
- `padding: 10px 12px`
- `border: 1px solid var(--input-border)`
- `border-radius: 6px`
- `background: var(--input-bg)`
- `color: var(--text-color)`
- `font-size: 14px`

**Focus state:**
- `border-color: var(--accent-color)`
- `box-shadow: 0 0 0 3px rgba(59, 130, 246, 0.1)`

### Cards

**Base class:** `.card`

**Properties:**
- `background: var(--card-bg)`
- `border: 1px solid var(--border-color)`
- `border-radius: 8px`
- `padding: 20px`
- `margin-bottom: 16px`

Used for: Content containers, sections

### Header/Navbar

**Main header:** `.topbar`

**Properties:**
- `padding: 10px 16px` (thinner on small screens)
- `background: var(--header-bg, var(--card-bg))`
- `border: 1px solid var(--border-color)`
- `border-radius: 8px`
- `box-shadow: 0 1px 2px var(--shadow)`

**Navigation tabs:** `.nav-tab`
- `padding: 8px 16px`
- `border-radius: 6px`
- Active state: blue background (#eff6ff), blue text (#2563eb)

**Responsive behavior:**
- On screens < 1400px: Header becomes fixed position
- Logo and account controls move to absolute positions
- Navigation tabs move to top-right corner

### Pills/Badges

**Base class:** `.pill`

**Properties:**
- `padding: 4px 8px`
- `background: #f3f4f6`
- `border: 1px solid #d1d5db`
- `border-radius: 6px`
- `font-size: 11px`
- `font-weight: 500`

**Variants:**
- `.pill.danger`: Red hover state
- `.pill.active`: Active state styling
- `.pill.ghost`: Transparent background variant

### Charts

**Chart wrapper:** `.chart-wrapper`

**Properties:**
- `background: var(--card-bg)`
- `border: 1px solid var(--border-color)`
- `border-radius: 8px`
- `min-width: 300px`
- `min-height: 250px`
- `box-shadow: 0 1px 2px rgba(0, 0, 0, 0.05)`

**Fullscreen state:** `.chart-wrapper.fullscreen`
- `position: fixed`
- `width: 100vw, height: 100vh`
- `z-index: 10000`
- `border-radius: 0`

**Chart controls:** `.chart-btn`
- Small icon buttons (24x24px)
- Transparent background
- Border on hover

### Modals

**Modal overlay:** `.*-modal-overlay`

**Properties:**
- `position: fixed`
- `background: rgba(0, 0, 0, 0.5)` or `rgba(0, 0, 0, 0.7)`
- `z-index: 10005-10007` (varies by modal type)
- `display: flex`, centered

**Modal container:** `.*-modal`

**Properties:**
- `background: var(--card-bg)`
- `border-radius: 12px`
- `box-shadow: 0 20px 25px -5px var(--shadow)`
- `max-width: 500px-900px` (varies)
- `max-height: 80vh-90vh`

### Messages/Alerts

**Messages container:** `.messages`
- `position: fixed, bottom: 0`
- `background: #ffffff`
- `border-top: 1px solid #e5e7eb`
- `z-index: 10001`

**Alert container:** `.alerts-container`
- `position: fixed, top: 20px, right: 20px`
- `z-index: 1000`

**Alert variants:**
- `.alert.error`: Red border, red background tint
- `.alert.success`: Green border, green background tint

### Trading Components

**Stats bar:** `.stats-bar`
- `display: flex`
- `gap: 16px`
- `padding: 16px`
- `background: var(--card-bg)`

**Trade card:** `.trade-card`
- `display: flex`
- `padding: 12px`
- `background: #f9fafb`
- `border: 1px solid #e5e7eb`

**Trading bar:** `.trading-bar`
- `display: flex`
- `justify-content: space-between`
- `padding: 12px`

**Trade side buttons:** `.trade-side`
- `flex: 1`
- `text-align: center`
- `padding: 12px`
- Always black text for visibility

### Quotes/Settings Pages

**Page container:** `.quotes-page`, `.settings-page`
- `padding: 20px`
- `background: var(--card-bg)`
- `min-height: calc(100vh - 140px)`

**Category headers:** `.quotes-category-header`, `.settings-category-header`
- `padding: 4px 8px`
- `background: var(--bg-secondary)`
- `min-height: 32px`
- `cursor: pointer`

**Category items:** `.quotes-pair-item`, `.settings-item`
- `padding: 4px 8px`
- `background: var(--bg-secondary)`
- `border: 1px solid var(--border-color)`
- `border-radius: 4px`
- `min-height: 32px`

**Hover effects:**
- `background: var(--bg-tertiary)`
- `border-color: var(--accent-color)`
- `transform: translateY(-2px)` (quotes)
- Box-shadow increase

### Trading News

**News grid:** `.trading-news-grid`
- `display: grid`
- `grid-template-columns: repeat(auto-fill, minmax(280px, 1fr))`
- `gap: 16px`

**News widget:** `.trading-news-widget`
- `background: var(--bg-secondary)`
- `border: 1px solid var(--border-color)`
- `border-radius: 8px`
- `cursor: pointer`
- `transition: all 0.3s ease`

**Widget sizes:**
- `.trading-news-widget-small`: `grid-row: span 1`
- `.trading-news-widget-medium`: `grid-row: span 2`
- `.trading-news-widget-large`: `grid-column: span 2, grid-row: span 2`

**Hover effect:**
- `transform: translateY(-4px)`
- `box-shadow: 0 8px 16px rgba(0, 0, 0, 0.15)`
- `border-color: var(--accent-color)`

---

## 5. Responsive Design

### Breakpoints

**Primary breakpoint: 1400px**
- Header becomes fixed/absolute positioned
- Logo and controls move to corners
- Navigation tabs move to top-right

**Secondary breakpoint: 768px**
- Further size reductions
- Smaller padding/margins
- Adjusted font sizes

**Mobile breakpoint: 600px**
- Logo hidden on very small screens
- More space for account controls

### Media Query Pattern

```css
@media (max-width: 1400px) {
  /* Small screen styles */
}

@media (max-width: 768px) {
  /* Mobile styles */
}

@media (max-width: 600px) {
  /* Very small mobile styles */
}
```

### Responsive Patterns

1. **Header transformation:**
   - Large: Normal header with all elements
   - Small: Fixed logo (top-left) and controls (top-right)
   - Mobile: Logo hidden, controls only

2. **Grid layouts:**
   - Large: Multi-column grids
   - Medium: Fewer columns
   - Small: Single column

3. **Typography scaling:**
   - Headings: 24px → 20px → 16px
   - Body: 14px → 12px → 11px

4. **Spacing reduction:**
   - Padding: 20px → 16px → 12px
   - Gaps: 16px → 12px → 8px

---

## 6. Z-Index Hierarchy

Organized hierarchy for proper layering:

- **Base content:** `1` - Normal charts, cards, content
- **Dragging:** `10` - Charts being dragged
- **Alerts:** `1000` - Alert notifications
- **Context menus:** `10000` - Right-click menus
- **Fullscreen charts:** `10000` - Charts in fullscreen mode
- **Messages tabs:** `10003` - Bottom message tabs (always clickable)
- **Messages popup:** `10002` - Message popup overlay
- **Locked charts:** `10001` - Floating charts that are "locked"
- **Header elements:** `10001` - Logo, account controls (above charts)
- **Chart overlay controls:** `10003` - Buttons overlaid on charts
- **Trade controllers:** `10002-10004` - Floating trade control panels
- **Modals:** `10005-10007` - Chart selector: 10005, Indicators modal: 10006, Trading news modal: 10007
- **Connect account modal:** `10004`

---

## 7. Common Patterns & Utilities

### Flexbox Patterns

**Centered content:**
```css
display: flex;
align-items: center;
justify-content: center;
```

**Space between:**
```css
display: flex;
justify-content: space-between;
align-items: center;
```

**Column layout:**
```css
display: flex;
flex-direction: column;
gap: 16px;
```

### Transitions

- Standard transition: `all 0.2s`
- Smooth transitions: `all 0.3s ease`

Used for:
- Hover states
- Theme switching
- State changes

### Hover Effects

**Common hover patterns:**

**Buttons:**
- Background color change
- Border color change
- Slight shadow increase

**Cards/Items:**
- `background: var(--bg-tertiary)`
- `border: var(--accent-color)`
- `transform: translateY(-2px)` or `translateY(-4px)`
- Box-shadow increase

**Links:**
- Color change to accent color
- Underline (if applicable)

### Active States

**Active tab/button:**
- `background: #eff6ff` (light blue)
- `color: #2563eb` (blue)
- `border: accent color` (if applicable)

**Active indicator:**
- `background: rgba(59, 130, 246, 0.2)`
- `border: var(--accent-color)`

### Disabled States

**Disabled buttons:**
- `opacity: 0.5`
- `cursor: not-allowed`
- `pointer-events: none` (sometimes)

### Loading States

**Refreshing indicator:**
- Animation: `refreshBlink 0.3s ease-in-out`
- Opacity change: `1 → 0.7 → 1`

**Loading screen:**
- Centered content
- Brand dot + title
- Full viewport height

### Scrollbars

**Custom scrollbar styling:**
```css
scrollbar-width: thin;
scrollbar-color: var(--border-color) var(--bg-secondary);
```

**Webkit scrollbars:**
```css
::-webkit-scrollbar { width: 8px; }
::-webkit-scrollbar-track { background: var(--bg-secondary); }
::-webkit-scrollbar-thumb { background: var(--border-color); }
::-webkit-scrollbar-thumb:hover { background: var(--text-secondary); }
```

### Text Utilities

**.muted:** Secondary text color
```css
color: var(--text-secondary);
font-size: 14px;
```

**Text truncation:**
```css
overflow: hidden;
text-overflow: ellipsis;
white-space: nowrap;
```

**Multi-line truncation:**
```css
display: -webkit-box;
-webkit-line-clamp: 2;
-webkit-box-orient: vertical;
overflow: hidden;
```

### Color Utilities

- **Success/Positive:** `#059669` (green)
- **Error/Negative:** `#dc2626` (red)
- **Warning:** `#f59e0b` (amber)
- **Info:** `#3b82f6` (blue)

**Background tints:**
- Success: `#d1fae5` (light green)
- Error: `#fee2e2` (light red)
- Warning: `#fef3c7` (light amber)
- Info: `#eff6ff` (light blue)

### Animations

**Blink animation (for cursors):**
```css
@keyframes blink {
  0%, 50% { opacity: 1; }
  51%, 100% { opacity: 0; }
}
```

**Refresh blink:**
```css
@keyframes refreshBlink {
  0% { opacity: 1; }
  50% { opacity: 0.7; }
  100% { opacity: 1; }
}
```

---

## Implementation Notes

### Key Principles

1. Use CSS variables for all colors - enables easy theme switching
2. Consistent spacing scale (4px, 8px, 12px, 16px, 20px, 24px)
3. Border radius scale (4px, 6px, 8px, 12px)
4. Transitions on interactive elements (0.2s standard)
5. Hover states on all interactive elements
6. Responsive design with mobile-first considerations
7. Proper z-index hierarchy for layering
8. Accessible color contrasts
9. Consistent typography scale
10. Reusable component classes

### Dark Mode Considerations

- Always use CSS variables, never hardcoded colors
- Test both light and dark modes
- Buttons may need special handling (white buttons in dark mode)
- Ensure sufficient contrast ratios
- Shadows may need adjustment for dark mode

### Responsive Considerations

- Test at 1400px breakpoint (main responsive change)
- Test at 768px (mobile)
- Test at 600px (very small mobile)
- Use flexbox/grid for layouts
- Consider touch targets (min 44x44px)
- Test with different screen orientations

### Performance

- Use CSS transitions instead of JavaScript animations when possible
- Minimize repaints/reflows
- Use transform/opacity for animations (GPU accelerated)
- Avoid layout shifts
- Optimize images and assets

---

## Reference Files

- **Main stylesheet:** `frontend/src/styles.css` - Complete implementation
- **Quick reference:** `frontend/src/STYLING_PROMPT.md` - Condensed guide for coding agents

