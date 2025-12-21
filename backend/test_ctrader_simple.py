#!/usr/bin/env python3
"""
Simple test for cTrader OAuth implementation.
"""

import os
import sys
import logging
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.append(str(project_root))

# Load environment variables from .env file
env_file = Path(__file__).parent / '.env'
if env_file.exists():
    with open(env_file, 'r') as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith('#') and '=' in line:
                key, value = line.split('=', 1)
                os.environ[key] = value.strip('"')

def main():
    print("Testing cTrader OAuth Implementation")
    print("=" * 50)
    
    # Test 1: Environment Variables
    print("\n1. Testing Environment Variables...")
    client_id = os.getenv('CTRADER_CLIENT_ID')
    client_secret = os.getenv('CTRADER_CLIENT_SECRET')
    access_token = os.getenv('CTRADER_ACCESS_TOKEN')
    refresh_token = os.getenv('CTRADER_REFRESH_TOKEN')
    
    print(f"   Client ID: {'OK' if client_id else 'MISSING'}")
    print(f"   Client Secret: {'OK' if client_secret else 'MISSING'}")
    print(f"   Access Token: {'OK' if access_token else 'MISSING'}")
    print(f"   Refresh Token: {'OK' if refresh_token else 'MISSING'}")
    
    env_ok = all([client_id, client_secret, access_token, refresh_token])
    print(f"   Result: {'PASS' if env_ok else 'FAIL'}")
    
    # Test 2: Adapter Creation
    print("\n2. Testing Adapter Creation...")
    try:
        from core.ctrader_adapter import CTraderAdapter
        
        logger = logging.getLogger(__name__)
        adapter = CTraderAdapter('9726908', '', 'cTrader demo', logger)
        
        print(f"   Adapter created: OK")
        print(f"   Client ID loaded: {'OK' if adapter._client_id else 'MISSING'}")
        print(f"   Access Token loaded: {'OK' if adapter._access_token else 'MISSING'}")
        print(f"   Refresh Token loaded: {'OK' if adapter._refresh_token else 'MISSING'}")
        
        adapter_ok = all([adapter._client_id, adapter._access_token, adapter._refresh_token])
        print(f"   Result: {'PASS' if adapter_ok else 'FAIL'}")
        
    except Exception as e:
        print(f"   Error: {e}")
        adapter_ok = False
        print(f"   Result: FAIL")
    
    # Test 3: OAuth Functions
    print("\n3. Testing OAuth Functions...")
    try:
        oauth_url = adapter.get_oauth_url()
        print(f"   OAuth URL: OK ({len(oauth_url)} chars)")
        
        timeframe = adapter.get_timeframe_constant('H1')
        print(f"   Timeframe conversion: OK (H1 -> {timeframe})")
        
        functions_ok = True
        print(f"   Result: PASS")
        
    except Exception as e:
        print(f"   Error: {e}")
        functions_ok = False
        print(f"   Result: FAIL")
    
    # Test 4: Connection
    print("\n4. Testing Connection...")
    try:
        success = adapter.connect()
        print(f"   Connection: {'OK' if success else 'FAILED'}")
        print(f"   Connected status: {adapter.is_connected()}")
        
        connection_ok = success
        print(f"   Result: {'PASS' if connection_ok else 'FAIL'}")
        
    except Exception as e:
        print(f"   Error: {e}")
        connection_ok = False
        print(f"   Result: FAIL")
    
    # Test 5: Database
    print("\n5. Testing Database Integration...")
    try:
        import psycopg2
        
        db_host = os.getenv('DB_HOST', 'localhost')
        db_port = os.getenv('DB_PORT', '5432')
        db_name = os.getenv('DB_NAME', 'manipulai')
        db_user = os.getenv('DB_USER', 'postgres')
        db_pass = os.getenv('DB_PASS', 'S0DAs0da')
        
        conn_str = f"host={db_host} port={db_port} dbname={db_name} user={db_user} password={db_pass}"
        conn = psycopg2.connect(conn_str)
        cursor = conn.cursor()
        
        # Check refresh token column
        cursor.execute("""
            SELECT column_name 
            FROM information_schema.columns 
            WHERE table_schema = 'trade_control' 
            AND table_name = 'accounts' 
            AND column_name = 'ctrader_refresh_token'
        """)
        
        column_exists = cursor.fetchone() is not None
        print(f"   Refresh token column: {'OK' if column_exists else 'MISSING'}")
        
        # Check cTrader accounts
        cursor.execute("SELECT COUNT(*) FROM trade_control.accounts WHERE broker_type = 'ctrader'")
        account_count = cursor.fetchone()[0]
        print(f"   cTrader accounts: {account_count}")
        
        cursor.close()
        conn.close()
        
        database_ok = column_exists and account_count > 0
        print(f"   Result: {'PASS' if database_ok else 'FAIL'}")
        
    except Exception as e:
        print(f"   Error: {e}")
        database_ok = False
        print(f"   Result: FAIL")
    
    # Summary
    print("\n" + "=" * 50)
    print("SUMMARY")
    print("=" * 50)
    tests = [
        ("Environment Variables", env_ok),
        ("Adapter Creation", adapter_ok),
        ("OAuth Functions", functions_ok),
        ("Connection", connection_ok),
        ("Database Integration", database_ok)
    ]
    
    passed = sum(1 for _, result in tests if result)
    total = len(tests)
    
    for test_name, result in tests:
        status = "PASS" if result else "FAIL"
        print(f"{test_name:.<30} {status}")
    
    print("-" * 50)
    print(f"Total: {passed}/{total} tests passed ({passed/total*100:.1f}%)")
    
    if passed == total:
        print("\nSUCCESS: All tests passed! cTrader OAuth is ready!")
    else:
        print(f"\nWARNING: {total-passed} tests failed. Check implementation.")
    
    return passed == total

if __name__ == "__main__":
    main()