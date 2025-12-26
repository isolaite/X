"""
WebSocket endpoint for streaming real order book (DOM) data from MT5 to frontend.
"""
import asyncio
import json


from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from core.mt5_adapter import MT5Adapter
import logging

router = APIRouter()
logger = logging.getLogger("OrderFlowWebSocket")

# You may want to manage adapters per account/session in production
mt5_adapter = MT5Adapter()

@router.websocket("/api/ws/{account_id}/order_flow")
async def order_flow_ws(websocket: WebSocket, account_id: str, symbol: str = 'XAUUSD'):
    await websocket.accept()
    logger.info(f"WebSocket order flow connection for {account_id}, symbol: {symbol}")
    try:
        # Connect to MT5 if not already
        if not mt5_adapter.is_connected():
            mt5_adapter.connect()
        logger.info(f"Connected accounts: {[account_id]}")
        logger.info(f"Starting order flow stream for {symbol} on account {account_id}")
        while True:
            try:
                dom = mt5_adapter.get_dom_data(symbol)
                if dom is None or (not dom["bids"] and not dom["asks"]):
                    logger.warning(f"No real order book data available for {symbol} (account: {account_id})")
                    await websocket.send_text(json.dumps({"error": "No real order book data available for this symbol/broker."}))
                else:
                    await websocket.send_text(json.dumps({"dom": dom}))
            except Exception as dom_err:
                logger.error(f"Error fetching/sending DOM data for {symbol} (account: {account_id}): {dom_err}")
                await websocket.send_text(json.dumps({"error": f"Internal server error: {dom_err}"}))
            await asyncio.sleep(1)  # Adjust frequency as needed
    except WebSocketDisconnect:
        logger.info(f"Order flow WebSocket disconnected for {account_id}, symbol: {symbol}")
    except Exception as e:
        logger.error(f"Order flow WebSocket error for {account_id}, symbol: {symbol}: {e}")
        await websocket.close(code=1011, reason=str(e))
