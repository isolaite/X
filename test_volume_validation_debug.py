#!/usr/bin/env python3
"""
Test script to debug volume validation.
"""

import sys
import os
sys.path.insert(0, 'backend')

from manual_trading_routes import validate_and_normalize_volume

def test_volume_validation():
    """Test volume validation with debug output."""
    
    print("=== Testing Volume Validation ===")
    
    # Test cases
    test_cases = [
        (0.01, "Minimum volume"),
        (0.03, "User's test volume"),
        (0.1, "Standard volume"),
        (0.25, "Quarter lot"),
        (1.0, "Full lot"),
        (0.005, "Below minimum"),
        (101.0, "Above maximum"),
    ]
    
    for volume, description in test_cases:
        print(f"\nTesting {description}: volume={volume}")
        try:
            result = validate_and_normalize_volume(volume)
            print(f"  Result: {result}")
        except Exception as e:
            print(f"  Error: {e}")

if __name__ == "__main__":
    test_volume_validation()