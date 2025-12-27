"""
MT5 Adapter - Wraps MetaTrader5 Python API to implement BrokerAdapter interface.
This allows the bot to work with MT5 during migration period.
"""
import logging
from typing import Optional, List, Dict, Any
from datetime import datetime, timezone
from collections import defaultdict
try:
    import MetaTrader5 as mt5
    MT5_AVAILABLE = True
except ImportError:
    MT5_AVAILABLE = False
    mt5 = None

from core.broker_adapter import (
    BrokerAdapter, AccountInfo, SymbolInfo, Tick, Candle, Position,
    OrderResult, OrderDirection
)


class MT5Adapter(BrokerAdapter):
    """MT5 implementation of BrokerAdapter."""
    
    def __init__(self, path: Optional[str] = None, login: Optional[int] = None,
                 password: Optional[str] = None, server: Optional[str] = None,
                 logger: Optional[logging.Logger] = None):
        if not MT5_AVAILABLE:
            raise ImportError("MetaTrader5 package not installed. Install with: pip install MetaTrader5")

        self.logger = logger or logging.getLogger("MT5Adapter")
        # Normalize path: if it's a directory, append terminal64.exe
        self.path = self._normalize_mt5_path(path)
        self.login = login
        self.password = password
        self.server = server
        self._connected = False
        self._mt5 = mt5  # Expose mt5 module for strategy access
        self._dom_data: Dict[str, Any] = {}
        self._footprint_data: Dict[str, Any] = {}
        self._last_tick_prices: Dict[str, float] = {}
        self._tick_collection_thread = None
        self._tick_collection_active = False
        self._subscribed_symbols = set()
        
        # Volume provider not needed - MT5 provides volume directly
        self._volume_provider = None
        
        self.logger.debug(f"MT5Adapter initialized: login={self.login}, server={self.server}, path={self.path or 'auto-detect'}")
    
    def _normalize_mt5_path(self, path: Optional[str]) -> Optional[str]:
        """Normalize MT5 path to point to terminal64.exe.
        
        If path is a directory, append terminal64.exe.
        If path is None or empty, try to find MT5 in common locations.
        """
        import os
        
        if not path or not path.strip():
            # Try common default locations
            common_paths = [
                r"C:\Program Files\MetaTrader 5 IC Markets Global\terminal64.exe",
                r"C:\Program Files\MetaTrader 5\terminal64.exe",
                r"C:\Program Files (x86)\MetaTrader 5\terminal64.exe",
            ]
            for common_path in common_paths:
                if os.path.exists(common_path):
                    self.logger.info(f"Using default MT5 path: {common_path}")
                    return common_path
            # If no default found, return None (MT5 will try to auto-detect)
            self.logger.info("No MT5 path specified, MT5 will try to auto-detect")
            return None
        
        # Normalize path separators and strip whitespace
        path = os.path.normpath(path.strip())
        
        # If path points to a directory, append terminal64.exe
        if os.path.isdir(path):
            terminal_path = os.path.join(path, "terminal64.exe")
            if os.path.exists(terminal_path):
                self.logger.info(f"Found terminal64.exe in directory: {terminal_path}")
                return terminal_path
            else:
                self.logger.warning(f"MT5 directory found but terminal64.exe not found: {path}")
                # Return the path anyway - MT5 might still work
                return terminal_path
        
        # If path points to a file, verify it's terminal64.exe or similar
        if os.path.isfile(path):
            filename = os.path.basename(path).lower()
            if filename in ['terminal64.exe', 'terminal.exe', 'metaeditor.exe']:
                return path
            else:
                self.logger.warning(f"Path points to file but not terminal64.exe: {path}")
                return path  # Return it anyway
        
        # If path doesn't exist, assume it's meant to be a directory and append terminal64.exe
        if not os.path.exists(path):
            terminal_path = os.path.join(path, "terminal64.exe")
            self.logger.warning(f"MT5 path doesn't exist, assuming directory: {terminal_path}")
            return terminal_path
        
        return path
    
    def connect(self) -> bool:
        """Initialize MT5 connection.

        IMPORTANT: This method will use the existing MT5 terminal connection if available,
        regardless of which account is logged in. Make sure the desktop app is logged in
        to the correct account before starting the bot.
        """
        try:
            self.logger.info(f"MT5Adapter.connect() called for account {self.login} (server: {self.server}, path: {self.path or 'auto-detect'})")
            
            # First, check if MT5 is already initialized and connected
            terminal_info = mt5.terminal_info()
            self.logger.info(f"MT5 terminal_info(): {terminal_info is not None}")
            if terminal_info:
                account_info = mt5.account_info()
                self.logger.info(f"MT5 account_info(): {account_info is not None}")
                if account_info:
                    # Always use existing connection - this is the safest approach
                    # to avoid disconnecting the desktop MT5 app
                    self.logger.info(f"Using existing MT5 connection: Account {account_info.login} | Server: {account_info.server}")
                    if self.login and account_info.login != self.login:
                        self.logger.warning(
                            f"Desktop MT5 is logged in to account {account_info.login}, "
                            f"but bot is configured for account {self.login}. "
                            f"Using the desktop account to avoid disconnection."
                        )
                        # Update our login to match the actual connected account
                        self.login = account_info.login
                        self.server = account_info.server
                    else:
                        self.logger.info(f"Desktop MT5 account matches bot configuration: {account_info.login}")
                    self._connected = True
                    self.logger.info("MT5Adapter connect() returning True - using existing connection")
                    return True
                else:
                    self.logger.warning("MT5 terminal_info() returned data but account_info() is None - terminal may not be logged in")
            
            # No existing connection visible - try to initialize
            # PRIORITY 1: Try auto-detect first (works best when terminal is already running)
            self.logger.info("Attempting MT5.initialize() with auto-detect (no path)")
            if mt5.initialize():
                self.logger.info("MT5.initialize() succeeded with auto-detect")
                account_info = mt5.account_info()
                if account_info:
                    # Successfully connected to existing terminal
                    self.logger.info(f"Connected to existing MT5 terminal via auto-detect: Account {account_info.login} | Server: {account_info.server}")
                    # Update our login/server to match the actual connected account
                    if self.login and account_info.login != self.login:
                        self.logger.warning(
                            f"Desktop MT5 is logged in to account {account_info.login}, "
                            f"but bot is configured for account {self.login}. "
                            f"Using the desktop account to avoid disconnection."
                        )
                    self.login = account_info.login
                    self.server = account_info.server
                    self._connected = True
                    self.logger.info("MT5Adapter connect() returning True - connected via auto-detect")
                    return True
                else:
                    self.logger.warning("MT5.initialize() succeeded but account_info() is None - terminal not logged in")
                    if self.login and self.password:
                        # Terminal is running but not logged in - need to login
                        # WARNING: This will disconnect the desktop app if it's logged in
                        self.logger.warning(
                            "MT5 terminal found but not logged in. Logging in with provided credentials. "
                            "This may disconnect the desktop app if it's currently logged in."
                        )
                        mt5.shutdown()  # Close the unauthenticated connection
                    else:
                        # No credentials provided
                        self.logger.warning("MT5 terminal found but not logged in, and no credentials provided")
                        mt5.shutdown()
                        return False
            else:
                error = mt5.last_error()
                self.logger.warning(f"MT5.initialize() with auto-detect failed: {error}")
            
            # PRIORITY 2: Auto-detect failed, try with specified path (if provided)
            if self.path:
                self.logger.info(f"Auto-detect failed, trying MT5.initialize() with path: {self.path}")
                if mt5.initialize(path=self.path):
                    self.logger.info("MT5.initialize() succeeded with path")
                    account_info = mt5.account_info()
                    if account_info:
                        self.logger.info(f"Connected to existing MT5 terminal via path: Account {account_info.login} | Server: {account_info.server}")
                        if self.login and account_info.login != self.login:
                            self.logger.warning(
                                f"Desktop MT5 is logged in to account {account_info.login}, "
                                f"but bot is configured for account {self.login}. "
                                f"Using the desktop account to avoid disconnection."
                            )
                        self.login = account_info.login
                        self.server = account_info.server
                        self._connected = True
                        self.logger.info("MT5Adapter connect() returning True - connected via path")
                        return True
                    else:
                        self.logger.warning("MT5.initialize() with path succeeded but account_info() is None")
                        if self.login and self.password:
                            self.logger.warning(
                                "MT5 terminal found but not logged in. Logging in with provided credentials. "
                                "This may disconnect the desktop app if it's currently logged in."
                            )
                            mt5.shutdown()
                        else:
                            self.logger.warning("MT5 terminal found but not logged in, and no credentials provided")
                            mt5.shutdown()
                            return False
                else:
                    error = mt5.last_error()
                    self.logger.warning(f"MT5 initialization with path failed: {error}")

            # PRIORITY 3: All initialization attempts failed - try with credentials
            # NOTE: This will disconnect any existing desktop app session
            if self.login and self.password:
                self.logger.info(f"Attempting MT5.initialize() with credentials for account {self.login} on server '{self.server}'...")
                init_kwargs = {
                    'login': self.login,
                    'password': self.password,
                    'server': self.server
                }
                if self.path:
                    init_kwargs['path'] = self.path
                    self.logger.info(f"Using MT5 path: {self.path}")
                else:
                    self.logger.info("No MT5 path specified, using auto-detect with credentials")

                if not mt5.initialize(**init_kwargs):
                    error = mt5.last_error()
                    self.logger.error(f"MT5 initialization with credentials failed!")
                    self.logger.error(f"  Error code: {error}")
                    self.logger.error(f"  Login: {self.login}")
                    self.logger.error(f"  Server: {self.server}")
                    if self.path:
                        self.logger.error(f"  Path: {self.path}")
                    else:
                        self.logger.error(f"  Path: auto-detect")
                    self.logger.error(f"  Common issues:")
                    self.logger.error(f"    1. MT5 terminal not installed or path incorrect")
                    self.logger.error(f"    2. Login/password/server incorrect")
                    self.logger.error(f"    3. MT5 terminal already running with different account")
                    return False
                
                account_info = mt5.account_info()
                if account_info:
                    self.logger.info(f"Connected to MT5 Account: {account_info.login} | Server: {account_info.server}")
                    self._connected = True
                    return True
                else:
                    self.logger.error("MT5 initialized with credentials but account_info() returned None")
                    return False
            else:
                # No credentials provided and no existing connection
                self.logger.warning("No MT5 credentials provided and no existing connection found")
                return False
            
        except Exception as e:
            self.logger.error(f"MT5 connection error: {e}", exc_info=True)
            self.logger.error(f"  Login: {self.login}, Server: {self.server}, Path: {self.path or 'auto-detect'}")
            return False
    
    def disconnect(self) -> bool:
        """Shutdown MT5 connection."""
        try:
            mt5.shutdown()
            self._connected = False
            self.logger.info("MT5 disconnected")
            return True
        except Exception as e:
            self.logger.error(f"MT5 disconnect error: {e}")
            return False
    
    def is_connected(self) -> bool:
        """Check if MT5 is connected."""
        return self._connected and mt5.terminal_info() is not None
    
    def get_account_info(self) -> Optional[AccountInfo]:
        """Get account information from MT5."""
        if not self.is_connected():
            return None
        
        try:
            account = mt5.account_info()
            if not account:
                return None
            
            return AccountInfo(
                login=account.login,
                balance=account.balance,
                equity=account.equity,
                margin=account.margin,
                margin_free=account.margin_free,
                margin_level=account.margin_level,
                currency=account.currency,
                server=account.server,
                leverage=account.leverage
            )
        except Exception as e:
            self.logger.error(f"Failed to get account info: {e}")
            return None
    
    def get_symbol_info(self, symbol: str) -> Optional[SymbolInfo]:
        """Get symbol information from MT5."""
        if not self.is_connected():
            return None
        
        try:
            info = mt5.symbol_info(symbol)
            if not info:
                return None
            
            return SymbolInfo(
                name=info.name,
                point=info.point,
                digits=info.digits,
                volume_min=info.volume_min,
                volume_max=info.volume_max,
                volume_step=info.volume_step,
                trade_stops_level=info.trade_stops_level,
                spread=info.spread,
                contract_size=info.trade_contract_size
            )
        except Exception as e:
            self.logger.error(f"Failed to get symbol info for {symbol}: {e}")
            return None
    
    def get_tick(self, symbol: str) -> Optional[Tick]:
        """Get current tick from MT5."""
        if not self.is_connected():
            return None
        
        try:
            tick = mt5.symbol_info_tick(symbol)
            if not tick:
                return None
            
            return Tick(
                symbol=symbol,
                time=int(tick.time),
                bid=tick.bid,
                ask=tick.ask,
                last=tick.last,
                volume=tick.volume
            )
        except Exception as e:
            self.logger.error(f"Failed to get tick for {symbol}: {e}")
            return None
    
    def get_rates(self, symbol: str, timeframe: int, count: int, start_pos: int = 0) -> Optional[List[Candle]]:
        """Get historical candles from MT5."""
        if not self.is_connected():
            return None
        
        try:
            rates = mt5.copy_rates_from_pos(symbol, timeframe, start_pos, count)
            if rates is None or len(rates) == 0:
                return None
            
            candles = []
            for rate in rates:
                candles.append(Candle(
                    time=int(rate['time']),
                    open=float(rate['open']),
                    high=float(rate['high']),
                    low=float(rate['low']),
                    close=float(rate['close']),
                    volume=int(rate['tick_volume']),
                    spread=int(rate['spread'])
                ))
            return candles
        except Exception as e:
            self.logger.error(f"Failed to get rates for {symbol}: {e}")
            return None
    
    def get_positions(self, symbol: Optional[str] = None, ticket: Optional[int] = None) -> List[Position]:
        """Get open positions from MT5."""
        if not self.is_connected():
            return []
        
        try:
            if ticket:
                positions = mt5.positions_get(ticket=ticket)
            elif symbol:
                positions = mt5.positions_get(symbol=symbol)
            else:
                positions = mt5.positions_get()
            
            if positions is None:
                return []
            
            result = []
            for pos in positions:
                result.append(Position(
                    ticket=pos.ticket,
                    symbol=pos.symbol,
                    type=pos.type,  # 0=BUY, 1=SELL
                    volume=pos.volume,
                    price_open=pos.price_open,
                    price_current=pos.price_current,
                    profit=pos.profit,
                    swap=pos.swap,
                    sl=pos.sl,
                    tp=pos.tp,
                    time=int(pos.time),
                    magic=pos.magic,
                    comment=pos.comment
                ))
            return result
        except Exception as e:
            self.logger.error(f"Failed to get positions: {e}")
            return []
    
    def get_position_by_ticket(self, ticket: int) -> Optional[Position]:
        """Get position by ticket from MT5."""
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
        """Place order via MT5."""
        if not self.is_connected():
            return OrderResult(success=False, error="Not connected to MT5")
        
        try:
            symbol_info = mt5.symbol_info(symbol)
            if not symbol_info:
                return OrderResult(success=False, error=f"Symbol {symbol} not found")
            
            if symbol_info.visible == False:
                if not mt5.symbol_select(symbol, True):
                    return OrderResult(success=False, error=f"Failed to select symbol {symbol}")
            
            # Get current price
            tick = mt5.symbol_info_tick(symbol)
            if not tick:
                return OrderResult(success=False, error=f"Failed to get tick for {symbol}")
            
            # Determine order type and price
            if direction == OrderDirection.BUY:
                order_type = mt5.ORDER_TYPE_BUY
                price = tick.ask
            else:
                order_type = mt5.ORDER_TYPE_SELL
                price = tick.bid
            
            # FIX: Validate and normalize volume according to symbol requirements
            volume_min = symbol_info.volume_min
            volume_max = symbol_info.volume_max
            volume_step = symbol_info.volume_step
            
            # Validate volume is within acceptable range
            if volume < volume_min:
                return OrderResult(success=False, error=f"Volume {volume} is below minimum {volume_min} for {symbol}")
            if volume > volume_max:
                return OrderResult(success=False, error=f"Volume {volume} exceeds maximum {volume_max} for {symbol}")
            
            # Normalize volume to nearest valid step
            normalized_volume = round(volume / volume_step) * volume_step
            
            # Ensure we don't exceed max after normalization
            if normalized_volume > volume_max:
                normalized_volume = volume_max
            
            # Ensure we don't go below min after normalization
            if normalized_volume < volume_min:
                normalized_volume = volume_min
            
            self.logger.info(f"Volume validation: requested={volume}, normalized={normalized_volume}, min={volume_min}, max={volume_max}, step={volume_step}")
            
            # Build request with normalized volume
            request = {
                "action": mt5.TRADE_ACTION_DEAL,
                "symbol": symbol,
                "volume": normalized_volume,
                "type": order_type,
                "price": price,
                "deviation": 20,
                "magic": magic or 0,
                "comment": comment,
                "type_time": mt5.ORDER_TIME_GTC,
                "type_filling": mt5.ORDER_FILLING_IOC,
            }
            
            if sl:
                request["sl"] = sl
            if tp:
                request["tp"] = tp
            
            # Send order
            result = mt5.order_send(request)
            if result.retcode != mt5.TRADE_RETCODE_DONE:
                return OrderResult(
                    success=False,
                    error=f"Order failed: {result.retcode} - {result.comment}"
                )
            
            return OrderResult(success=True, ticket=result.order)
        except Exception as e:
            self.logger.error(f"Failed to place order: {e}")
            return OrderResult(success=False, error=str(e))
    
    def modify_position(
        self,
        ticket: int,
        sl: Optional[float] = None,
        tp: Optional[float] = None
    ) -> OrderResult:
        """Modify position SL/TP via MT5."""
        if not self.is_connected():
            return OrderResult(success=False, error="Not connected to MT5")
        
        try:
            position = mt5.positions_get(ticket=ticket)
            if not position or len(position) == 0:
                return OrderResult(success=False, error=f"Position {ticket} not found")
            
            pos = position[0]
            request = {
                "action": mt5.TRADE_ACTION_SLTP,
                "symbol": pos.symbol,
                "position": ticket,
            }
            
            # Handle SL: if 0, omit from request to remove; if None, keep current; otherwise set new value
            if sl is not None:
                if sl == 0:
                    # To remove SL, omit it from request entirely
                    pass
                else:
                    request["sl"] = sl
            else:
                # Keep current SL
                if pos.sl and pos.sl > 0:
                    request["sl"] = pos.sl
            
            # Handle TP: if 0, omit from request to remove; if None, keep current; otherwise set new value
            if tp is not None:
                if tp == 0:
                    # To remove TP, omit it from request entirely
                    pass
                else:
                    request["tp"] = tp
            else:
                # Keep current TP
                if pos.tp and pos.tp > 0:
                    request["tp"] = pos.tp
            
            result = mt5.order_send(request)
            
            # Check if result is None (MT5 not initialized or other critical error)
            if result is None:
                last_error = mt5.last_error()
                error_msg = f"MT5 order_send returned None. Last error: {last_error}"
                self.logger.error(error_msg)
                return OrderResult(success=False, error=error_msg)
            
            if result.retcode != mt5.TRADE_RETCODE_DONE:
                # Get detailed error message from MT5
                error_msg = f"MT5 error {result.retcode}: {result.comment or 'Unknown error'}"
                # Add common error explanations based on retcode
                # Note: MT5 retcodes are integers, check common ones
                retcode = result.retcode
                if retcode == 10016:  # TRADE_RETCODE_MARKET_CLOSED
                    error_msg += " (Market is closed - cannot modify positions outside trading hours)"
                elif retcode == 10014:  # TRADE_RETCODE_INVALID_STOPS
                    error_msg += " (Invalid stop loss/take profit levels - too close to current price or invalid distance)"
                elif retcode == 10015:  # TRADE_RETCODE_INVALID_PRICE
                    error_msg += " (Invalid price level)"
                elif retcode == 10019:  # TRADE_RETCODE_NO_MONEY
                    error_msg += " (Insufficient margin)"
                elif retcode == 10027:  # TRADE_RETCODE_OFF quotes
                    error_msg += " (No quotes available - market may be closed or symbol unavailable)"
                
                self.logger.error(f"Failed to modify position {ticket}: MT5 retcode={result.retcode}, comment={result.comment}")
                return OrderResult(success=False, error=error_msg)
            
            return OrderResult(success=True, ticket=ticket)
        except Exception as e:
            error_msg = f"Exception modifying position {ticket}: {str(e)}"
            self.logger.error(error_msg, exc_info=True)
            return OrderResult(success=False, error=error_msg)
            return False
    
    def close_position(self, ticket: int, volume: Optional[float] = None) -> bool:
        """Close position via MT5."""
        if not self.is_connected():
            return False
        
        try:
            position = mt5.positions_get(ticket=ticket)
            if not position or len(position) == 0:
                return False
            
            pos = position[0]
            tick = mt5.symbol_info_tick(pos.symbol)
            if not tick:
                return False
            
            # Determine close price and type
            if pos.type == mt5.POSITION_TYPE_BUY:
                order_type = mt5.ORDER_TYPE_SELL
                price = tick.bid
            else:
                order_type = mt5.ORDER_TYPE_BUY
                price = tick.ask
            
            close_volume = volume if volume else pos.volume
            
            request = {
                "action": mt5.TRADE_ACTION_DEAL,
                "symbol": pos.symbol,
                "volume": close_volume,
                "type": order_type,
                "position": ticket,
                "price": price,
                "deviation": 20,
                "magic": pos.magic,
                "comment": "Close position",
                "type_time": mt5.ORDER_TIME_GTC,
                "type_filling": mt5.ORDER_FILLING_IOC,
            }
            
            result = mt5.order_send(request)
            # Handle None result (MT5 not initialized or critical error)
            if result is None:
                last_error = mt5.last_error() if hasattr(mt5, 'last_error') else None
                self.logger.error(f"MT5 order_send returned None while closing position {ticket}. Last error: {last_error}")
                return False

            # Check retcode and log detailed reason if not successful
            if result.retcode != mt5.TRADE_RETCODE_DONE:
                comment = getattr(result, 'comment', None)
                self.logger.error(f"Failed to close position {ticket}: MT5 retcode={result.retcode}, comment={comment}")
                return False

            return True
        except Exception as e:
            self.logger.error(f"Failed to close position {ticket}: {e}", exc_info=True)
            return False
    
    def close_all_positions(self, symbol: Optional[str] = None) -> int:
        """Close all positions via MT5."""
        if not self.is_connected():
            return 0
        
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
        """Calculate profit/loss for a trade."""
        if not self.is_connected():
            return 0.0
        
        try:
            symbol_info = mt5.symbol_info(symbol)
            if not symbol_info:
                return 0.0
            
            if direction == OrderDirection.BUY:
                profit = (exit_price - entry_price) * volume * symbol_info.trade_contract_size
            else:
                profit = (entry_price - exit_price) * volume * symbol_info.trade_contract_size
            
            # Adjust for account currency if needed
            if symbol_info.currency_profit != symbol_info.currency_margin:
                # Would need conversion rate - simplified for now
                pass
            
            return profit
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
        """Calculate margin required for a trade."""
        if not self.is_connected():
            return 0.0
        
        try:
            symbol_info = mt5.symbol_info(symbol)
            if not symbol_info:
                return 0.0
            
            if direction == OrderDirection.BUY:
                order_type = mt5.ORDER_TYPE_BUY
            else:
                order_type = mt5.ORDER_TYPE_SELL
            
            margin = mt5.order_calc_margin(order_type, symbol, volume, price)
            return margin if margin else 0.0
        except Exception as e:
            self.logger.error(f"Failed to calculate margin: {e}")
            return 0.0
    
    def get_timeframe_constant(self, timeframe_str: str) -> int:
        """Convert timeframe string to MT5 constant."""
        timeframe_map = {
            "M1": mt5.TIMEFRAME_M1,
            "M5": mt5.TIMEFRAME_M5,
            "M15": mt5.TIMEFRAME_M15,
            "M30": mt5.TIMEFRAME_M30,
            "H1": mt5.TIMEFRAME_H1,
            "H4": mt5.TIMEFRAME_H4,
            "D1": mt5.TIMEFRAME_D1,
            "W1": mt5.TIMEFRAME_W1,
            "MN1": mt5.TIMEFRAME_MN1,
        }
        return timeframe_map.get(timeframe_str.upper(), mt5.TIMEFRAME_M1)
    
    def get_deal_history(self, date_from: datetime, date_to: datetime) -> Optional[List]:
        """
        Fetch historical deals (closed trades) from MT5.
        
        Args:
            date_from: Start date for deal history
            date_to: End date for deal history
            
        Returns:
            List of MT5 deal objects, or None if error
        """
        if not self.is_connected():
            self.logger.warning("Cannot fetch deal history: MT5 not connected")
            return None
        
        try:
            self.logger.info(f"Fetching MT5 deal history from {date_from} to {date_to}")
            deals = mt5.history_deals_get(date_from, date_to)
            
            if deals is None:
                error = mt5.last_error()
                self.logger.warning(f"MT5.history_deals_get() returned None. Error: {error}")
                return None
            
            self.logger.info(f"Successfully fetched {len(deals)} deals from MT5")
            return list(deals)  # Convert tuple to list
        except Exception as e:
            self.logger.error(f"Error fetching MT5 deal history: {e}", exc_info=True)
            return None

    def get_dom_data(self, symbol: str) -> Optional[Dict[str, Any]]:
        """Get real DOM/order book data for a symbol (MT5). Returns None if not available."""
        if not self.is_connected():
            return None
        try:
            book = mt5.market_book_get(symbol)
            if not book or len(book) == 0:
                # No real order book data available
                return None
            bids = []
            asks = []
            for level in book:
                if hasattr(level, 'type') and hasattr(level, 'price') and hasattr(level, 'volume'):
                    if level.type == mt5.BOOK_TYPE_ASK:
                        asks.append({"price": level.price, "volume": level.volume})
                    elif level.type == mt5.BOOK_TYPE_BID:
                        bids.append({"price": level.price, "volume": level.volume})
            # Sort bids descending, asks ascending
            bids = sorted(bids, key=lambda x: -x["price"])
            asks = sorted(asks, key=lambda x: x["price"])
            return {"bids": bids, "asks": asks}
        except Exception as e:
            self.logger.error(f"Error fetching real DOM/order book for {symbol}: {e}")
            return None

    def subscribe_to_ticks(self, symbol: str):
        """Subscribe to tick data for a symbol to build footprint chart."""
        if not self.is_connected():
            self.logger.warning(f"Cannot subscribe to ticks for {symbol}: MT5 not connected")
            return
        
        self._subscribed_symbols.add(symbol)
        
        # Start tick collection thread if not already running
        if not self._tick_collection_active:
            self._tick_collection_active = True
            import threading
            self._tick_collection_thread = threading.Thread(target=self._collect_ticks, daemon=True)
            self._tick_collection_thread.start()
            self.logger.info(f"Started tick collection thread for MT5")
    
    def unsubscribe_from_ticks(self, symbol: str):
        """Unsubscribe from tick data for a symbol."""
        if symbol in self._subscribed_symbols:
            self._subscribed_symbols.discard(symbol)
            self.logger.debug(f"Unsubscribed from {symbol} tick collection")
            
            # Stop tick collection thread if no more subscriptions
            if len(self._subscribed_symbols) == 0:
                self._tick_collection_active = False
                self.logger.info(f"Stopped tick collection thread - no active subscriptions")
    
    def _collect_ticks(self):
        """Background thread to collect ticks and aggregate footprint data using real MT5 volume."""
        import time
        
        while self._tick_collection_active and self.is_connected():
            try:
                for symbol in list(self._subscribed_symbols):
                    # Get current tick for price
                    tick = mt5.symbol_info_tick(symbol)
                    if tick is None:
                        continue
                    
                    bid_price = tick.bid
                    ask_price = tick.ask
                    mid_price = (bid_price + ask_price) / 2
                    tick_time = tick.time
                    
                    # Determine tick direction
                    if symbol not in self._last_tick_prices:
                        self._last_tick_prices[symbol] = mid_price
                    
                    last_price = self._last_tick_prices[symbol]
                    is_buy = mid_price > last_price
                    is_sell = mid_price < last_price
                    
                    # Get bar volume from MT5 for the current minute
                    rates = mt5.copy_rates_from_pos(symbol, mt5.TIMEFRAME_M1, 0, 1)
                    if rates is not None and len(rates) > 0:
                        current_bar = rates[0]
                        # Numpy structured array - use bracket notation, not .get()
                        real_volume = int(current_bar['real_volume']) if 'real_volume' in current_bar.dtype.names else 0
                        tick_volume_total = int(current_bar['tick_volume']) if 'tick_volume' in current_bar.dtype.names else 1
                        bar_volume = real_volume if real_volume > 0 else tick_volume_total
                        # Use proportional volume per tick
                        tick_volume = max(1, bar_volume // max(tick_volume_total, 1))
                    else:
                        tick_volume = 1
                    
                    # Aggregate for footprint with price level granularity
                    from datetime import datetime
                    current_minute = datetime.fromtimestamp(tick_time).replace(second=0, microsecond=0)
                    minute_key = int(current_minute.timestamp())
                    
                    if symbol not in self._footprint_data:
                        self._footprint_data[symbol] = {}
                    
                    if minute_key not in self._footprint_data[symbol]:
                        self._footprint_data[symbol][minute_key] = {
                            "time": minute_key,
                            "open": mid_price,
                            "high": mid_price,
                            "low": mid_price,
                            "close": mid_price,
                            "buy_volume": 0,
                            "sell_volume": 0,
                            "price_levels": {}
                        }
                    
                    minute_data = self._footprint_data[symbol][minute_key]
                    
                    # Update OHLC
                    minute_data["high"] = max(minute_data["high"], mid_price)
                    minute_data["low"] = min(minute_data["low"], mid_price)
                    minute_data["close"] = mid_price
                    
                    # Round price to tick size
                    price_key = round(mid_price, 2)
                    
                    if price_key not in minute_data["price_levels"]:
                        minute_data["price_levels"][price_key] = {"bid_vol": 0, "ask_vol": 0}
                    
                    # Aggregate volume at this price level
                    if is_buy:
                        minute_data["price_levels"][price_key]["ask_vol"] += tick_volume
                        minute_data["buy_volume"] += tick_volume
                    elif is_sell:
                        minute_data["price_levels"][price_key]["bid_vol"] += tick_volume
                        minute_data["sell_volume"] += tick_volume
                    
                    self._last_tick_prices[symbol] = mid_price
                    
                    # Log every 50 ticks (but only if we have ticks)
                    total_ticks = minute_data["buy_volume"] + minute_data["sell_volume"]
                    if total_ticks > 0 and total_ticks % 50 == 0:
                        self.logger.info(f"MT5 Footprint: {symbol} - {total_ticks} ticks, {len(minute_data['price_levels'])} price levels")
                
                time.sleep(0.1)  # Poll every 100ms
                
            except Exception as e:
                self.logger.error(f"Error in tick collection thread: {e}")
                time.sleep(1)
    
    def get_footprint_data(self, symbol: str) -> Optional[Dict[str, Any]]:
        """Get current Footprint data for a symbol (MT5) with proper formatting."""
        if not self.is_connected():
            self.logger.warning(f"Cannot get footprint data for {symbol}: MT5 not connected")
            return None
        
        # Auto-subscribe if not already subscribed
        if symbol not in self._subscribed_symbols:
            self.logger.info(f"Auto-subscribing to {symbol} for footprint data")
            self.subscribe_to_ticks(symbol)
        
        if symbol not in self._footprint_data:
            self.logger.debug(f"No footprint data yet for {symbol}, waiting for ticks...")
            return {
                "current_minute": {"buy_volume": 0, "sell_volume": 0, "price_levels": {}},
                "historical_minutes": []
            }
        
        self.logger.debug(f"Footprint data for {symbol}: {len(self._footprint_data[symbol])} minutes")
        
        # Convert to frontend format
        footprint_dict = self._footprint_data[symbol]
        sorted_minutes = sorted(footprint_dict.items(), key=lambda x: x[0])[-60:]
        
        if not sorted_minutes:
            return {
                "current_minute": {"buy_volume": 0, "sell_volume": 0, "price_levels": {}},
                "historical_minutes": []
            }
        
        historical = []
        for minute_key, minute_data in sorted_minutes[:-1]:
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
