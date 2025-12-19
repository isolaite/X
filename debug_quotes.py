#!/usr/bin/env python3
import sys
sys.path.append('backend')

from backend.db_pool import get_db_connection
from backend.db_auth import get_user_id
from psycopg2.extras import RealDictCursor
import logging
logging.basicConfig(level=logging.INFO)

def debug_quotes():
    """Debug user quotes loading issue."""

    # Test user lookup
    test_users = ['admin', 'Admin', 'ADMIN']
    for username in test_users:
        user_id = get_user_id(username)
        print(f"User '{username}' -> ID: {user_id}")

        if user_id:
            # Check quotes for this user
            try:
                with get_db_connection() as conn:
                    with conn.cursor(cursor_factory=RealDictCursor) as cur:
                        cur.execute("""
                            SELECT trading_pair, created_at
                            FROM trade_control.user_quotes
                            WHERE user_id = %s
                            ORDER BY created_at ASC
                        """, (user_id,))
                        quotes = cur.fetchall()
                        print(f"  Quotes for user {username} (ID {user_id}): {len(quotes)} found")
                        for quote in quotes:
                            print(f"    - {quote['trading_pair']} (created: {quote['created_at']})")
            except Exception as e:
                print(f"  Error querying quotes: {e}")

    # Also check all users in the database
    print("\nAll users in database:")
    try:
        with get_db_connection() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute("SELECT id, username, is_active FROM trade_control.users ORDER BY id")
                users = cur.fetchall()
                for user in users:
                    print(f"  ID {user['id']}: {user['username']} (active: {user['is_active']})")
    except Exception as e:
        print(f"Error querying users: {e}")

if __name__ == '__main__':
    debug_quotes()
