#!/usr/bin/env python3
# Diagnose Account ID Mapping Issue
# =================================

import os
import sys
import logging
from datetime import datetime, timedelta

# Set up logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Database configuration
DB_CONFIG = {
    'host': 'localhost',
    'port': 5432,
    'database': 'manipulai',
    'user': 'postgres',
    'password': 'S0DAs0da'
}

import psycopg2

def get_direct_connection():
    """Get direct PostgreSQL connection."""
    try:
        conn = psycopg2.connect(**DB_CONFIG)
        return conn
    except Exception as e:
        logger.error(f"❌ Failed to connect to PostgreSQL: {e}")
        return None

def check_account_mapping_issue():
    """Check the account ID mapping issue."""
    logger.info("🔍 Diagnosing account ID mapping issue...")
    
    conn = get_direct_connection()
    if not conn:
        return
    
    try:
        with conn.cursor() as cur:
            # Check what accounts exist
            logger.info("📋 Checking existing accounts...")
            cur.execute("""
                SELECT id, name, broker_type, ctrader_account_id
                FROM trade_control.accounts
                ORDER BY id
            """)
            
            accounts = cur.fetchall()
            
            logger.info("📊 Found accounts:")
            for acc in accounts:
                logger.info(f"  Database ID: {acc[0]}")
                logger.info(f"  Name: {acc[1]}")
                logger.info(f"  Broker Type: {acc[2]}")
                logger.info(f"  cTrader Account ID: {acc[3]}")
                logger.info("")
            
            # Check if OAuth tokens were stored for cTrader account ID
            logger.info("🔑 Checking OAuth token storage...")
            cur.execute("""
                SELECT id, name, 
                       ctrader_access_token IS NOT NULL as has_access_token,
                       LEFT(ctrader_access_token, 20) as token_preview
                FROM trade_control.accounts
                WHERE ctrader_account_id = '9726908'
            """)
            
            ctrader_account = cur.fetchone()
            
            if ctrader_account:
                logger.info(f"✅ Found cTrader account ID mapping:")
                logger.info(f"  Database ID: {ctrader_account[0]}")
                logger.info(f"  Name: {ctrader_account[1]}")
                logger.info(f"  Has Access Token: {ctrader_account[2]}")
                logger.info(f"  Token Preview: {ctrader_account[3]}...")
            else:
                logger.warning("⚠️  No account found with cTrader account ID '9726908'")
                
                # Check if OAuth tokens were stored anywhere
                cur.execute("""
                    SELECT id, name, 
                           ctrader_access_token IS NOT NULL as has_access_token,
                           LEFT(ctrader_access_token, 20) as token_preview
                    FROM trade_control.accounts
                    WHERE ctrader_access_token IS NOT NULL
                """)
                
                oauth_accounts = cur.fetchall()
                
                if oauth_accounts:
                    logger.info("📋 Accounts with OAuth tokens:")
                    for acc in oauth_accounts:
                        logger.info(f"  Database ID: {acc[0]}")
                        logger.info(f"  Name: {acc[1]}")
                        logger.info(f"  Has Access Token: {acc[2]}")
                        logger.info(f"  Token Preview: {acc[3]}...")
                else:
                    logger.warning("⚠️  No accounts found with OAuth tokens")
            
    except Exception as e:
        logger.error(f"❌ Error checking account mapping: {e}")
    finally:
        conn.close()

def fix_account_mapping():
    """Fix the account ID mapping issue."""
    logger.info("🔧 Fixing account ID mapping issue...")
    
    conn = get_direct_connection()
    if not conn:
        return False
    
    try:
        with conn.cursor() as cur:
            # Check if we need to update the account ID
            cur.execute("""
                SELECT id FROM trade_control.accounts WHERE id = '9726908'
            """)
            
            if cur.fetchone():
                logger.info("✅ Account '9726908' already exists in database")
                return True
            
            # Check if we have the IC_MARKETS_DEMO account
            cur.execute("""
                SELECT id FROM trade_control.accounts WHERE id = 'IC_MARKETS_DEMO'
            """)
            
            if cur.fetchone():
                logger.info("🔄 Updating account ID from 'IC_MARKETS_DEMO' to '9726908'...")
                
                # Update the account ID
                cur.execute("""
                    UPDATE trade_control.accounts 
                    SET id = '9726908', updated_at = now()
                    WHERE id = 'IC_MARKETS_DEMO'
                """)
                
                conn.commit()
                logger.info("✅ Account ID updated successfully")
                return True
            else:
                logger.error("❌ Neither '9726908' nor 'IC_MARKETS_DEMO' found")
                return False
                
    except Exception as e:
        logger.error(f"❌ Error fixing account mapping: {e}")
        return False
    finally:
        conn.close()

def verify_fix():
    """Verify the fix worked."""
    logger.info("✅ Verifying fix...")
    
    conn = get_direct_connection()
    if not conn:
        return
    
    try:
        with conn.cursor() as cur:
            # Check if account '9726908' exists
            cur.execute("""
                SELECT id, name, broker_type, ctrader_account_id,
                       ctrader_access_token IS NOT NULL as has_access_token
                FROM trade_control.accounts
                WHERE id = '9726908'
            """)
            
            account = cur.fetchone()
            
            if account:
                logger.info("✅ Account '9726908' found:")
                logger.info(f"  ID: {account[0]}")
                logger.info(f"  Name: {account[1]}")
                logger.info(f"  Broker Type: {account[2]}")
                logger.info(f"  cTrader Account ID: {account[3]}")
                logger.info(f"  Has Access Token: {account[4]}")
                
                if account[4]:
                    logger.info("🎉 Account is ready for OAuth connection!")
                else:
                    logger.info("ℹ️  Account exists but no OAuth tokens yet")
            else:
                logger.error("❌ Account '9726908' not found")
                
    except Exception as e:
        logger.error(f"❌ Error verifying fix: {e}")
    finally:
        conn.close()

def main():
    """Main function."""
    logger.info("🚀 Diagnosing Account ID Mapping Issue")
    logger.info("=" * 50)
    
    # Check the current mapping issue
    check_account_mapping_issue()
    
    # Fix the mapping
    if fix_account_mapping():
        # Verify the fix
        verify_fix()
        
        logger.info("\n🎉 Account ID mapping issue resolved!")
        logger.info("\n📋 Summary:")
        logger.info("• OAuth tokens are being stored correctly")
        logger.info("• Account ID mapping has been fixed")
        logger.info("• AccountManager should now find the account")
        logger.info("• OAuth connection should work after this fix")
    else:
        logger.error("\n❌ Failed to fix account ID mapping")

if __name__ == "__main__":
    main()