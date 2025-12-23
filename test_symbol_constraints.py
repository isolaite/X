#!/usr/bin/env python3
"""
Test script to check actual MT5 symbol constraints.
"""

import sys
import os
sys.path.insert(0, 'core')

try:
    import MetaTrader5 as mt5
    MT5_AVAILABLE = True
except ImportError:
    MT5_AVAILABLE = False
    print("MetaTrader5 package not available")

def test_symbol_constraints():
    """Test actual symbol constraints from MT5."""
    
    if not MT5_AVAILABLE:
        print("MT5 not available")
        return
    
    # Initialize MT5
    if not mt5.initialize():
        print(f"MT5 initialization failed: {mt5.last_error()}")
        return
    
    try:
        # Get XAUUSD symbol info
        symbol_info = mt5.symbol_info("XAUUSD")
        if not symbol_info:
            print("XAUUSD symbol not found")
            return
        
        print("=== XAUUSD Symbol Constraints ===")
        print(f"Name: {symbol_info.name}")
        print(f"Point: {symbol_info.point}")
        print(f"Digits: {symbol_info.digits}")
        print(f"Volume Min: {symbol_info.volume_min}")
        print(f"Volume Max: {symbol_info.volume_max}")
        print(f"Volume Step: {symbol_info.volume_step}")
        print(f"Trade Stops Level: {symbol_info.trade_stops_level}")
        print(f"Spread: {symbol_info.spread}")
        print(f"Contract Size: {symbol_info.trade_contract_size}")
        
        # Test volume normalization with actual constraints
        print("\n=== Volume Normalization Tests ===")
        test_volumes = [0.01, 0.02, 0.03, 0.04, 0.05, 0.1, 0.25, 0.5, 1.0]
        
        for volume in test_volumes:
            # Normalize volume
            volume_min = symbol_info.volume_min
            volume_max = symbol_info.volume_max
            volume_step = symbol_info.volume_step
            
            # Validate volume is within acceptable range
            if volume < volume_min:
                print(f"Volume {volume}: ERROR - below minimum {volume_min}")
                continue
            if volume > volume_max:
                print(f"Volume {volume}: ERROR - exceeds maximum {volume_max}")
                continue
            
            # Normalize volume to nearest valid step
            normalized_volume = round(volume / volume_step) * volume_step
            
            # Ensure we don't exceed max after normalization
            if normalized_volume > volume_max:
                normalized_volume = volume_max
            
            # Ensure we don't go below min after normalization
            if normalized_volume < volume_min:
                normalized_volume = volume_min
            
            print(f"Volume {volume} -> Normalized: {normalized_volume}")
            
    finally:
        mt5.shutdown()

if __name__ == "__main__":
    test_symbol_constraints()