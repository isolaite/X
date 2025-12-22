"""
Final robust script to fix TP/SL handlers in Home.jsx and Messages.jsx
Handles line-by-line with proper state tracking
"""

def fix_file(filepath):
    print(f"\nProcessing {filepath}...")
    
    with open(filepath, 'r', encoding='utf-8') as f:
        lines = f.readlines()
    
    new_lines = []
    i = 0
    changes_made = 0
    
    while i < len(lines):
        line = lines[i]
        
        # Check if we're at an onClick that sets editingSlTp for TP
        if "onClick={(e) => {" in line or "onClick={async (e) => {" in line or "onClick={(async (e) => {" in line:
            # Look ahead to see if this is the setEditingSlTp pattern
            is_tp_edit = False
            is_sl_edit = False
            
            for j in range(i, min(i+10, len(lines))):
                if "setEditingSlTp" in lines[j] and "field: 'tp'" in lines[j+2] if j+2 < len(lines) else False:
                    is_tp_edit = True
                    break
                if "setEditingSlTp" in lines[j] and "field: 'sl'" in lines[j+2] if j+2 < len(lines) else False:
                    is_sl_edit = True
                    break
            
            if is_tp_edit or is_sl_edit:
                field = 'tp' if is_tp_edit else 'sl'
                indent = len(line) - len(line.lstrip())
                
                # Write new onClick
                new_lines.append(' ' * indent + f"onClick={{async (e) => {{\n")
                new_lines.append(' ' * (indent + 2) + "e.stopPropagation()\n")
                new_lines.append(' ' * (indent + 2) + "e.preventDefault()\n")
                new_lines.append(' ' * (indent + 2) + "if (e.button === 2 || e.which === 3) return\n")
                new_lines.append(' ' * (indent + 2) + f"await handleSlTpEdit(trade, '{field}', -5, isTradingLive, true)\n")
                new_lines.append(' ' * indent + "}}\n")
                
                # Skip old onClick block
                i += 1
                brace_count = 1
                while i < len(lines) and brace_count > 0:
                    if '{' in lines[i]:
                        brace_count += lines[i].count('{')
                    if '}' in lines[i]:
                        brace_count -= lines[i].count('}')
                    i += 1
                
                changes_made += 1
                print(f"  Fixed {field.upper()} onClick")
                continue
        
        # Check if we're at an onContextMenu with price calculation
        if "onContextMenu={async (e) => {" in line:
            # Look ahead to see if this has getPriceEquivalent or priceDecrement
            has_calculation = False
            is_tp = False
            is_sl = False
            
            for j in range(i, min(i+50, len(lines))):
                if "getPriceEquivalent" in lines[j] or "priceIncrement" in lines[j] or "priceDecrement" in lines[j]:
                    has_calculation = True
                if "'tp'" in lines[j] and "handleSlTpEdit" in lines[j]:
                    is_tp = True
                if "'sl'" in lines[j] and "handleSlTpEdit" in lines[j]:
                    is_sl = True
                if has_calculation and (is_tp or is_sl):
                    break
            
            if has_calculation and (is_tp or is_sl):
                field = 'tp' if is_tp else 'sl'
                indent = len(line) - len(line.lstrip())
                
                # Write new onContextMenu
                new_lines.append(' ' * indent + f"onContextMenu={{async (e) => {{\n")
                new_lines.append(' ' * (indent + 2) + "e.preventDefault()\n")
                new_lines.append(' ' * (indent + 2) + "e.stopPropagation()\n")
                new_lines.append(' ' * (indent + 2) + f"await handleSlTpEdit(trade, '{field}', 5, isTradingLive, true)\n")
                new_lines.append(' ' * (indent + 2) + "return false\n")
                new_lines.append(' ' * indent + "}}\n")
                
                # Skip old onContextMenu block
                i += 1
                brace_count = 1
                while i < len(lines) and brace_count > 0:
                    if '{' in lines[i]:
                        brace_count += lines[i].count('{')
                    if '}' in lines[i]:
                        brace_count -= lines[i].count('}')
                    i += 1
                
                changes_made += 1
                print(f"  Fixed {field.upper()} onContextMenu")
                continue
        
        # Keep line as-is
        new_lines.append(line)
        i += 1
    
    # Write back
    with open(filepath, 'w', encoding='utf-8') as f:
        f.writelines(new_lines)
    
    print(f"  Total changes: {changes_made}")
    return changes_made > 0

# Fix both files
home_fixed = fix_file(r'c:\Users\henry\OneDrive\Desktop\XADXAI\frontend\src\components\Home.jsx')
messages_fixed = fix_file(r'c:\Users\henry\OneDrive\Desktop\XADXAI\frontend\src\components\Messages.jsx')

if home_fixed and messages_fixed:
    print("\n[SUCCESS] Fixed both files!")
    print("  - onClick handlers now send -5")
    print("  - onContextMenu handlers now send +5")
    print("  - Input fields still present but won't open on click")
else:
    print("\n[WARNING] Some files may not have been modified")
