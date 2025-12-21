#!/usr/bin/env python3
"""
Simple test to verify the async fix for OAuth endpoints.
This tests that the OAuth endpoints are properly async and don't return coroutine objects.
"""

import asyncio
import inspect
from pathlib import Path
import sys

# Add project root to path
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.append(str(ROOT))

def test_oauth_endpoint_signatures():
    """Test that OAuth endpoints have correct async signatures."""
    
    try:
        print("Testing OAuth endpoint signatures...")
        
        # Import the app and check endpoint functions
        from backend.app import app
        
        # Get the route for the OAuth status endpoint
        routes = [route for route in app.routes if hasattr(route, 'path') and '/oauth/status' in route.path]
        
        if not routes:
            print("FAIL: Could not find OAuth status endpoint")
            return False
        
        oauth_route = routes[0]
        print(f"Found OAuth status endpoint: {oauth_route.path}")
        
        # Check if the endpoint function is async
        endpoint_func = oauth_route.endpoint
        if asyncio.iscoroutinefunction(endpoint_func):
            print("PASS: OAuth status endpoint is async")
        else:
            print("FAIL: OAuth status endpoint is NOT async")
            return False
        
        # Check OAuth callback endpoint
        callback_routes = [route for route in app.routes if hasattr(route, 'path') and '/oauth/callback' in route.path]
        if callback_routes:
            callback_route = callback_routes[0]
            callback_func = callback_route.endpoint
            if asyncio.iscoroutinefunction(callback_func):
                print("PASS: OAuth callback endpoint is async")
            else:
                print("FAIL: OAuth callback endpoint is NOT async")
                return False
        
        # Check OAuth refresh endpoint
        refresh_routes = [route for route in app.routes if hasattr(route, 'path') and '/oauth/refresh' in route.path]
        if refresh_routes:
            refresh_route = refresh_routes[0]
            refresh_func = refresh_route.endpoint
            if asyncio.iscoroutinefunction(refresh_func):
                print("PASS: OAuth refresh endpoint is async")
            else:
                print("FAIL: OAuth refresh endpoint is NOT async")
                return False
        
        return True
        
    except Exception as e:
        print(f"ERROR testing endpoint signatures: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_ctrader_oauth_manager_async():
    """Test that cTrader OAuth manager methods are properly async."""
    
    try:
        print("Testing cTrader OAuth manager async methods...")
        
        from core.ctrader_oauth_manager import CTraderOAuthManager
        
        # Check if methods are async
        manager = CTraderOAuthManager()
        
        # Test key methods
        async_methods = [
            'get_tokens_from_database',
            'ensure_valid_access_token', 
            'exchange_code_for_tokens',
            'refresh_access_token',
            'store_tokens_in_database',
            'complete_oauth_flow'
        ]
        
        for method_name in async_methods:
            method = getattr(manager, method_name)
            if asyncio.iscoroutinefunction(method):
                print(f"PASS: {method_name} is async")
            else:
                print(f"FAIL: {method_name} is NOT async")
                return False
        
        return True
        
    except Exception as e:
        print(f"ERROR testing OAuth manager: {e}")
        import traceback
        traceback.print_exc()
        return False

def main():
    """Main test function."""
    print("=" * 60)
    print("OAuth Async Fix Verification Test")
    print("=" * 60)
    
    test1_passed = test_oauth_endpoint_signatures()
    print()
    test2_passed = test_ctrader_oauth_manager_async()
    
    print()
    print("=" * 60)
    
    if test1_passed and test2_passed:
        print("SUCCESS: All async tests passed!")
        print("The fix should resolve the 'coroutine' object has no attribute 'get' error.")
    else:
        print("FAILURE: Some async tests failed!")
        print("The async issue may still exist.")
    
    return test1_passed and test2_passed

if __name__ == "__main__":
    main()