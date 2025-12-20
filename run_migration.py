#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Standalone script to execute the user_messages viewed_at migration.
This script can be run from the project root directory.
"""

import os
import sys
import psycopg2
from pathlib import Path
from dotenv import load_dotenv
import getpass

# Fix Windows console encoding
if sys.platform == 'win32':
    import codecs
    sys.stdout = codecs.getwriter('utf-8')(sys.stdout.buffer, 'strict')
    sys.stderr = codecs.getwriter('utf-8')(sys.stderr.buffer, 'strict')

# Load .env file from backend directory first, then project root (same as backend/app.py)
ROOT = Path(__file__).resolve().parent
BACKEND_DIR = ROOT / "backend"
load_dotenv(BACKEND_DIR / ".env")  # Try backend/.env first
load_dotenv(ROOT / ".env")  # Then try root .env (overrides backend/.env if exists)

def execute_migration():
    """Execute the add_user_messages_viewed_at migration."""
    
    # Get database connection parameters from environment
    db_password = os.getenv("DB_PASSWORD", "") or os.getenv("DB_PASS", "")
    if not db_password:
        print("DB_PASSWORD or DB_PASS environment variable is not set.")
        print("Checked locations:")
        print(f"  - {BACKEND_DIR / '.env'}")
        print(f"  - {ROOT / '.env'}")
        print()
        print("Please enter your database password:")
        db_password = getpass.getpass("Password: ")
        if not db_password:
            print("ERROR: Password is required.")
            return False
    
    # For migrations, connect directly to PostgreSQL (not through pgbouncer)
    # Pgbouncer is typically on port 6432, but migrations should use direct PostgreSQL port 5432
    db_port = int(os.getenv("DB_PORT", "5432"))
    # If DB_PORT is set to pgbouncer port (6432), use PostgreSQL port (5432) instead
    if db_port == 6432:
        db_port = 5432
        print(f"Note: DB_PORT was set to 6432 (pgbouncer). Using direct PostgreSQL port 5432 for migration.")
    
    db_config = {
        'host': os.getenv("DB_HOST", "localhost"),
        'port': db_port,
        'database': os.getenv("DB_NAME", "manipulai"),
        'user': os.getenv("DB_USER", "postgres"),
        'password': db_password,
    }
    
    # Read the migration SQL file
    migration_file = BACKEND_DIR / "migrations" / "add_user_messages_viewed_at.sql"
    
    if not migration_file.exists():
        print(f"ERROR: Migration file not found: {migration_file}")
        return False
    
    print(f"Reading migration file: {migration_file}")
    with open(migration_file, 'r', encoding='utf-8') as f:
        sql = f.read()
    
    print(f"Connecting to database: {db_config['database']}@{db_config['host']}:{db_config['port']}")
    print(f"Using user: {db_config['user']}")
    
    try:
        # Connect to database
        conn = psycopg2.connect(**db_config)
        conn.autocommit = False
        
        with conn.cursor() as cur:
            print("Executing migration SQL...")
            # Execute the migration SQL
            cur.execute(sql)
            conn.commit()
        
        print("[SUCCESS] Migration executed successfully!")
        print("  - Added 'viewed_at' column to trade_control.user_messages table")
        print("  - Created index for unviewed messages")
        conn.close()
        return True
        
    except psycopg2.OperationalError as e:
        error_msg = str(e)
        print(f"[ERROR] Database connection error: {e}")
        print("  Please check your database connection settings (DB_HOST, DB_PORT, DB_NAME, DB_USER, DB_PASSWORD)")
        print(f"  Current settings: host={db_config['host']}, port={db_config['port']}, database={db_config['database']}, user={db_config['user']}")
        
        # If database doesn't exist, try to list available databases
        if "no such database" in error_msg.lower() or "database" in error_msg.lower():
            print("\n  Attempting to list available databases...")
            try:
                # Connect to default 'postgres' database to list databases
                list_config = db_config.copy()
                list_config['database'] = 'postgres'
                list_conn = psycopg2.connect(**list_config)
                with list_conn.cursor() as cur:
                    cur.execute("SELECT datname FROM pg_database WHERE datistemplate = false;")
                    databases = [row[0] for row in cur.fetchall()]
                    print(f"  Available databases: {', '.join(databases)}")
                list_conn.close()
            except Exception as list_e:
                print(f"  Could not list databases: {list_e}")
        
        return False
    except psycopg2.errors.DuplicateColumn as e:
        print("[INFO] Column 'viewed_at' already exists. Migration may have already been run.")
        print("  This is not an error - the migration is already applied.")
        return True
    except psycopg2.errors.DuplicateObject as e:
        print("[INFO] Index or object already exists. Migration may have already been run.")
        print("  This is not an error - the migration is already applied.")
        return True
    except Exception as e:
        print(f"[ERROR] Error executing migration: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    print("=" * 60)
    print("User Messages Viewed At Migration")
    print("=" * 60)
    print()
    
    success = execute_migration()
    
    print()
    if success:
        print("Migration completed successfully!")
        sys.exit(0)
    else:
        print("Migration failed. Please check the errors above.")
        sys.exit(1)

