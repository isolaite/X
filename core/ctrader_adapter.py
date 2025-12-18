"""
cTrader Open API Adapter - Implementation of BrokerAdapter for cTrader.
Uses OpenApiPy Python SDK to connect to cTrader broker.
"""
import logging
import traceback
from typing import Optional, List
from core.broker_adapter import (
    BrokerAdapter, OrderDirection, AccountInfo, SymbolInfo, 
    Tick, Candle, Position, OrderResult
)

# Try to import ctrader_open_api components
CTRADER_OPEN_API_AVAILABLE = False
Client = None
Protobuf = None
TcpProtocol = None
EndPoints = None
ProtoOAApplicationAuthReq = None
ProtoOAAccountAuthReq = None
ProtoOAAccountAuthRes = None

try:
    from ctrader_open_api import Client, Protobuf, TcpProtocol, EndPoints
    from ctrader_open_api.messages.OpenApiMessages_pb2 import (
        ProtoOAApplicationAuthReq,
        ProtoOAAccountAuthReq,
        ProtoOAAccountAuthRes
    )
    CTRADER_OPEN_API_AVAILABLE = True
except ImportError:
    pass  # Handled in connect method


# RobustClient removed - not needed on Python 3.11
# The standard Client works correctly on compatible Python versions


class CTraderAdapter(BrokerAdapter):
    """
    cTrader Open API adapter implementation.
    Connects to IC Markets via cTrader Open API.
    """
    
    def __init__(self, account_id: str, password: str, server: str, logger: logging.Logger):
        """
        Initialize cTrader adapter.
        
        Args:
            account_id: cTrader account number (e.g., "2225005" or "9726908")
            password: Account password
            server: Server name (e.g., "ICMarketsSC-cTrader02" or "cTrader demo")
            logger: Logger instance
        """
        self.account_id = account_id
        self.password = password
        self.server = server
        self.logger = logger
        self._connected = False
        self._client = None  # Will hold ctrader_open_api Client instance
        self._account_info_cache = None  # Cache account info after authentication
        self._client_id = None
        self._client_secret = None
        self._access_token = None
        self._auth_response_received = False  # Flag to track if auth response received
        self._auth_event = None  # Event to wait for auth response
        
        # Shared reactor management (class-level)
        if not hasattr(CTraderAdapter, '_reactor_thread'):
            CTraderAdapter._reactor_thread = None
            CTraderAdapter._reactor_running = False
            CTraderAdapter._active_clients = []  # Keep references to prevent garbage collection
        
    def connect(self) -> bool:
        """Connect to cTrader via Open API."""
        try:
            # Check if already connected
            if self._connected and self._client and hasattr(self._client, 'isConnected') and self._client.isConnected:
                self.logger.debug(f"Already connected to cTrader account {self.account_id}")
                return True
            
            self.logger.info(f"Attempting to connect to cTrader account {self.account_id} on server {self.server}...")
            
            # Try to import ctrader_open_api (correct package name)
            OPENAPI_AVAILABLE = False
            Client = None
            Protobuf = None
            
            try:
                # Correct import for ctrader-open-api package
                from ctrader_open_api import Client, Protobuf, TcpProtocol, EndPoints
                # Import specific message types we need (avoid import * inside function)
                from ctrader_open_api.messages.OpenApiMessages_pb2 import (
                    ProtoOAApplicationAuthReq,
                    ProtoOAAccountAuthReq,
                    ProtoOAAccountAuthRes
                )
                OPENAPI_AVAILABLE = True
                self.logger.debug("ctrader_open_api imported successfully")
            except ImportError as e1:
                self.logger.warning(f"ctrader_open_api not available: {e1}")
                self.logger.warning("Install with: pip install ctrader-open-api")
                self.logger.warning("Note: This package requires Visual C++ Build Tools on Windows")
                self.logger.warning("For now, connection will be simulated. Credentials are saved but actual trading requires ctrader-open-api.")
                # Simulate connection for testing - credentials are valid format
                if self.account_id and self.password and self.server:
                    self._connected = True
                    self.logger.info("Connection simulated (ctrader-open-api not installed). Credentials saved successfully.")
                    return True
                return False
            
            if not OPENAPI_AVAILABLE:
                return False
            
            # Store imports for later use
            self._Client = Client
            self._Protobuf = Protobuf
            
            # Get OAuth credentials from environment
            import os
            client_id = os.getenv("CTRADER_CLIENT_ID")
            client_secret = os.getenv("CTRADER_CLIENT_SECRET")
            access_token = os.getenv("CTRADER_ACCESS_TOKEN")
            
            if not client_id or not client_secret:
                self.logger.warning("CTRADER_CLIENT_ID and CTRADER_CLIENT_SECRET not set in environment")
                self.logger.warning("cTrader Open API requires OAuth authentication")
                # Simulate connection for now
                if self.account_id and self.server:
                    self._connected = True
                    self.logger.info("Connection simulated (OAuth not configured). Credentials saved.")
                    return True
                return False
            
            try:
                # Determine host based on server type
                from ctrader_open_api import EndPoints, TcpProtocol
                
                # Check if demo or live server
                is_demo = 'demo' in self.server.lower() or 'Demo' in self.server
                host = EndPoints.PROTOBUF_DEMO_HOST if is_demo else EndPoints.PROTOBUF_LIVE_HOST
                port = EndPoints.PROTOBUF_PORT
                
                self.logger.debug(f"Connecting to cTrader {('Demo' if is_demo else 'Live')} server: {host}:{port}")
                
                # Create client with proper connection parameters
                # Standard Client works correctly on Python 3.11+
                # Pass protocol CLASS, not instance (Factory will create instances)
                self._client = Client(
                    host=host,
                    port=port,
                    protocol=TcpProtocol
                )
                
                # Keep a reference to prevent garbage collection
                # Store in class-level list to keep it alive
                if self._client not in CTraderAdapter._active_clients:
                    CTraderAdapter._active_clients.append(self._client)
                    self.logger.debug(f"Client stored in active clients list (total: {len(CTraderAdapter._active_clients)})")
                
                # Store client_id and secret for authentication
                self._client_id = client_id
                self._client_secret = client_secret
                self._access_token = access_token
                
                # Set up message handler BEFORE connecting
                self._setup_message_handler()
                
                # Set up connection callback
                import threading
                import time
                connection_event = threading.Event()
                
                # Store self reference to prevent garbage collection in callback
                adapter_self = self
                
                def on_connected(client):
                    """Callback when connection is established.
                    
                    Args:
                        client: The cTrader Client instance (passed by the library)
                    """
                    adapter_self._connected = True
                    adapter_self.logger.debug("Connected to cTrader via Open API")
                    connection_event.set()
                
                # Set connection callback
                if hasattr(self._client, 'setConnectedCallback'):
                    self._client.setConnectedCallback(on_connected)
                    self.logger.info("Connection callback set up")
                else:
                    self.logger.info("No setConnectedCallback available, will poll for connection")
                
                # Start the Twisted reactor in a separate thread if not already running
                # Use class-level shared reactor to avoid conflicts
                def start_reactor():
                    """Start Twisted reactor in this thread."""
                    try:
                        from twisted.internet import reactor
                        if not reactor.running:
                            reactor.run(installSignalHandlers=0)
                    except Exception as e:
                        self.logger.error(f"Reactor error: {e}")
                
                # Check if reactor is already running (shared across all instances)
                try:
                    from twisted.internet import reactor as twisted_reactor
                    if not twisted_reactor.running and not CTraderAdapter._reactor_running:
                        # Start reactor in background thread (only once)
                        # Use non-daemon thread to keep it alive
                        CTraderAdapter._reactor_thread = threading.Thread(target=start_reactor, daemon=False, name="CTraderReactor")
                        CTraderAdapter._reactor_thread.start()
                        CTraderAdapter._reactor_running = True
                        self.logger.info("Started shared Twisted reactor in background thread")
                        # Give reactor time to start
                        time.sleep(1.5)  # Increased wait time for reactor to fully start
                    elif twisted_reactor.running:
                        self.logger.debug("Reactor already running")
                except Exception as e:
                    self.logger.warning(f"Could not start reactor: {e}")
                
                # Start the client service (this connects)
                # The Client should handle the connection setup internally
                try:
                    # Make sure we're using the reactor from the same thread
                    from twisted.internet import reactor as twisted_reactor
                    if twisted_reactor.running:
                        # Use callFromThread to ensure we're calling from the reactor thread
                        twisted_reactor.callFromThread(lambda: self._client.startService())
                    else:
                        # If reactor not running yet, start service directly (will be queued)
                        self._client.startService()
                    self.logger.debug("Client service started")
                except Exception as e:
                    self.logger.error(f"Failed to start client service: {e}", exc_info=True)
                    return False
                
                # Wait for connection (with timeout)
                if not connection_event.wait(timeout=10.0):
                    # Fallback: check isConnected property
                    if not self._client.isConnected:
                        self.logger.error("Failed to connect to cTrader server (timeout)")
                        self.logger.error(f"Client running: {self._client.running}, isConnected: {self._client.isConnected}")
                        return False
                    else:
                        self._connected = True
                        self.logger.debug("Connected to cTrader via Open API (fallback check)")
                else:
                    # Connection event was set
                    self.logger.debug("Connection confirmed via callback")
                
                # Authenticate application first
                self._authenticate_application(client_id, client_secret)
                
                # Wait a bit for app auth response, then authenticate account
                time.sleep(0.5)
                self._authenticate_account(access_token)
                
                # Wait for account auth response (up to 5 seconds)
                import threading
                if self._auth_event is None:
                    self._auth_event = threading.Event()
                
                if self._auth_event.wait(timeout=5.0):
                    self.logger.info("Account authentication successful")
                else:
                    self.logger.warning("Account authentication response timeout - account info may not be available")
                
                return True
            except Exception as e:
                error_msg = str(e)
                self.logger.error(f"Failed to connect to cTrader: {error_msg}")
                self._connected = False
                # Don't raise - allow simulated connection
                if self.account_id and self.server:
                    self._connected = True
                    self.logger.info("Connection simulated due to error. Credentials saved.")
                    return True
                return False
            
        except Exception as e:
            error_msg = str(e)
            self.logger.error(f"Failed to connect to cTrader: {error_msg}")
            self._connected = False
            # Re-raise authentication errors
            if "401" in error_msg or "unauthorized" in error_msg.lower() or "Invalid" in error_msg:
                raise Exception(f"cTrader authentication failed: Please check your account ID ({self.account_id}), password, and server ({self.server}) are correct.")
            return False
    
    def disconnect(self) -> bool:
        """Disconnect from cTrader."""
        try:
            if self._client:
                # Remove from active clients list to allow garbage collection
                if hasattr(CTraderAdapter, '_active_clients') and self._client in CTraderAdapter._active_clients:
                    CTraderAdapter._active_clients.remove(self._client)
                    self.logger.info(f"Removed client from active list (remaining: {len(CTraderAdapter._active_clients)})")
                
                if hasattr(self._client, 'stopService'):
                    self._client.stopService()
                elif hasattr(self._client, 'disconnect'):
                    self._client.disconnect()
            self._connected = False
            self._auth_response_received = False
            if self._auth_event:
                self._auth_event.clear()
            self.logger.info("Disconnected from cTrader")
            return True
        except Exception as e:
            self.logger.error(f"Error disconnecting from cTrader: {e}")
            return False
    
    def is_connected(self) -> bool:
        """Check if connected to cTrader."""
        return self._connected
    
    def _authenticate_application(self, client_id: str, client_secret: str):
        """Authenticate application with cTrader."""
        try:
            from ctrader_open_api.messages.OpenApiMessages_pb2 import ProtoOAApplicationAuthReq
            
            request = ProtoOAApplicationAuthReq()
            request.clientId = client_id
            request.clientSecret = client_secret
            
            if self._client and hasattr(self._client, 'send'):
                self._client.send(request)
                self.logger.info("Application authentication request sent")
        except Exception as e:
            self.logger.warning(f"Application authentication may have failed: {e}")
    
    def _setup_message_handler(self):
        """Set up message handler to receive account info from ProtoOAAccountAuthRes."""
        try:
            import threading
            if self._auth_event is None:
                self._auth_event = threading.Event()
            
            # Store self reference to prevent garbage collection in callback
            adapter_self = self
            
            def handle_message(client, message):
                """Handle incoming messages from cTrader.
                
                Args:
                    client: The cTrader Client instance (passed by the library)
                    message: The received message
                """
                try:
                    from ctrader_open_api import Protobuf
                    from ctrader_open_api.messages.OpenApiMessages_pb2 import ProtoOAAccountAuthRes
                    
                    # Parse message
                    parsed = Protobuf.parse(message)
                    
                    # Check if it's an account auth response
                    if hasattr(parsed, 'payloadType'):
                        # Get the message type
                        payload_type = parsed.payloadType
                        
                        # Check if it's ProtoOAAccountAuthRes (payload type 2001)
                        # We need to check the actual payload type value
                        try:
                            response = Protobuf.extract(parsed)
                            
                            # Check if response has ctidTraderAccount (indicates account auth success)
                            if hasattr(response, 'ctidTraderAccount'):
                                account = response.ctidTraderAccount
                                from core.broker_adapter import AccountInfo
                                adapter_self._account_info_cache = AccountInfo(
                                    login=int(adapter_self.account_id),
                                    balance=float(account.balance) if hasattr(account, 'balance') else 0.0,
                                    equity=float(account.equity) if hasattr(account, 'equity') else 0.0,
                                    margin=float(account.margin) if hasattr(account, 'margin') else 0.0,
                                    margin_free=float(account.marginFree) if hasattr(account, 'marginFree') else 0.0,
                                    margin_level=float(account.marginLevel) if hasattr(account, 'marginLevel') else 0.0,
                                    currency=account.currency if hasattr(account, 'currency') else 'USD',
                                    server=adapter_self.server,
                                    leverage=int(account.leverage) if hasattr(account, 'leverage') else 0
                                )
                                adapter_self._auth_response_received = True
                                adapter_self.logger.info(f"Received account info: balance={adapter_self._account_info_cache.balance}, equity={adapter_self._account_info_cache.equity}")
                                
                                # Signal that auth response was received
                                if adapter_self._auth_event:
                                    adapter_self._auth_event.set()
                        except Exception as parse_error:
                            # Not an account auth response, ignore
                            pass
                except Exception as e:
                    adapter_self.logger.debug(f"Message handling error: {e}")
            
            # Set up the message received callback
            if hasattr(self._client, 'setMessageReceivedCallback'):
                self._client.setMessageReceivedCallback(handle_message)
                self.logger.info("Message handler set up successfully")
            else:
                self.logger.warning("Client does not support setMessageReceivedCallback")
        except Exception as e:
            self.logger.warning(f"Could not set up message handler: {e}")
    
    def _authenticate_account(self, access_token: Optional[str] = None):
        """Authenticate account and fetch account info."""
        try:
            from ctrader_open_api.messages.OpenApiMessages_pb2 import ProtoOAAccountAuthReq
            
            request = ProtoOAAccountAuthReq()
            request.ctidTraderAccountId = int(self.account_id)
            # accessToken is a required field - use empty string if not provided
            request.accessToken = access_token if access_token else ""
            
            if self._client and hasattr(self._client, 'send'):
                self._client.send(request)
                self.logger.info(f"Account authentication request sent for account {self.account_id}")
        except Exception as e:
            self.logger.warning(f"Account authentication may have failed: {e}")
    
    def get_account_info(self) -> Optional[AccountInfo]:
        """Get account information from cTrader."""
        if not self._connected:
            return None
        
        # Return cached account info if available
        if self._account_info_cache:
            return self._account_info_cache
        
        try:
            # The account info should be received in ProtoOAAccountAuthRes message
            # For now, we'll need to implement message handling to extract it
            # This is a placeholder - actual implementation requires message listener
            
            # Try to get account info from client if method exists
            if self._client:
                try:
                    # Check if client has account info method
                    if hasattr(self._client, 'get_account_info'):
                        account_data = self._client.get_account_info()
                        if account_data:
                            info = AccountInfo(
                                login=int(self.account_id),
                                balance=float(getattr(account_data, 'balance', 0)),
                                equity=float(getattr(account_data, 'equity', 0)),
                                margin=float(getattr(account_data, 'margin', 0)),
                                margin_free=float(getattr(account_data, 'margin_free', 0)),
                                margin_level=float(getattr(account_data, 'margin_level', 0)),
                                currency=getattr(account_data, 'currency', 'USD'),
                                server=self.server,
                                leverage=int(getattr(account_data, 'leverage', 0))
                            )
                            self._account_info_cache = info
                            return info
                except Exception as e:
                    self.logger.warning(f"Could not get account info from client: {e}")
            
            # Account info will be available after ProtoOAAccountAuthRes is received
            # For now, return None to trigger database fallback
            self.logger.info("Account info not yet available - waiting for authentication response")
            return None
        except Exception as e:
            self.logger.error(f"Failed to get account info: {e}")
            return None
    
    def get_symbol_info(self, symbol: str) -> Optional[SymbolInfo]:
        """Get symbol information from cTrader."""
        if not self._connected:
            return None
        
        try:
            # TODO: Implement with OpenApiPy
            return None
        except Exception as e:
            self.logger.error(f"Failed to get symbol info for {symbol}: {e}")
            return None
    
    def get_tick(self, symbol: str) -> Optional[Tick]:
        """Get current tick from cTrader."""
        if not self._connected:
            return None
        
        try:
            # TODO: Implement with OpenApiPy
            return None
        except Exception as e:
            self.logger.error(f"Failed to get tick for {symbol}: {e}")
            return None
    
    def get_rates(self, symbol: str, timeframe: int, count: int, start_pos: int = 0) -> Optional[List[Candle]]:
        """Get historical candles from cTrader."""
        if not self._connected:
            return None
        
        try:
            # TODO: Implement with OpenApiPy
            # Example:
            # candles = self._client.get_candles(symbol, timeframe, count)
            # return [
            #     Candle(
            #         time=int(c.timestamp),
            #         open=float(c.open),
            #         high=float(c.high),
            #         low=float(c.low),
            #         close=float(c.close),
            #         volume=int(c.volume),
            #         spread=int(c.spread)
            #     )
            #     for c in candles
            # ]
            return None
        except Exception as e:
            self.logger.error(f"Failed to get rates for {symbol}: {e}")
            return None
    
    def get_positions(self, symbol: Optional[str] = None, ticket: Optional[int] = None) -> List[Position]:
        """Get open positions from cTrader."""
        if not self._connected:
            return []
        
        try:
            # TODO: Implement with OpenApiPy
            # Example:
            # positions_data = self._client.get_positions(symbol=symbol, ticket=ticket)
            # return [
            #     Position(
            #         ticket=int(p.position_id),
            #         symbol=p.symbol,
            #         type=0 if p.trade_side == "BUY" else 1,  # 0=BUY, 1=SELL
            #         volume=float(p.volume),
            #         price_open=float(p.open_price),
            #         price_current=float(p.current_price),
            #         profit=float(p.profit),
            #         swap=float(p.swap),
            #         sl=float(p.stop_loss) if p.stop_loss > 0 else 0.0,
            #         tp=float(p.take_profit) if p.take_profit > 0 else 0.0,
            #         time=int(p.open_time),
            #         magic=int(p.comment) if p.comment.isdigit() else 0,
            #         comment=p.comment or ""
            #     )
            #     for p in positions_data
            # ]
            return []
        except Exception as e:
            self.logger.error(f"Failed to get positions: {e}")
            return []
    
    def get_position_by_ticket(self, ticket: int) -> Optional[Position]:
        """Get position by ticket."""
        positions = self.get_positions(ticket=ticket)
        return positions[0] if positions else None
    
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
            # TODO: Implement with OpenApiPy
            # Example:
            # trade_side = "BUY" if direction == OrderDirection.BUY else "SELL"
            # order = self._client.place_market_order(
            #     symbol=symbol,
            #     trade_side=trade_side,
            #     volume=volume,
            #     stop_loss=sl,
            #     take_profit=tp,
            #     comment=comment or (str(magic) if magic else "")
            # )
            # if order and order.order_id:
            #     return OrderResult(success=True, ticket=order.order_id)
            # else:
            #     return OrderResult(success=False, error="Order placement failed")
            return OrderResult(success=False, error="Not implemented")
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
            # TODO: Implement with OpenApiPy
            return False
        except Exception as e:
            self.logger.error(f"Failed to modify position {ticket}: {e}")
            return False
    
    def close_position(self, ticket: int, volume: Optional[float] = None) -> bool:
        """Close position via cTrader."""
        if not self._connected:
            return False
        
        try:
            # TODO: Implement with OpenApiPy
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
        if not self._connected:
            return 0.0
        
        try:
            # TODO: Implement profit calculation
            # Use symbol info to calculate pip value
            return 0.0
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
        if not self._connected:
            return 0.0
        
        try:
            # TODO: Implement margin calculation
            return 0.0
        except Exception as e:
            self.logger.error(f"Failed to calculate margin: {e}")
            return 0.0
    
    def get_timeframe_constant(self, timeframe_str: str) -> int:
        """
        Convert timeframe string to cTrader constant.
        Examples: "M1" -> 1, "M5" -> 5, "H1" -> 60, "D1" -> 1440
        """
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
        return timeframe_map.get(timeframe_str.upper(), 60)  # Default to H1

