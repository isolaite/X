"""
Migration script to add default_mt5_path column to users table
"""
import os
import sys
from pathlib import Path
from dotenv import load_dotenv
import psycopg2
from psycopg2.extensions import ISOLATION_LEVEL_AUTOCOMMIT

from backend.env import load_env, get_db_config

# Load environment variables
load_env()

def run_migration():
    """Run the migration to add default_mt5_path column."""
    db_config = get_db_config()
    
    if not db_config['password']:
        print("ERROR: DB_PASSWORD or DB_PASS not set. Cannot run migration.")
        sys.exit(1)
    
    try:
        # Try direct connection (not via pgbouncer)
        conn = psycopg2.connect(
            dbname=db_config['dbname'],
            user=db_config['user'],
            password=db_config['password'],
            host=db_config['host'],
            port=db_config['port']
        )
        conn.set_isolation_level(ISOLATION_LEVEL_AUTOCOMMIT)
        cur = conn.cursor()
        
        # Add column if it doesn't exist
        cur.execute("""
            ALTER TABLE trade_control.users 
            ADD COLUMN IF NOT EXISTS default_mt5_path TEXT;
        """)
        
        # Add comment
        cur.execute("""
            COMMENT ON COLUMN trade_control.users.default_mt5_path IS 
            'Default MT5 installation path for this user. Used when connecting new MT5 accounts.';
        """)
        
        print("✓ Migration completed successfully")
        print("✓ Added default_mt5_path column to trade_control.users table")
        
        cur.close()
        conn.close()
        
    except Exception as e:
        print(f"ERROR: Migration failed: {e}")
        sys.exit(1)

if __name__ == "__main__":
    run_migration()

