#!/usr/bin/env python3
"""
Direct PostgreSQL Connection and Fix Script
===========================================

Connects directly to PostgreSQL on port 5432 to check and fix
cTrader OAuth account integration issues.
"""

import os
import sys
import logging
from datetime import datetime, timedelta
import psycopg2
from psycopg2.extras import RealDictCursor

# Set up logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Database configuration for direct PostgreSQL connection
DB_CONFIG = {
    'host': 'localhost',
    'port': 5432,
    'database': 'manipulai',
    'user': 'postgres',
    'password': 'S0DAs0da'
}

def get_direct_connection():
    """Get direct PostgreSQL connection."""
    try:
        conn = psycopg2.connect(**DB_CONFIG)
        return conn
    except Exception as e:
        logger.error(f"❌ Failed to connect to PostgreSQL: {e}")
        return None

def check_existing_accounts():
    """Check existing accounts in the database."""
    logger.info("🔍 Checking existing accounts in PostgreSQL...")
    
    conn = get_direct_connection()
    if not conn:
        return []
    
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            # Check all accounts
            cur.execute("""
                SELECT 
                    id, name, broker_type, 
                    ctrader_account_id, ctrader_server,
                    ctrader_access_token IS NOT NULL as has_access_token,
                    ctrader_refresh_token IS NOT NULL as has_refresh_token,
                    ctrader_token_expires_at,
                    ctrader_password IS NOT NULL as has_password,
                    trading_enabled, last_connected_at,
                    created_at, updated_at
                FROM trade_control.accounts
                ORDER BY broker_type, id
            """)
            
            accounts = cur.fetchall()
            
            logger.info(f"📊 Found {len(accounts)} accounts in database:")
            logger.info("=" * 80)
            
            for acc in accounts:
                logger.info(f"Account ID: {acc['id']}")
                logger.info(f"  Name: {acc['name']}")
                logger.info(f"  Broker Type: {acc['broker_type']}")
                
                if acc['broker_type'] == 'ctrader':
                    logger.info(f"  cTrader Account ID: {acc['ctrader_account_id']}")
                    logger.info(f"  cTrader Server: {acc['ctrader_server']}")
                    logger.info(f"  Has Access Token: {acc['has_access_token']}")
                    logger.info(f"  Has Refresh Token: {acc['has_refresh_token']}")
                    logger.info(f"  Token Expires At: {acc['ctrader_token_expires_at']}")
                    logger.info(f"  Has Password: {acc['has_password']}")
                    
                    if acc['has_access_token']:
                        logger.info(f"  ✅ OAuth tokens are present")
                    else:
                        logger.warning(f"  ⚠️  No OAuth tokens found")
                        
                    if acc['has_password']:
                        logger.info(f"  ℹ️  Password authentication available (legacy)")
                    else:
                        logger.info(f"  🔒 No password (OAuth-only)")
                
                logger.info(f"  Trading Enabled: {acc['trading_enabled']}")
                logger.info(f"  Last Connected: {acc['last_connected_at']}")
                logger.info("-" * 40)
            
            return accounts
            
    except Exception as e:
        logger.error(f"❌ Error checking accounts: {e}")
        return []
    finally:
        conn.close()

def create_oauth_only_ctrader_account():
    """Create a new OAuth-only cTrader account."""
    logger.info("🔧 Creating OAuth-only cTrader account...")
    
    conn = get_direct_connection()
    if not conn:
        return False
    
    try:
        account_id = "ctrader-oauth-demo"
        
        with conn.cursor() as cur:
            # Delete existing test account
            cur.execute("DELETE FROM trade_control.accounts WHERE id = %s", (account_id,))
            
            # Insert OAuth-only cTrader account (no password)
            expires_at = datetime.now() + timedelta(hours=1)
            
            cur.execute("""
                INSERT INTO trade_control.accounts (
                    id, name, broker_type, 
                    ctrader_account_id, ctrader_server,
                    ctrader_access_token, ctrader_refresh_token, ctrader_token_expires_at,
                    trading_enabled
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
            """, (
                account_id,
                "cTrader OAuth Demo Account",
                "ctrader",
                "9726908",  # cTrader demo account ID
                "cTrader demo",
                "mock_oauth_access_token_12345",  # Will be replaced by real OAuth token
                "mock_oauth_refresh_token_67890", # Will be replaced by real OAuth token
                expires_at,
                False  # Not trading by default
            ))
            
            conn.commit()
            logger.info(f"✅ Created OAuth-only cTrader account: {account_id}")
            return True
            
    except Exception as e:
        logger.error(f"❌ Error creating account: {e}")
        return False
    finally:
        conn.close()

def remove_password_fields_for_ctrader():
    """Remove password fields for cTrader accounts to enforce OAuth-only."""
    logger.info("🔒 Removing password-based authentication for cTrader accounts...")
    
    conn = get_direct_connection()
    if not conn:
        return False
    
    try:
        with conn.cursor() as cur:
            # Clear cTrader passwords to enforce OAuth-only
            cur.execute("""
                UPDATE trade_control.accounts 
                SET ctrader_password = NULL 
                WHERE broker_type = 'ctrader'
            """)
            
            rows_affected = cur.rowcount
            conn.commit()
            
            logger.info(f"✅ Removed passwords from {rows_affected} cTrader accounts")
            return True
            
    except Exception as e:
        logger.error(f"❌ Error removing passwords: {e}")
        return False
    finally:
        conn.close()

def check_oauth_schema():
    """Check if OAuth schema fields exist."""
    logger.info("📋 Checking OAuth schema...")
    
    conn = get_direct_connection()
    if not conn:
        return False
    
    try:
        with conn.cursor() as cur:
            # Check if OAuth fields exist
            cur.execute("""
                SELECT column_name, data_type 
                FROM information_schema.columns 
                WHERE table_schema = 'trade_control' 
                AND table_name = 'accounts'
                AND column_name LIKE 'ctrader_%'
                ORDER BY column_name
            """)
            
            columns = cur.fetchall()
            
            logger.info("📋 Found cTrader-related columns:")
            for col in columns:
                logger.info(f"  {col['column_name']}: {col['data_type']}")
            
            # Check for required OAuth fields
            required_fields = [
                'ctrader_access_token',
                'ctrader_refresh_token', 
                'ctrader_token_expires_at'
            ]
            
            existing_fields = [col['column_name'] for col in columns]
            missing_fields = [field for field in required_fields if field not in existing_fields]
            
            if missing_fields:
                logger.warning(f"⚠️  Missing OAuth fields: {missing_fields}")
                return False
            else:
                logger.info("✅ All required OAuth fields exist")
                return True
                
    except Exception as e:
        logger.error(f"❌ Error checking schema: {e}")
        return False
    finally:
        conn.close()

def run_oauth_migration():
    """Run OAuth migration if needed."""
    logger.info("🔄 Running OAuth migration...")
    
    conn = get_direct_connection()
    if not conn:
        return False
    
    try:
        with conn.cursor() as cur:
            # Check if migration already applied
            cur.execute("""
                SELECT COUNT(*) FROM information_schema.columns 
                WHERE table_schema = 'trade_control' 
                AND table_name = 'accounts'
                AND column_name = 'ctrader_token_expires_at'
            """)
            
            if cur.fetchone()[0] == 0:
                logger.info("🔧 Running OAuth fields migration...")
                
                # Apply the OAuth migration
                cur.execute("""
                    ALTER TABLE trade_control.accounts 
                    ADD COLUMN ctrader_token_expires_at TIMESTAMPTZ,
                    ADD COLUMN ctrader_oauth_code TEXT,
                    ADD COLUMN ctrader_oauth_redirect_uri TEXT
                """)
                
                # Create indexes
                cur.execute("""
                    CREATE INDEX idx_accounts_ctrader_access_token 
                    ON trade_control.accounts(ctrader_access_token) 
                    WHERE ctrader_access_token IS NOT NULL
                """)
                
                cur.execute("""
                    CREATE INDEX idx_accounts_ctrader_refresh_token 
                    ON trade_control.accounts(ctrader_refresh_token) 
                    WHERE ctrader_refresh_token IS NOT NULL
                """)
                
                conn.commit()
                logger.info("✅ OAuth migration completed")
            else:
                logger.info("✅ OAuth fields already exist")
                
            return True
            
    except Exception as e:
        logger.error(f"❌ Error running migration: {e}")
        return False
    finally:
        conn.close()

def test_oauth_token_storage():
    """Test storing OAuth tokens."""
    logger.info("🧪 Testing OAuth token storage...")
    
    conn = get_direct_connection()
    if not conn:
        return False
    
    try:
        with conn.cursor() as cur:
            # Update the demo account with real OAuth tokens from environment
            access_token = os.getenv("CTRADER_ACCESS_TOKEN", "mock_access_token")
            refresh_token = os.getenv("CTRADER_REFRESH_TOKEN", "mock_refresh_token")
            expires_at = datetime.now() + timedelta(hours=1)
            
            cur.execute("""
                UPDATE trade_control.accounts 
                SET 
                    ctrader_access_token = %s,
                    ctrader_refresh_token = %s,
                    ctrader_token_expires_at = %s,
                    updated_at = now()
                WHERE id = %s
            """, (
                access_token,
                refresh_token,
                expires_at,
                "ctrader-oauth-demo"
            ))
            
            if cur.rowcount > 0:
                conn.commit()
                logger.info("✅ OAuth tokens stored successfully")
                logger.info(f"  Access Token: {access_token[:20]}...")
                logger.info(f"  Refresh Token: {refresh_token[:20]}...")
                logger.info(f"  Expires At: {expires_at}")
                return True
            else:
                logger.warning("⚠️  No account found to update")
                return False
                
    except Exception as e:
        logger.error(f"❌ Error storing tokens: {e}")
        return False
    finally:
        conn.close()

def main():
    """Main function to check and fix the database."""
    logger.info("🚀 Starting PostgreSQL Database Check and Fix")
    logger.info("=" * 60)
    
    # Check schema first
    schema_ok = check_oauth_schema()
    
    # Run migration if needed
    if not schema_ok:
        run_oauth_migration()
        check_oauth_schema()
    
    # Check existing accounts
    accounts = check_existing_accounts()
    
    # Remove password-based authentication for cTrader
    remove_password_fields_for_ctrader()
    
    # Create OAuth-only account if none exist
    ctrader_accounts = [acc for acc in accounts if acc['broker_type'] == 'ctrader']
    
    if len(ctrader_accounts) == 0:
        logger.info("📝 No cTrader accounts found, creating OAuth-only account...")
        create_oauth_only_ctrader_account()
        
        # Test token storage
        test_oauth_token_storage()
    else:
        logger.info(f"📋 Found {len(ctrader_accounts)} existing cTrader accounts")
        
        # Check if any have OAuth tokens
        oauth_accounts = [acc for acc in ctrader_accounts if acc['has_access_token']]
        
        if len(oauth_accounts) == 0:
            logger.info("🔧 No OAuth tokens found, updating accounts...")
            test_oauth_token_storage()
    
    # Final check
    logger.info("\n📊 Final Database State:")
    final_accounts = check_existing_accounts()
    
    logger.info("\n✅ PostgreSQL Database Check and Fix Complete!")
    logger.info("\nNext steps:")
    logger.info("1. Run the OAuth flow to get real tokens")
    logger.info("2. The AccountManager should now connect OAuth accounts automatically")
    logger.info("3. cTrader accounts should appear in connected accounts list")

if __name__ == "__main__":
    main()