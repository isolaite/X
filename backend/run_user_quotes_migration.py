"""
Run user quotes migration
Creates database table for storing user's selected trading pairs.
"""
import os
import sys
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables
backend_dir = Path(__file__).parent
env_file = backend_dir / ".env"
if env_file.exists():
    load_dotenv(env_file)

# Add parent directory to path so we can import backend modules
parent_dir = backend_dir.parent
sys.path.insert(0, str(parent_dir))

from backend.db_pool import get_db_connection

def run_migration():
    """Run the user quotes migration."""
    migration_file = Path(__file__).parent / "migrations" / "add_user_quotes.sql"
    
    if not migration_file.exists():
        print(f"Error: Migration file not found at {migration_file}")
        return False
    
    print(f"Reading migration file: {migration_file}")
    with open(migration_file, 'r', encoding='utf-8') as f:
        sql = f.read()
    
    # Split SQL into individual statements
    statements = []
    current_statement = ""
    
    for line in sql.split('\n'):
        stripped = line.strip()
        if not stripped or stripped.startswith('--'):
            continue
        
        current_statement += line + '\n'
        
        if stripped.endswith(';'):
            statements.append(current_statement.strip())
            current_statement = ""
    
    if current_statement.strip():
        statements.append(current_statement.strip())
    
    print(f"Found {len(statements)} SQL statements to execute")
    
    try:
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                for i, statement in enumerate(statements, 1):
                    if not statement.strip():
                        continue
                    print(f"\nExecuting statement {i}/{len(statements)}...")
                    try:
                        cur.execute(statement)
                        conn.commit()
                        print(f"[OK] Statement {i} executed successfully")
                    except Exception as e:
                        # Check if it's a "already exists" error (OK to ignore)
                        error_msg = str(e).lower()
                        if 'already exists' in error_msg or 'duplicate' in error_msg:
                            print(f"[SKIP] Statement {i} skipped (already exists): {e}")
                            conn.rollback()
                        else:
                            print(f"[ERROR] Error executing statement {i}: {e}")
                            conn.rollback()
                            raise
        
        print("\n" + "="*60)
        print("Migration completed successfully!")
        print("="*60)
        return True
        
    except Exception as e:
        print(f"\n[ERROR] Migration failed: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    print("="*60)
    print("User Quotes Migration")
    print("="*60)
    success = run_migration()
    sys.exit(0 if success else 1)

