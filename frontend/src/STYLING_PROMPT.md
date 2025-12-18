# Styling System Prompt for Coding Agent

Use this document to implement the same styling system in another application.

## Design System Overview

This application uses a **CSS custom properties (variables) based design system** with **light and dark mode support**. All styling is centralized in a single CSS file using CSS variables for easy theme switching.

## Core Design Tokens

### Colors

**Light Mode:**
- Background: `#ffffff` (white)
- Secondary Background: `#f9fafb` (very light grey)
- Tertiary Background: `#f3f4f6` (light grey)
- Primary Text: `#1f2937` (dark grey)
- Secondary Text: `#6b7280` (medium grey)
- Muted Text: `#9ca3af` (light grey)
- Border: `#e5e7eb` (light grey)
- Accent: `#3b82f6` (blue)
- Accent Hover: `#2563eb` (darker blue)

**Dark Mode:**
- Background: `#000000` (black)
- Secondary Background: `#2a2a2a` (light grey - used for cards)
- Tertiary Background: `#3a3a3a` (lighter grey)
- Primary Text: `#ffffff` (white)
- Secondary Text: `#b3b3b3` (light grey)
- Muted Text: `#808080` (medium grey)
- Border: `#4a4a4a` (light grey)
- Accent: `#3b82f6` (blue - same as light)
- Accent Hover: `#60a5fa` (lighter blue)

### Typography

- **Font Family:** `"Inter", "Segoe UI", system-ui, -apple-system, BlinkMacSystemFont, sans-serif`
- **Base Size:** `14px`
- **Base Weight:** `400`
- **Line Height:** `1.5`

**Font Sizes:**
- Headings: `20px-28px` (h1), `18px-24px` (h2), `14px-16px` (h3)
- Body: `14px`
- Small: `10px-12px` (labels, badges)
- Large: `16px-18px` (important values)

**Font Weights:**
- Normal: `400`
- Medium: `500`
- Semibold: `600`
- Bold: `700`

### Spacing Scale

Use consistent spacing:
- `4px` - Very small gaps (icon spacing)
- `8px` - Small gaps (button padding, small margins)
- `12px` - Medium-small gaps (input padding)
- `16px` - Medium gaps (section spacing, card margins)
- `20px` - Large gaps (page padding)
- `24px` - Very large gaps (page headers)

### Border Radius

- `4px` - Small elements (buttons, badges)
- `6px` - Medium elements (inputs, cards)
- `8px` - Large elements (main cards)
- `12px` - Very large elements (modals)

### Shadows

- Default: `rgba(0, 0, 0, 0.05)` - very subtle
- Hover: `rgba(0, 0, 0, 0.1)` - slightly more visible
- Dark mode: `rgba(0, 0, 0, 0.5)` and `rgba(0, 0, 0, 0.7)`

## CSS Variables Structure

```css
:root {
  /* Light mode colors (default) */
  --bg-color: #ffffff;
  --bg-secondary: #f9fafb;
  --bg-tertiary: #f3f4f6;
  --text-color: #1f2937;
  --text-secondary: #6b7280;
  --text-muted: #9ca3af;
  --border-color: #e5e7eb;
  --border-hover: #d1d5db;
  --shadow: rgba(0, 0, 0, 0.05);
  --shadow-hover: rgba(0, 0, 0, 0.1);
  --accent-color: #3b82f6;
  --accent-hover: #2563eb;
  --card-bg: #ffffff;
  --input-bg: #ffffff;
  --input-border: #e5e7eb;
}

[data-theme="dark"] {
  /* Dark mode colors */
  --bg-color: #000000;
  --bg-secondary: #2a2a2a;
  --bg-tertiary: #3a3a3a;
  --text-color: #ffffff;
  --text-secondary: #b3b3b3;
  --text-muted: #808080;
  --border-color: #4a4a4a;
  --border-hover: #5a5a5a;
  --shadow: rgba(0, 0, 0, 0.5);
  --shadow-hover: rgba(0, 0, 0, 0.7);
  --accent-color: #3b82f6;
  --accent-hover: #60a5fa;
  --card-bg: #2a2a2a;
  --input-bg: #3a3a3a;
  --input-border: #4a4a4a;
  --header-bg: #000000;
}
```

## Component Patterns

### Buttons

```css
.btn {
  padding: 10px 20px;
  background: var(--bg-tertiary);
  border: 1px solid var(--border-color);
  border-radius: 6px;
  color: var(--text-color);
  font-size: 14px;
  font-weight: 500;
  cursor: pointer;
  transition: all 0.2s;
}

.btn:hover {
  background: var(--bg-secondary);
  border-color: var(--border-hover);
}

.btn-primary {
  background: var(--accent-color);
  border-color: var(--accent-color);
  color: #ffffff;
}

.btn-primary:hover {
  background: var(--accent-hover);
  border-color: var(--accent-hover);
}
```

### Inputs

```css
.input {
  width: 100%;
  padding: 10px 12px;
  background: var(--input-bg);
  border: 1px solid var(--input-border);
  border-radius: 6px;
  color: var(--text-color);
  font-size: 14px;
  transition: all 0.2s;
}

.input:focus {
  outline: none;
  border-color: var(--accent-color);
  box-shadow: 0 0 0 3px rgba(59, 130, 246, 0.1);
}
```

### Cards

```css
.card {
  background: var(--card-bg);
  border: 1px solid var(--border-color);
  border-radius: 8px;
  padding: 20px;
  margin-bottom: 16px;
  color: var(--text-color);
}
```

### Navigation Tabs

```css
.nav-tab {
  padding: 8px 16px;
  background: transparent;
  border: none;
  border-radius: 6px;
  color: #6b7280;
  font-size: 14px;
  font-weight: 500;
  cursor: pointer;
  transition: all 0.2s;
}

.nav-tab:hover {
  background: #f3f4f6;
  color: #111827;
}

.nav-tab.active {
  background: #eff6ff;
  color: #2563eb;
}
```

## Responsive Design

### Breakpoints

- **1400px** - Main responsive breakpoint (header transformation)
- **768px** - Mobile breakpoint (further size reductions)
- **600px** - Very small mobile (logo hidden)

### Responsive Pattern

```css
/* Default (large screens) */
.header {
  display: flex;
  padding: 10px 16px;
}

/* Small screens */
@media (max-width: 1400px) {
  .header {
    display: none; /* Hide main header */
  }
  
  .header-logo-absolute {
    display: flex;
    position: fixed;
    top: 8px;
    left: 16px;
    z-index: 10001;
  }
  
  .header-account-absolute {
    display: flex;
    position: fixed;
    top: 8px;
    right: 16px;
    z-index: 10001;
  }
}
```

## Z-Index Hierarchy

Organize z-index values in layers:
- Base content: `1`
- Dragging: `10`
- Alerts: `1000`
- Context menus: `10000`
- Fullscreen charts: `10000`
- Messages tabs: `10003`
- Messages popup: `10002`
- Locked charts: `10001`
- Header elements: `10001`
- Chart overlay controls: `10003`
- Trade controllers: `10002-10004`
- Modals: `10005-10007`

## Theme Switching

Theme is controlled via `data-theme` attribute:

```javascript
// Switch to dark mode
document.documentElement.setAttribute('data-theme', 'dark')

// Switch to light mode
document.documentElement.setAttribute('data-theme', 'light')
// or
document.documentElement.removeAttribute('data-theme')
```

## Key Principles

1. **Always use CSS variables** - Never hardcode colors
2. **Consistent spacing** - Use the spacing scale (4px, 8px, 12px, 16px, 20px, 24px)
3. **Transitions** - Use `transition: all 0.2s` on interactive elements
4. **Hover states** - All interactive elements should have hover effects
5. **Responsive** - Design mobile-first, use media queries for larger screens
6. **Accessibility** - Ensure proper color contrast ratios
7. **Reusability** - Create reusable component classes

## Common Patterns

### Hover Effects
- Background color change to `var(--bg-tertiary)`
- Border color change to `var(--accent-color)`
- Optional: `transform: translateY(-2px)` for cards
- Box-shadow increase

### Active States
- Background: `#eff6ff` (light blue)
- Color: `#2563eb` (blue)
- Border: accent color

### Disabled States
- `opacity: 0.5`
- `cursor: not-allowed`

### Loading States
- Use opacity animations
- Show centered loading indicator with brand elements

## Implementation Checklist

- [ ] Set up CSS variables for light and dark themes
- [ ] Implement base reset styles
- [ ] Create button component styles
- [ ] Create input component styles
- [ ] Create card component styles
- [ ] Create navigation/tab styles
- [ ] Implement responsive breakpoints
- [ ] Set up z-index hierarchy
- [ ] Add hover states to all interactive elements
- [ ] Implement theme switching mechanism
- [ ] Test in both light and dark modes
- [ ] Test responsive behavior at all breakpoints
- [ ] Ensure proper color contrast for accessibility

## Example Implementation

See `frontend/src/styles.css` for the complete implementation reference.

