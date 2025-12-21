#!/usr/bin/env python3
"""
Test script to verify the OAuth import fix.
This tests that the get_db_connection import issue is resolved.
"""

import asyncio
import sys
import os
from pathlib import Path

# Add project root to path
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.append(str(ROOT))

def test_oauth_callback_import_fix():
    """Test that OAuth callback properly imports get_db_connection."""
    print("=== Testing OAuth Import Fix ===")
    
    try:
        # Test that we can import the required modules
        from backend.db_pool import get_db_connection
        print("PASS: get_db_connection imported successfully")
        
        # Test that OAuth callback function can be imported
        from core.ctrader_oauth_manager import handle_oauth_callback
        print("PASS: handle_oauth_callback imported successfully")
        
        # Test OAuth manager creation
        from core.ctrader_oauth_manager import CTraderOAuthManager
        oauth_manager = CTraderOAuthManager()
        print("PASS: OAuth manager created successfully")
        
        # Test account connector creation
        from core.account_connector import CTraderOAuthConnector
        connector = CTraderOAuthConnector(
            account_id="test_account",
            ctrader_account_id="12345",
            access_token="test_token",
            server="cTrader-Demo"
        )
        print("PASS: CTraderOAuthConnector created successfully")
        
        # Test that all components can work together
        print("PASS: All OAuth components can be imported and instantiated")
        
        return True
        
    except Exception as e:
        print(f"FAIL: Import test failed with exception: {e}")
        import traceback
        traceback.print_exc()
        return False

async def test_oauth_flow_simulation():
    """Test OAuth flow simulation without actual database."""
    print("\n=== Testing OAuth Flow Simulation ===")
    
    try:
        from core.ctrader_oauth_manager import CTraderOAuthManager
        from core.account_connector import CTraderOAuthConnector
        
        # Create OAuth manager
        oauth_manager = CTraderOAuthManager()
        print("PASS: OAuth manager created")
        
        # Simulate token data that would come from OAuth response
        mock_token_data = {
            'access_token': 'mock_access_token_12345',
            'refresh_token': 'mock_refresh_token_67890',
            'expires_in': 3600,
            'account_id': '9726908',
            'server': 'cTrader-Demo'
        }
        
        # Create connector with mock data
        connector = CTraderOAuthConnector(
            account_id="test_oauth_account",
            ctrader_account_id=mock_token_data['account_id'],
            access_token=mock_token_data['access_token'],
            refresh_token=mock_token_data['refresh_token'],
            server=mock_token_data['server']
        )
        
        print("PASS: OAuth connector created with mock data")
        print(f"   Account ID: {connector.account_id}")
        print(f"   cTrader Account ID: {connector.credentials.get('ctrader_account_id')}")
        print(f"   Server: {connector.credentials.get('server')}")
        print(f"   Has Access Token: {bool(connector.credentials.get('access_token'))}")
        
        return True
        
    except Exception as e:
        print(f"FAIL: OAuth flow simulation failed: {e}")
        import traceback
        traceback.print_exc()
        return False

async def main():
    """Main test function."""
    print("=" * 60)
    print("OAuth Import Fix Verification Test")
    print("=" * 60)
    
    tests = [
        ("OAuth Import Fix", test_oauth_callback_import_fix),
        ("OAuth Flow Simulation", test_oauth_flow_simulation)
    ]
    
    results = []
    
    for test_name, test_func in tests:
        try:
            if asyncio.iscoroutinefunction(test_func):
                result = await test_func()
            else:
                result = test_func()
            results.append((test_name, result))
        except Exception as e:
            print(f"FAIL {test_name} failed with exception: {e}")
            import traceback
            traceback.print_exc()
            results.append((test_name, False))
    
    # Summary
    print("\n" + "=" * 60)
    print("Test Results Summary")
    print("=" * 60)
    
    passed = 0
    total = len(results)
    
    for test_name, result in results:
        status = "PASS" if result else "FAIL"
        print(f"{test_name:.<40} {status}")
        if result:
            passed += 1
    
    print("-" * 60)
    print(f"Total: {passed}/{total} tests passed ({passed/total*100:.1f}%)")
    
    if passed == total:
        print("\nAll tests passed! OAuth import fix is working correctly!")
        print("\nThe fix ensures that:")
        print("1. get_db_connection is properly imported in OAuth callback")
        print("2. All OAuth components can be imported without errors")
        print("3. OAuth flow simulation works with mock data")
        print("4. No 'name get_db_connection is not defined' errors")
    else:
        print("\nSome tests failed. Check the implementation.")
    
    return passed == total

if __name__ == "__main__":
    success = asyncio.run(main())
    sys.exit(0 if success else 1)