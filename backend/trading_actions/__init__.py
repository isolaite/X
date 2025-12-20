"""
Trading Actions Module
Independent trading operations that can be used by:
- API endpoints (manual use)
- Strategy (bot use)
- Scheduled action executor (automatic execution)
"""

from .close_actions import close_sells, close_buys, close_all, close_position
from .trade_actions import execute_buy, execute_sell
from .trade_modify import modify_sl_tp
from .hedge_actions import hedge, quick_recovery, hedged_pause, ultimate_hedge
from .alert_actions import set_alert, stop_alert

__all__ = [
    'close_sells',
    'close_buys',
    'close_all',
    'close_position',
    'execute_buy',
    'execute_sell',
    'modify_sl_tp',
    'hedge',
    'quick_recovery',
    'hedged_pause',
    'ultimate_hedge',
    'set_alert',
    'stop_alert',
]

