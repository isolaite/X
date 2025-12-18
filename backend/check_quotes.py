"""
Check quotes in database for admin user.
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

def check_quotes():
    """Check quotes in database for admin user."""
    try:
        with get_db_connection() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                # Find admin user
                cur.execute("SELECT id, username FROM trade_control.users WHERE username = 'admin' OR LOWER(username) = 'admin'")
                user = cur.fetchone()
                
                if not user:
                    print("ERROR: Admin user not found!")
                    return False
                
                user_id = user['id']
                username = user['username']
                print(f"Found user: {username} (ID: {user_id})")
                print()
                
                # Get all quotes for admin
                cur.execute("""
                    SELECT trading_pair, created_at
                    FROM trade_control.user_quotes
                    WHERE user_id = %s
                    ORDER BY created_at ASC
                """, (user_id,))
                quotes = cur.fetchall()
                
                print("="*60)
                print(f"QUOTES FOR {username.upper()}:")
                print("="*60)
                
                if not quotes:
                    print("  No quotes found in database.")
                else:
                    print(f"  Total quotes: {len(quotes)}")
                    print()
                    for i, quote in enumerate(quotes, 1):
                        print(f"  {i}. {quote['trading_pair']} (added: {quote['created_at']})")
                
                print()
                print("="*60)
                
                # Check for the specific three pairs mentioned
                expected_pairs = ['USDSEK', 'USDNOK', 'USDDKK']
                found_pairs = [q['trading_pair'] for q in quotes]
                
                print("VERIFICATION:")
                print("="*60)
                for pair in expected_pairs:
                    if pair in found_pairs:
                        print(f"  [OK] {pair} - Found in database")
                    else:
                        print(f"  [MISSING] {pair} - Not found in database")
                
                print()
                return True
                
    except Exception as e:
        print(f"ERROR: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    print("="*60)
    print("CHECKING QUOTES IN DATABASE FOR ADMIN USER")
    print("="*60)
    print()
    
    check_quotes()

