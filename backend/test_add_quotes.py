"""
Test script to add quotes directly to the database for admin user.
This helps isolate whether the issue is with database interaction or frontend/cache.
"""
import sys
import os
from pathlib import Path
from dotenv import load_dotenv

# Add project root to path
ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

# Set working directory
os.chdir(ROOT)

# Load environment variables
load_dotenv()

from backend.db_pool import get_db_connection
from psycopg2.extras import RealDictCursor

def add_test_quotes():
    """Add test quotes to database for admin user."""
    test_quotes = ['XAUUSD', 'EURUSD', 'GBPUSD', 'BTCUSD', 'USDJPY']
    
    try:
        with get_db_connection() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                # First, find the admin user
                cur.execute("SELECT id, username FROM trade_control.users WHERE username = 'admin' OR LOWER(username) = 'admin'")
                user = cur.fetchone()
                
                if not user:
                    print("ERROR: Admin user not found in database!")
                    print("\nAvailable users:")
                    cur.execute("SELECT id, username FROM trade_control.users LIMIT 10")
                    all_users = cur.fetchall()
                    for u in all_users:
                        print(f"  - {u['username']} (ID: {u['id']})")
                    return False
                
                user_id = user['id']
                username = user['username']
                print(f"Found user: {username} (ID: {user_id})")
                
                # Check existing quotes
                cur.execute("""
                    SELECT trading_pair FROM trade_control.user_quotes
                    WHERE user_id = %s
                    ORDER BY created_at ASC
                """, (user_id,))
                existing = [row['trading_pair'] for row in cur.fetchall()]
                print(f"\nExisting quotes: {existing if existing else 'None'}")
                
                # Add test quotes
                added = []
                skipped = []
                for quote in test_quotes:
                    if quote in existing:
                        skipped.append(quote)
                        print(f"  SKIP: {quote} (already exists)")
                    else:
                        try:
                            cur.execute("""
                                INSERT INTO trade_control.user_quotes (user_id, trading_pair)
                                VALUES (%s, %s)
                                ON CONFLICT (user_id, trading_pair) DO NOTHING
                                RETURNING id
                            """, (user_id, quote))
                            result = cur.fetchone()
                            if result:
                                added.append(quote)
                                print(f"  ADDED: {quote} (ID: {result['id']})")
                            else:
                                skipped.append(quote)
                                print(f"  SKIP: {quote} (conflict)")
                        except Exception as e:
                            print(f"  ERROR adding {quote}: {e}")
                
                # Verify the quotes were added
                cur.execute("""
                    SELECT trading_pair FROM trade_control.user_quotes
                    WHERE user_id = %s
                    ORDER BY created_at ASC
                """, (user_id,))
                final_quotes = [row['trading_pair'] for row in cur.fetchall()]
                
                print(f"\n{'='*60}")
                print(f"SUMMARY:")
                print(f"  Added: {len(added)} quotes - {added}")
                print(f"  Skipped: {len(skipped)} quotes - {skipped}")
                print(f"  Total quotes for {username}: {len(final_quotes)}")
                print(f"  All quotes: {final_quotes}")
                print(f"{'='*60}")
                
                return True
                
    except Exception as e:
        print(f"ERROR: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    print("="*60)
    print("TEST: Adding quotes directly to database for admin user")
    print("="*60)
    print()
    
    success = add_test_quotes()
    
    if success:
        print("\n[SUCCESS] Test completed successfully!")
        print("\nNow try:")
        print("  1. Refresh the Quotes page in the frontend")
        print("  2. Check if the quotes appear")
        print("  3. Try adding a new quote via the UI")
        print("  4. Check backend logs for any errors")
    else:
        print("\n[FAILED] Test failed. Check the errors above.")

