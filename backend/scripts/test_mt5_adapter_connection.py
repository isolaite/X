"""Test MT5Adapter connection logic."""
import sys
from pathlib import Path
import logging

# Add project root to path
ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.append(str(ROOT))

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

from core.mt5_adapter import MT5Adapter

# Test with minimal credentials (should use existing terminal connection)
print("Testing MT5Adapter connection...")
print("=" * 60)

try:
    # Create adapter (no path, should auto-detect)
    adapter = MT5Adapter(
        login=52613400,  # This might not match, but should use existing connection
        password="dummy",  # Not needed if terminal is already logged in
        server="ICMarketsSC-Demo",
        path=None  # Auto-detect
    )
    print(f"[OK] MT5Adapter created")
    
    # Try to connect
    print("\nAttempting to connect...")
    result = adapter.connect()
    
    if result:
        print("[OK] Connection successful!")
        account_info = adapter.get_account_info()
        if account_info:
            print(f"  - Login: {account_info.login}")
            print(f"  - Server: {account_info.server}")
            print(f"  - Balance: {account_info.balance}")
            print(f"  - Equity: {account_info.equity}")
        
        # Test getting positions
        positions = adapter.get_positions()
        print(f"\n[OK] Retrieved {len(positions)} open positions")
        for pos in positions:
            print(f"  - {pos.symbol} {pos.type} {pos.volume} @ {pos.price_open}")
    else:
        print("[ERROR] Connection failed")
        print("Check the logs above for details")
    
    adapter.disconnect()
    
except Exception as e:
    print(f"[ERROR] Exception: {e}")
    import traceback
    traceback.print_exc()

