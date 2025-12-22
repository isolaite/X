"""
Fix remaining SL input handlers in Home.jsx
- Remove setTimeout delays from SL onBlur
- Fix field parameter bug (tp -> sl) in SL onKeyDown
"""

with open(r'c:\Users\henry\OneDrive\Desktop\XADXAI\frontend\src\components\Home.jsx', 'r', encoding='utf-8') as f:
    content = f.read()

# Fix SL onBlur handlers - remove setTimeout wrapper
# Pattern: onBlur with setTimeout and handleSlTpEdit(trade, 'sl', ...)
import re

# Replace SL onBlur with setTimeout
old_sl_onblur = r"""onBlur=\{\(e\) => \{
                            e\.stopPropagation\(\)
                            // Add a delay to prevent immediate blur when input is first created
                            // This is especially important when popup is open
                            const inputElement = e\.target
                            setTimeout\(\(\) => \{
                              // Check if input still exists and is not focused
                              // Also check if we're clicking on another input/button \(which is valid\)
                              const activeElement = document\.activeElement
                              const isClickingOnInteractive = activeElement && \(
                                activeElement\.tagName === 'INPUT' \|\| 
                                activeElement\.tagName === 'BUTTON' \|\|
                                activeElement\.closest\('input'\) \|\|
                                activeElement\.closest\('button'\)
                              \)
                              
                              if \(!inputElement \|\| \(document\.activeElement !== inputElement && !isClickingOnInteractive\)\) \{
                                const value = inputElement\.value\.trim\(\)
                                if \(value === ''\) \{
                                  // If empty, exit edit mode without changing
                                  setEditingSlTp\(prev => \{
                                    const newState = \{ \.\.\.prev \}
                                    delete newState\[trade\.ticket\]
                                    return newState
                                  \}\)
                                \} else \{
                                  handleSlTpEdit\(trade, 'sl', value, isTradingLive\)
                                \}
                              \}
                            \}, 150\)
                          \}\}"""

new_sl_onblur = """onBlur={(e) => {
                            e.stopPropagation()
                            const value = e.target.value.trim()
                            if (value === '') {
                              setEditingSlTp(prev => {
                                const newState = { ...prev }
                                delete newState[trade.ticket]
                                return newState
                              })
                            } else {
                              handleSlTpEdit(trade, 'sl', value, isTradingLive)
                            }
                          }}"""

content = re.sub(old_sl_onblur, new_sl_onblur, content)

# Fix SL onKeyDown handlers that incorrectly call 'tp' instead of 'sl'
# Find: handleSlTpEdit(trade, 'tp', value, isTradingLive) in SL input sections
# This is tricky - need to find SL sections specifically

# Split by SL input sections and fix
lines = content.split('\n')
new_lines = []
in_sl_input = False
sl_input_depth = 0

for i, line in enumerate(lines):
    # Detect SL input start
    if "editingSlTp[trade.ticket]?.field === 'sl'" in line:
        in_sl_input = True
        sl_input_depth = 0
    
    # Track depth in SL input
    if in_sl_input:
        sl_input_depth += line.count('{') - line.count('}')
        
        # Fix the bug: handleSlTpEdit(trade, 'tp', ...) should be handleSlTpEdit(trade, 'sl', ...)
        if "handleSlTpEdit(trade, 'tp', value, isTradingLive)" in line:
            line = line.replace("handleSlTpEdit(trade, 'tp', value, isTradingLive)", 
                              "handleSlTpEdit(trade, 'sl', value, isTradingLive)")
        
        # Exit SL input section when depth returns to 0
        if sl_input_depth <= 0:
            in_sl_input = False
    
    new_lines.append(line)

content = '\n'.join(new_lines)

# Write back
with open(r'c:\Users\henry\OneDrive\Desktop\XADXAI\frontend\src\components\Home.jsx', 'w', encoding='utf-8') as f:
    f.write(content)

print("[SUCCESS] Fixed SL input handlers")
print("  - Removed setTimeout delays from SL onBlur")
print("  - Fixed field parameter bug in SL onKeyDown (tp -> sl)")
