"""
Inspect broker positions and try closing the first position to capture return values.
"""
import time
import traceback
import sys
from pathlib import Path
# Ensure project root is on sys.path so we can import the running backend package
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

# Import controller from running app
try:
    import backend.app as app_mod
    controller = getattr(app_mod, 'controller')
except Exception as e:
    print('Could not import controller from backend.app:', e)
    raise

broker = controller.get_broker_for_account('IC_MARKETS_DEMO')
print('Broker:', type(broker), 'connected:', hasattr(broker, 'is_connected') and broker.is_connected())

# List positions
try:
    positions = broker.get_positions()
    print('Found positions count:', len(positions))
    for p in positions[:10]:
        print('ticket', p.ticket, 'symbol', getattr(p, 'symbol', None), 'type', getattr(p, 'type', None), 'volume', getattr(p,'volume',None))
except Exception as e:
    print('Error getting positions:', e)
    traceback.print_exc()

# Try closing first position (non-destructive test)
if positions:
    t = positions[0].ticket
    print('\nAttempting to close single position', t)
    try:
        res = broker.close_position(t)
        print('broker.close_position returned:', res)
    except Exception as e:
        print('Exception calling close_position:', e)
        traceback.print_exc()
else:
    print('No positions to try closing')
