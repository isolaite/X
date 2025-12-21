#!/usr/bin/env python3
"""
Test script to verify cTrader Open API connection after installing the package.
"""

import asyncio
import sys
import os
from pathlib import Path

# Add project root to path
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.append(str(ROOT))

def test_ctrader_api_import():
    """Test that cTrader Open API can be imported."""
    print("=== Testing cTrader Open API Import ===")
    
    try:
        # Test import
        from ctrader_open_api import Client, Protobuf, TcpProtocol, EndPoints
        print("PASS: ctrader_open_api imported successfully")
        
        # Test protobuf messages import
        from ctrader_open_api.messages.OpenApiMessages_pb2 import (
            ProtoOAApplicationAuthReq,
            ProtoOAAccountAuthReq,
            ProtoOAAccountAuthRes,
            ProtoOANewOrderReq,
            ProtoOAClosePositionReq,
            ProtoOAAmendPositionSLTPReq,
            ProtoOASpotEvent,
            ProtoOADepthEvent
        )
        print("PASS: cTrader protobuf messages imported successfully")
        
        # Test endpoints
        print(f"Demo host: {EndPoints.PROTOBUF_DEMO_HOST}")
        print(f"Live host: {EndPoints.PROTOBUF_LIVE_HOST}")
        print(f"Port: {EndPoints.PROTOBUF_PORT}")
        print("PASS: cTrader endpoints accessible")
        
        return True
        
    except Exception as e:
        print(f"FAIL: cTrader API import failed: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_ctrader_adapter_initialization():
    """Test that CTraderAdapter can be initialized with Open API."""
    print("\n=== Testing CTrader Adapter Initialization ===")
    
    try:
        from core.ctrader_adapter import CTraderAdapter
        import logging
        
        logger = logging.getLogger("TestAdapter")
        logger.setLevel(logging.INFO)
        
        # Test initialization
        adapter = CTraderAdapter(
            account_id="9726908",
            password="test_password",  # Not used with OAuth
            server="cTrader-Demo",
            logger=logger,
            access_token="test_access_token",
            refresh_token="test_refresh_token"
        )
        
        print("PASS: CTraderAdapter initialized successfully")
        print(f"   Account ID: {adapter.account_id}")
        print(f"   Server: {adapter.server}")
        print(f"   Has Access Token: {bool(adapter._access_token)}")
        
        # Test that Open API is now available
        from core.ctrader_adapter import CTRADER_OPEN_API_AVAILABLE
        if CTRADER_OPEN_API_AVAILABLE:
            print("PASS: CTRADER_OPEN_API_AVAILABLE is True")
        else:
            print("FAIL: CTRADER_OPEN_API_AVAILABLE is still False")
            return False
        
        return True
        
    except Exception as e:
        print(f"FAIL: CTraderAdapter initialization failed: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_oauth_credentials():
    """Test that OAuth credentials are properly set."""
    print("\n=== Testing OAuth Credentials ===")
    
    try:
        # Check environment variables
        client_id = os.getenv("CTRADER_CLIENT_ID")
        client_secret = os.getenv("CTRADER_CLIENT_SECRET")
        
        if client_id:
            print(f"* CTRADER_CLIENT_ID found: {client_id[:10]}...")
        else:
            print("WARNING: CTRADER_CLIENT_ID not found in environment")
        
        if client_secret:
            print(f"* CTRADER_CLIENT_SECRET found: {client_secret[:10]}...")
        else:
            print("WARNING: CTRADER_CLIENT_SECRET not found in environment")
        
        # Test OAuth manager
        from core.ctrader_oauth_manager import CTraderOAuthManager
        oauth_manager = CTraderOAuthManager()
        
        print("PASS: OAuth manager created successfully")
        print(f"   Client ID: {oauth_manager.client_id[:10]}...")
        
        return True
        
    except Exception as e:
        print(f"FAIL: OAuth credentials test failed: {e}")
        import traceback
        traceback.print_exc()
        return False

async def main():
    """Main test function."""
    print("=" * 60)
    print("cTrader Open API Connection Test")
    print("=" * 60)
    
    tests = [
        ("cTrader API Import", test_ctrader_api_import),
        ("CTrader Adapter Initialization", test_ctrader_adapter_initialization),
        ("OAuth Credentials", test_oauth_credentials)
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
        print("\nAll tests passed! cTrader Open API is ready!")
        print("\nNext steps:")
        print("1. Test OAuth flow with real cTrader account")
        print("2. Verify account appears in frontend")
        print("3. Test trading operations")
        print("\nThe 'ctrader_open_api not available' error should be resolved!")
    else:
        print("\nSome tests failed. Check the implementation.")
    
    return passed == total

if __name__ == "__main__":
    success = asyncio.run(main())
    sys.exit(0 if success else 1)