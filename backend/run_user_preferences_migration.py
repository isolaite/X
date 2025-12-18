"""
Run migration to add user preferences tables.
"""
import os
import sys
import psycopg2
from psycopg2.extensions import ISOLATION_LEVEL_AUTOCOMMIT
from dotenv import load_dotenv

# Add the backend directory to the Python path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.db_pool import init_pool, get_db_connection, close_pool

# Load environment variables
load_dotenv()

DB_NAME = os.getenv("DB_NAME", "manipulai")
DB_USER = os.getenv("DB_USER", "postgres")
DB_PASSWORD = os.getenv("DB_PASSWORD", "password")
DB_HOST = os.getenv("DB_HOST", "localhost")
DB_PORT = os.getenv("DB_PORT", "5432")

def run_migration():
    print("============================================================")
    print("User Preferences Migration")
    print("============================================================")

    migration_file_path = os.path.join(os.path.dirname(__file__), 'migrations', 'add_user_preferences.sql')
    
    try:
        with open(migration_file_path, 'r', encoding='utf-8') as f:
            sql_script = f.read()
        
        statements = [s.strip() for s in sql_script.split(';') if s.strip()]
        print(f"Reading migration file: {migration_file_path}")
        print(f"Found {len(statements)} SQL statements to execute")

        # Initialize the connection pool (direct to PostgreSQL for migration)
        init_pool(
            minconn=1,
            maxconn=1
        )

        with get_db_connection() as conn:
            with conn.cursor() as cur:
                for i, statement in enumerate(statements):
                    print(f"\nExecuting statement {i+1}/{len(statements)}...")
                    try:
                        cur.execute(statement)
                        print("[OK] Statement executed successfully")
                    except psycopg2.Error as e:
                        print(f"[ERROR] Failed to execute statement {i+1}: {e}")
                        conn.rollback()
                        raise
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

