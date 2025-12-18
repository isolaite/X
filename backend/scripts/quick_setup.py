#!/usr/bin/env python3
"""
Quick setup script for Manipulai database.
Creates .env file and runs database setup.
"""
import os
import sys
from pathlib import Path

def create_env_file():
    """Create .env file if it doesn't exist."""
    env_path = Path(".env")
    
    if env_path.exists():
        print("✓ .env file already exists")
        response = input("Overwrite? (y/N): ").strip().lower()
        if response != 'y':
            print("Keeping existing .env file")
            return True
        print("Overwriting .env file...")
    
    env_content = """# Manipulai Environment Configuration

# API Authentication
MANIPULAI_USER=admin
MANIPULAI_PASS=changeme

# Database Configuration
DB_NAME=manipulai
DB_USER=postgres
DB_PASS=postgres
DB_HOST=localhost
DB_PORT=5432

# Broker Configuration
BROKER_TYPE=ctrader

# cTrader Demo Account
CTRADER_ACCOUNT_ID=9726908
CTRADER_PASSWORD=5XJ!SIez81DsYh
CTRADER_SERVER=cTrader demo

# Strategy Configuration
STRATEGY_ID=manipulai-local
SYMBOL=XAUUSD

# Backend API
MANIPULAI_API_ENABLE=1
MANIPULAI_API_HOST=0.0.0.0
MANIPULAI_API_PORT=8081
"""
    
    try:
        with open(env_path, 'w', encoding='utf-8') as f:
            f.write(env_content)
        print("✓ .env file created successfully")
        print("\n⚠ IMPORTANT: Update DB_PASS in .env with your PostgreSQL password!")
        return True
    except Exception as e:
        print(f"✗ Failed to create .env file: {e}")
        return False

def check_dependencies():
    """Check if required Python packages are installed."""
    print("\nChecking dependencies...")
    missing = []
    
    try:
        import psycopg2
        print("✓ psycopg2 installed")
    except ImportError:
        missing.append("psycopg2-binary")
        print("✗ psycopg2 not found")
    
    try:
        import dotenv
        print("✓ python-dotenv installed")
    except ImportError:
        missing.append("python-dotenv")
        print("✗ python-dotenv not found")
    
    if missing:
        print(f"\n✗ Missing dependencies. Install with:")
        print(f"  pip install {' '.join(missing)}")
        return False
    
    return True

def main():
    print("=== Manipulai Database Setup ===\n")
    
    # Create .env file
    if not create_env_file():
        sys.exit(1)
    
    # Check dependencies
    if not check_dependencies():
        sys.exit(1)
    
    # Run database setup
    print("\n" + "="*50)
    print("Running database setup...")
    print("="*50 + "\n")
    
    try:
        from setup_database import create_database, run_schema_migration
        import os
        from dotenv import load_dotenv
        
        load_dotenv()
        
        if create_database():
            # Get backend directory (parent of scripts directory)
            script_dir = os.path.dirname(os.path.abspath(__file__))
            backend_dir = os.path.dirname(script_dir)
            schema_file = os.path.join(backend_dir, "migrations", "schema.sql")
            if run_schema_migration(schema_file):
                print("\n" + "="*50)
                print("=== Setup Complete! ===")
                print("="*50)
                print("\nNext steps:")
                print("1. Update DB_PASS in .env if needed")
                print("2. Start backend: python -m uvicorn app:app --host 0.0.0.0 --port 8081")
                print("3. Start frontend: npm run dev (in frontend folder)")
            else:
                print("\n✗ Schema migration failed")
                sys.exit(1)
        else:
            print("\n✗ Database creation failed")
            sys.exit(1)
    except Exception as e:
        print(f"\n✗ Error during setup: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

if __name__ == "__main__":
    main()

