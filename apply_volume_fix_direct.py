#!/usr/bin/env python3
"""
Direct application of volume validation fix to MT5 adapter.
"""

import os
import shutil
from datetime import datetime

def apply_volume_fix():
    """Apply the volume validation fix to MT5 adapter."""
    
    # File paths
    mt5_adapter_path = "core/mt5_adapter.py"
    backup_path = f"core/mt5_adapter.py.backup.{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    
    # Check if file exists
    if not os.path.exists(mt5_adapter_path):
        print(f"ERROR: {mt5_adapter_path} not found")
        return False
    
    # Create backup
    print(f"Creating backup: {backup_path}")
    shutil.copy2(mt5_adapter_path, backup_path)
    
    # Read the file
    print(f"Reading {mt5_adapter_path}...")
    with open(mt5_adapter_path, 'r', encoding='utf-8') as f:
        content = f.read()
    
    print("Applying volume validation fix...")
    
    # The fix to apply
    volume_validation_code = '''            # FIX: Validate and normalize volume according to symbol requirements
            volume_min = symbol_info.volume_min
            volume_max = symbol_info.volume_max
            volume_step = symbol_info.volume_step
            
            # Validate volume is within acceptable range
            if volume < volume_min:
                return OrderResult(success=False, error=f"Volume {volume} is below minimum {volume_min} for {symbol}")
            if volume > volume_max:
                return OrderResult(success=False, error=f"Volume {volume} exceeds maximum {volume_max} for {symbol}")
            
            # Normalize volume to nearest valid step
            normalized_volume = round(volume / volume_step) * volume_step
            
            # Ensure we don't exceed max after normalization
            if normalized_volume > volume_max:
                normalized_volume = volume_max
            
            # Ensure we don't go below min after normalization
            if normalized_volume < volume_min:
                normalized_volume = volume_min
            
            self.logger.info(f"Volume validation: requested={volume}, normalized={normalized_volume}, min={volume_min}, max={volume_max}, step={volume_step}")
            
            # Build request with normalized volume'''
    
    # Pattern to find and replace
    old_pattern = '''            # Build request
            request = {
                "action": mt5.TRADE_ACTION_DEAL,
                "symbol": symbol,
                "volume": volume,'''
    
    new_pattern = volume_validation_code + '''
            request = {
                "action": mt5.TRADE_ACTION_DEAL,
                "symbol": symbol,
                "volume": normalized_volume,'''
    
    # Apply the fix
    if old_pattern in content:
        print("Found the pattern, applying fix...")
        content = content.replace(old_pattern, new_pattern)
    else:
        print("ERROR: Could not find the exact pattern to replace!")
        print("This might be due to minor formatting differences.")
        print("Please apply the fix manually.")
        return False
    
    # Write the updated file
    print(f"Writing updated file to {mt5_adapter_path}...")
    with open(mt5_adapter_path, 'w', encoding='utf-8') as f:
        f.write(content)
    
    print("Volume validation fix applied successfully!")
    print(f"Backup saved as: {backup_path}")
    print("\nFix Summary:")
    print("   * Added volume validation against symbol requirements")
    print("   * Added automatic volume normalization")
    print("   * Added clear error messages for invalid volumes")
    print("   * Added debug logging for troubleshooting")
    
    return True

if __name__ == "__main__":
    print("Applying Volume Validation Fix (Direct Method)")
    print("=" * 50)
    
    success = apply_volume_fix()
    
    if success:
        print("\nFix applied successfully!")
        print("The buy/sell endpoints should now work properly with volume validation.")
        print("Test the endpoints with various volumes to verify the fix.")
    else:
        print("\nFix application failed!")
        print("Please apply the fix manually using the documentation in BUY_SELL_VOLUME_ISSUE_FIX.md")