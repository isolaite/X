#!/usr/bin/env python3
"""
Standalone test script to debug volume validation.
"""

import logging

# Set up logging
logging.basicConfig(level=logging.INFO, format='%(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

def validate_and_normalize_volume(volume):
    """
    Validate and normalize volume according to MT5 symbol constraints.
    
    Args:
        volume (float): The requested volume
        
    Returns:
        float: The normalized volume
        
    Raises:
        ValueError: If volume is invalid
    """
    # MT5 XAUUSD constraints (typical values)
    volume_min = 0.01
    volume_max = 100.0
    volume_step = 0.01
    
    logger.info(f"Volume validation: requested={volume}, min={volume_min}, max={volume_max}, step={volume_step}")
    
    # Validate volume is within acceptable range
    if volume < volume_min:
        raise ValueError(f"Volume {volume} is below minimum allowed volume of {volume_min}")
    if volume > volume_max:
        raise ValueError(f"Volume {volume} exceeds maximum allowed volume of {volume_max}")
    
    # Normalize volume to nearest valid step
    normalized_volume = round(volume / volume_step) * volume_step
    
    # Ensure we don't exceed max after normalization
    if normalized_volume > volume_max:
        normalized_volume = volume_max
    
    # Ensure we don't go below min after normalization
    if normalized_volume < volume_min:
        normalized_volume = volume_min
    
    logger.info(f"Volume normalized: {volume} -> {normalized_volume}")
    
    return normalized_volume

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