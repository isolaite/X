import asyncio
import logging
import time
from fastapi import WebSocket, APIRouter, WebSocketDisconnect
from core.account_connector import connector_manager

router = APIRouter()
logger = logging.getLogger("OrderFlowWebSocket")

@router.websocket("/api/ws/{account_id}/order_flow")
async def websocket_order_flow(websocket: WebSocket, account_id: str):
    """WebSocket endpoint for real-time order flow (DOM and Footprint) updates.

    Sends live DOM and Footprint data for the specified symbol every 500ms.

    Query parameters (passed via URL query string):
        symbol: Trading symbol (e.g., XAUUSD, EURUSD)

    Returns JSON messages with order flow data:
        {
            "symbol": "XAUUSD",
            "timestamp": int(time.time() * 1000),
            "dom": {
                "bids": [{"price": 2650.50, "volume": 5000000}],
                "asks": [{"price": 2650.75, "volume": 6000000}]
            },
            "footprint": {
                "current_minute": {
                    "buy_volume": 100,
                    "sell_volume": 50,
                    "price_levels": {
                        "2650.50": {"buy": 30, "sell": 20},
                        "2650.75": {"buy": 70, "sell": 30}
                    }
                },
                "historical_minutes": [
                    {"time": 1640000000, "buy_volume": 80, "sell_volume": 60, "price_levels": {...}}
                ]
            }
        }
    """
    await websocket.accept()
    
    symbol = websocket.query_params.get("symbol", "XAUUSD")
    
    logger.info(f"WebSocket order flow connection for {account_id}, symbol: {symbol}")

    try:
        # Get list of available accounts for debugging
        connected_accounts = connector_manager.get_connected_accounts()
        logger.info(f"Connected accounts: {connected_accounts}")
        
        broker = connector_manager.get_broker_for_account(account_id)

        if not broker:
            error_msg = f"No broker found for account '{account_id}'. Connected accounts: {connected_accounts}"
            logger.error(error_msg)
            await websocket.send_json({
                "error": error_msg,
                "connected_accounts": connected_accounts,
                "requested_account": account_id
            })
            await websocket.close(code=1008, reason="Broker not found")
            return
        
        if not broker.is_connected():
            error_msg = f"Broker not connected for account {account_id}. Please connect your account first."
            logger.warning(error_msg)
            await websocket.send_json({
                "error": error_msg,
                "account_id": account_id,
                "is_connected": False
            })
            await websocket.close(code=1008, reason="Broker not connected")
            return
        
        logger.info(f"Starting order flow stream for {symbol} on account {account_id}")
        
        # Subscribe to tick collection for this symbol
        if hasattr(broker, 'subscribe_to_ticks'):
            broker.subscribe_to_ticks(symbol)
            logger.debug(f"Subscribed to ticks for {symbol}")

        try:
            while True:
                try:
                    # Get DOM and footprint data from broker
                    dom_data = None
                    footprint_data = None
                    
                    if hasattr(broker, 'get_dom_data'):
                        try:
                            dom_data = broker.get_dom_data(symbol)
                        except Exception as e:
                            logger.error(f"Error getting DOM data: {e}")
                    
                    if hasattr(broker, 'get_footprint_data'):
                        try:
                            footprint_data = broker.get_footprint_data(symbol)
                        except Exception as e:
                            logger.error(f"Error getting footprint data: {e}")

                    # Send data even if empty (frontend will show "waiting for data")
                    await websocket.send_json({
                        "symbol": symbol,
                        "timestamp": int(time.time() * 1000),
                        "dom": dom_data or {"bids": [], "asks": []},
                        "footprint": footprint_data or {"current_minute": {"buy_volume": 0, "sell_volume": 0, "price_levels": {}}, "historical_minutes": []}
                    })
                    await asyncio.sleep(2.0) # Update every 2 seconds (reduced from 500ms for performance)

                except asyncio.CancelledError:
                    break
                except WebSocketDisconnect:
                    logger.info(f"WebSocket order flow client disconnected for {account_id}")
                    break
                except Exception as e:
                    error_str = str(e).lower()
                    if 'connection closed' in error_str or '1005' in error_str or '1006' in error_str:
                        logger.info(f"WebSocket order flow connection closed for {account_id}")
                        break
                    logger.error(f"WebSocket order flow streaming error: {e}")
                    await websocket.send_json({"error": f"Error: {str(e)}"})
                    await asyncio.sleep(2)
        finally:
            # Unsubscribe from tick collection when client disconnects
            if hasattr(broker, 'unsubscribe_from_ticks'):
                broker.unsubscribe_from_ticks(symbol)
                logger.debug(f"Unsubscribed from ticks for {symbol}")
                
    except asyncio.CancelledError:
        logger.info(f"WebSocket order flow connection cancelled for {account_id}")
    except WebSocketDisconnect:
        logger.info(f"WebSocket order flow client disconnected for {account_id}")
    except Exception as e:
        error_str = str(e).lower()
        if 'connection closed' in error_str or '1005' in error_str or '1006' in error_str:
            logger.info(f"WebSocket order flow connection closed for {account_id}")
        else:
            logger.error(f"WebSocket order flow error: {e}")
    finally:
        try:
            await websocket.close()
        except:
            pass
