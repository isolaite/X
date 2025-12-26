"""
Database Setup Script for Manipulai
Creates the 'manipulai' PostgreSQL database with two schemas:
- trade_control: UI state, user preferences, account management
- bot: Trading logic, decisions, performance metrics
"""
import psycopg2
from psycopg2.extensions import ISOLATION_LEVEL_AUTOCOMMIT
import os
from dotenv import load_dotenv
import logging
import argparse

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


def create_database():
    """Create the manipulai database if it doesn't exist."""
    load_dotenv()
    
    db_name = os.environ.get("DB_NAME", "manipulai")
    db_user = os.environ.get("DB_USER", "postgres")
    db_password = os.environ.get("DB_PASS")
    db_host = os.environ.get("DB_HOST", "localhost")
    db_port = int(os.environ.get("DB_PORT", "5432"))
    logger.info(f"DEBUG (create_database): DB_HOST={db_host}, DB_PORT={db_port}, DB_USER={db_user}, DB_PASS={'*' * len(db_password) if db_password else 'None'}")

    if not db_password:
        logger.error("DB_PASS environment variable is required.")
        return False
    
    try:
        # Connect to postgres database (default database)
        conn = psycopg2.connect(
            dbname='postgres',
            user=db_user,
            password=db_password,
            host=db_host,
            port=db_port
        )
        conn.set_isolation_level(ISOLATION_LEVEL_AUTOCOMMIT)
        cur = conn.cursor()
        
        # Check if database exists
        cur.execute("SELECT 1 FROM pg_database WHERE datname = %s", (db_name,))
        exists = cur.fetchone()
        
        if not exists:
            logger.info(f"Creating database '{db_name}'...")
            cur.execute(f"CREATE DATABASE {db_name}")
            logger.info(f"✓ Database '{db_name}' created successfully.")
        else:
            logger.info(f"Database '{db_name}' already exists.")
        
        cur.close()
        conn.close()
        return True
    except Exception as e:
        logger.error(f"Failed to create database: {e}")
        return False


def run_schema_migration(schema_file):
    """Run the schema migration from the specified schema file."""
    load_dotenv()
    
    db_name = os.environ.get("DB_NAME", "manipulai")
    db_user = os.environ.get("DB_USER", "postgres")
    db_password = os.environ.get("DB_PASS")
    db_host = os.environ.get("DB_HOST", "localhost")
    db_port = int(os.environ.get("DB_PORT", "5432"))
    logger.info(f"DEBUG (run_schema_migration): DB_HOST={db_host}, DB_PORT={db_port}, DB_USER={db_user}, DB_PASS={'*' * len(db_password) if db_password else 'None'}")

    if not db_password:
        logger.error("DB_PASS environment variable is required.")
        return False
    
    try:
        # Read schema file
        if not os.path.exists(schema_file):
            logger.error(f"Schema file not found: {schema_file}")
            return False
        
        with open(schema_file, 'r', encoding='utf-8') as f:
            schema_sql = f.read()
        
        # Connect to the specified database
        conn = psycopg2.connect(
            dbname=db_name,
            user=db_user,
            password=db_password,
            host=db_host,
            port=db_port
        )
        cur = conn.cursor()
        
        logger.info(f"Running schema migration from '{schema_file}'...")
        cur.execute(schema_sql)
        conn.commit()
        
        logger.info("✓ Schema migration completed successfully.")
        
        cur.close()
        conn.close()
        return True
    except Exception as e:
        logger.error(f"Failed to run schema migration: {e}")
        return False


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Database Setup Script for Manipulai")
    parser.add_argument(
        "--schema",
        default=None,  # Will be set to migrations/schema.sql if not provided
        help="Path to the schema SQL file to execute."
    )
    args = parser.parse_args()

    load_dotenv()
    db_name = os.environ.get("DB_NAME", "manipulai")

    logger.info("=== Manipulai Database Setup ===")
    logger.info("This script will:")
    logger.info(f"1. Create the '{db_name}' database (if it doesn't exist)")
    logger.info(f"2. Run the schema migration from {args.schema}")
    logger.info("   - Creates 'trade_control' schema for UI/account management")
    logger.info("   - Creates 'bot' schema for trading logic and performance")
    logger.info("")

    if create_database():
        if run_schema_migration(args.schema):
            logger.info("")
            logger.info("=== Setup Complete ===")
            logger.info(f"✓ Database '{db_name}' is ready!")
            logger.info("")
            logger.info("Schema Structure:")
            logger.info("  - trade_control: UI state, user preferences, accounts")
            logger.info("  - bot: Trading decisions, performance, logs")
            logger.info("")
            logger.info("Next Steps:")
            logger.info("  1. Configure your .env file with database credentials")
            logger.info("  2. Start the backend: python -m uvicorn app:app --host 0.0.0.0 --port 8081")
            logger.info("  3. Start the frontend: npm run dev (in frontend folder)")
        else:
            logger.error("Schema migration failed. Please check the error above.")
    else:
        logger.error("Database creation failed. Please check the error above.")

