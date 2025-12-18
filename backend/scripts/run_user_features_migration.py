"""
Run migration to add user features (email verification, 2FA, user-account linking)
"""
import psycopg2
import os
from dotenv import load_dotenv

load_dotenv()

# Use direct PostgreSQL connection (not pgbouncer) for migrations
db_config = {
    'host': os.getenv("DB_HOST", "localhost"),
    'port': 5432,  # Direct PostgreSQL port
    'database': os.getenv("DB_NAME", "manipulai"),
    'user': os.getenv("DB_USER", "postgres"),
    'password': os.getenv("DB_PASSWORD", ""),
}

try:
    print("Connecting to database...")
    conn = psycopg2.connect(**db_config)
    cur = conn.cursor()
    
    print("Reading migration file...")
    # Get script directory and find migrations folder
    script_dir = os.path.dirname(os.path.abspath(__file__))
    backend_dir = os.path.dirname(script_dir)
    migration_path = os.path.join(backend_dir, 'migrations', 'add_user_features.sql')
    with open(migration_path, 'r', encoding='utf-8') as f:
        migration_sql = f.read()
    
    print("Running migration...")
    import re
    
    # Use regex to find DO $$ blocks and regular statements
    # First, extract DO $$ blocks
    do_blocks = re.findall(r'DO \$\$\s*BEGIN.*?END \$\$;', migration_sql, re.DOTALL | re.IGNORECASE)
    
    # Remove DO blocks from SQL to process regular statements
    sql_without_do = re.sub(r'DO \$\$\s*BEGIN.*?END \$\$;', '-- DO BLOCK PLACEHOLDER', migration_sql, flags=re.DOTALL | re.IGNORECASE)
    
    # Remove comments
    sql_no_comments = re.sub(r'--.*$', '', sql_without_do, flags=re.MULTILINE)
    
    # Split regular statements by semicolon
    regular_statements = [s.strip() for s in sql_no_comments.split(';') if s.strip() and not s.strip().startswith('===')]
    
    # Combine DO blocks and regular statements in order
    all_statements = []
    do_idx = 0
    for stmt in regular_statements:
        if 'DO BLOCK PLACEHOLDER' in stmt:
            if do_idx < len(do_blocks):
                all_statements.append(do_blocks[do_idx].strip())
                do_idx += 1
        else:
            all_statements.append(stmt)
    
    # Execute each statement
    for i, stmt in enumerate(all_statements, 1):
        if not stmt:
            continue
        
        try:
            cur.execute(stmt)
            print(f"  Executed statement {i}/{len(all_statements)}")
        except psycopg2.Error as e:
            error_str = str(e).lower()
            if any(x in error_str for x in ["already exists", "duplicate", "does not exist"]):
                print(f"  Statement {i} skipped (already exists)")
            else:
                print(f"  Error in statement {i}: {e}")
                raise
    
    conn.commit()
    
    print("\nMigration completed successfully!")
    print("\nAdded features:")
    print("  - Email verification columns to users table")
    print("  - Two-factor authentication columns to users table")
    print("  - user_id foreign key to accounts table")
    print("  - Indexes for performance")
    
    cur.close()
    conn.close()
    
except psycopg2.Error as e:
    print(f"Database error: {e}")
    exit(1)
except Exception as e:
    print(f"Error: {e}")
    exit(1)

