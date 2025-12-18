"""
Database cleanup script - Remove invalid accounts
"""
import os
import sys
from pathlib import Path

# Add project root to path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv
# Load from backend/.env first, then root .env
load_dotenv(ROOT / "backend" / ".env")
load_dotenv(ROOT / ".env")

# Initialize database pool
from backend.db_pool import init_pool, get_db_connection
from psycopg2.extras import RealDictCursor

def cleanup_database():
    """Remove accounts with no credentials configured."""

    print("Initializing database connection pool...")
    init_pool()

    print("Connecting to database...")

    try:
        with get_db_connection() as conn:
          with conn.cursor(cursor_factory=RealDictCursor) as cur:
            # Find accounts with no credentials
            print("\nFinding accounts with no credentials...")
            cur.execute("""
                SELECT id, broker_type, mt5_login, ctrader_account_id
                FROM trade_control.accounts
                WHERE (broker_type = 'mt5' AND (mt5_login IS NULL OR mt5_password IS NULL))
                   OR (broker_type = 'ctrader' AND (ctrader_account_id IS NULL OR ctrader_password IS NULL))
            """)
            invalid_accounts = cur.fetchall()

            if invalid_accounts:
                print(f"Found {len(invalid_accounts)} invalid accounts:")
                for acc in invalid_accounts:
                    print(f"  - {acc['id']} ({acc['broker_type']})")

                # Delete them
                print("\nDeleting invalid accounts...")
                for acc in invalid_accounts:
                    cur.execute("DELETE FROM trade_control.accounts WHERE id = %s", (acc['id'],))
                    print(f"  ✅ Deleted: {acc['id']}")

                print(f"\n✅ Successfully deleted {len(invalid_accounts)} invalid accounts")
            else:
                print("✅ No invalid accounts found - database is clean!")

            # Show remaining accounts
            print("\nRemaining accounts:")
            cur.execute("""
                SELECT id, broker_type, mt5_login, ctrader_account_id, created_at
                FROM trade_control.accounts
                ORDER BY created_at DESC
            """)
            accounts = cur.fetchall()

            if accounts:
                for acc in accounts:
                    login = acc['mt5_login'] or acc['ctrader_account_id'] or 'N/A'
                    print(f"  - {acc['id']} ({acc['broker_type']}) - Login: {login}")
            else:
                print("  (No accounts)")

        print("\n✅ Database cleanup complete!")

    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    cleanup_database()

