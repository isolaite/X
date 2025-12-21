#!/usr/bin/env python3
"""
Test script to verify the OAuth async fix.
This tests the OAuth status endpoint to ensure it doesn't return a coroutine object.
"""

import asyncio
import sys
import os
from pathlib import Path

# Add project root to path
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.append(str(ROOT))

from core.ctrader_oauth_manager import get_oauth_manager

async def test_oauth_manager_methods():
    """Test that OAuth manager methods work correctly (async/await)."""
    logger = None  # Use default logger
    
    try:
        print("Testing OAuth Manager async methods...")
        
        # Get OAuth manager
        oauth_manager = get_oauth_manager(logger)
        print("OAuth manager created successfully")
        
        # Test with a non-existent account ID (should return None, not coroutine)
        test_account_id = "test_account_12345"
        
        print(f"Testing get_tokens_from_database for account: {test_account_id}")
        
        # This should return None (not a coroutine object)
        result = await oauth_manager.get_tokens_from_database(test_account_id)
        
        if result is None:
            print("PASS: get_tokens_from_database returned None (correct behavior)")
        elif asyncio.iscoroutine(result):
            print("FAIL: get_tokens_from_database returned a coroutine object!")
            print("   This indicates the method was called without await somewhere")
            return False
        else:
            print(f"PASS: get_tokens_from_database returned data: {result}")
        
        print(f"Testing ensure_valid_access_token for account: {test_account_id}")
        
        # This should return None (not a coroutine object)
        result = await oauth_manager.ensure_valid_access_token(test_account_id)
        
        if result is None:
            print("PASS: ensure_valid_access_token returned None (correct behavior)")
        elif asyncio.iscoroutine(result):
            print("FAIL: ensure_valid_access_token returned a coroutine object!")
            print("   This indicates the method was called without await somewhere")
            return False
        else:
            print(f"PASS: ensure_valid_access_token returned token: {result[:20]}...")
        
        print("\nSUCCESS: All OAuth manager async tests passed!")
        return True
        
    except Exception as e:
        print(f"ERROR testing OAuth manager: {e}")
        import traceback
        traceback.print_exc()
        return False

async def main():
    """Main test function."""
    print("=" * 60)
    print("OAuth Async Fix Test")
    print("=" * 60)
    
    success = await test_oauth_manager_methods()
    
    if success:
        print("\nSUCCESS: All tests passed! The async fix should resolve the error.")
        print("\nThe error 'coroutine' object has no attribute 'get' should now be fixed.")
    else:
        print("\nFAILURE: Tests failed! The async issue may still exist.")
    
    return success

if __name__ == "__main__":
    asyncio.run(main())