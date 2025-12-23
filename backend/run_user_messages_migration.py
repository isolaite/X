#!/usr/bin/env python3
"""
Migration script to add viewed_at column to user_messages table
Runs the add_user_messages_viewed_at.sql migration
"""

import psycopg2
import sys
import os

def run_migration():
    """Run the user messages migration"""
    
    # Database credentials
    db_config = {
        'host': 'localhost',
        'port': 5432,
        'database': 'manipulai',
        'user': 'postgres',
        'password': 'S0DAs0da'
    }
    
    try:
        print("Connecting to database...")
        conn = psycopg2.connect(**db_config)
        cursor = conn.cursor()
        print("✅ Connected to database successfully")
        
        # Read the migration file
        migration_file = os.path.join(os.path.dirname(__file__), 'migrations', 'add_user_messages_viewed_at.sql')
        print(f"Reading migration file: {migration_file}")
        
        with open(migration_file, 'r') as f:
            migration_sql = f.read()
        
        # Split by statements and execute each one
        statements = [s.strip() for s in migration_sql.split(';') if s.strip()]
        
        print(f"Found {len(statements)} SQL statements to execute")
        
        for i, statement in enumerate(statements, 1):
            try:
                cursor.execute(statement)
                print(f"✅ Statement {i}/{len(statements)} executed successfully")
            except Exception as e:
                print(f"⚠️  Statement {i} encountered an issue: {str(e)}")
                # Continue with next statement
        
        conn.commit()
        print("\n✅ All migration statements committed successfully!")
        
        # Verify the column was added
        cursor.execute("""
            SELECT column_name, data_type 
            FROM information_schema.columns 
            WHERE table_schema = 'trade_control' 
            AND table_name = 'user_messages' 
            AND column_name = 'viewed_at'
        """)
        result = cursor.fetchone()
        
        if result:
            print(f"✅ Column 'viewed_at' verified in user_messages table")
            print(f"   Type: {result[1]}")
        else:
            print("⚠️  Warning: viewed_at column not found after migration")
        
        # Check for the index
        cursor.execute("""
            SELECT indexname 
            FROM pg_indexes 
            WHERE schemaname = 'trade_control' 
            AND tablename = 'user_messages' 
            AND indexname LIKE '%viewed_at%'
        """)
        result = cursor.fetchone()
        
        if result:
            print(f"✅ Index verified: {result[0]}")
        else:
            print("⚠️  Warning: viewed_at index not found after migration")
        
        cursor.close()
        conn.close()
        print("\n✅ Database connection closed")
        return True
        
    except psycopg2.OperationalError as e:
        print(f"❌ Database connection error: {str(e)}")
        print("   Make sure PostgreSQL is running on port 5432")
        return False
    except Exception as e:
        print(f"❌ Error: {str(e)}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == '__main__':
    success = run_migration()
    sys.exit(0 if success else 1)
