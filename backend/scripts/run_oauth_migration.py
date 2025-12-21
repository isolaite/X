#!/usr/bin/env python3
"""
Database Migration Script for cTrader OAuth Fields
Uses .env file and connects directly to PostgreSQL on port 5432 (not pgbouncer)
"""
import os
import sys
import psycopg2
from pathlib import Path
from dotenv import load_dotenv

def load_env():
    """Load environment variables from .env file in backend directory."""
    backend_dir = Path(__file__).resolve().parent.parent
    env_file = backend_dir / ".env"
    
    if env_file.exists():
        load_dotenv(env_file)
        print(f"Loaded environment from: {env_file}")
    else:
        print(f"Warning: .env file not found at {env_file}")
    
    return env_file.exists()

def get_db_config():
    """Get database configuration from environment variables."""
    config = {
        'host': os.getenv('DB_HOST', 'localhost'),
        'port': '5432',  # Force direct PostgreSQL connection, ignore pgbouncer
        'database': os.getenv('DB_NAME', 'manipulai'),
        'user': os.getenv('DB_USER', 'postgres'),
        'password': os.getenv('DB_PASSWORD') or os.getenv('DB_PASS')
    }
    
    if not config['password']:
        raise ValueError("DB_PASSWORD or DB_PASS environment variable is required")
    
    return config

def run_migration():
    """Run the OAuth fields migration."""
    print("=" * 60)
    print("CTRADER OAUTH DATABASE MIGRATION")
    print("=" * 60)
    
    # Load environment variables
    env_loaded = load_env()
    if not env_loaded:
        print("ERROR: Could not load .env file")
        return False
    
    try:
        # Get database configuration
        db_config = get_db_config()
        print(f"Database config:")
        print(f"  Host: {db_config['host']}:{db_config['port']} (DIRECT POSTGRES, not pgbouncer)")
        print(f"  Database: {db_config['database']}")
        print(f"  User: {db_config['user']}")
        
        # Read migration SQL
        migration_file = Path(__file__).resolve().parent.parent / "migrations" / "add_ctrader_oauth_fields.sql"
        
        if not migration_file.exists():
            print(f"ERROR: Migration file not found: {migration_file}")
            return False
        
        with open(migration_file, 'r') as f:
            migration_sql = f.read()
        
        print(f"Loaded migration from: {migration_file}")
        
        # Connect to database (direct connection on port 5432, not pgbouncer)
        print("\nConnecting to database...")
        conn = psycopg2.connect(**db_config)
        cur = conn.cursor()
        
        # Check current schema
        print("\nChecking current OAuth columns...")
        cur.execute("""
            SELECT column_name 
            FROM information_schema.columns 
            WHERE table_schema = 'trade_control' 
            AND table_name = 'accounts' 
            AND column_name LIKE 'ctrader_%'
            ORDER BY column_name
        """)
        
        existing_columns = [row[0] for row in cur.fetchall()]
        print(f"Existing OAuth columns: {existing_columns}")
        
        # Run migration
        print("\nRunning migration...")
        cur.execute(migration_sql)
        conn.commit()
        print("Migration executed successfully!")
        
        # Verify new columns
        print("\nVerifying new OAuth columns...")
        cur.execute("""
            SELECT column_name, data_type, is_nullable
            FROM information_schema.columns 
            WHERE table_schema = 'trade_control' 
            AND table_name = 'accounts' 
            AND column_name LIKE 'ctrader_%'
            ORDER BY column_name
        """)
        
        columns = cur.fetchall()
        print("OAuth columns in database:")
        for col_name, data_type, is_nullable in columns:
            nullable = "NULL" if is_nullable == 'YES' else "NOT NULL"
            print(f"  {col_name}: {data_type} {nullable}")
        
        # Check indexes
        print("\nChecking OAuth-related indexes...")
        cur.execute("""
            SELECT indexname, indexdef
            FROM pg_indexes 
            WHERE schemaname = 'trade_control' 
            AND tablename = 'accounts'
            AND indexname LIKE '%ctrader%'
            ORDER BY indexname
        """)
        
        indexes = cur.fetchall()
        if indexes:
            print("OAuth indexes:")
            for index_name, index_def in indexes:
                print(f"  {index_name}: {index_def}")
        else:
            print("No OAuth-specific indexes found")
        
        # Cleanup
        cur.close()
        conn.close()
        
        print("\n" + "=" * 60)
        print("MIGRATION COMPLETED SUCCESSFULLY!")
        print("=" * 60)
        print("[OK] OAuth fields added to accounts table")
        print("[OK] Indexes created for performance")
        print("[OK] Database schema updated")
        print("\nNext steps:")
        print("1. Restart your application to use new OAuth fields")
        print("2. Configure cTrader OAuth credentials in .env")
        print("3. Test OAuth flow with frontend")
        
        return True
        
    except Exception as e:
        print(f"\n[ERROR] MIGRATION FAILED: {e}")
        print("\nCommon issues:")
        print("- Database server not running on port 5432")
        print("- Wrong database credentials in .env")
        print("- Permission issues with postgres user")
        print("- Database 'manipulai' doesn't exist")
        
        return False

if __name__ == "__main__":
    success = run_migration()
    sys.exit(0 if success else 1)