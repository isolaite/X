"""
cTrader Open API Adapter - Complete implementation with OAuth flow.
Uses the official cTrader Open API Python SDK with proper OAuth authentication.
"""
import logging
import os
import threading
import time
import json
import requests
from typing import Optional, List, Dict, Any
from datetime import datetime, timedelta

# Try to import ctrader_open_api components
CTRADER_OPEN_API_AVAILABLE = False
try:
    from ctrader_open_api import Client, Protobuf, TcpProtocol, WebSocketProtocol, EndPoints
    from ctrader_open_api.messages.OpenApiMessages_pb2 import (
        ProtoOAApplicationAuthReq,
        ProtoOAAccountAuthReq,
        ProtoOAAccountAuthRes,
        ProtoOANewOrderReq,
        ProtoOAClosePositionReq,
        ProtoOAAmendPositionSLTPReq,
        ProtoOASpotEvent,
        ProtoOADepthEvent,
        ProtoOASubscribeSpotsReq,
        ProtoOAGetTickDataReq
    )
    CTRADER_OPEN_API_AVAILABLE = True
except ImportError:
    pass  # Handled in connect method

from core.broker_adapter import (
    BrokerAdapter, OrderDirection, AccountInfo, SymbolInfo, 
    Tick, Candle, Position, OrderResult
)


class CTraderAdapter(BrokerAdapter):
    """
    cTrader Open API adapter implementation with complete OAuth flow.
    Connects to IC Markets via cTrader Open API.
    """
    
    # Common symbol name to cTrader symbol ID mapping
    # These IDs are typical for IC Markets, but may vary by broker
    SYMBOL_ID_MAP = {
        'XAUUSD': 1,
        'EURUSD': 2,
        'GBPUSD': 3,
        'USDJPY': 4,
        'AUDUSD': 5,
        'USDCAD': 6,
        'USDCHF': 7,
        'NZDUSD': 8,
        'EURGBP': 9,
        'EURJPY': 10,
        'GBPJPY': 11,
        'XAGUSD': 12,
        'BTCUSD': 13,
        'ETHUSD': 14,
    }
    
    def __init__(self, account_id: str, password: str, server: str, logger: logging.Logger, access_token: Optional[str] = None, refresh_token: Optional[str] = None, token_expires_at = None):
        """
        Initialize cTrader adapter.
        
        Args:
            account_id: cTrader account number (e.g., "9726908")
            password: Account password (not used directly - OAuth handles authentication)
            server: Server name (e.g., "cTrader demo" or "ICMarketsSC-cTrader02")
            logger: Logger instance
            access_token: OAuth access token (if using OAuth authentication)
            refresh_token: OAuth refresh token (if using OAuth authentication)
            token_expires_at: Token expiration datetime (if using OAuth authentication)
        """
        self.account_id = account_id
        self.password = password
        self.server = server
        self.logger = logger
        self._connected = False
        self._client = None
        self._account_info_cache = None
        self._client_id = os.getenv("CTRADER_CLIENT_ID")
        self._client_secret = os.getenv("CTRADER_CLIENT_SECRET")
        # Use provided tokens or fall back to environment variables
        self._access_token = access_token or os.getenv("CTRADER_ACCESS_TOKEN")
        self._refresh_token = refresh_token or os.getenv("CTRADER_REFRESH_TOKEN")
        self._token_expires_at = token_expires_at
        self._auth_response_received = False
        self._auth_event = threading.Event()
        self._position_cache = {}
        self._symbols_cache = {}
        self._dom_data: Dict[str, Any] = {}
        self._footprint_data: Dict[str, Any] = {} # Stores footprint data per symbol, aggregated over a time period
        self._last_spot_prices: Dict[str, float] = {} # Stores the last spot price for tick direction calculation
        self._subscribed_symbols: set = set()
        
        # Volume provider not needed - using simple tick counting
        self._volume_provider = None
        
        # OAuth endpoints
        self._oauth_base_url = "https://openapi.ctrader.com/apps"
        self._token_endpoint = f"{self._oauth_base_url}/token"
        
        # Shared reactor management (class-level)
        if not hasattr(CTraderAdapter, '_reactor_thread'):
            CTraderAdapter._reactor_thread = None
            CTraderAdapter._reactor_running = False
            CTraderAdapter._active_clients = []
        
    def _perform_oauth_exchange(self, authorization_code: str) -> Dict[str, Any]:
        """
        Exchange authorization code for access and refresh tokens.
        
        Args:
            authorization_code: The authorization code from OAuth callback
            
        Returns:
            Dict containing access_token, refresh_token, expires_in, etc.
        """
        try:
            data = {
                'grant_type': 'authorization_code',
                'code': authorization_code,
                'client_id': self._client_id,
                'client_secret': self._client_secret,
                'redirect_uri': 'https://your-app.com/callback'  # Update with your redirect URI
            }
            
            headers = {
                'Content-Type': 'application/x-www-form-urlencoded',
                'Accept': 'application/json'
            }
            
            response = requests.post(
                self._token_endpoint,
                data=data,
                headers=headers,
                timeout=30
            )
            
            if response.status_code == 200:
                token_data = response.json()
                self.logger.info("OAuth token exchange successful")
                return token_data
            else:
                error_msg = f"OAuth token exchange failed: {response.status_code} - {response.text}"
                self.logger.error(error_msg)
                raise Exception(error_msg)
                
        except Exception as e:
            error_msg = f"OAuth exchange error: {e}"
            self.logger.error(error_msg)
            raise Exception(error_msg)
    
    def _refresh_access_token(self) -> bool:
        """
        Refresh the access token using the refresh token.
        
        Returns:
            True if refresh successful, False otherwise
        """
        try:
            if not self._refresh_token:
                self.logger.error("No refresh token available")
                return False
                
            data = {
                'grant_type': 'refresh_token',
                'refresh_token': self._refresh_token,
                'client_id': self._client_id,
                'client_secret': self._client_secret
            }
            
            headers = {
                'Content-Type': 'application/x-www-form-urlencoded',
                'Accept': 'application/json'
            }
            
            response = requests.post(
                self._token_endpoint,
                data=data,
                headers=headers,
                timeout=30
            )
            
            if response.status_code == 200:
                token_data = response.json()
                self._access_token = token_data.get('access_token')
                if 'refresh_token' in token_data:
                    self._refresh_token = token_data['refresh_token']
                
                expires_in = token_data.get('expires_in', 3600)
                self._token_expires_at = datetime.now() + timedelta(seconds=expires_in)
                
                self.logger.info("Access token refreshed successfully")
                return True
            else:
                self.logger.error(f"Token refresh failed: {response.status_code} - {response.text}")
                return False
                
        except Exception as e:
            self.logger.error(f"Token refresh error: {e}")
            return False
    
    def connect(self, authorization_code: Optional[str] = None) -> bool:
        """
        Connect to cTrader via Open API with OAuth.
        
        Args:
            authorization_code: OAuth authorization code (if doing initial OAuth flow)
            
        Returns:
            True if connected successfully, False otherwise
        """
        try:
            # Check if already connected
            if self._connected and self._client and hasattr(self._client, 'isConnected') and self._client.isConnected:
                self.logger.debug(f"Already connected to cTrader account {self.account_id}")
                return True
            
            self.logger.info(f"Attempting to connect to cTrader account {self.account_id} on server {self.server}...")
            
            # Check OAuth credentials
            if not self._client_id or not self._client_secret:
                self.logger.error("CTRADER_CLIENT_ID and CTRADER_CLIENT_SECRET not set in environment")
                return False
            
            # Handle OAuth flow
            if authorization_code:
                # Initial OAuth exchange
                try:
                    token_data = self._perform_oauth_exchange(authorization_code)
                    self._access_token = token_data.get('access_token')
                    self._refresh_token = token_data.get('refresh_token')
                    
                    expires_in = token_data.get('expires_in', 3600)
                    self._token_expires_at = datetime.now() + timedelta(seconds=expires_in)
                    
                    self.logger.info("OAuth authorization successful")
                except Exception as e:
                    self.logger.error(f"OAuth authorization failed: {e}")
                    return False
            elif not self._access_token:
                # Try to use stored access token or refresh if needed
                if not self._token_expires_at or datetime.now() >= self._token_expires_at:
                    if not self._refresh_access_token():
                        self.logger.error("No valid access token and refresh failed")
                        return False
            
            # Check if ctrader_open_api is available
            if not CTRADER_OPEN_API_AVAILABLE:
                self.logger.warning("ctrader_open_api not available - simulating connection")
                if self._access_token and self.account_id and self.server:
                    self._connected = True
                    self.logger.info("Connection simulated with OAuth token")
                    return True
                return False
            
            # Connect to cTrader Open API
            return self._connect_to_open_api()
                
        except Exception as e:
            self.logger.error(f"Failed to connect to cTrader: {e}")
            self._connected = False
            return False
    
    def _connect_to_open_api(self) -> bool:
        """Connect to cTrader Open API using the ctrader-open-api package."""
        try:
            from ctrader_open_api import EndPoints, TcpProtocol
            
            # Determine host based on server type
            is_demo = 'demo' in self.server.lower() or 'Demo' in self.server
            host = EndPoints.PROTOBUF_DEMO_HOST_WS if is_demo else EndPoints.PROTOBUF_LIVE_HOST_WS
            port = EndPoints.PROTOBUF_WEBSOCKET_PORT

            self.logger.debug(f"Connecting to cTrader {('Demo' if is_demo else 'Live')} server: {host}:{port}")

            # Create client
            self._client = Client(host=host, port=port, protocol=WebSocketProtocol)
            
            # Store in active clients list
            if self._client not in CTraderAdapter._active_clients:
                CTraderAdapter._active_clients.append(self._client)
            
            # Set up message handler
            self._setup_message_handler()
            
            # Start service
            import threading
            connection_event = threading.Event()
            
            def on_connected(client):
                """Callback when connection is established."""
                self._connected = True
                self.logger.debug("Connected to cTrader via Open API")
                connection_event.set()
            
            # Set connection callback
            if hasattr(self._client, 'setConnectedCallback'):
                self._client.setConnectedCallback(on_connected)
            
            # Start reactor if not running
            self._start_reactor()
            
            # Start client service
            self._client.startService()
            
            # Wait for connection
            if not connection_event.wait(timeout=10.0):
                if not self._client.isConnected:
                    self.logger.error("Failed to connect to cTrader server (timeout)")
                    return False
                else:
                    self._connected = True
            
            # Authenticate application and account
            self._authenticate_application()
            time.sleep(0.5)
            self._authenticate_account()

            # Subscribe to market data after authentication
            self._subscribe_to_spots()
            self._subscribe_to_tick_data()
            
            # Wait for auth response
            if self._auth_event.wait(timeout=10.0):
                self.logger.info("Account authentication successful")
            else:
                self.logger.warning("Account authentication response timeout")
            
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to connect to Open API: {e}")
            return False
    
    def _start_reactor(self):
        """Start Twisted reactor if not already running."""
        try:
            from twisted.internet import reactor
            if not reactor.running and not CTraderAdapter._reactor_running:
                CTraderAdapter._reactor_thread = threading.Thread(
                    target=lambda: reactor.run(installSignalHandlers=0), 
                    daemon=False, 
                    name="CTraderReactor"
                )
                CTraderAdapter._reactor_thread.start()
                CTraderAdapter._reactor_running = True
                self.logger.info("Started shared Twisted reactor")
                time.sleep(1.5)
            elif reactor.running:
                self.logger.debug("Reactor already running")
        except Exception as e:
            self.logger.warning(f"Could not start reactor: {e}")
    
    def _authenticate_application(self):
        """Authenticate application with cTrader."""
        try:
            from ctrader_open_api.messages.OpenApiMessages_pb2 import ProtoOAApplicationAuthReq
            
            request = ProtoOAApplicationAuthReq()
            request.clientId = self._client_id
            request.clientSecret = self._client_secret
            
            if self._client and hasattr(self._client, 'send'):
                self._client.send(request)
                self.logger.info("Application authentication request sent")
        except Exception as e:
            self.logger.warning(f"Application authentication may have failed: {e}")
    
    def _authenticate_account(self):
        """Authenticate account and fetch account info."""
        try:
            from ctrader_open_api.messages.OpenApiMessages_pb2 import ProtoOAAccountAuthReq
            
            request = ProtoOAAccountAuthReq()
            request.ctidTraderAccountId = int(self.account_id)
            request.accessToken = self._access_token or ""
            
            if self._client and hasattr(self._client, 'send'):
                self._client.send(request)
                self.logger.info(f"Account authentication request sent for account {self.account_id}")
        except Exception as e:
            self.logger.warning(f"Account authentication may have failed: {e}")

    def _subscribe_to_spots(self, symbol_id: int = None):
        """Subscribe to spot events for specific symbols."""
        try:
            from ctrader_open_api.messages.OpenApiMessages_pb2 import ProtoOASubscribeSpotsReq

            if symbol_id is None:
                # Subscribe to default symbol (XAUUSD)
                symbol_id = 1
            
            # Check if already subscribed
            if symbol_id in self._subscribed_symbols:
                self.logger.debug(f"Already subscribed to symbol ID {symbol_id}")
                return
            
            request = ProtoOASubscribeSpotsReq()
            request.ctidTraderAccountId = int(self.account_id)
            request.symbolId.append(symbol_id)
            
            if self._client and hasattr(self._client, 'send'):
                self._client.send(request)
                self._subscribed_symbols.add(symbol_id)
                self.logger.info(f"Spot subscription request sent for symbol ID {symbol_id} for account {self.account_id}")
        except Exception as e:
            self.logger.error(f"Failed to subscribe to spots: {e}")

    def _subscribe_to_tick_data(self):
        """Subscribe to tick data for specific symbols."""
        try:
            from ctrader_open_api.messages.OpenApiMessages_pb2 import ProtoOAGetTickDataReq

            # For now, subscribe to a hardcoded symbol. This will be dynamic later.
            symbol_id = 1 # Example: Placeholder for XAUUSD or similar
            
            request = ProtoOAGetTickDataReq()
            request.ctidTraderAccountId = int(self.account_id)
            request.symbolId = symbol_id
            request.fromTimestamp = int(time.time() - 3600) * 1000 # Last hour of data
            request.toTimestamp = int(time.time()) * 1000
            
            if self._client and hasattr(self._client, 'send'):
                self._client.send(request)
                self.logger.info(f"Tick data subscription request sent for symbol ID {symbol_id} for account {self.account_id}")
        except Exception as e:
            self.logger.error(f"Failed to subscribe to tick data: {e}")
    
    def _setup_message_handler(self):
        """Set up message handler to receive account info and trading data."""
        try:
            if self._auth_event is None:
                self._auth_event = threading.Event()
            
            def handle_message(client, message):
                """Handle incoming messages from cTrader."""
                try:
                    from ctrader_open_api import Protobuf
                    from ctrader_open_api.messages.OpenApiMessages_pb2 import (
                        ProtoOAAccountAuthRes, ProtoOASpotEvent, ProtoOADepthEvent
                    )
                    
                    # Parse message
                    parsed = Protobuf.parse(message)
                    
                    if hasattr(parsed, 'payloadType'):
                        try:
                            response = Protobuf.extract(parsed)
                            
                            # Handle account auth response
                            if hasattr(response, 'ctidTraderAccount'):
                                self._handle_account_auth_response(response)
                            
                            # Handle spot event (market data)
                            elif hasattr(response, 'data'):
                                self._handle_market_data(response)
                            
                            # Handle depth event
                            elif hasattr(response, 'prices'):
                                self._handle_market_data(response)
                                
                        except Exception as parse_error:
                            # Not a message we handle, ignore
                            pass
                except Exception as e:
                    self.logger.debug(f"Message handling error: {e}")
            
            # Set up the message received callback
            if hasattr(self._client, 'setMessageReceivedCallback'):
                self._client.setMessageReceivedCallback(handle_message)
                self.logger.info("Message handler set up successfully")
            else:
                self.logger.warning("Client does not support setMessageReceivedCallback")
                
        except Exception as e:
            self.logger.warning(f"Could not set up message handler: {e}")
    
    def _handle_account_auth_response(self, response):
        """Handle ProtoOAAccountAuthRes message."""
        try:
            account = response.ctidTraderAccount
            self._account_info_cache = AccountInfo(
                login=int(self.account_id),
                balance=float(getattr(account, 'balance', 0)),
                equity=float(getattr(account, 'equity', 0)),
                margin=float(getattr(account, 'margin', 0)),
                margin_free=float(getattr(account, 'marginFree', 0)),
                margin_level=float(getattr(account, 'marginLevel', 0)),
                currency=getattr(account, 'currency', 'USD'),
                server=self.server,
                leverage=int(getattr(account, 'leverage', 0))
            )
            self._auth_response_received = True
            self.logger.info(f"Received account info: balance={self._account_info_cache.balance}, equity={self._account_info_cache.equity}")
            
            if self._auth_event:
                self._auth_event.set()
                
        except Exception as e:
            self.logger.error(f"Error handling account auth response: {e}")
    
    def _handle_position_report(self, response):
        """Handle position-related messages and update position cache."""
        try:
            # ProtoOAPosition is the expected type for position updates
            # response can be a single position or a list
            from core.broker_adapter import Position
            positions = []
            if hasattr(response, 'position'):
                # Single position
                positions = [response.position]
            elif hasattr(response, 'positions'):
                # List of positions
                positions = response.positions
            else:
                positions = [response]

            for pos in positions:
                try:
                    p = Position(
                        ticket=pos.positionId,
                        symbol=pos.symbolName,
                        type=0 if pos.tradeSide == 1 else 1,  # 1=BUY, 2=SELL
                        volume=pos.volume,
                        price_open=pos.openPrice,
                        price_current=pos.currentPrice,
                        profit=pos.profit,
                        swap=getattr(pos, 'swap', 0),
                        sl=getattr(pos, 'stopLoss', 0),
                        tp=getattr(pos, 'takeProfit', 0),
                        time=int(getattr(pos, 'openTimestamp', 0) / 1000),
                        magic=getattr(pos, 'magic', 0),
                        comment=getattr(pos, 'comment', '')
                    )
                    self._position_cache[p.ticket] = p
                except Exception as e:
                    self.logger.error(f"Error parsing position: {e}")
            self.logger.debug(f"Updated position cache: {list(self._position_cache.keys())}")
        except Exception as e:
            self.logger.error(f"Error handling position report: {e}")
    
    def _handle_market_data(self, response):
        """Handle market data messages (spot and depth)."""
        try:
            from ctrader_open_api.messages.OpenApiMessages_pb2 import ProtoOASpotEvent, ProtoOADepthEvent

            if isinstance(response, ProtoOASpotEvent):
                # Handle spot event (tick data for footprint and last price)
                symbol_id = response.symbolId
                bid_price = response.bid
                ask_price = response.ask
                timestamp = response.timestamp

                self.logger.debug(f"Received spot event for symbol {symbol_id}: Bid={bid_price}, Ask={ask_price}")

                # Update last spot price for tick direction calculation
                if symbol_id not in self._last_spot_prices:
                    self._last_spot_prices[symbol_id] = (bid_price + ask_price) / 2

                current_mid_price = (bid_price + ask_price) / 2
                last_mid_price = self._last_spot_prices[symbol_id]

                # Determine if trade hit bid (sell) or ask (buy)
                # When price moves up, it's a buy (hitting the ask)
                # When price moves down, it's a sell (hitting the bid)
                is_buy = current_mid_price > last_mid_price
                is_sell = current_mid_price < last_mid_price
                
                # Use simple tick counting (1 per tick)
                # In future, can be enhanced with cTrader trend bar volume
                tick_volume = 1

                # Aggregate for footprint with PRICE LEVEL granularity
                current_minute = datetime.fromtimestamp(timestamp / 1000).replace(second=0, microsecond=0)
                minute_key = int(current_minute.timestamp())
                
                if symbol_id not in self._footprint_data:
                    self._footprint_data[symbol_id] = {}
                
                if minute_key not in self._footprint_data[symbol_id]:
                    self._footprint_data[symbol_id][minute_key] = {
                        "time": minute_key,
                        "open": current_mid_price,
                        "high": current_mid_price,
                        "low": current_mid_price,
                        "close": current_mid_price,
                        "buy_volume": 0,
                        "sell_volume": 0,
                        "price_levels": {}  # Key: price, Value: {bid_vol, ask_vol}
                    }
                
                minute_data = self._footprint_data[symbol_id][minute_key]
                
                # Update OHLC
                minute_data["high"] = max(minute_data["high"], current_mid_price)
                minute_data["low"] = min(minute_data["low"], current_mid_price)
                minute_data["close"] = current_mid_price
                
                # Round price to tick size (e.g., 0.01 for most forex, 0.25 for gold)
                # For now, use 2 decimal places as default
                price_key = round(current_mid_price, 2)
                
                if price_key not in minute_data["price_levels"]:
                    minute_data["price_levels"][price_key] = {"bid_vol": 0, "ask_vol": 0}
                
                # Aggregate volume at this price level
                if is_buy:
                    minute_data["price_levels"][price_key]["ask_vol"] += tick_volume
                    minute_data["buy_volume"] += tick_volume
                elif is_sell:
                    minute_data["price_levels"][price_key]["bid_vol"] += tick_volume
                    minute_data["sell_volume"] += tick_volume

                self._last_spot_prices[symbol_id] = current_mid_price
                self.logger.debug(f"Footprint tick for {symbol_id} at {price_key}: buy={is_buy}, sell={is_sell}")

            elif isinstance(response, ProtoOADepthEvent):
                # Handle depth event (DOM data)
                symbol_id = response.symbolId
                self.logger.debug(f"Received depth event for symbol {symbol_id}")

                # Update DOM data
                self._dom_data[symbol_id] = {
                    "bids": [{'price': entry.price, 'volume': entry.volume} for entry in response.bid],
                    "asks": [{'price': entry.price, 'volume': entry.volume} for entry in response.ask]
                }
                self.logger.debug(f"DOM data for {symbol_id}: {self._dom_data[symbol_id]}")

        except Exception as e:
            self.logger.error(f"Error handling market data: {e}")
    
    def disconnect(self) -> bool:
        """Disconnect from cTrader."""
        try:
            if self._client:
                if hasattr(CTraderAdapter, '_active_clients') and self._client in CTraderAdapter._active_clients:
                    CTraderAdapter._active_clients.remove(self._client)
                
                if hasattr(self._client, 'stopService'):
                    self._client.stopService()
                elif hasattr(self._client, 'disconnect'):
                    self._client.disconnect()
            
            self._connected = False
            self._auth_response_received = False
            self._auth_event.clear()
            self.logger.info("Disconnected from cTrader")
            return True
            
        except Exception as e:
            self.logger.error(f"Error disconnecting from cTrader: {e}")
            return False
    
    def is_connected(self) -> bool:
        """Check if connected to cTrader."""
        return self._connected
    
    def get_account_info(self) -> Optional[AccountInfo]:
        """Get account information from cTrader."""
        if not self._connected:
            return None
        
        # Return cached account info if available
        if self._account_info_cache:
            return self._account_info_cache
        
        # Try to refresh token if expired
        if self._token_expires_at and datetime.now() >= self._token_expires_at:
            if not self._refresh_access_token():
                self.logger.warning("Token expired and refresh failed")
                return None
        
        self.logger.info("Account info not yet available - waiting for authentication response")
        return None
    
    def get_symbol_info(self, symbol: str) -> Optional[SymbolInfo]:
        """Get symbol information from cTrader (live request if not cached)."""
        if not self._connected:
            return None

        # Return cached symbol info if available
        if symbol in self._symbols_cache:
            return self._symbols_cache[symbol]

        symbol_id = self.symbol_to_id(symbol)
        if symbol_id is None:
            self.logger.warning(f"Unknown symbol: {symbol}")
            return None

        try:
            from ctrader_open_api.messages.OpenApiMessages_pb2 import ProtoOAGetSymbolByIdReq
            request = ProtoOAGetSymbolByIdReq()
            request.ctidTraderAccountId = int(self.account_id)
            request.symbolId = symbol_id

            # We'll use a threading.Event to wait for the response
            response_event = threading.Event()
            result_holder = {}

            def handle_symbol_info(client, message):
                try:
                    from ctrader_open_api import Protobuf
                    from ctrader_open_api.messages.OpenApiMessages_pb2 import ProtoOASymbolByIdRes
                    parsed = Protobuf.parse(message)
                    if hasattr(parsed, 'payloadType'):
                        response = Protobuf.extract(parsed)
                        if isinstance(response, ProtoOASymbolByIdRes) and response.symbol.symbolId == symbol_id:
                            s = response.symbol
                            info = SymbolInfo(
                                name=s.symbolName,
                                point=10 ** -s.digits,
                                digits=s.digits,
                                volume_min=s.minVolume,
                                volume_max=s.maxVolume,
                                volume_step=s.stepVolume,
                                trade_stops_level=getattr(s, 'tradeStopsLevel', 0),
                                spread=getattr(s, 'spread', 0),
                                contract_size=getattr(s, 'contractSize', 100000)
                            )
                            result_holder['info'] = info
                            self._symbols_cache[symbol] = info
                            response_event.set()
                except Exception as e:
                    self.logger.error(f"Error parsing symbol info: {e}")

            # Temporarily override message handler
            orig_handler = None
            if hasattr(self._client, 'setMessageReceivedCallback'):
                orig_handler = getattr(self._client, '_messageReceivedCallback', None)
                self._client.setMessageReceivedCallback(handle_symbol_info)

            if self._client and hasattr(self._client, 'send'):
                self._client.send(request)
                self.logger.info(f"Symbol info request sent for {symbol} (ID: {symbol_id})")
                # Wait for up to 3 seconds for response
                response_event.wait(timeout=3.0)

            # Restore original handler
            if orig_handler:
                self._client.setMessageReceivedCallback(orig_handler)

            return result_holder.get('info')
        except Exception as e:
            self.logger.error(f"Failed to fetch symbol info for {symbol}: {e}")
            return None
    
    def get_tick(self, symbol: str) -> Optional[Tick]:
        """Get current tick from cTrader (live request if not cached)."""
        if not self._connected:
            return None

        symbol_id = self.symbol_to_id(symbol)
        if symbol_id is None:
            self.logger.warning(f"Unknown symbol: {symbol}")
            return None

        # We'll use a threading.Event to wait for the response
        response_event = threading.Event()
        result_holder = {}

        def handle_spot(client, message):
            try:
                from ctrader_open_api import Protobuf
                from ctrader_open_api.messages.OpenApiMessages_pb2 import ProtoOASpotEvent
                parsed = Protobuf.parse(message)
                if hasattr(parsed, 'payloadType'):
                    response = Protobuf.extract(parsed)
                    if isinstance(response, ProtoOASpotEvent) and response.symbolId == symbol_id:
                        tick = Tick(
                            symbol=symbol,
                            time=int(response.timestamp / 1000),
                            bid=response.bid,
                            ask=response.ask,
                            last=(response.bid + response.ask) / 2,
                            volume=getattr(response, 'volume', 0)
                        )
                        result_holder['tick'] = tick
                        response_event.set()
            except Exception as e:
                self.logger.error(f"Error parsing spot event: {e}")

        # Temporarily override message handler
        orig_handler = None
        if hasattr(self._client, 'setMessageReceivedCallback'):
            orig_handler = getattr(self._client, '_messageReceivedCallback', None)
            self._client.setMessageReceivedCallback(handle_spot)

        try:
            from ctrader_open_api.messages.OpenApiMessages_pb2 import ProtoOASubscribeSpotsReq
            request = ProtoOASubscribeSpotsReq()
            request.ctidTraderAccountId = int(self.account_id)
            request.symbolId.append(symbol_id)
            if self._client and hasattr(self._client, 'send'):
                self._client.send(request)
                self.logger.info(f"Spot subscription request sent for tick: {symbol} (ID: {symbol_id})")
                response_event.wait(timeout=2.0)
        except Exception as e:
            self.logger.error(f"Failed to request tick for {symbol}: {e}")

        # Restore original handler
        if orig_handler:
            self._client.setMessageReceivedCallback(orig_handler)

        return result_holder.get('tick')
    
    def get_rates(self, symbol: str, timeframe: int, count: int, start_pos: int = 0) -> Optional[List[Candle]]:
        """Get historical candles from cTrader (live request)."""
        if not self._connected:
            return None

        symbol_id = self.symbol_to_id(symbol)
        if symbol_id is None:
            self.logger.warning(f"Unknown symbol: {symbol}")
            return None

        # Calculate time range for requested candles
        now = int(time.time())
        tf_sec = timeframe * 60  # timeframe in minutes
        to_ts = now - (start_pos * tf_sec)
        from_ts = to_ts - (count * tf_sec)

        response_event = threading.Event()
        result_holder = {}

        def handle_candles(client, message):
            try:
                from ctrader_open_api import Protobuf
                from ctrader_open_api.messages.OpenApiMessages_pb2 import ProtoOAGetTrendbarsRes
                parsed = Protobuf.parse(message)
                if hasattr(parsed, 'payloadType'):
                    response = Protobuf.extract(parsed)
                    if isinstance(response, ProtoOAGetTrendbarsRes) and response.symbolId == symbol_id:
                        candles = []
                        for bar in response.trendbar:
                            candles.append(Candle(
                                time=int(bar.timestamp / 1000),
                                open=bar.open,
                                high=bar.high,
                                low=bar.low,
                                close=bar.close,
                                volume=bar.volume,
                                spread=getattr(bar, 'spread', 0)
                            ))
                        result_holder['candles'] = candles
                        response_event.set()
            except Exception as e:
                self.logger.error(f"Error parsing trendbars: {e}")

        # Temporarily override message handler
        orig_handler = None
        if hasattr(self._client, 'setMessageReceivedCallback'):
            orig_handler = getattr(self._client, '_messageReceivedCallback', None)
            self._client.setMessageReceivedCallback(handle_candles)

        try:
            from ctrader_open_api.messages.OpenApiMessages_pb2 import ProtoOAGetTrendbarsReq
            request = ProtoOAGetTrendbarsReq()
            request.ctidTraderAccountId = int(self.account_id)
            request.symbolId = symbol_id
            request.period = timeframe
            request.fromTimestamp = from_ts * 1000
            request.toTimestamp = to_ts * 1000
            if self._client and hasattr(self._client, 'send'):
                self._client.send(request)
                self.logger.info(f"Trendbars request sent for {symbol} (ID: {symbol_id})")
                response_event.wait(timeout=3.0)
        except Exception as e:
            self.logger.error(f"Failed to request trendbars for {symbol}: {e}")

        # Restore original handler
        if orig_handler:
            self._client.setMessageReceivedCallback(orig_handler)

        return result_holder.get('candles')
    
    def get_positions(self, symbol: Optional[str] = None, ticket: Optional[int] = None) -> List[Position]:
        """Get open positions from cTrader."""
        if not self._connected:
            return []
        
        positions = list(self._position_cache.values())
        
        if symbol:
            positions = [p for p in positions if p.symbol == symbol]
        
        if ticket:
            positions = [p for p in positions if p.ticket == ticket]
        
        return positions
    
    def get_position_by_ticket(self, ticket: int) -> Optional[Position]:
        """Get position by ticket."""
        return self._position_cache.get(ticket)
    
    def place_order(
        self,
        symbol: str,
        direction: OrderDirection,
        volume: float,
        sl: Optional[float] = None,
        tp: Optional[float] = None,
        magic: Optional[int] = None,
        comment: str = ""
    ) -> OrderResult:
        """Place order via cTrader and wait for broker confirmation."""
        if not self._connected:
            return OrderResult(success=False, error="Not connected to broker")

        symbol_id = self.symbol_to_id(symbol)
        if symbol_id is None:
            return OrderResult(success=False, error=f"Unknown symbol: {symbol}")

        response_event = threading.Event()
        result_holder = {}

        def handle_order_response(client, message):
            try:
                from ctrader_open_api import Protobuf
                from ctrader_open_api.messages.OpenApiMessages_pb2 import ProtoOANewOrderRes, ProtoOAErrorRes
                parsed = Protobuf.parse(message)
                if hasattr(parsed, 'payloadType'):
                    response = Protobuf.extract(parsed)
                    if isinstance(response, ProtoOANewOrderRes) and response.symbolId == symbol_id:
                        result_holder['ticket'] = response.orderId
                        response_event.set()
                    elif isinstance(response, ProtoOAErrorRes):
                        result_holder['error'] = response.description
                        response_event.set()
            except Exception as e:
                self.logger.error(f"Error parsing order response: {e}")

        # Temporarily override message handler
        orig_handler = None
        if hasattr(self._client, 'setMessageReceivedCallback'):
            orig_handler = getattr(self._client, '_messageReceivedCallback', None)
            self._client.setMessageReceivedCallback(handle_order_response)

        try:
            from ctrader_open_api.messages.OpenApiMessages_pb2 import ProtoOANewOrderReq
            request = ProtoOANewOrderReq()
            request.ctidTraderAccountId = int(self.account_id)
            request.symbolId = symbol_id
            request.volume = volume
            request.orderType = 1  # Market order
            request.tradeSide = 1 if direction == OrderDirection.BUY else 2
            if sl:
                request.stopLoss = sl
            if tp:
                request.takeProfit = tp
            if comment:
                request.comment = comment
            if self._client and hasattr(self._client, 'send'):
                self._client.send(request)
                self.logger.info(f"Order sent: {direction.value} {volume} {symbol}")
                response_event.wait(timeout=5.0)
        except Exception as e:
            self.logger.error(f"Failed to place order: {e}")
            if orig_handler:
                self._client.setMessageReceivedCallback(orig_handler)
            return OrderResult(success=False, error=str(e))

        # Restore original handler
        if orig_handler:
            self._client.setMessageReceivedCallback(orig_handler)

        if 'ticket' in result_holder:
            return OrderResult(success=True, ticket=result_holder['ticket'])
        elif 'error' in result_holder:
            return OrderResult(success=False, error=result_holder['error'])
        else:
            return OrderResult(success=False, error="No response from broker")
    
    def modify_position(
        self,
        ticket: int,
        sl: Optional[float] = None,
        tp: Optional[float] = None
    ) -> bool:
        """Modify position SL/TP via cTrader and wait for broker confirmation."""
        if not self._connected:
            return False

        response_event = threading.Event()
        result_holder = {}

        def handle_modify_response(client, message):
            try:
                from ctrader_open_api import Protobuf
                from ctrader_open_api.messages.OpenApiMessages_pb2 import ProtoOAAmendPositionSLTPRes, ProtoOAErrorRes
                parsed = Protobuf.parse(message)
                if hasattr(parsed, 'payloadType'):
                    response = Protobuf.extract(parsed)
                    if isinstance(response, ProtoOAAmendPositionSLTPRes) and response.positionId == ticket:
                        result_holder['success'] = True
                        response_event.set()
                    elif isinstance(response, ProtoOAErrorRes):
                        result_holder['error'] = response.description
                        response_event.set()
            except Exception as e:
                self.logger.error(f"Error parsing modify response: {e}")

        # Temporarily override message handler
        orig_handler = None
        if hasattr(self._client, 'setMessageReceivedCallback'):
            orig_handler = getattr(self._client, '_messageReceivedCallback', None)
            self._client.setMessageReceivedCallback(handle_modify_response)

        try:
            from ctrader_open_api.messages.OpenApiMessages_pb2 import ProtoOAAmendPositionSLTPReq
            request = ProtoOAAmendPositionSLTPReq()
            request.ctidTraderAccountId = int(self.account_id)
            request.positionId = ticket
            if sl is not None:
                request.stopLoss = sl
            if tp is not None:
                request.takeProfit = tp
            if self._client and hasattr(self._client, 'send'):
                self._client.send(request)
                self.logger.info(f"Position modification sent: ticket {ticket}, SL: {sl}, TP: {tp}")
                response_event.wait(timeout=5.0)
        except Exception as e:
            self.logger.error(f"Failed to modify position {ticket}: {e}")
            if orig_handler:
                self._client.setMessageReceivedCallback(orig_handler)
            return False

        # Restore original handler
        if orig_handler:
            self._client.setMessageReceivedCallback(orig_handler)

        if 'success' in result_holder:
            return True
        elif 'error' in result_holder:
            self.logger.error(f"Failed to modify position {ticket}: {result_holder['error']}")
            return False
        else:
            self.logger.error(f"No response from broker for modify_position {ticket}")
            return False
    
    def close_position(self, ticket: int, volume: Optional[float] = None) -> bool:
        """Close position via cTrader."""
        if not self._connected:
            return False
        
        try:
            from ctrader_open_api.messages.OpenApiMessages_pb2 import ProtoOAClosePositionReq
            
            request = ProtoOAClosePositionReq()
            request.ctidTraderAccountId = int(self.account_id)
            request.orderId = ticket
            
            if volume:
                request.volume = volume
            
            if self._client and hasattr(self._client, 'send'):
                self._client.send(request)
                self.logger.info(f"Position close request sent: ticket {ticket}")
                return True
            else:
                return False
                
        except Exception as e:
            self.logger.error(f"Failed to close position {ticket}: {e}")
            return False
    
    def close_all_positions(self, symbol: Optional[str] = None) -> int:
        """Close all positions via cTrader."""
        positions = self.get_positions(symbol=symbol)
        closed = 0
        for pos in positions:
            if self.close_position(pos.ticket):
                closed += 1
        return closed
    
    def calculate_profit(
        self,
        symbol: str,
        direction: OrderDirection,
        volume: float,
        entry_price: float,
        exit_price: float
    ) -> float:
        """Calculate profit/loss."""
        try:
            # TODO: Implement profit calculation using symbol info
            # For now, return simple calculation
            price_diff = exit_price - entry_price
            if direction == OrderDirection.SELL:
                price_diff = -price_diff
            return price_diff * volume * 100000  # Assuming 100k contract size for forex
        except Exception as e:
            self.logger.error(f"Failed to calculate profit: {e}")
            return 0.0
    
    def calculate_margin(
        self,
        symbol: str,
        direction: OrderDirection,
        volume: float,
        price: float
    ) -> float:
        """Calculate margin required."""
        try:
            # TODO: Implement margin calculation using symbol info
            # For now, return simple calculation
            return price * volume * 100000 * 0.01  # 1% margin requirement
        except Exception as e:
            self.logger.error(f"Failed to calculate margin: {e}")
            return 0.0
    
    def get_timeframe_constant(self, timeframe_str: str) -> int:
        """Convert timeframe string to cTrader constant."""
        timeframe_map = {
            "M1": 1,
            "M5": 5,
            "M15": 15,
            "M30": 30,
            "H1": 60,
            "H4": 240,
            "D1": 1440,
            "W1": 10080,
            "MN1": 43200,
        }
        return timeframe_map.get(timeframe_str.upper(), 60)
    
    def get_oauth_url(self) -> str:
        """
        Get OAuth authorization URL for user to authorize the application.
        
        Returns:
            URL for OAuth authorization
        """
        redirect_uri = "https://your-app.com/callback"  # Update with your redirect URI
        scope = "trading"  # or "accounts" for read-only
        
        params = {
            'response_type': 'code',
            'client_id': self._client_id,
            'redirect_uri': redirect_uri,
            'scope': scope,
            'state': self.account_id  # Include account ID as state
        }
        
        from urllib.parse import urlencode
        query_string = urlencode(params)
        return f"https://openapi.ctrader.com/apps/authorize?{query_string}"

    def symbol_to_id(self, symbol: str) -> Optional[int]:
        """Convert symbol name to cTrader symbol ID."""
        return self.SYMBOL_ID_MAP.get(symbol.upper())
    
    def _get_symbol_name_from_id(self, symbol_id: int) -> Optional[str]:
        """Convert cTrader symbol ID back to symbol name (reverse lookup)."""
        for name, sid in self.SYMBOL_ID_MAP.items():
            if sid == symbol_id:
                return name
        return None
    
    def get_dom_data(self, symbol: str) -> Optional[Dict[str, Any]]:
        """Get current DOM data for a symbol (accepts symbol name like 'XAUUSD')."""
        symbol_id = self.symbol_to_id(symbol)
        if symbol_id is None:
            self.logger.warning(f"Unknown symbol: {symbol}")
            return None
        return self._dom_data.get(symbol_id)

    def get_footprint_data(self, symbol: str) -> Optional[Dict[str, Any]]:
        """Get current Footprint data for a symbol with proper formatting (accepts symbol name like 'XAUUSD')."""
        symbol_id = self.symbol_to_id(symbol)
        if symbol_id is None:
            self.logger.warning(f"Unknown symbol: {symbol}")
            return None
        
        # Auto-subscribe to this symbol if not already subscribed
        if symbol_id not in self._subscribed_symbols:
            self.logger.info(f"Auto-subscribing to symbol {symbol} (ID: {symbol_id}) for footprint data")
            self._subscribe_to_spots(symbol_id)
        
        if symbol_id not in self._footprint_data:
            # Return empty structure while waiting for data
            self.logger.debug(f"No footprint data yet for {symbol} (ID: {symbol_id}), waiting for ticks...")
            return {
                "current_minute": {"buy_volume": 0, "sell_volume": 0, "price_levels": {}},
                "historical_minutes": []
            }
        
        # Convert the footprint data to the format expected by frontend
        footprint_dict = self._footprint_data[symbol_id]
        
        # Sort by time and get last 60 minutes
        sorted_minutes = sorted(footprint_dict.items(), key=lambda x: x[0])[-60:]
        
        if not sorted_minutes:
            return {
                "current_minute": {"buy_volume": 0, "sell_volume": 0, "price_levels": {}},
                "historical_minutes": []
            }
        
        # Format historical minutes
        historical = []
        for minute_key, minute_data in sorted_minutes[:-1]:  # All except last
            historical.append({
                "time": minute_key,
                "open": minute_data["open"],
                "high": minute_data["high"],
                "low": minute_data["low"],
                "close": minute_data["close"],
                "buy_volume": minute_data["buy_volume"],
                "sell_volume": minute_data["sell_volume"],
                "price_levels": minute_data["price_levels"]
            })
        
        # Current minute is the last one
        current_key, current_data = sorted_minutes[-1]
        current_minute = {
            "time": current_key,
            "open": current_data["open"],
            "high": current_data["high"],
            "low": current_data["low"],
            "close": current_data["close"],
            "buy_volume": current_data["buy_volume"],
            "sell_volume": current_data["sell_volume"],
            "price_levels": current_data["price_levels"]
        }
        
        return {
            "current_minute": current_minute,
            "historical_minutes": historical
        }
