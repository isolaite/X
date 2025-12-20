#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Standalone script to execute the pending_sl_tp_modifications table migration.
This script can be run from the project root directory.
"""

import os
import sys
import psycopg2
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables from .env file
# Try backend/.env first, then project root .env
BACKEND_DIR = Path(__file__).resolve().parent / "backend"
load_dotenv(BACKEND_DIR / ".env")
load_dotenv(Path(__file__).resolve().parent / ".env")

def get_db_connection_params():
    """Get database connection parameters from environment variables."""
    db_password = os.getenv("DB_PASSWORD", "") or os.getenv("DB_PASS", "")
    db_host = os.getenv("DB_HOST", "localhost")
    db_port = int(os.getenv("DB_PORT", "5432"))
    db_name = os.getenv("DB_NAME", "manipulai")
    db_user = os.getenv("DB_USER", "postgres")

    # For migrations, always connect directly to PostgreSQL on port 5432
    # even if DB_PORT is set to pgbouncer's port (e.g., 6432)
    if db_port == 6432:
        print("Note: DB_PORT was set to 6432 (pgbouncer). Using direct PostgreSQL port 5432 for migration.")
        db_port = 5432

    return {
        'host': db_host,
        'port': db_port,
        'database': db_name,
        'user': db_user,
        'password': db_password,
    }

def execute_migration():
    """Execute the add_pending_sl_tp_modifications migration."""

    print("=" * 60)
    print("Pending SL/TP Modifications Migration".center(60))
    print("=" * 60)

    db_config = get_db_connection_params()
    db_password = db_config.get('password')

    if not db_password:
        print("WARNING: DB_PASSWORD or DB_PASS environment variable is not set.")
        print("Attempting to connect without password (may work for local PostgreSQL)...")
        # If password is not set, remove it from config to avoid psycopg2 error
        db_config.pop('password')

    migration_file = Path(__file__).resolve().parent / "backend" / "migrations" / "add_pending_sl_tp_table.sql"
    if not migration_file.exists():
        print(f"ERROR: Migration file not found at {migration_file}")
        return False

    print(f"Reading migration file: {migration_file}")
    try:
        with open(migration_file, 'r') as f:
            migration_sql = f.read()
    except Exception as e:
        print(f"ERROR: Could not read migration file: {e}")
        return False

    print(f"Connecting to database: {db_config['database']}@{db_config['host']}:{db_config['port']}")
    print(f"Using user: {db_config['user']}")

    conn = None
    try:
        conn = psycopg2.connect(**db_config)
        conn.autocommit = False # Ensure transactions for migration
        cur = conn.cursor()

        print("Executing migration SQL...")
        cur.execute(migration_sql)
        conn.commit()
        print("[SUCCESS] Migration executed successfully!")
        print("  - Created 'pending_sl_tp_modifications' table")
        print("  - Created indexes for efficient lookups")
        return True
    except psycopg2.OperationalError as e:
        print(f"[ERROR] Database connection error: {e}")
        print(f"  Please check your database connection settings (DB_HOST, DB_PORT, DB_NAME, DB_USER, DB_PASSWORD)")
        print(f"  Current settings: host={db_config.get('host')}, port={db_config.get('port')}, database={db_config.get('database')}, user={db_config.get('user')}")
        if conn:
            conn.rollback()
        return False
    except Exception as e:
        print(f"[ERROR] An unexpected error occurred during migration: {e}")
        if conn:
            conn.rollback()
        return False
    finally:
        if conn:
            cur.close()
            conn.close()
            print("Database connection closed.")

if __name__ == "__main__":
    success = execute_migration()
    if success:
        print("\nMigration completed successfully!")
    else:
        print("\nMigration failed. Please check the errors above.")
    sys.exit(0 if success else 1)

