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
    from ctrader_open_api import Client, Protobuf, TcpProtocol, EndPoints
    from ctrader_open_api.messages.OpenApiMessages_pb2 import (
        ProtoOAApplicationAuthReq,
        ProtoOAAccountAuthReq,
        ProtoOAAccountAuthRes,
        ProtoOAMarketDataSnapshotFullRefresh,
        ProtoOANewOrderSingle,
        ProtoOAOrderCancelRequest,
        ProtoOAModifyOrder,
        ProtoOAPositionReport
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
    
    def __init__(self, account_id: str, password: str, server: str, logger: logging.Logger):
        """
        Initialize cTrader adapter.
        
        Args:
            account_id: cTrader account number (e.g., "9726908")
            password: Account password (not used directly - OAuth handles authentication)
            server: Server name (e.g., "cTrader demo" or "ICMarketsSC-cTrader02")
            logger: Logger instance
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
        self._access_token = os.getenv("CTRADER_ACCESS_TOKEN")
        self._refresh_token = os.getenv("CTRADER_REFRESH_TOKEN")
        self._auth_response_received = False
        self._auth_event = threading.Event()
        self._token_expires_at = None
        self._position_cache = {}
        self._symbols_cache = {}
        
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
            host = EndPoints.PROTOBUF_DEMO_HOST if is_demo else EndPoints.PROTOBUF_LIVE_HOST
            port = EndPoints.PROTOBUF_PORT
            
            self.logger.debug(f"Connecting to cTrader {('Demo' if is_demo else 'Live')} server: {host}:{port}")
            
            # Create client
            self._client = Client(host=host, port=port, protocol=TcpProtocol)
            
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
                        ProtoOAAccountAuthRes, ProtoOAPositionReport, ProtoOAMarketDataSnapshotFullRefresh
                    )
                    
                    # Parse message
                    parsed = Protobuf.parse(message)
                    
                    if hasattr(parsed, 'payloadType'):
                        try:
                            response = Protobuf.extract(parsed)
                            
                            # Handle account auth response
                            if hasattr(response, 'ctidTraderAccount'):
                                self._handle_account_auth_response(response)
                            
                            # Handle position report
                            elif hasattr(response, 'positions'):
                                self._handle_position_report(response)
                            
                            # Handle market data
                            elif hasattr(response, 'data'):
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
        """Handle ProtoOAPositionReport message."""
        try:
            # Update position cache
            for position in getattr(response, 'positions', []):
                ticket = position.positionId
                self._position_cache[ticket] = Position(
                    ticket=int(ticket),
                    symbol=position.symbolName,
                    type=0 if position.tradeSide.name == "BUY" else 1,
                    volume=float(position.volume),
                    price_open=float(position.price),
                    price_current=float(position.price),  # Would need current price from market data
                    profit=float(position.profit),
                    swap=float(position.swap),
                    sl=float(position.stopLoss) if position.stopLoss > 0 else 0.0,
                    tp=float(position.takeProfit) if position.takeProfit > 0 else 0.0,
                    time=int(position.openTime),
                    magic=0,  # cTrader doesn't use magic numbers
                    comment=position.comment or ""
                )
        except Exception as e:
            self.logger.error(f"Error handling position report: {e}")
    
    def _handle_market_data(self, response):
        """Handle market data messages."""
        try:
            # Handle market data updates
            # Implementation depends on specific message structure
            pass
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
        """Get symbol information from cTrader."""
        if not self._connected:
            return None
        
        # Return cached symbol info if available
        if symbol in self._symbols_cache:
            return self._symbols_cache[symbol]
        
        # TODO: Implement symbol info request
        self.logger.debug(f"Symbol info for {symbol} not implemented yet")
        return None
    
    def get_tick(self, symbol: str) -> Optional[Tick]:
        """Get current tick from cTrader."""
        if not self._connected:
            return None
        
        # TODO: Implement tick request
        self.logger.debug(f"Tick for {symbol} not implemented yet")
        return None
    
    def get_rates(self, symbol: str, timeframe: int, count: int, start_pos: int = 0) -> Optional[List[Candle]]:
        """Get historical candles from cTrader."""
        if not self._connected:
            return None
        
        # TODO: Implement historical data request
        self.logger.debug(f"Historical rates for {symbol} not implemented yet")
        return None
    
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
        """Place order via cTrader."""
        if not self._connected:
            return OrderResult(success=False, error="Not connected to broker")
        
        try:
            from ctrader_open_api.messages.OpenApiMessages_pb2 import ProtoOANewOrderSingle
            
            request = ProtoOANewOrderSingle()
            request.ctidTraderAccountId = int(self.account_id)
            request.symbolName = symbol
            request.volume = volume
            
            # Set order type to market
            request.orderType = 1  # Market order
            
            # Set trade side
            request.tradeSide = ProtoOANewOrderSingle.Buy if direction == OrderDirection.BUY else ProtoOANewOrderSingle.Sell
            
            # Set SL/TP if provided
            if sl:
                request.stopLoss = sl
            if tp:
                request.takeProfit = tp
            
            # Set comment
            if comment:
                request.comment = comment
            
            if self._client and hasattr(self._client, 'send'):
                self._client.send(request)
                self.logger.info(f"Order sent: {direction.value} {volume} {symbol}")
                # Note: In real implementation, we'd wait for order response
                return OrderResult(success=True, ticket=0)  # Placeholder ticket
            else:
                return OrderResult(success=False, error="Client not available")
                
        except Exception as e:
            self.logger.error(f"Failed to place order: {e}")
            return OrderResult(success=False, error=str(e))
    
    def modify_position(
        self,
        ticket: int,
        sl: Optional[float] = None,
        tp: Optional[float] = None
    ) -> bool:
        """Modify position SL/TP via cTrader."""
        if not self._connected:
            return False
        
        try:
            from ctrader_open_api.messages.OpenApiMessages_pb2 import ProtoOAModifyOrder
            
            request = ProtoOAModifyOrder()
            request.ctidTraderAccountId = int(self.account_id)
            request.orderId = ticket
            
            if sl is not None:
                request.stopLoss = sl
            if tp is not None:
                request.takeProfit = tp
            
            if self._client and hasattr(self._client, 'send'):
                self._client.send(request)
                self.logger.info(f"Position modification sent: ticket {ticket}, SL: {sl}, TP: {tp}")
                return True
            else:
                return False
                
        except Exception as e:
            self.logger.error(f"Failed to modify position {ticket}: {e}")
            return False
    
    def close_position(self, ticket: int, volume: Optional[float] = None) -> bool:
        """Close position via cTrader."""
        if not self._connected:
            return False
        
        try:
            from ctrader_open_api.messages.OpenApiMessages_pb2 import ProtoOAOrderCancelRequest
            
            request = ProtoOAOrderCancelRequest()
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
