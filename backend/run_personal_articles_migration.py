"""
Run migration to add personal articles support.
"""
import os
import sys
import psycopg2
from dotenv import load_dotenv

# Add the backend directory to the Python path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.db_pool import init_pool, get_db_connection, close_pool

# Load environment variables
load_dotenv()

def run_migration():
    print("============================================================")
    print("Personal Articles Migration")
    print("============================================================")

    try:
        init_pool(minconn=1, maxconn=1)

        with get_db_connection() as conn:
            with conn.cursor() as cur:
                print("Adding user_id column to news_articles...")
                cur.execute("""
                    ALTER TABLE trade_control.news_articles 
                    ADD COLUMN IF NOT EXISTS user_id INTEGER REFERENCES trade_control.users(id) ON DELETE CASCADE
                """)
                
                print("Creating index...")
                cur.execute("""
                    CREATE INDEX IF NOT EXISTS idx_news_articles_user_id 
                    ON trade_control.news_articles(user_id) 
                    WHERE user_id IS NOT NULL
                """)
                
                conn.commit()
        
        print("\n============================================================")
        print("Migration completed successfully!")
        print("============================================================")
        return True

    except Exception as e:
        print(f"\nMigration failed: {e}")
        return False
    finally:
        close_pool()

if __name__ == "__main__":
    run_migration()

