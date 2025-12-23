#!/usr/bin/env python3
"""
Script to apply the volume validation fix to core/mt5_adapter.py
This fixes the buy/sell endpoints volume issue.
"""

import os
import re
import shutil
from datetime import datetime

def apply_volume_validation_fix():
    """Apply the volume validation fix to MT5 adapter."""
    
    # File paths
    mt5_adapter_path = "core/mt5_adapter.py"
    backup_path = f"core/mt5_adapter.py.backup.{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    
    # Check if file exists
    if not os.path.exists(mt5_adapter_path):
        print(f"❌ Error: {mt5_adapter_path} not found")
        return False
    
    # Create backup
    print(f"📁 Creating backup: {backup_path}")
    shutil.copy2(mt5_adapter_path, backup_path)
    
    # Read the file
    print(f"📖 Reading {mt5_adapter_path}...")
    with open(mt5_adapter_path, 'r', encoding='utf-8') as f:
        content = f.read()
    
    # Find the place_order method and the volume assignment
    print("🔍 Looking for the problematic volume assignment...")
    
    # Pattern to find the volume assignment in the request dictionary
    pattern = r'(\s+"volume":\s+volume,\s*# No validation!)'
    replacement = r'''            # ✅ FIX: Validate and normalize volume according to symbol requirements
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
            
            # Build request with normalized volume
            request = {
                "action": mt5.TRADE_ACTION_DEAL,
                "symbol": symbol,
                "volume": normalized_volume,  # ✅ Use normalized volume'''
    
    # Check if the pattern exists
    if not re.search(pattern, content):
        print("⚠️  Could not find the exact pattern. Looking for alternative patterns...")
        
        # Alternative pattern - look for "volume": volume, without comment
        alt_pattern = r'(\s+"volume":\s+volume,\s*)'
        if re.search(alt_pattern, content):
            print("✅ Found alternative pattern, applying fix...")
            content = re.sub(alt_pattern, replacement + r'\n', content)
        else:
            print("❌ Could not find volume assignment pattern")
            print("📝 Please manually apply the fix to core/mt5_adapter.py")
            print("🔍 Look for the place_order method and add volume validation before the request dictionary")
            return False
    else:
        print("✅ Found the pattern, applying fix...")
        content = re.sub(pattern, replacement, content)
    
    # Write the updated file
    print(f"💾 Writing updated file to {mt5_adapter_path}...")
    with open(mt5_adapter_path, 'w', encoding='utf-8') as f:
        f.write(content)
    
    print("✅ Volume validation fix applied successfully!")
    print(f"📁 Backup saved as: {backup_path}")
    print("\n🔧 Fix Summary:")
    print("   • Added volume validation against symbol requirements")
    print("   • Added automatic volume normalization")
    print("   • Added clear error messages for invalid volumes")
    print("   • Added debug logging for troubleshooting")
    
    return True

if __name__ == "__main__":
    print("🚀 Applying Volume Validation Fix")
    print("=" * 50)
    
    success = apply_volume_validation_fix()
    
    if success:
        print("\n✅ Fix applied successfully!")
        print("📝 The buy/sell endpoints should now work properly with volume validation.")
        print("🧪 Test the endpoints with various volumes to verify the fix.")
    else:
        print("\n❌ Fix application failed!")
        print("📝 Please apply the fix manually using the documentation in BUY_SELL_VOLUME_ISSUE_FIX.md")