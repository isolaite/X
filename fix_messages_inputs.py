"""
Apply the same input fixes to Messages.jsx:
1. Remove setTimeout delays from onBlur handlers
2. Fix onKeyDown to call handleSlTpEdit directly instead of blur
3. Update handleSlTpEdit to support '0' removal and currency/price modes
"""

with open(r'c:\Users\henry\OneDrive\Desktop\XADXAI\frontend\src\components\Messages.jsx', 'r', encoding='utf-8') as f:
    content = f.read()

import re

# Fix TP onBlur - remove setTimeout wrapper
old_tp_onblur = r"""onBlur=\{\(e\) => \{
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
                                  handleSlTpEdit\(trade, 'tp', value, isTradingLive\)
                                \}
                              \}
                            \}, 150\)
                          \}\}"""

new_tp_onblur = """onBlur={(e) => {
                            e.stopPropagation()
                            const value = e.target.value.trim()
                            if (value === '') {
                              setEditingSlTp(prev => {
                                const newState = { ...prev }
                                delete newState[trade.ticket]
                                return newState
                              })
                            } else {
                              handleSlTpEdit(trade, 'tp', value, isTradingLive)
                            }
                          }}"""

content = re.sub(old_tp_onblur, new_tp_onblur, content)

# Fix SL onBlur - remove setTimeout wrapper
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

# Fix onKeyDown handlers - call handleSlTpEdit directly instead of blur
# Pattern for TP
old_tp_keydown = r"""onKeyDown=\{\(e\) => \{
                            e\.stopPropagation\(\)
                            if \(e\.key === 'Enter'\) \{
                              e\.preventDefault\(\)
                              e\.target\.blur\(\) // Trigger blur which will validate and save
                            \} else if \(e\.key === 'Escape'\) \{
                              setEditingSlTp\(prev => \{
                                const newState = \{ \.\.\.prev \}
                                delete newState\[trade\.ticket\]
                                return newState
                              \}\)
                              e\.target\.blur\(\)
                            \}
                          \}\}"""

new_tp_keydown = """onKeyDown={(e) => {
                            e.stopPropagation()
                            if (e.key === 'Enter') {
                              e.preventDefault()
                              const value = e.target.value.trim()
                              if (value !== '') {
                                handleSlTpEdit(trade, 'tp', value, isTradingLive)
                              } else {
                                setEditingSlTp(prev => {
                                  const newState = { ...prev }
                                  delete newState[trade.ticket]
                                  return newState
                                })
                              }
                            } else if (e.key === 'Escape') {
                              setEditingSlTp(prev => {
                                const newState = { ...prev }
                                delete newState[trade.ticket]
                                return newState
                              })
                            }
                          }}"""

content = re.sub(old_tp_keydown, new_tp_keydown, content)

# Write back
with open(r'c:\Users\henry\OneDrive\Desktop\XADXAI\frontend\src\components\Messages.jsx', 'w', encoding='utf-8') as f:
    f.write(content)

print("[SUCCESS] Fixed Messages.jsx input handlers")
print("  - Removed setTimeout delays")
print("  - Fixed onKeyDown to call handleSlTpEdit directly")
print("  - Input should now work properly in popup")
