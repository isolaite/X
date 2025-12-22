"""
Fix right-click handlers to pass isAbsolutePrice=true parameter
so they bypass display mode conversion
"""

with open(r'c:\Users\henry\OneDrive\Desktop\XADXAI\frontend\src\components\Home.jsx', 'r', encoding='utf-8') as f:
    content = f.read()

# Replace TP right-click handleSlTpEdit calls
content = content.replace(
    "await handleSlTpEdit(trade, 'tp', newTp.toFixed(2), isTradingLive, true)",
    "await handleSlTpEdit(trade, 'tp', newTp.toFixed(2), isTradingLive, true, true)"
)

# Replace SL right-click handleSlTpEdit calls
content = content.replace(
    "await handleSlTpEdit(trade, 'sl', newSl.toFixed(2), isTradingLive, true)",
    "await handleSlTpEdit(trade, 'sl', newSl.toFixed(2), isTradingLive, true, true)"
)

with open(r'c:\Users\henry\OneDrive\Desktop\XADXAI\frontend\src\components\Home.jsx', 'w', encoding='utf-8') as f:
    f.write(content)

print("[SUCCESS] Fixed Home.jsx right-click handlers")
print("  - TP right-click now passes isAbsolutePrice=true")
print("  - SL right-click now passes isAbsolutePrice=true")
print("  - Both will now respect slTpDisplayMode setting")
