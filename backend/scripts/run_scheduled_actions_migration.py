"""
Script to run the scheduled actions persistence migration.
"""
import os
import sys
import psycopg2
from dotenv import load_dotenv

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

def run_migration():
    """Run the scheduled actions persistence migration."""
    # Load environment variables
    load_dotenv()
    
    db_name = os.getenv("DB_NAME", "manipulai")
    db_user = os.getenv("DB_USER", "postgres")
    db_password = os.getenv("DB_PASS") or os.getenv("DB_PASSWORD")
    db_host = os.getenv("DB_HOST", "localhost")
    # For migrations, always use direct PostgreSQL port (5432), not pgbouncer (6432)
    db_port = 5432
    
    if not db_password:
        print("ERROR: DB_PASS environment variable is required.")
        return False
    
    # Read migration file
    script_dir = os.path.dirname(os.path.abspath(__file__))
    backend_dir = os.path.dirname(script_dir)
    migration_file = os.path.join(backend_dir, "migrations", "add_scheduled_actions_persistence.sql")
    
    if not os.path.exists(migration_file):
        print(f"ERROR: Migration file not found: {migration_file}")
        return False
    
    with open(migration_file, 'r') as f:
        migration_sql = f.read()
    
    # Connect to database
    try:
        print(f"Connecting to database '{db_name}' at {db_host}:{db_port}...")
        conn = psycopg2.connect(
            dbname=db_name,
            user=db_user,
            password=db_password,
            host=db_host,
            port=db_port
        )
        conn.autocommit = True
        cursor = conn.cursor()
        
        print("Running migration...")
        cursor.execute(migration_sql)
        
        print("\n✓ Migration completed successfully!")
        print("\nTables created:")
        print("  - trade_control.scheduled_actions")
        print("  - trade_control.user_settings")
        print("  - trade_control.strategy_states")
        print("\nHelper functions created:")
        print("  - get_user_setting()")
        print("  - set_user_setting()")
        print("  - get_strategy_state()")
        print("  - set_strategy_state()")
        
        cursor.close()
        conn.close()
        return True
        
    except psycopg2.Error as e:
        print(f"\nERROR: Database error occurred:")
        print(f"  {e}")
        return False
    except Exception as e:
        print(f"\nERROR: Unexpected error occurred:")
        print(f"  {e}")
        return False

if __name__ == "__main__":
    print("="*60)
    print("Scheduled Actions Persistence Migration")
    print("="*60)
    print()
    
    success = run_migration()
    
    if success:
        print("\n" + "="*60)
        print("Migration complete! Next steps:")
        print("="*60)
        print("1. Implement scheduled actions persistence in app.py")
        print("2. Implement settings persistence in user_preferences_db.py")
        print("3. Test scheduled actions across logout/login")
        sys.exit(0)
    else:
        print("\n" + "="*60)
        print("Migration failed. Please fix the errors above.")
        print("="*60)
        sys.exit(1)

