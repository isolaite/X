#!/usr/bin/env python3
"""
Test cTrader OAuth endpoints and URL generation.
This verifies the OAuth authorization URL is correctly formatted.
"""

import sys
from pathlib import Path

# Add project root to path
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.append(str(ROOT))

def test_oauth_endpoints():
    """Test that OAuth endpoints are correctly configured."""
    
    try:
        print("Testing cTrader OAuth endpoint configuration...")
        
        from core.ctrader_oauth_manager import CTraderOAuthManager
        
        # Create OAuth manager
        oauth_manager = CTraderOAuthManager()
        print(f"Authorization endpoint: {oauth_manager.AUTHORIZATION_ENDPOINT}")
        print(f"Token endpoint: {oauth_manager.TOKEN_ENDPOINT}")
        
        # Test authorization URL generation
        test_account_id = "9726908"
        test_redirect_uri = "http://localhost:5173/oauth-callback"
        
        print(f"\nTesting authorization URL generation...")
        print(f"Account ID: {test_account_id}")
        print(f"Redirect URI: {test_redirect_uri}")
        
        auth_url = oauth_manager.generate_authorization_url(
            account_id=test_account_id,
            redirect_uri=test_redirect_uri,
            scope="trading"
        )
        
        print(f"\nGenerated authorization URL:")
        print(f"{auth_url}")
        
        # Verify the URL structure
        if "id.ctrader.com/my/settings/openapi/grantingaccess" in auth_url:
            print("✅ Authorization endpoint is correct (id.ctrader.com)")
        else:
            print("❌ Authorization endpoint is incorrect")
            return False
        
        if f"client_id={oauth_manager.client_id}" in auth_url:
            print("✅ Client ID is included")
        else:
            print("❌ Client ID missing")
            return False
        
        if f"redirect_uri={test_redirect_uri}" in auth_url:
            print("✅ Redirect URI is included")
        else:
            print("❌ Redirect URI missing")
            return False
        
        if "product=web" in auth_url:
            print("✅ Product parameter is correct")
        else:
            print("❌ Product parameter missing")
            return False
        
        if "scope=trading" in auth_url:
            print("✅ Scope is correct")
        else:
            print("❌ Scope incorrect")
            return False
        
        if f"state={test_account_id}" in auth_url:
            print("✅ State parameter is correct")
        else:
            print("❌ State parameter missing")
            return False
        
        print("\n✅ All OAuth URL components are correctly formatted!")
        return True
        
    except Exception as e:
        print(f"❌ Error testing OAuth endpoints: {e}")
        import traceback
        traceback.print_exc()
        return False

def main():
    """Main test function."""
    print("=" * 60)
    print("cTrader OAuth Endpoints Test")
    print("=" * 60)
    
    success = test_oauth_endpoints()
    
    print()
    print("=" * 60)
    
    if success:
        print("SUCCESS: OAuth endpoints are correctly configured!")
        print("The 404 error should now be resolved.")
    else:
        print("FAILURE: OAuth endpoint configuration has issues!")
    
    return success

if __name__ == "__main__":
    main()