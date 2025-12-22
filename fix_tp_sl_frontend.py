"""
Script to remove TP/SL input fields from Home.jsx and replace with simple click handlers.
"""
import re

# Read the file
with open(r'c:\Users\henry\OneDrive\Desktop\XADXAI\frontend\src\components\Home.jsx', 'r', encoding='utf-8') as f:
    content = f.read()

# Pattern to match the TP input field section
tp_pattern = r'\{editingSlTp\[trade\.ticket\]\?\.field === \'tp\' \? \(\s*<input[\s\S]*?autoFocus[\s\S]*?\/>\s*\) : \(\s*<button'

# Replacement for TP - just the button
tp_replacement = r'<button'

# Pattern to match the SL input field section  
sl_pattern = r'\{editingSlTp\[trade\.ticket\]\?\.field === \'sl\' \? \(\s*<input[\s\S]*?autoFocus[\s\S]*?\/>\s*\) : \(\s*<button'

# Replacement for SL - just the button
sl_replacement = r'<button'

# Remove the conditionals
content = re.sub(tp_pattern, tp_replacement, content)
content = re.sub(sl_pattern, sl_replacement, content)

# Now fix the onClick handlers for TP buttons
# Find onClick that sets editingSlTp and replace with handleSlTpEdit call
tp_onclick_pattern = r"onClick=\{(?:async )?\(e\) => \{\s*e\.stopPropagation\(\)\s*(?:e\.preventDefault\(\)\s*)?(?:\/\/ Only handle left-click\s*)?(?:if \(e\.button === 2 \|\| e\.which === 3\) return\s*)?setEditingSlTp\(prev => \(\{\s*\.\.\.prev,\s*\[trade\.ticket\]: \{ field: 'tp', value: '' \}\s*\}\)\)\s*\}\}"

tp_onclick_replacement = r"onClick={async (e) => {\n                          e.stopPropagation()\n                          e.preventDefault()\n                          if (e.button === 2 || e.which === 3) return\n                          // Left-click: subtract -5 from TP\n                          await handleSlTpEdit(trade, 'tp', -5, isTradingLive, true)\n                        }}"

content = re.sub(tp_onclick_pattern, tp_onclick_replacement, content)

# Fix TP onContextMenu to send +5
tp_context_pattern = r"onContextMenu=\{async \(e\) => \{[\s\S]*?await handleSlTpEdit\(trade, 'tp'[^}]*?\}\}"

tp_context_replacement = r"onContextMenu={async (e) => {\n                          e.preventDefault()\n                          e.stopPropagation()\n                          // Right-click: add +5 to TP\n                          await handleSlTpEdit(trade, 'tp', 5, isTradingLive, true)\n                          return false\n                        }}"

content = re.sub(tp_context_pattern, tp_context_replacement, content)

# Fix SL onClick handlers
sl_onclick_pattern = r"onClick=\{(?:async )?\(e\) => \{\s*e\.stopPropagation\(\)\s*(?:e\.preventDefault\(\)\s*)?(?:\/\/ Only handle left-click\s*)?(?:if \(e\.button === 2 \|\| e\.which === 3\) return\s*)?setEditingSlTp\(prev => \(\{\s*\.\.\.prev,\s*\[trade\.ticket\]: \{ field: 'sl', value: '' \}\s*\}\)\)\s*\}\}"

sl_onclick_replacement = r"onClick={async (e) => {\n                          e.stopPropagation()\n                          e.preventDefault()\n                          if (e.button === 2 || e.which === 3) return\n                          // Left-click: subtract -5 from SL\n                          await handleSlTpEdit(trade, 'sl', -5, isTradingLive, true)\n                        }}"

content = re.sub(sl_onclick_pattern, sl_onclick_replacement, content)

# Fix SL onContextMenu to send +5
sl_context_pattern = r"onContextMenu=\{async \(e\) => \{[\s\S]*?await handleSlTpEdit\(trade, 'sl'[^}]*?\}\}"

sl_context_replacement = r"onContextMenu={async (e) => {\n                          e.preventDefault()\n                          e.stopPropagation()\n                          // Right-click: add +5 to SL\n                          await handleSlTpEdit(trade, 'sl', 5, isTradingLive, true)\n                          return false\n                        }}"

content = re.sub(sl_context_pattern, sl_context_replacement, content)

# Remove closing parenthesis and bracket after buttons
content = re.sub(r'(\{getSlTpValue\(trade, \'tp\'\)[^}]*\})\s*<\/button>\s*\)\}', r'\1</button>', content)
content = re.sub(r'(\{getSlTpValue\(trade, \'sl\'\)[^}]*\})\s*<\/button>\s*\)\}', r'\1</button>', content)

# Write back
with open(r'c:\Users\henry\OneDrive\Desktop\XADXAI\frontend\src\components\Home.jsx', 'w', encoding='utf-8') as f:
    f.write(content)

print("[SUCCESS] Fixed Home.jsx - removed input fields and simplified TP/SL click handlers")
print("  - Left-click: -5")
print("  - Right-click: +5")
