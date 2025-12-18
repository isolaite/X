"""
Test script to check if news articles exist in database and verify retrieval.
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
from backend.news_db import get_user_news
from psycopg2.extras import RealDictCursor

def test_news_retrieval():
    """Test news retrieval from database."""
    try:
        # Find admin user
        with get_db_connection() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute("SELECT id, username FROM trade_control.users WHERE username = 'admin' OR LOWER(username) = 'admin'")
                user = cur.fetchone()
                
                if not user:
                    print("ERROR: Admin user not found!")
                    return False
                
                user_id = user['id']
                username = user['username']
                print(f"Found user: {username} (ID: {user_id})")
                print()
                
                # Get user's quotes
                cur.execute("""
                    SELECT trading_pair
                    FROM trade_control.user_quotes
                    WHERE user_id = %s
                    ORDER BY created_at ASC
                """, (user_id,))
                quotes = [row['trading_pair'] for row in cur.fetchall()]
                print(f"User quotes: {quotes}")
                print()
                
                # Check total articles in database
                cur.execute("SELECT COUNT(*) as count FROM trade_control.news_articles")
                total_articles = cur.fetchone()['count']
                print(f"Total articles in database: {total_articles}")
                
                if total_articles == 0:
                    print("\n[WARNING] No articles in database! News needs to be fetched first.")
                    return False
                
                # Check articles with matching trading pairs
                if quotes:
                    cur.execute("""
                        SELECT COUNT(*) as count 
                        FROM trade_control.news_articles 
                        WHERE trading_pairs && %s::text[]
                    """, (quotes,))
                    matching_articles = cur.fetchone()['count']
                    print(f"Articles matching user's quotes: {matching_articles}")
                else:
                    print("[WARNING] User has no quotes selected!")
                
                print()
                print("="*60)
                print("TESTING get_user_news FUNCTION:")
                print("="*60)
                
                # Test the get_user_news function
                if quotes:
                    test_pairs = quotes[:5]  # Use first 5 quotes
                    print(f"Testing with pairs: {test_pairs}")
                    articles = get_user_news(user_id, test_pairs, limit=12)
                    print(f"get_user_news returned: {len(articles)} articles")
                    
                    if articles:
                        print("\nSample article structure:")
                        sample = articles[0]
                        print(f"  Keys: {list(sample.keys())}")
                        print(f"  ID: {sample.get('id')}")
                        print(f"  Title: {sample.get('title', 'N/A')[:50]}...")
                        print(f"  URL: {sample.get('url', 'N/A')}")
                        print(f"  Has full_text: {bool(sample.get('full_text'))}")
                        print(f"  Has ai_summary: {bool(sample.get('ai_summary'))}")
                    else:
                        print("\n[WARNING] get_user_news returned empty list!")
                        print("This could mean:")
                        print("  1. No articles match the trading pairs")
                        print("  2. The query is not working correctly")
                        print("  3. Articles exist but don't have matching trading_pairs")
                else:
                    print("Cannot test - user has no quotes")
                
                print()
                print("="*60)
                print("CHECKING RECENT ARTICLES:")
                print("="*60)
                
                # Show recent articles regardless of trading pairs
                cur.execute("""
                    SELECT id, title, article_url, trading_pairs, created_at
                    FROM trade_control.news_articles
                    ORDER BY created_at DESC
                    LIMIT 5
                """)
                recent = cur.fetchall()
                
                if recent:
                    for i, article in enumerate(recent, 1):
                        print(f"{i}. {article['title'][:60]}...")
                        print(f"   URL: {article['article_url']}")
                        print(f"   Pairs: {article['trading_pairs']}")
                        print(f"   Created: {article['created_at']}")
                        print()
                else:
                    print("No articles found in database")
                
                return True
                
    except Exception as e:
        print(f"ERROR: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    print("="*60)
    print("TESTING NEWS DATABASE RETRIEVAL")
    print("="*60)
    print()
    
    test_news_retrieval()

