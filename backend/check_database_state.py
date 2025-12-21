#!/usr/bin/env python3
"""
Check Database State for cTrader OAuth Accounts
===============================================

This script checks the current state of accounts in the database
to understand why OAuth accounts aren't appearing as connected.
"""

import os
import sys
import logging
from datetime import datetime

# Add backend to path
sys.path.append(os.path.join(os.path.dirname(__file__), '..'))

from backend.db_pool import get_db_connection
from psycopg2.extras import RealDictCursor

# Set up logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

def check_accounts():
    """Check all accounts in the database."""
    logger.info("🔍 Checking database state for cTrader accounts...")
    
    try:
        with get_db_connection() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                # Get all accounts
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
                    logger.info(f"  Created: {acc['created_at']}")
                    logger.info(f"  Updated: {acc['updated_at']}")
                    logger.info("-" * 40)
        
        # Check for OAuth token details
        logger.info("\n🔑 Checking OAuth token details...")
        
        with get_db_connection() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                # Get accounts with OAuth tokens
                cur.execute("""
                    SELECT 
                        id, 
                        LEFT(ctrader_access_token, 20) as access_token_preview,
                        LEFT(ctrader_refresh_token, 20) as refresh_token_preview,
                        ctrader_token_expires_at,
                        EXTRACT(EPOCH FROM (ctrader_token_expires_at - NOW())) / 3600 as hours_until_expiry
                    FROM trade_control.accounts
                    WHERE broker_type = 'ctrader' 
                    AND ctrader_access_token IS NOT NULL
                    ORDER BY id
                """)
                
                oauth_accounts = cur.fetchall()
                
                if oauth_accounts:
                    logger.info(f"📋 Found {len(oauth_accounts)} accounts with OAuth tokens:")
                    for acc in oauth_accounts:
                        logger.info(f"  Account: {acc['id']}")
                        logger.info(f"    Access Token: {acc['access_token_preview']}...")
                        logger.info(f"    Refresh Token: {acc['refresh_token_preview']}...")
                        logger.info(f"    Expires At: {acc['ctrader_token_expires_at']}")
                        
                        if acc['hours_until_expiry'] and acc['hours_until_expiry'] > 0:
                            logger.info(f"    Hours Until Expiry: {acc['hours_until_expiry']:.1f}")
                        else:
                            logger.warning(f"    ⚠️  Token expired or expires soon!")
                        logger.info("")
                else:
                    logger.warning("⚠️  No accounts found with OAuth tokens")
        
        return accounts
        
    except Exception as e:
        logger.error(f"❌ Error checking database: {e}")
        import traceback
        traceback.print_exc()
        return []

def check_account_listener_status():
    """Check if AccountListener is running for any accounts."""
    logger.info("\n👂 Checking AccountListener status...")
    
    try:
        # Try to import and check connector manager
        from core.account_connector import connector_manager
        
        connected_accounts = connector_manager.get_connected_accounts()
        
        if connected_accounts:
            logger.info(f"✅ Found {len(connected_accounts)} connected accounts:")
            for acc_id in connected_accounts:
                is_connected = connector_manager.is_account_connected(acc_id)
                logger.info(f"  Account: {acc_id} - Connected: {is_connected}")
        else:
            logger.warning("⚠️  No accounts currently connected")
            
    except Exception as e:
        logger.error(f"❌ Error checking AccountListener: {e}")

if __name__ == "__main__":
    accounts = check_accounts()
    check_account_listener_status()
    
    logger.info("\n📋 Summary:")
    ctrader_accounts = [acc for acc in accounts if acc['broker_type'] == 'ctrader']
    oauth_accounts = [acc for acc in ctrader_accounts if acc['has_access_token']]
    
    logger.info(f"  Total accounts: {len(accounts)}")
    logger.info(f"  cTrader accounts: {len(ctrader_accounts)}")
    logger.info(f"  cTrader accounts with OAuth: {len(oauth_accounts)}")
    
    if len(oauth_accounts) == 0:
        logger.warning("\n⚠️  No cTrader accounts with OAuth tokens found!")
        logger.warning("   This might explain why no accounts appear as connected.")
    elif len(oauth_accounts) > 0:
        logger.info(f"\n✅ Found {len(oauth_accounts)} cTrader accounts with OAuth tokens")
        logger.info("   These should appear as connected after OAuth callback.")