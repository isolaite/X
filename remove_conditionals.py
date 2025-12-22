"""
Remove the input field conditionals from TP/SL buttons
"""

def remove_conditionals(filepath):
    print(f"\nProcessing {filepath}...")
    
    with open(filepath, 'r', encoding='utf-8') as f:
        content = f.read()
    
    # Remove TP input conditionals
    # Pattern: {editingSlTp[trade.ticket]?.field === 'tp' ? ( <input.../> ) : ( <button>
    # We want to keep only the button part
    
    import re
    
    # Find and remove TP conditionals
    # Match from the conditional check to the closing of the input, then remove the ") : (" wrapper
    tp_pattern = r"\{editingSlTp\[trade\.ticket\]\?\.field === 'tp' \? \(\s*<input[\s\S]*?\/>\s*\) : \("
    content = re.sub(tp_pattern, '', content)
    
    # Find and remove SL conditionals
    sl_pattern = r"\{editingSlTp\[trade\.ticket\]\?\.field === 'sl' \? \(\s*<input[\s\S]*?\/>\s*\) : \("
    content = re.sub(sl_pattern, '', content)
    
    # Remove the closing )} after buttons
    # Find </button> followed by )}
    content = re.sub(r'(</button>)\s*\)\}', r'\1', content)
    
    with open(filepath, 'w', encoding='utf-8') as f:
        f.write(content)
    
    print(f"  Removed input field conditionals")

# Fix both files
remove_conditionals(r'c:\Users\henry\OneDrive\Desktop\XADXAI\frontend\src\components\Home.jsx')
remove_conditionals(r'c:\Users\henry\OneDrive\Desktop\XADXAI\frontend\src\components\Messages.jsx')

print("\n[SUCCESS] Removed all input field conditionals")
print("  - Buttons are now always visible")
print("  - No input fields will appear")
