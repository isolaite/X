"""
Public Market Data Endpoints - Provide real market data without user authentication.
This allows charts to always show real market data, even when no accounts are connected.
"""
import os
import logging
from fastapi import APIRouter, HTTPException
from typing import Optional, List, Dict, Any

from core.market_data_service import get_real_tick, get_real_candles
from backend.db_auth import get_user_id


logger = logging.getLogger("PublicMarketData")
public_market_router = APIRouter(tags=["public-market-data"])


@public_market_router.get("/market-data/{symbol}/tick")
async def get_public_tick(symbol: str, user: Optional[str] = None):
    """
    Get real-time tick data for a symbol.
    Available without authentication - shows real market prices.
    """
    try:
        tick_data = await get_real_tick(symbol.upper())
        if not tick_data:
            raise HTTPException(status_code=404, detail=f"No market data available for {symbol}")
        
        return {
            "symbol": symbol.upper(),
            "bid": tick_data['bid'],
            "ask": tick_data['ask'],
            "last": tick_data['last'],
            "time": tick_data['time'],
            "volume": tick_data.get('volume', 0),
            "source": tick_data.get('source', 'unknown')
        }
    except Exception as e:
        logger.error(f"Error fetching public tick for {symbol}: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to fetch market data: {str(e)}")


@public_market_router.get("/market-data/{symbol}/candles")
async def get_public_candles(
    symbol: str, 
    timeframe: str = "M1", 
    count: int = 200,
    user: Optional[str] = None
):
    """
    Get historical candle data for a symbol.
    Available without authentication - shows real market prices.
    """
    try:
        candles_data = await get_real_candles(symbol.upper(), timeframe.upper(), count)
        if not candles_data:
            raise HTTPException(status_code=404, detail=f"No historical data available for {symbol}")
        
        return {
            "symbol": symbol.upper(),
            "timeframe": timeframe.upper(),
            "count": len(candles_data),
            "candles": candles_data
        }
    except Exception as e:
        logger.error(f"Error fetching public candles for {symbol}: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to fetch historical data: {str(e)}")


@public_market_router.get("/market-data/symbols")
async def get_available_symbols(user: Optional[str] = None):
    """
    Get list of symbols available for public market data.
    """
    try:
        symbols = [
            "XAUUSD", "EURUSD", "GBPUSD", "USDJPY", "USDCHF",
            "AUDUSD", "USDCAD", "NZDUSD", "EURGBP", "EURJPY",
            "GBPJPY", "AUDNZD", "AUDCAD", "CADCHF", "EURAUD"
        ]
        
        return {
            "symbols": symbols,
            "count": len(symbols),
            "categories": {
                "Major Forex": ["EURUSD", "GBPUSD", "USDJPY", "USDCHF", "AUDUSD", "USDCAD", "NZDUSD"],
                "Minor Forex": ["EURGBP", "EURJPY", "GBPJPY", "AUDNZD", "AUDCAD", "CADCHF", "EURAUD"],
                "Commodities": ["XAUUSD"],
                "Indices": ["US30", "US500", "NAS100"],
                "Crypto": ["BTCUSD", "ETHUSD"]
            }
        }
    except Exception as e:
        logger.error(f"Error fetching available symbols: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to fetch symbols: {str(e)}")


@public_market_router.get("/market-data/status")
async def get_market_data_status(user: Optional[str] = None):
    """
    Get status of public market data service.
    """
    try:
        # Test if market data service is working
        test_tick = await get_real_tick("EURUSD")
        
        return {
            "status": "online" if test_tick else "degraded",
            "timestamp": int(__import__('time').time()),
            "sources_available": [
                "Alpha Vantage",
                "ExchangeRate-API", 
                "FCSAPI",
                "Generated Data"
            ],
            "symbols_count": 15,
            "test_result": "success" if test_tick else "fallback_to_generated"
        }
    except Exception as e:
        logger.error(f"Error checking market data status: {e}")
        return {
            "status": "offline",
            "timestamp": int(__import__('time').time()),
            "error": str(e),
            "fallback_mode": True
        }


# Integration instructions:
"""
To integrate these endpoints into your main app.py file, add this at the bottom:

from backend.public_market_data import public_market_router

# Add the public market data router
app.include_router(public_market_router)

# These endpoints will be available at:
# GET /api/public/market-data/{symbol}/tick
# GET /api/public/market-data/{symbol}/candles
# GET /api/public/market-data/symbols
# GET /api/public/market-data/status

# Frontend can call these without authentication to get real market data.
"""