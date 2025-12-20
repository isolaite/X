#!/usr/bin/env python3
"""
Script to execute database migrations.
Usage: python execute_migration.py <migration_file.sql>
"""

import sys
import os
import psycopg2
from pathlib import Path

# Add project root to path to import db_pool
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from backend.db_pool import get_db_connection, USE_POOL

def execute_migration(migration_file):
    """Execute a SQL migration file."""
    if not USE_POOL:
        print("ERROR: Database pool is not configured. Cannot execute migration.")
        return False
    
    migration_path = Path(__file__).parent / migration_file
    
    if not migration_path.exists():
        print(f"ERROR: Migration file not found: {migration_path}")
        return False
    
    print(f"Reading migration file: {migration_path}")
    with open(migration_path, 'r', encoding='utf-8') as f:
        sql = f.read()
    
    print("Executing migration...")
    try:
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                # Execute the migration SQL
                cur.execute(sql)
                conn.commit()
        print("✓ Migration executed successfully!")
        return True
    except Exception as e:
        print(f"✗ Error executing migration: {e}")
        return False

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python execute_migration.py <migration_file.sql>")
        print("Example: python execute_migration.py add_user_messages_viewed_at.sql")
        sys.exit(1)
    
    migration_file = sys.argv[1]
    success = execute_migration(migration_file)
    sys.exit(0 if success else 1)

