"""
Carefully remove input field conditionals from Messages.jsx only
"""

def remove_conditionals_carefully(filepath):
    print(f"\nProcessing {filepath}...")
    
    with open(filepath, 'r', encoding='utf-8') as f:
        lines = f.readlines()
    
    new_lines = []
    i = 0
    skip_mode = False
    skip_until_button = False
    removed_count = 0
    
    while i < len(lines):
        line = lines[i]
        
        # Check if we're at a TP or SL conditional
        if "editingSlTp[trade.ticket]?.field === 'tp'" in line or "editingSlTp[trade.ticket]?.field === 'sl'" in line:
            # Skip this line and enter skip mode
            skip_until_button = True
            i += 1
            removed_count += 1
            continue
        
        # If we're skipping until we find the button
        if skip_until_button:
            # Skip input and all its props until we hit ") : ("
            if ") : (" in line:
                # Found the separator, stop skipping, next line should be button
                skip_until_button = False
                i += 1
                continue
            i += 1
            continue
        
        # Check if this is a closing )} after a button
        if ")}" in line and i > 0 and "</button>" in lines[i-1]:
            # Skip this closing
            i += 1
            removed_count += 1
            continue
        
        # Keep the line
        new_lines.append(line)
        i += 1
    
    # Write back
    with open(filepath, 'w', encoding='utf-8') as f:
        f.writelines(new_lines)
    
    print(f"  Removed {removed_count} conditional/closing lines")
    return removed_count > 0

# Fix Messages.jsx only
success = remove_conditionals_carefully(r'c:\Users\henry\OneDrive\Desktop\XADXAI\frontend\src\components\Messages.jsx')

if success:
    print("\n[SUCCESS] Fixed Messages.jsx")
    print("  - Removed input field conditionals")
    print("  - Buttons now always visible")
else:
    print("\n[WARNING] No changes made")
