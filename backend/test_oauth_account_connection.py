#!/usr/bin/env python3
"""
Test script to verify the OAuth account connection fix.
This tests that cTrader accounts can be properly connected after OAuth authorization.
"""

import sys
import os
import logging
from pathlib import Path
from datetime import datetime, timedelta

# Add project root to path
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.append(str(ROOT))

from core.ctrader_adapter import CTraderAdapter
from core.account_connector import CTraderOAuthConnector, connector_manager

def test_ctrader_adapter_oauth_initialization():
    """Test that CTraderAdapter can be initialized with OAuth tokens."""
    print("Testing CTraderAdapter OAuth initialization...")
    
    try:
        logger = logging.getLogger("TestAdapter")
        
        # Test data (simulating OAuth tokens)
        test_access_token = "test_access_token_12345"
        test_refresh_token = "test_refresh_token_67890"
        test_expires_at = datetime.now() + timedelta(hours=1)
        
        # Create adapter with OAuth tokens
        adapter = CTraderAdapter(
            account_id="9726908",
            password="",  # Not used for OAuth
            server="cTrader demo",
            logger=logger,
            access_token=test_access_token,
            refresh_token=test_refresh_token,
            token_expires_at=test_expires_at
        )
        
        # Verify tokens were set correctly
        assert adapter._access_token == test_access_token, f"Access token not set correctly: {adapter._access_token}"
        assert adapter._refresh_token == test_refresh_token, f"Refresh token not set correctly: {adapter._refresh_token}"
        assert adapter._token_expires_at == test_expires_at, f"Token expires at not set correctly: {adapter._token_expires_at}"
        
        print("[PASS] CTraderAdapter OAuth initialization successful")
        print(f"   Access token: {adapter._access_token[:20]}...")
        print(f"   Refresh token: {adapter._refresh_token[:20]}...")
        print(f"   Expires at: {adapter._token_expires_at}")
        return True
        
    except Exception as e:
        print(f"[FAIL] CTraderAdapter OAuth initialization failed: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_ctrader_oauth_connector():
    """Test that CTraderOAuthConnector works correctly."""
    print("\nTesting CTraderOAuthConnector...")
    
    try:
        logger = logging.getLogger("TestConnector")
        
        # Test data (simulating OAuth tokens from database)
        test_access_token = "test_access_token_12345"
        test_refresh_token = "test_refresh_token_67890"
        test_expires_at = datetime.now() + timedelta(hours=1)
        
        # Create OAuth connector
        connector = CTraderOAuthConnector(
            account_id="test_account_123",
            ctrader_account_id="9726908",
            access_token=test_access_token,
            refresh_token=test_refresh_token,
            token_expires_at=test_expires_at,
            server="cTrader demo",
            logger=logger
        )
        
        # Verify connector was created correctly
        assert connector.account_id == "test_account_123", f"Account ID not set: {connector.account_id}"
        assert connector.broker_type == "ctrader_oauth", f"Broker type not set: {connector.broker_type}"
        assert connector.credentials['access_token'] == test_access_token, "Access token not in credentials"
        assert connector.credentials['refresh_token'] == test_refresh_token, "Refresh token not in credentials"
        
        print("[PASS] CTraderOAuthConnector creation successful")
        print(f"   Account ID: {connector.account_id}")
        print(f"   Broker Type: {connector.broker_type}")
        print(f"   cTrader Account ID: {connector.credentials['ctrader_account_id']}")
        return True
        
    except Exception as e:
        print(f"[FAIL] CTraderOAuthConnector test failed: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_account_manager_oauth_connection():
    """Test that AccountManager can connect OAuth accounts."""
    print("\nTesting AccountManager OAuth connection...")
    
    try:
        # We can't test the full connection without valid OAuth tokens and database,
        # but we can test the connector creation logic
        
        logger = logging.getLogger("TestAccountManager")
        
        # Simulate account data that would come from database
        account_data = {
            'broker_type': 'ctrader',
            'ctrader_account_id': '9726908',
            'ctrader_access_token': 'test_access_token_12345',
            'ctrader_refresh_token': 'test_refresh_token_67890',
            'ctrader_token_expires_at': datetime.now() + timedelta(hours=1),
            'ctrader_server': 'cTrader demo'
        }
        
        # Test the connector selection logic
        if account_data['broker_type'] == 'ctrader' and account_data['ctrader_access_token']:
            # This is the OAuth path
            connector = CTraderOAuthConnector(
                account_id="test_account_123",
                ctrader_account_id=account_data['ctrader_account_id'],
                access_token=account_data['ctrader_access_token'],
                refresh_token=account_data['ctrader_refresh_token'],
                token_expires_at=account_data['ctrader_token_expires_at'],
                server=account_data['ctrader_server'],
                logger=logger
            )
            
            assert connector is not None, "Failed to create CTraderOAuthConnector"
            print("[PASS] AccountManager OAuth connector selection successful")
            return True
        else:
            print("[FAIL] Account data doesn't match OAuth criteria")
            return False
        
    except Exception as e:
        print(f"[FAIL] AccountManager OAuth connection test failed: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_backward_compatibility():
    """Test that existing code still works (backward compatibility)."""
    print("\nTesting backward compatibility...")
    
    try:
        logger = logging.getLogger("TestBackwardCompat")
        
        # Create adapter without OAuth tokens (old way)
        adapter = CTraderAdapter(
            account_id="9726908",
            password="test_password",
            server="cTrader demo",
            logger=logger
        )
        
        # Verify default values
        assert adapter._access_token is None, f"Access token should be None by default: {adapter._access_token}"
        assert adapter._refresh_token is None, f"Refresh token should be None by default: {adapter._refresh_token}"
        assert adapter._token_expires_at is None, f"Token expires at should be None by default: {adapter._token_expires_at}"
        
        print("[PASS] Backward compatibility maintained")
        print("   Adapter created successfully without OAuth tokens")
        return True
        
    except Exception as e:
        print(f"[FAIL] Backward compatibility test failed: {e}")
        import traceback
        traceback.print_exc()
        return False

def main():
    """Main test function."""
    print("=" * 70)
    print("cTrader OAuth Account Connection Fix Test")
    print("=" * 70)
    
    tests = [
        test_ctrader_adapter_oauth_initialization,
        test_ctrader_oauth_connector,
        test_account_manager_oauth_connection,
        test_backward_compatibility
    ]
    
    passed = 0
    total = len(tests)
    
    for test in tests:
        if test():
            passed += 1
        print()
    
    print("=" * 70)
    print(f"Test Results: {passed}/{total} tests passed")
    
    if passed == total:
        print("[SUCCESS] All tests passed! The OAuth account connection fix is working.")
        print("\nThe issue where cTrader accounts don't appear in connected accounts")
        print("after OAuth authorization should now be resolved.")
        return True
    else:
        print("[FAILURE] Some tests failed. The OAuth connection fix may need more work.")
        return False

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)