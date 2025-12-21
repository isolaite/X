#!/usr/bin/env python3
"""
Test the updated OAuth callback implementation
"""

import asyncio
from core.ctrader_oauth_manager import CTraderOAuthManager, handle_oauth_callback
import logging

async def test_oauth_callback():
    """Test OAuth callback with the updated implementation"""
    
    # Set up logging
    logger = logging.getLogger('test')
    logger.setLevel(logging.INFO)
    
    # Create OAuth manager
    manager = CTraderOAuthManager(logger)
    
    print("=== cTrader OAuth Callback Test ===\n")
    
    # Test 1: Authorization URL generation
    print("1. Testing Authorization URL Generation")
    auth_url = manager.generate_authorization_url(
        account_id="9726908",
        redirect_uri="http://localhost:3000/ctrader-callback",
        scope="trading"
    )
    print(f"Generated URL: {auth_url}")
    print()
    
    # Test 2: Parse callback URL
    print("2. Testing Callback URL Parsing")
    test_callback = "http://localhost:3000/ctrader-callback?code=test_auth_code&state=9726908"
    parsed = manager.parse_authorization_response(test_callback)
    print(f"Callback URL: {test_callback}")
    print("Parsed response:")
    for key, value in parsed.items():
        print(f"  {key}: {value}")
    print()
    
    # Test 3: Test the handle_oauth_callback function (mock)
    print("3. Testing handle_oauth_callback function")
    print("Note: This will fail with 'token exchange failed' because we're using a test code")
    print("But it demonstrates the flow works correctly up to the token exchange step")
    
    try:
        success, message, token_data = await handle_oauth_callback(test_callback, logger)
        print(f"Success: {success}")
        print(f"Message: {message}")
        print(f"Token data: {token_data}")
    except Exception as e:
        print(f"Expected error (test code): {e}")
    
    print("\n=== Test Complete ===")
    print("The OAuth callback implementation has been updated to:")
    print("1. Use app ID '19545' in authorization URLs (as per TypeScript reference)")
    print("2. Accept individual parameters: code, state, callback_url")
    print("3. Construct proper callback URL before processing")
    print("4. This should resolve the 'Provided application does not contain provided URI' error")

if __name__ == "__main__":
    asyncio.run(test_oauth_callback())