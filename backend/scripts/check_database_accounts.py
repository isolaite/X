"""
Script to check what accounts exist in the manipulai database.
Compares with PRINCESS_LIVE schema to identify any missing data.
"""
import os
import sys
from pathlib import Path

# Add project root to path
ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.append(str(ROOT))

from dotenv import load_dotenv
from backend.db_pool import get_db_connection, USE_POOL
from psycopg2.extras import RealDictCursor

load_dotenv()

def check_accounts():
    """Check what accounts exist in the database."""
    if not USE_POOL:
        print("ERROR: Database pool not available (USE_POOL=False)")
        print("Please set DB_PASSWORD in your .env file")
        return
    
    try:
        with get_db_connection() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                # Check if trade_control schema exists
                cur.execute("""
                    SELECT schema_name 
                    FROM information_schema.schemata 
                    WHERE schema_name = 'trade_control'
                """)
                schema_exists = cur.fetchone()
                
                if not schema_exists:
                    print("ERROR: trade_control schema does not exist!")
                    print("Please run the migrations: backend/migrations/schema.sql")
                    return
                
                # Check if accounts table exists
                cur.execute("""
                    SELECT table_name 
                    FROM information_schema.tables 
                    WHERE table_schema = 'trade_control' 
                    AND table_name = 'accounts'
                """)
                table_exists = cur.fetchone()
                
                if not table_exists:
                    print("ERROR: trade_control.accounts table does not exist!")
                    print("Please run the migrations: backend/migrations/schema.sql")
                    return
                
                # Get all accounts
                cur.execute("""
                    SELECT id, name, broker_type, 
                           mt5_login, mt5_server, mt5_path,
                           ctrader_account_id, ctrader_server,
                           trading_enabled, manual_pause,
                           created_at
                    FROM trade_control.accounts
                    ORDER BY created_at DESC
                """)
                accounts = cur.fetchall()
                
                print(f"\n{'='*80}")
                print(f"Found {len(accounts)} account(s) in trade_control.accounts:")
                print(f"{'='*80}\n")
                
                if not accounts:
                    print("WARNING: No accounts found in database!")
                    print("\nThe schema includes a default account 'manipulai-demo'.")
                    print("If you don't see it, the migrations may not have been run.")
                    print("\nTo fix:")
                    print("1. Run: backend/migrations/schema.sql")
                    print("2. Or create an account via the UI or API")
                else:
                    for acc in accounts:
                        print(f"Account ID: {acc['id']}")
                        print(f"  Name: {acc['name']}")
                        print(f"  Broker Type: {acc['broker_type']}")
                        if acc['broker_type'] == 'mt5':
                            print(f"  MT5 Login: {acc['mt5_login']}")
                            print(f"  MT5 Server: {acc['mt5_server']}")
                            print(f"  MT5 Path: {acc['mt5_path'] or 'None (uses default)'}")
                        elif acc['broker_type'] == 'ctrader':
                            print(f"  cTrader Account ID: {acc['ctrader_account_id']}")
                            print(f"  cTrader Server: {acc['ctrader_server']}")
                        print(f"  Trading Enabled: {acc['trading_enabled']}")
                        print(f"  Manual Pause: {acc['manual_pause']}")
                        print(f"  Created: {acc['created_at']}")
                        print()
                
                # Check for 'admin' account specifically
                cur.execute("""
                    SELECT id FROM trade_control.accounts WHERE id = 'admin'
                """)
                admin_account = cur.fetchone()
                
                if not admin_account:
                    print("NOTE: No account with id='admin' found.")
                    print("The frontend uses 'admin' as a fallback account_id.")
                    print("You can either:")
                    print("  1. Create an account with id='admin' via the UI")
                    print("  2. Use one of the existing account IDs in the frontend")
                    if accounts:
                        print(f"\nAvailable account IDs: {', '.join([a['id'] for a in accounts])}")
                
    except Exception as e:
        print(f"ERROR checking database: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    check_accounts()

