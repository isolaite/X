"""
Run database migration to add users table.
"""
import psycopg2
import os
from dotenv import load_dotenv
from pathlib import Path

load_dotenv()

def run_migration():
    """Run the add_users_table migration."""
    db_name = os.getenv("DB_NAME", "manipulai")
    db_user = os.getenv("DB_USER", "postgres")
    db_password = os.getenv("DB_PASS")
    db_host = os.getenv("DB_HOST", "localhost")
    db_port = int(os.getenv("DB_PORT", "5432"))
    
    if not db_password:
        print("[ERROR] DB_PASS environment variable is required.")
        return False
    
    # Get backend directory (parent of scripts directory)
    script_dir = Path(__file__).parent
    backend_dir = script_dir.parent
    migration_file = backend_dir / "migrations" / "add_users_table.sql"
    
    if not migration_file.exists():
        print(f"[ERROR] Migration file not found: {migration_file}")
        return False
    
    try:
        with open(migration_file, 'r', encoding='utf-8') as f:
            migration_sql = f.read()
        
        conn = psycopg2.connect(
            dbname=db_name,
            user=db_user,
            password=db_password,
            host=db_host,
            port=db_port
        )
        cur = conn.cursor()
        
        print("Running migration: add_users_table.sql")
        cur.execute(migration_sql)
        conn.commit()
        
        print("[OK] Migration completed successfully")
        
        cur.close()
        conn.close()
        return True
    except Exception as e:
        print(f"[ERROR] Migration failed: {e}")
        return False

if __name__ == "__main__":
    if run_migration():
        print("")
        print("Next step: Run 'python scripts/create_default_user.py' to create the admin user")
    else:
        print("Migration failed. Please check the error above.")

