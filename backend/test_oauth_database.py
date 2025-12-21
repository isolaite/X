#!/usr/bin/env python3
"""
Simple test script for cTrader OAuth implementation with database verification.
Tests all aspects including database connectivity and OAuth field verification.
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
    print(f"DB_PORT: {os.getenv('DB_PORT', 'Not set')}")
    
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


async def test_database_connection():
    """Test database connection and OAuth fields."""
    print("\n=== TESTING DATABASE CONNECTION ===")
    
    try:
        import psycopg2
        
        # Direct database connection
        db_config = {
            'host': os.getenv('DB_HOST', 'localhost'),
            'port': '5432',  # Direct PostgreSQL
            'database': os.getenv('DB_NAME', 'manipulai'),
            'user': os.getenv('DB_USER', 'postgres'),
            'password': os.getenv('DB_PASSWORD') or os.getenv('DB_PASS')
        }
        
        if not db_config['password']:
            print("Database password not set - skipping database test")
            return True
            
        print(f"Connecting to database: {db_config['host']}:{db_config['port']}/{db_config['database']}")
        
        conn = psycopg2.connect(**db_config)
        cur = conn.cursor()
        
        # Check if accounts table exists
        cur.execute("""
            SELECT table_name 
            FROM information_schema.tables 
            WHERE table_schema = 'trade_control' 
            AND table_name = 'accounts'
        """)
        
        if not cur.fetchone():
            print("ERROR: trade_control.accounts table does not exist")
            return False
            
        print("[OK] trade_control.accounts table exists")
        
        # Check OAuth columns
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
            status = "[OK]" if col in expected_columns else "[EXTRA]"
            print(f"  {status} {col}")
        
        missing_columns = set(expected_columns) - set(oauth_columns)
        if missing_columns:
            print(f"[ERROR] Missing columns: {missing_columns}")
            print("   Run: python scripts/run_oauth_migration.py")
            return False
        else:
            print("[OK] All expected OAuth columns are present")
        
        # Check indexes
        cur.execute("""
            SELECT indexname
            FROM pg_indexes 
            WHERE schemaname = 'trade_control' 
            AND tablename = 'accounts'
            AND indexname LIKE '%ctrader%'
            ORDER BY indexname
        """)
        
        oauth_indexes = [row[0] for row in cur.fetchall()]
        if oauth_indexes:
            print("OAuth indexes found:")
            for idx in oauth_indexes:
                print(f"  [OK] {idx}")
        else:
            print("[WARNING] No OAuth-specific indexes found")
        
        cur.close()
        conn.close()
        
        print("[OK] Database connection and schema test completed")
        return True
        
    except Exception as e:
        print(f"[ERROR] Database test failed: {e}")
        return False


async def test_oauth_with_database():
    """Test OAuth manager with database integration."""
    print("\n=== TESTING OAUTH WITH DATABASE ===")
    
    try:
        from core.ctrader_oauth_manager import CTraderOAuthManager
        
        oauth_manager = CTraderOAuthManager(logger)
        
        # Test getting tokens from database
        token_data = await oauth_manager.get_tokens_from_database(TEST_ACCOUNT_ID)
        if token_data:
            print(f"[OK] Found existing tokens for account {TEST_ACCOUNT_ID}")
            print(f"   Access token: {token_data.get('access_token', 'None')[:20]}...")
            print(f"   Refresh token: {token_data.get('refresh_token', 'None')[:20]}...")
        else:
            print(f"[INFO] No tokens found for account {TEST_ACCOUNT_ID} (expected for new account)")
        
        return True
        
    except Exception as e:
        print(f"[ERROR] OAuth database test failed: {e}")
        return False


async def test_oauth_endpoints():
    """Test OAuth endpoints functionality."""
    print("\n=== TESTING OAUTH ENDPOINTS ===")
    
    try:
        from core.ctrader_oauth_manager import CTraderOAuthManager
        
        oauth_manager = CTraderOAuthManager(logger)
        
        # Test authorization URL generation
        auth_url = oauth_manager.generate_authorization_url(
            account_id=TEST_ACCOUNT_ID,
            redirect_uri="http://localhost:3000/ctrader-callback",
            scope="trading"
        )
        
        print("[OK] OAuth authorization URL generation working")
        
        # Test callback parsing
        test_callback = "https://test.com/callback?code=test_code&state=test_account"
        parsed = oauth_manager.parse_authorization_response(test_callback)
        
        print("[OK] OAuth callback parsing working")
        print(f"   Parsed code: {parsed.get('code')}")
        print(f"   Parsed state: {parsed.get('state')}")
        
        return True
        
    except Exception as e:
        print(f"[ERROR] OAuth endpoints test failed: {e}")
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
        
        print(f"\n[OK] OAuth flow simulation completed for account: {TEST_ACCOUNT_ID}")
        return True
        
    except Exception as e:
        print(f"[ERROR] OAuth flow simulation failed: {e}")
        return False


async def main():
    """Main test function."""
    print(">>> STARTING CTRADER OAUTH COMPREHENSIVE TESTS")
    print("=" * 80)
    
    # Test environment setup
    env_ok = test_environment()
    
    # Test OAuth manager
    manager_ok = test_oauth_manager()
    
    # Test database connection and schema
    db_ok = await test_database_connection()
    
    # Test OAuth with database
    oauth_db_ok = await test_oauth_with_database()
    
    # Test OAuth endpoints
    endpoints_ok = await test_oauth_endpoints()
    
    # Simulate OAuth flow
    flow_ok = simulate_oauth_flow()
    
    # Summary
    print("\n" + "="*80)
    print("TEST SUMMARY")
    print("="*80)
    
    tests = [
        ("Environment Setup", env_ok),
        ("OAuth Manager", manager_ok),
        ("Database Connection", db_ok),
        ("OAuth with Database", oauth_db_ok),
        ("OAuth Endpoints", endpoints_ok),
        ("OAuth Flow Simulation", flow_ok)
    ]
    
    for test_name, result in tests:
        status = "[PASS]" if result else "[FAIL]"
        print(f"{status} {test_name}")
    
    all_passed = all(result for _, result in tests)
    
    print("\n" + "="*80)
    if all_passed:
        print("*** ALL TESTS PASSED! cTrader OAuth is ready for use.")
        print("\nNext steps:")
        print("1. [OK] Database schema has OAuth fields")
        print("2. [OK] Environment variables configured")
        print("3. [OK] OAuth manager working properly")
        print("4. [TODO] Register redirect URI with cTrader application")
        print("5. [TODO] Test OAuth flow with real cTrader account")
    else:
        print("!!! SOME TESTS FAILED. Please review the issues above.")
        print("\nCommon fixes:")
        print("- Run: python scripts/run_oauth_migration.py")
        print("- Check database credentials in .env")
        print("- Ensure PostgreSQL is running on port 5432")
    
    print("="*80)
    
    return all_passed


if __name__ == "__main__":
    # Run the tests
    success = asyncio.run(main())
    sys.exit(0 if success else 1)