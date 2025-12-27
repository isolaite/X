# Fix for Excessive MT5 Footprint Logging Issue

## Problem
The MT5 footprint collection thread was running continuously and logging "0 ticks" messages even when:
1. No orderflow/footprint chart was open on the frontend
2. No WebSocket connections were active
3. This excessive logging was bombarding the logs and likely blocking the event loop, preventing scheduled actions from executing

## Root Cause
The `_collect_ticks()` background thread in `core/mt5_adapter.py` had two issues:

1. **Always-on logging**: The condition `if total_ticks % 50 == 0:` would trigger at 0 ticks since `0 % 50 == 0`, causing logs every 100ms even with no ticks

2. **No subscription management**: The thread continued running even when no WebSocket clients were requesting footprint data

## Solution

### 1. Added Unsubscribe Mechanism (core/mt5_adapter.py)
```python
def unsubscribe_from_ticks(self, symbol: str):
    """Unsubscribe from tick data for a symbol."""
    if symbol in self._subscribed_symbols:
        self._subscribed_symbols.discard(symbol)
        self.logger.debug(f"Unsubscribed from {symbol} tick collection")
        
        # Stop tick collection thread if no more subscriptions
        if len(self._subscribed_symbols) == 0:
            self._tick_collection_active = False
            self.logger.info(f"Stopped tick collection thread - no active subscriptions")
```

This allows the adapter to stop the background thread when all clients disconnect.

### 2. Fixed Logging Condition (core/mt5_adapter.py)
Changed:
```python
if total_ticks % 50 == 0:
    self.logger.info(...)
```

To:
```python
if total_ticks > 0 and total_ticks % 50 == 0:
    self.logger.info(...)
```

Now it only logs when there are actual ticks to report.

### 3. Added WebSocket Subscribe/Unsubscribe (backend/order_flow_ws.py)
- When a WebSocket client connects, it now explicitly subscribes to tick collection
- When the client disconnects (in the finally block), it unsubscribes
- This ensures the background thread only runs when someone is actively viewing the orderflow chart

```python
# Subscribe to tick collection for this symbol
if hasattr(broker, 'subscribe_to_ticks'):
    broker.subscribe_to_ticks(symbol)
    logger.debug(f"Subscribed to ticks for {symbol}")

try:
    while True:
        # ... streaming loop ...
finally:
    # Unsubscribe from tick collection when client disconnects
    if hasattr(broker, 'unsubscribe_from_ticks'):
        broker.unsubscribe_from_ticks(symbol)
        logger.debug(f"Unsubscribed from ticks for {symbol}")
```

## Impact
- **Reduced CPU usage**: Background thread stops running when not needed
- **Reduced logging**: No more spam logs of "0 ticks"
- **Better event loop responsiveness**: Event loop is no longer blocked by constant logging and tick collection
- **Fixed scheduled actions**: Buy/Sell/Hedge buttons should now work properly as the event loop can process requests

## Testing
After deploying these changes, users should:
1. See significantly fewer log entries
2. Be able to click Buy/Sell/Hedge without the black dot appearing
3. See scheduled actions execute properly (when market is open)

The orderflow chart will still auto-subscribe when visited and unsubscribe when left, maintaining the same user experience while dramatically reducing resource usage.
