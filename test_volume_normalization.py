#!/usr/bin/env python3
"""
Test script to verify volume normalization logic.
"""

def normalize_volume(volume, volume_min, volume_max, volume_step):
    """Test the volume normalization logic."""
    
    print(f"Input: volume={volume}, min={volume_min}, max={volume_max}, step={volume_step}")
    
    # Validate volume is within acceptable range
    if volume < volume_min:
        print(f"ERROR: Volume {volume} is below minimum {volume_min}")
        return None
    if volume > volume_max:
        print(f"ERROR: Volume {volume} exceeds maximum {volume_max}")
        return None
    
    # Normalize volume to nearest valid step
    normalized_volume = round(volume / volume_step) * volume_step
    
    # Ensure we don't exceed max after normalization
    if normalized_volume > volume_max:
        normalized_volume = volume_max
    
    # Ensure we don't go below min after normalization
    if normalized_volume < volume_min:
        normalized_volume = volume_min
    
    print(f"Normalized: {normalized_volume}")
    return normalized_volume

# Test cases
print("=== Testing Volume Normalization ===")

# Test case 1: XAUUSD typical constraints
print("\n1. XAUUSD (min=0.01, max=100, step=0.01):")
normalize_volume(0.03, 0.01, 100, 0.01)
normalize_volume(0.01, 0.01, 100, 0.01)
normalize_volume(0.02, 0.01, 100, 0.01)
normalize_volume(0.04, 0.01, 100, 0.01)

# Test case 2: Different step sizes
print("\n2. Different step sizes:")
normalize_volume(0.03, 0.01, 100, 0.05)  # Should round to 0.05
normalize_volume(0.07, 0.01, 100, 0.05)  # Should round to 0.10
normalize_volume(0.02, 0.01, 100, 0.05)  # Should round to 0.00, then clamped to 0.01

# Test case 3: Edge cases
print("\n3. Edge cases:")
normalize_volume(0.005, 0.01, 100, 0.01)  # Below minimum
normalize_volume(150, 0.01, 100, 0.01)   # Above maximum
normalize_volume(0.001, 0.01, 100, 0.01) # Below minimum

print("\n=== Testing Complete ===")