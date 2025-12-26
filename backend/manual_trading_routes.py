"""
Manual Trading Routes - FastAPI endpoints for manual trading without bot logic.
Add these routes to the main app.py file.
"""
import os
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from pydantic import BaseModel
from typing import Optional, Dict, Any

from .account_manager import account_manager
from .db_auth import get_user_id

# Create router for manual trading endpoints
manual_trading_router = APIRouter(tags=["manual-trading"])

# Security instance for authentication
security = HTTPBasic()

# Pydantic model for trade payload
class TradePayload(BaseModel):
    volume: Optional[float] = 0.01
    symbol: Optional[str] = 'XAUUSD'

class TradeActionPayload(BaseModel):
    action: str
    volume: Optional[float] = 0.01
    symbol: Optional[str] = 'XAUUSD'

def authenticate(credentials: HTTPBasicCredentials = Depends(security)):
    """
    Authenticate user against database.
    Falls back to environment variables if database is unavailable.
    """
    from backend.db_auth import verify_password
    
    # Try database authentication first
    db_auth_success = False
    try:
        if verify_password(credentials.username, credentials.password):
            return credentials.username
        db_auth_success = False
    except Exception as e:
        # If database auth fails, fall back to env vars for backward compatibility
        import logging
        logger = logging.getLogger(__name__)
        logger.warning(f"Database authentication failed, falling back to env vars: {e}")
        db_auth_success = False
    
    # Fall back to environment variables
    USERNAME = os.getenv("MANIPULAI_USER", "admin")
    PASSWORD = os.getenv("MANIPULAI_PASS", "changeme")
    
    if credentials.username == USERNAME and credentials.password == PASSWORD:
        return credentials.username
    
    # Authentication failed
    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid credentials",
        headers={"WWW-Authenticate": "Basic"},
    )


@manual_trading_router.post("/accounts/{account_id}/connect")
def manual_connect_account(account_id: str, user=Depends(authenticate)):
    """
    Connect an account for manual trading without starting the bot.
    This allows users to trade manually immediately after connection.
    """
    return account_manager.connect_account_for_manual_trading(account_id, user)


@manual_trading_router.delete("/accounts/{account_id}/disconnect")
def manual_disconnect_account(account_id: str, user=Depends(authenticate)):
    """Disconnect an account from manual trading."""
    return account_manager.disconnect_.account(account_id)


@manual_trading_router.get("/accounts/{account_id}/status")
def manual_account_status(account_id: str, user=Depends(authenticate)):
    """Get the connection status of an account."""
    return account_manager.get_account_connection_status(account_id)


@manual_trading_router.get("/accounts/connected")
def list_connected_accounts(user=Depends(authenticate)):
    """Get list of manually connected account IDs."""
    connected_accounts = account_manager.list_connected_accounts()
    return {"connected_accounts": connected_accounts}


@manual_trading_router.post("/accounts/{account_id}/trade")
def manual_trade_endpoint(
    account_id: str,
    payload: TradeActionPayload,
    user=Depends(authenticate)
):
    """Perform a generic manual trading action on a connected account."""
    kwargs = {}
    if payload.volume is not None:
        kwargs['volume'] = payload.volume
    if payload.symbol is not None:
        kwargs['symbol'] = payload.symbol

    # Log the action
    import logging
    logger = logging.getLogger(__name__)
    logger.info(f"[DEBUG] manual_trade_endpoint called with:")
    logger.info(f"  - account_id: {account_id}")
    logger.info(f"  - action: {payload.action}")
    logger.info(f"  - volume: {payload.volume}")
    logger.info(f"  - symbol: {payload.symbol}")
    logger.info(f"  - user: {user}")

    try:
        result = account_manager.manual_trade(account_id, payload.action, **kwargs)
        logger.info(f"[DEBUG] manual_trade_endpoint successful: {result}")
        return result
    except Exception as e:
        logger.error(f"[DEBUG] manual_trade_endpoint error: {e}", exc_info=True)
        raise


@manual_trading_router.post("/accounts/{account_id}/buy")
def manual_buy(
    account_id: str,
    payload: TradePayload,
    user=Depends(authenticate)
):
    """Place a buy order manually."""
    import logging
    logger = logging.getLogger(__name__)
    
    logger.info(f"[DEBUG] manual_buy called with:")
    logger.info(f"  - account_id: {account_id}")
    logger.info(f"  - volume: {payload.volume}")
    logger.info(f"  - symbol: {payload.symbol}")
    logger.info(f"  - user: {user}")
    
    try:
        result = account_manager.manual_trade(account_id, "buy", volume=payload.volume, symbol=payload.symbol)
        logger.info(f"[DEBUG] manual_buy successful: {result}")
        return result
    except Exception as e:
        logger.error(f"[DEBUG] manual_buy error: {e}")
        logger.error(f"[DEBUG] manual_buy error type: {type(e)}")
        logger.error(f"[DEBUG] manual_buy error details: {str(e)}")
        raise


@manual_trading_router.post("/accounts/{account_id}/sell")
def manual_sell(
    account_id: str,
    payload: TradePayload,
    user=Depends(authenticate)
):
    """Place a sell order manually."""
    import logging
    logger = logging.getLogger(__name__)
    
    logger.info(f"[DEBUG] manual_sell called with:")
    logger.info(f"  - account_id: {account_id}")
    logger.info(f"  - volume: {payload.volume}")
    logger.info(f"  - symbol: {payload.symbol}")
    logger.info(f"  - user: {user}")
    
    try:
        result = account_manager.manual_trade(account_id, "sell", volume=payload.volume, symbol=payload.symbol)
        logger.info(f"[DEBUG] manual_sell successful: {result}")
        return result
    except Exception as e:
        logger.error(f"[DEBUG] manual_sell error: {e}")
        logger.error(f"[DEBUG] manual_sell error type: {type(e)}")
        logger.error(f"[DEBUG] manual_sell error details: {str(e)}")
        raise


@manual_trading_router.post("/accounts/{account_id}/close-all")
def manual_close_all(account_id: str, user=Depends(authenticate)):
    """Close all positions manually."""
    return account_manager.manual_trade(account_id, "close_all")


@manual_trading_router.post("/accounts/{account_id}/close-buys")
def manual_close_buys(account_id: str, user=Depends(authenticate)):
    """Close all buy positions manually."""
    return account_manager.manual_trade(account_id, "close_buys")


@manual_trading_router.post("/accounts/{account_id}/close-sells")
def manual_close_sells(account_id: str, user=Depends(authenticate)):
    """Close all sell positions manually."""
    return account_manager.manual_trade(account_id, "close_sells")


# Integration instructions for app.py:
"""
To integrate these routes into your main app.py file, add this at the bottom:

from backend.manual_trading_routes import manual_trading_router
from backend.account_manager import account_manager

# Add the manual trading router
app.include_router(manual_trading_router)

# Update the connect account endpoint to not auto-start bot
# Replace the existing /accounts/connect endpoint with this version:
"""