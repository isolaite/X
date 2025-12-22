"""
Carefully fix TP/SL handlers in Home.jsx and Messages.jsx
"""

def fix_file(filepath):
    with open(filepath, 'r', encoding='utf-8') as f:
        lines = f.readlines()
    
    new_lines = []
    i = 0
    skip_until = None
    in_tp_input = False
    in_sl_input = False
    
    while i < len(lines):
        line = lines[i]
        
        # Skip input field sections
        if "editingSlTp[trade.ticket]?.field === 'tp' ? (" in line:
            in_tp_input = True
            # Skip the conditional, we'll add button directly
            i += 1
            continue
        
        if "editingSlTp[trade.ticket]?.field === 'sl' ? (" in line:
            in_sl_input = True
            i += 1
            continue
            
        # When we hit the button after input, keep it but remove the ") : (" wrapper
        if (in_tp_input or in_sl_input) and "<button" in line:
            # Remove the ") : (" that wraps the button
            in_tp_input = False
            in_sl_input = False
            new_lines.append(line)
            i += 1
            continue
        
        # Skip input tag and its props
        if in_tp_input or in_sl_input:
            if "/>" in line and "input" not in line:
                # End of input, next should be ") : ("
                in_tp_input = False
                in_sl_input = False
            i += 1
            continue
        
        # Fix TP onClick - change setEditingSlTp to handleSlTpEdit with -5
        if "setEditingSlTp(prev => ({" in line and i > 0 and "'tp'" in lines[i+2]:
            # This is TP onClick, replace next few lines
            indent = len(line) - len(line.lstrip())
            new_lines.append(' ' * indent + "onClick={async (e) => {\n")
            new_lines.append(' ' * (indent + 2) + "e.stopPropagation()\n")
            new_lines.append(' ' * (indent + 2) + "e.preventDefault()\n")
            new_lines.append(' ' * (indent + 2) + "if (e.button === 2 || e.which === 3) return\n")
            new_lines.append(' ' * (indent + 2) + "// Left-click: subtract -5 from TP\n")
            new_lines.append(' ' * (indent + 2) + "await handleSlTpEdit(trade, 'tp', -5, isTradingLive, true)\n")
            new_lines.append(' ' * indent + "}}\n")
            # Skip original onClick block
            while i < len(lines) and "})" not in lines[i]:
                i += 1
            i += 1
            continue
        
        # Fix SL onClick - change setEditingSlTp to handleSlTpEdit with -5
        if "setEditingSlTp(prev => ({" in line and i > 0 and "'sl'" in lines[i+2]:
            # This is SL onClick, replace next few lines
            indent = len(line) - len(line.lstrip())
            new_lines.append(' ' * indent + "onClick={async (e) => {\n")
            new_lines.append(' ' * (indent + 2) + "e.stopPropagation()\n")
            new_lines.append(' ' * (indent + 2) + "e.preventDefault()\n")
            new_lines.append(' ' * (indent + 2) + "if (e.button === 2 || e.which === 3) return\n")
            new_lines.append(' ' * (indent + 2) + "// Left-click: subtract -5 from SL\n")
            new_lines.append(' ' * (indent + 2) + "await handleSlTpEdit(trade, 'sl', -5, isTradingLive, true)\n")
            new_lines.append(' ' * indent + "}}\n")
            # Skip original onClick block
            while i < len(lines) and "})" not in lines[i]:
                i += 1
            i += 1
            continue
        
        # Fix TP onContextMenu - simplify to just send +5
        if "onContextMenu={async (e) => {" in line and i < len(lines) - 5:
            # Check if this is TP or SL by looking ahead
            is_tp = False
            is_sl = False
            for j in range(i, min(i+10, len(lines))):
                if "'tp'" in lines[j] and "handleSlTpEdit" in lines[j]:
                    is_tp = True
                    break
                if "'sl'" in lines[j] and "handleSlTpEdit" in lines[j]:
                    is_sl = True
                    break
            
            if is_tp or is_sl:
                field = 'tp' if is_tp else 'sl'
                indent = len(line) - len(line.lstrip())
                new_lines.append(' ' * indent + "onContextMenu={async (e) => {\n")
                new_lines.append(' ' * (indent + 2) + "e.preventDefault()\n")
                new_lines.append(' ' * (indent + 2) + "e.stopPropagation()\n")
                new_lines.append(' ' * (indent + 2) + f"// Right-click: add +5 to {field.upper()}\n")
                new_lines.append(' ' * (indent + 2) + f"await handleSlTpEdit(trade, '{field}', 5, isTradingLive, true)\n")
                new_lines.append(' ' * (indent + 2) + "return false\n")
                new_lines.append(' ' * indent + "}}\n")
                # Skip original onContextMenu block
                depth = 0
                i += 1
                while i < len(lines):
                    if "{" in lines[i]:
                        depth += lines[i].count("{")
                    if "}" in lines[i]:
                        depth -= lines[i].count("}")
                    if depth <= 0 and "}}" in lines[i]:
                        i += 1
                        break
                    i += 1
                continue
        
        # Remove closing )} from button conditionals
        if ")}" in line and i > 0 and "</button>" in lines[i-1]:
            # Skip this line, it's the closing of the conditional we removed
            i += 1
            continue
        
        new_lines.append(line)
        i += 1
    
    with open(filepath, 'w', encoding='utf-8') as f:
        f.writelines(new_lines)
    
    print(f"[SUCCESS] Fixed {filepath}")

# Fix both files
fix_file(r'c:\Users\henry\OneDrive\Desktop\XADXAI\frontend\src\components\Home.jsx')
fix_file(r'c:\Users\henry\OneDrive\Desktop\XADXAI\frontend\src\components\Messages.jsx')

print("\n[DONE] Removed input fields and simplified click handlers")
print("  - Left-click: -5")
print("  - Right-click: +5")
