"""
Account Manager - Separates account connection from bot logic.
This allows users to connect accounts for manual trading without starting bots.
"""
import os
import logging
from typing import Optional, List, Dict, Any
from fastapi import HTTPException, Depends
from psycopg2.extras import RealDictCursor

from .db_pool import get_db_connection
from core.account_connector import connector_manager, MT5Connector, CTraderConnector, CTraderOAuthConnector


logger = logging.getLogger("AccountManager")


class AccountManager:
    """Manages account connections separate from bot logic."""
    
    def __init__(self):
        self.logger = logging.getLogger("AccountManager")
    
    def connect_account_for_manual_trading(self, account_id: str, user: str) -> Dict[str, Any]:
        """Connect an account for manual trading without starting the bot."""
        try:
            db_password = os.getenv("DB_PASSWORD", "") or os.getenv("DB_PASS", "")
            if not db_password:
                raise HTTPException(
                    status_code=500,
                    detail="Database not configured. Please set DB_PASSWORD in your .env file."
                )
            
            # Get account data from database
            with get_db_connection() as conn:
                with conn.cursor(cursor_factory=RealDictCursor) as cur:
                    cur.execute("""
                        SELECT broker_type, ctrader_account_id, ctrader_password, ctrader_server,
                               ctrader_access_token, ctrader_refresh_token, ctrader_token_expires_at,
                               mt5_login, mt5_password, mt5_server, mt5_path
                        FROM trade_control.accounts
                        WHERE id = %s
                    """, (account_id,))
                    acc_data = cur.fetchone()
            
            if not acc_data:
                raise HTTPException(status_code=404, detail="Account not found in database")
            
            # Debug: Log account data fetched from DB
            self.logger.info(f"[DEBUG] Account data for {account_id}: {acc_data}")

            # Create appropriate connector
            connector = None
            if acc_data['broker_type'] == 'mt5':
                if not acc_data['mt5_login'] or not acc_data['mt5_password']:
                    raise HTTPException(status_code=400, detail="MT5 credentials not configured")
                
                connector = MT5Connector(
                    account_id=account_id,
                    login=int(acc_data['mt5_login']),
                    password=acc_data['mt5_password'],
                    server=acc_data['mt5_server'] or 'ICMarkets-Demo',
                    path=acc_data['mt5_path']
                )
            elif acc_data['broker_type'] == 'ctrader':
                if not acc_data['ctrader_account_id']:
                    raise HTTPException(status_code=400, detail="cTrader account ID not configured")
                
                # Check if OAuth tokens are available (preferred for OAuth accounts)
                if acc_data['ctrader_access_token']:
                    # Use OAuth-based connection with proper token validation
                    try:
                        from core.ctrader_oauth_manager import get_oauth_manager
                        
                        # Get OAuth manager and ensure we have valid tokens
                        oauth_manager = get_oauth_manager(self.logger)
                        
                        # Validate and refresh tokens if needed (async call)
                        # Note: In sync context, we check expiration manually
                        import asyncio
                        try:
                            # Try to get valid access token (may refresh if expired)
                            loop = asyncio.get_event_loop()
                            if loop.is_running():
                                # We're in an async context, use the token as-is for now
                                # The connector will handle validation on connect
                                valid_token = acc_data['ctrader_access_token']
                                self.logger.info(f"Using stored OAuth token for account {account_id}")
                            else:
                                # We're in a sync context, validate token
                                valid_token = loop.run_until_complete(
                                    oauth_manager.ensure_valid_access_token(account_id)
                                )
                                if valid_token:
                                    self.logger.info(f"OAuth token validated/refreshed for account {account_id}")
                        except RuntimeError:
                            # No event loop, create one for token validation
                            valid_token = asyncio.run(
                                oauth_manager.ensure_valid_access_token(account_id)
                            )
                            if valid_token:
                                self.logger.info(f"OAuth token validated/refreshed for account {account_id}")
                        
                        # If token validation failed, fall back to stored token
                        if not valid_token:
                            valid_token = acc_data['ctrader_access_token']
                            self.logger.warning(f"Token validation failed, using stored token for account {account_id}")
                        
                        if not valid_token:
                            raise HTTPException(status_code=400, detail="No valid OAuth access token found - please re-authenticate")
                        
                        # Create OAuth-enabled connector - it will load additional tokens from DB if needed
                        connector = CTraderOAuthConnector(
                            account_id=account_id,
                            ctrader_account_id=acc_data['ctrader_account_id'],
                            access_token=valid_token,
                            refresh_token=acc_data['ctrader_refresh_token'],
                            token_expires_at=acc_data['ctrader_token_expires_at'],
                            server=acc_data['ctrader_server'] or 'cTrader-Demo',
                            logger=self.logger
                        )
                        
                    except ImportError:
                        # Fallback if OAuth manager not available
                        self.logger.warning(f"OAuth manager not available, using stored token for account {account_id}")
                        connector = CTraderOAuthConnector(
                            account_id=account_id,
                            ctrader_account_id=acc_data['ctrader_account_id'],
                            access_token=acc_data['ctrader_access_token'],
                            refresh_token=acc_data['ctrader_refresh_token'],
                            token_expires_at=acc_data['ctrader_token_expires_at'],
                            server=acc_data['ctrader_server'] or 'cTrader-Demo',
                            logger=self.logger
                        )
                elif acc_data['ctrader_password']:
                    # Fallback to password-based connection (for non-OAuth accounts)
                    connector = CTraderConnector(
                        account_id=account_id,
                        ctrader_account_id=acc_data['ctrader_account_id'],
                        password=acc_data['ctrader_password'],
                        server=acc_data['ctrader_server'] or 'cTrader-Demo'
                    )
                else:
                    raise HTTPException(status_code=400, detail="cTrader account requires OAuth authentication or password")
            else:
                raise HTTPException(status_code=400, detail=f"Unknown broker type: {acc_data['broker_type']}")
            
            # Connect the account
            if connector.connect():
                # Add connector to manager
                connector_manager.add_connector(connector)

                # Create AccountListener to maintain connection and provide data access
                # This does NOT run strategy logic - just keeps connection alive
                from .account_listener import AccountListener
                from .bot_bridge import register_bot

                broker = connector.broker_adapter
                listener = AccountListener(account_id, broker)

                # Register listener in bot bridge (so endpoints can find it)
                register_bot(account_id, listener)

                # Start listener thread (keeps connection alive, no strategy)
                listener.start()

                self.logger.info(f"AccountListener started for {account_id} - connection alive, no strategy running")

                # Update database to mark as connected but not trading
                try:
                    with get_db_connection() as update_conn:
                        with update_conn.cursor() as update_cur:
                            update_cur.execute("""
                                UPDATE trade_control.accounts
                                SET trading_enabled = false, manual_pause = false, updated_at = now()
                                WHERE id = %s
                            """, (account_id,))
                except Exception as e:
                    self.logger.debug(f"Failed to update account status: {e}")

                return {
                    "ok": True,
                    "message": f"Account {account_id} connected successfully! Charts and manual trading are now available. Click START to begin automated trading.",
                    "connected": True,
                    "bot_running": False
                }
            else:
                raise HTTPException(status_code=500, detail="Failed to connect to broker")
                
        except HTTPException:
            raise
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Failed to connect account for manual trading: {str(e)}")
    
    def disconnect_account(self, account_id: str) -> Dict[str, Any]:
        """Disconnect an account from manual trading."""
        try:
            success = connector_manager.disconnect_account(account_id)
            if success:
                # Update database
                try:
                    with get_db_connection() as conn:
                        with conn.cursor() as cur:
                            cur.execute("""
                                UPDATE trade_control.accounts
                                SET trading_enabled = false, manual_pause = false, updated_at = now()
                                WHERE id = %s
                            """, (account_id,))
                except Exception as e:
                    self.logger.debug(f"Failed to update account status: {e}")
                
                return {
                    "ok": True,
                    "message": f"Account {account_id} disconnected successfully"
                }
            else:
                raise HTTPException(status_code=500, detail="Failed to disconnect account")
                
        except HTTPException:
            raise
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Failed to disconnect account: {str(e)}")
    
    def get_account_connection_status(self, account_id: str) -> Dict[str, Any]:
        """Get the connection status of an account."""
        is_connected = connector_manager.is_account_connected(account_id)
        bot = controller.get_bot(account_id) if 'controller' in globals() else None
        bot_running = bot is not None
        
        return {
            "account_id": account_id,
            "connected": is_connected,
            "bot_running": bot_running,
            "manual_trading_available": is_connected,
            "status": "connected" if is_connected else ("bot_running" if bot_running else "disconnected")
        }
    
    def list_connected_accounts(self) -> List[str]:
        """Get list of manually connected account IDs."""
        return connector_manager.get_connected_accounts()
    
    def manual_trade(self, account_id: str, action: str, **kwargs) -> Dict[str, Any]:
        """Perform manual trading on a connected account."""
        broker = connector_manager.get_broker_for_account(account_id)
        if not broker:
            raise HTTPException(status_code=500, detail="Account not connected for manual trading")
        
        try:
            from core.broker_adapter import OrderDirection
            
            if action == "buy":
                direction = OrderDirection.BUY
                volume = kwargs.get('volume', 0.01)
                symbol = kwargs.get('symbol', 'XAUUSD')
                
                result = broker.place_order(
                    symbol=symbol,
                    direction=direction,
                    volume=volume
                )
                
                if result.success:
                    return {"ok": True, "ticket": result.ticket, "message": "Buy order placed successfully"}
                else:
                    raise HTTPException(status_code=500, detail=f"Buy order failed: {result.error}")
            
            elif action == "sell":
                direction = OrderDirection.SELL
                volume = kwargs.get('volume', 0.01)
                symbol = kwargs.get('symbol', 'XAUUSD')
                
                result = broker.place_order(
                    symbol=symbol,
                    direction=direction,
                    volume=volume
                )
                
                if result.success:
                    return {"ok": True, "ticket": result.ticket, "message": "Sell order placed successfully"}
                else:
                    raise HTTPException(status_code=500, detail=f"Sell order failed: {result.error}")
            
            elif action == "close_all":
                closed = broker.close_all_positions()
                return {"ok": True, "closed": closed, "message": f"Closed {closed} positions"}
            
            elif action == "close_buys":
                positions = broker.get_positions()
                buy_positions = [p for p in positions if p.type == 0]
                closed = 0
                for pos in buy_positions:
                    if broker.close_position(pos.ticket):
                        closed += 1
                return {"ok": True, "closed": closed, "message": f"Closed {closed} buy positions"}
            
            elif action == "close_sells":
                positions = broker.get_positions()
                sell_positions = [p for p in positions if p.type == 1]
                closed = 0
                for pos in sell_positions:
                    if broker.close_position(pos.ticket):
                        closed += 1
                return {"ok": True, "closed": closed, "message": f"Closed {closed} sell positions"}
            
            else:
                raise HTTPException(status_code=400, detail=f"Unknown action: {action}")
                
        except HTTPException:
            raise
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Manual trade failed: {str(e)}")


# Global account manager instance
account_manager = AccountManager()