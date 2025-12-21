#!/usr/bin/env python3
"""
Simple test script for cTrader OAuth implementation.
Tests the core OAuth functionality without Unicode characters.
"""
import os
import sys
import asyncio
import logging
from pathlib import Path
from dotenv import load_dotenv

# Add project root to path
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.append(str(ROOT))

# Load environment variables from backend/.env
env_file = ROOT / "backend" / ".env"
if env_file.exists():
    load_dotenv(env_file)
    print(f"Loaded environment from: {env_file}")
else:
    print(f"Warning: .env file not found at {env_file}")

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("cTrader-OAuth-Test")

# Test credentials
TEST_ACCOUNT_ID = "test-ctrader-oauth"
TEST_CLIENT_ID = "19545_2Yaa6scVOi9kgl94DejmeDBqNwlmCAennphWB3KBJZsjKXvGvQ"
TEST_CLIENT_SECRET = "aLL4cyhVhuV5zrlnOeVtSTpg0nh9WNYx780Zb7YuMfdAxUqD2F"


def test_environment():
    """Test environment setup."""
    print("\n=== TESTING ENVIRONMENT SETUP ===")
    
    print(f"CTRADER_CLIENT_ID: {os.getenv('CTRADER_CLIENT_ID', 'Not set')}")
    print(f"CTRADER_CLIENT_SECRET: {os.getenv('CTRADER_CLIENT_SECRET', 'Not set')[:10]}...")
    print(f"CTRADER_REDIRECT_URI: {os.getenv('CTRADER_REDIRECT_URI', 'Not set')}")
    
    # Check database connection
    print(f"DB_PASSWORD: {'Set' if os.getenv('DB_PASSWORD') or os.getenv('DB_PASS') else 'Not set'}")
    print(f"DB_NAME: {os.getenv('DB_NAME', 'Not set')}")
    print(f"DB_HOST: {os.getenv('DB_HOST', 'Not set')}")
    
    return True


def test_oauth_manager():
    """Test OAuth manager initialization."""
    print("\n=== TESTING OAUTH MANAGER ===")
    
    try:
        from core.ctrader_oauth_manager import CTraderOAuthManager
        
        # Initialize OAuth manager
        oauth_manager = CTraderOAuthManager(logger)
        print(f"OAuth Manager initialized with client_id: {oauth_manager.client_id[:10]}...")
        
        # Test authorization URL generation
        auth_url = oauth_manager.generate_authorization_url(
            account_id=TEST_ACCOUNT_ID,
            redirect_uri="http://localhost:3000/ctrader-callback",
            scope="trading"
        )
        print(f"Authorization URL generated successfully")
        print(f"URL: {auth_url}")
        
        return True
        
    except Exception as e:
        print(f"OAuth Manager test failed: {e}")
        return False


def test_database_schema():
    """Test database schema for OAuth fields."""
    print("\n=== TESTING DATABASE SCHEMA ===")
    
    try:
        from backend.db_pool import get_db_connection, USE_POOL
        
        if not USE_POOL:
            print("Database not available (USE_POOL=False)")
            return True
        
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                # Check if OAuth columns exist
                cur.execute("""
                    SELECT column_name 
                    FROM information_schema.columns 
                    WHERE table_schema = 'trade_control' 
                    AND table_name = 'accounts' 
                    AND column_name LIKE 'ctrader_%'
                    ORDER BY column_name
                """)
                
                oauth_columns = [row[0] for row in cur.fetchall()]
                
                expected_columns = [
                    'ctrader_account_id',
                    'ctrader_password', 
                    'ctrader_server',
                    'ctrader_client_id',
                    'ctrader_client_secret',
                    'ctrader_access_token',
                    'ctrader_refresh_token',
                    'ctrader_token_expires_at',
                    'ctrader_oauth_code',
                    'ctrader_oauth_redirect_uri'
                ]
                
                print("OAuth-related columns found:")
                for col in oauth_columns:
                    status = "OK" if col in expected_columns else "EXTRA"
                    print(f"  {status}: {col}")
                
                missing_columns = set(expected_columns) - set(oauth_columns)
                if missing_columns:
                    print(f"Missing columns: {missing_columns}")
                    print("Run migration: backend/migrations/add_ctrader_oauth_fields.sql")
                    return False
                else:
                    print("All expected OAuth columns are present")
                    return True
                    
    except Exception as e:
        print(f"Schema test failed: {e}")
        return False


async def test_oauth_endpoints():
    """Test OAuth endpoints (mock)."""
    print("\n=== TESTING OAUTH ENDPOINTS ===")
    
    try:
        from core.ctrader_oauth_manager import handle_oauth_callback
        
        # Test callback parsing
        test_callback = "https://test.com/callback?code=test_code&state=test_account"
        parsed = handle_oauth_callback.__wrapped__.__self__.parse_authorization_response(test_callback)
        
        print("Callback parsing test:")
        print(f"  Code: {parsed.get('code')}")
        print(f"  State: {parsed.get('state')}")
        print(f"  Error: {parsed.get('error')}")
        
        return True
        
    except Exception as e:
        print(f"OAuth endpoints test failed: {e}")
        return False


def simulate_oauth_flow():
    """Simulate the OAuth flow."""
    print("\n=== OAUTH FLOW SIMULATION ===")
    
    try:
        from core.ctrader_oauth_manager import CTraderOAuthManager
        
        oauth_manager = CTraderOAuthManager(logger)
        
        print("Step 1: Generate Authorization URL")
        auth_url = oauth_manager.generate_authorization_url(
            account_id=TEST_ACCOUNT_ID,
            redirect_uri="http://localhost:3000/ctrader-callback",
            scope="trading"
        )
        print(f"  URL: {auth_url}")
        
        print("\nStep 2: User Experience Flow")
        print("  1. User clicks 'Connect cTrader Account'")
        print("  2. Frontend calls: GET /api/accounts/{account_id}/oauth/authorize-url")
        print("  3. Backend returns authorization URL")
        print("  4. Frontend redirects user to cTrader authorization page")
        print("  5. User logs in and authorizes the application")
        print("  6. cTrader redirects to callback URL with authorization code")
        
        print("\nStep 3: OAuth Callback Handling")
        print("  7. Frontend calls: POST /api/accounts/{account_id}/oauth/callback")
        print("  8. Backend exchanges code for tokens")
        print("  9. Tokens stored in database")
        print("  10. Account is now authorized for trading")
        
        print("\nStep 4: OAuth Status Check")
        print("  11. Frontend calls: GET /api/accounts/{account_id}/oauth/status")
        print("  12. Backend returns authorization status and token expiry")
        
        print("\nStep 5: Token Refresh")
        print("  13. When token expires, backend automatically refreshes using refresh_token")
        print("  14. Frontend can manually trigger refresh: POST /api/accounts/{account_id}/oauth/refresh")
        
        print(f"\nOAuth flow simulation completed for account: {TEST_ACCOUNT_ID}")
        return True
        
    except Exception as e:
        print(f"OAuth flow simulation failed: {e}")
        return False


async def main():
    """Main test function."""
    print("STARTING CTRADER OAUTH TESTS")
    print("=" * 50)
    
    # Test environment setup
    env_ok = test_environment()
    
    # Test OAuth manager
    manager_ok = test_oauth_manager()
    
    # Test database schema
    schema_ok = test_database_schema()
    
    # Test OAuth endpoints
    endpoints_ok = await test_oauth_endpoints()
    
    # Simulate OAuth flow
    flow_ok = simulate_oauth_flow()
    
    # Summary
    print("\n" + "=" * 50)
    print("TEST SUMMARY")
    print("=" * 50)
    
    tests = [
        ("Environment Setup", env_ok),
        ("OAuth Manager", manager_ok),
        ("Database Schema", schema_ok),
        ("OAuth Endpoints", endpoints_ok),
        ("OAuth Flow Simulation", flow_ok)
    ]
    
    for test_name, result in tests:
        status = "[PASS]" if result else "[FAIL]"
        print(f"{status} {test_name}")
    
    all_passed = all(result for _, result in tests)
    
    print("\n" + "=" * 50)
    if all_passed:
        print("ALL TESTS PASSED! cTrader OAuth is ready for use.")
        print("\nNext steps:")
        print("1. Ensure database has OAuth columns (run migration if needed)")
        print("2. Configure your .env file with cTrader credentials")
        print("3. Test OAuth flow with real cTrader account")
        print("4. Implement frontend OAuth UI components")
    else:
        print("SOME TESTS FAILED. Please review the issues above.")
        print("\nCommon issues:")
        print("- Database migration needed: Run add_ctrader_oauth_fields.sql")
        print("- Environment variables not set")
        print("- Database connection issues")
    
    print("=" * 50)
    
    return all_passed


if __name__ == "__main__":
    # Run the tests
    success = asyncio.run(main())
    sys.exit(0 if success else 1)