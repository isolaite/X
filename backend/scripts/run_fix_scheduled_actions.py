"""
Script to fix scheduled actions constraint issue.
Removes the UNIQUE constraint that was causing cancelled actions to reappear.
"""
import sys
import os
from dotenv import load_dotenv

# Add project root to path
project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, project_root)

# Load .env file
env_path = os.path.join(project_root, '.env')
load_dotenv(env_path)

# Set default database credentials if not in environment
if not os.getenv('DB_PASSWORD'):
    os.environ['DB_PASSWORD'] = 'S0DAs0da'
    os.environ['DB_HOST'] = 'localhost'
    os.environ['DB_PORT'] = '5432'
    os.environ['DB_NAME'] = 'manipulai'
    os.environ['DB_USER'] = 'postgres'

from backend.db_pool import get_db_connection

def run_migration():
    """Run the migration to fix scheduled actions constraint."""
    
    migration_sql = """
    -- Drop the problematic constraint
    ALTER TABLE trade_control.scheduled_actions 
    DROP CONSTRAINT IF EXISTS scheduled_actions_account_id_action_type_status_key;
    
    -- Add updated_at column if it doesn't exist
    ALTER TABLE trade_control.scheduled_actions 
    ADD COLUMN IF NOT EXISTS updated_at TIMESTAMPTZ DEFAULT now();
    
    -- Create index for faster queries on pending actions
    CREATE INDEX IF NOT EXISTS idx_scheduled_actions_pending 
    ON trade_control.scheduled_actions(account_id, status) 
    WHERE status = 'pending';
    """
    
    try:
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                print("Running migration to fix scheduled actions constraint...")
                cur.execute(migration_sql)
                conn.commit()
                print("[SUCCESS] Migration completed successfully!")
                print("   - Removed UNIQUE constraint on (account_id, action_type, status)")
                print("   - Added updated_at column")
                print("   - Created index for pending actions")
                print("\nCancelled actions will no longer reappear!")
                return True
    except Exception as e:
        print(f"[ERROR] Migration failed: {e}")
        return False

if __name__ == "__main__":
    success = run_migration()
    sys.exit(0 if success else 1)
