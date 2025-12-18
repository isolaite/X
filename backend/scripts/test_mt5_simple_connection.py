"""Quick test to check if MT5 terminal is accessible."""
import sys
from pathlib import Path

# Add project root to path
ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.append(str(ROOT))

try:
    import MetaTrader5 as mt5
    print("[OK] MetaTrader5 package imported successfully")
    
    # Check if terminal is already connected
    terminal_info = mt5.terminal_info()
    if terminal_info:
        print("[OK] MT5 terminal is running")
        print(f"  - Terminal: {terminal_info.name}")
        print(f"  - Path: {terminal_info.path}")
        print(f"  - Company: {terminal_info.company}")
        
        account_info = mt5.account_info()
        if account_info:
            print("[OK] MT5 account is logged in")
            print(f"  - Login: {account_info.login}")
            print(f"  - Server: {account_info.server}")
            print(f"  - Balance: {account_info.balance}")
            print(f"  - Equity: {account_info.equity}")
        else:
            print("[ERROR] MT5 terminal is running but not logged in")
    else:
        print("[ERROR] MT5 terminal_info() returned None - terminal may not be running")
        print("  Attempting to initialize...")
        
        # Try to initialize without path (auto-detect)
        if mt5.initialize():
            print("[OK] MT5 initialized successfully (auto-detect)")
            account_info = mt5.account_info()
            if account_info:
                print(f"[OK] Account logged in: {account_info.login} on {account_info.server}")
            else:
                print("[ERROR] Initialized but not logged in")
        else:
            error = mt5.last_error()
            print(f"[ERROR] MT5 initialization failed")
            print(f"  Error: {error}")
            
            # Try with common path
            common_paths = [
                r"C:\Program Files\MetaTrader 5 IC Markets Global\terminal64.exe",
                r"C:\Program Files\MetaTrader 5\terminal64.exe",
            ]
            for path in common_paths:
                print(f"  Trying path: {path}")
                if mt5.initialize(path=path):
                    print(f"[OK] MT5 initialized with path: {path}")
                    account_info = mt5.account_info()
                    if account_info:
                        print(f"[OK] Account logged in: {account_info.login} on {account_info.server}")
                    break
                else:
                    error = mt5.last_error()
                    print(f"  [ERROR] Failed: {error}")
    
    mt5.shutdown()
    
except ImportError as e:
    print(f"[ERROR] Failed to import MetaTrader5: {e}")
    print("  Install with: pip install MetaTrader5")
except Exception as e:
    print(f"[ERROR] Error: {e}")
    import traceback
    traceback.print_exc()

