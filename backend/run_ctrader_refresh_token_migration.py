"""
Migration script to add ctrader_refresh_token field to the accounts table.
This migration adds support for OAuth refresh tokens for cTrader connections.
"""
import os
import sys
import logging
from datetime import datetime

# Add the project root to the path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Set up logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

def run_migration():
    """Run the migration to add ctrader_refresh_token field."""
    try:
        # Import required modules
        import psycopg2
        
        logger.info("Starting ctrader_refresh_token migration...")
        
        # Get database connection
        db_host = os.getenv('DB_HOST', 'localhost')
        db_port = os.getenv('DB_PORT', '5432')
        db_name = os.getenv('DB_NAME', 'manipulai')
        db_user = os.getenv('DB_USER', 'postgres')
        db_pass = os.getenv('DB_PASS', 'S0DAs0da')
        
        conn_str = f"host={db_host} port={db_port} dbname={db_name} user={db_user} password={db_pass}"
        conn = psycopg2.connect(conn_str)
        cursor = conn.cursor()
        
        # Check if the field already exists
        cursor.execute("""
            SELECT column_name 
            FROM information_schema.columns 
            WHERE table_schema = 'trade_control' 
            AND table_name = 'accounts' 
            AND column_name = 'ctrader_refresh_token'
        """)
        
        if cursor.fetchone():
            logger.info("ctrader_refresh_token column already exists. Migration skipped.")
            cursor.close()
            conn.close()
            return True
        
        # Add the ctrader_refresh_token column
        logger.info("Adding ctrader_refresh_token column to accounts table...")
        cursor.execute("""
            ALTER TABLE trade_control.accounts 
            ADD COLUMN ctrader_refresh_token TEXT
        """)
        
        # Commit the transaction
        conn.commit()
        logger.info("Migration completed successfully!")
        
        # Show current accounts and their cTrader token status
        cursor.execute("""
            SELECT id, name, broker_type, 
                   CASE 
                       WHEN ctrader_access_token IS NOT NULL THEN 'Has Access Token'
                       ELSE 'No Access Token'
                   END as access_token_status,
                   CASE 
                       WHEN ctrader_refresh_token IS NOT NULL THEN 'Has Refresh Token'
                       ELSE 'No Refresh Token'
                   END as refresh_token_status
            FROM trade_control.accounts 
            WHERE broker_type = 'ctrader'
        """)
        
        accounts = cursor.fetchall()
        if accounts:
            logger.info("cTrader accounts found:")
            for account in accounts:
                logger.info(f"  Account: {account[0]} ({account[1]})")
                logger.info(f"    Access Token: {account[3]}")
                logger.info(f"    Refresh Token: {account[4]}")
        else:
            logger.info("No cTrader accounts found.")
        
        cursor.close()
        conn.close()
        
        return True
        
    except Exception as e:
        logger.error(f"Migration failed: {e}")
        return False

if __name__ == "__main__":
    logger.info("Running ctrader_refresh_token migration...")
    success = run_migration()
    if success:
        logger.info("Migration completed successfully!")
        sys.exit(0)
    else:
        logger.error("Migration failed!")
        sys.exit(1)