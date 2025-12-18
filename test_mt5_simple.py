#!/usr/bin/env python3
"""
Simple MT5 availability test
Run this after restarting MT5 terminal
"""
import sys
import os

# Add backend to path for imports
backend_path = os.path.join(os.path.dirname(__file__), 'backend')
sys.path.insert(0, backend_path)

def test_mt5():
    try:
        import MetaTrader5 as mt5
        print("[OK] MetaTrader5 package is installed")

        print("\nTesting MT5 initialization...")
        if mt5.initialize():
            print("[OK] MT5 terminal found and initialized")

            account_info = mt5.account_info()
            if account_info:
                print(f"[OK] MT5 is logged in: Account {account_info.login} | Server: {account_info.server}")
                print(f"     Balance: {account_info.balance}")
                print(f"     Equity: {account_info.equity}")

                # Test getting some data
                print("\nTesting data retrieval...")
                rates = mt5.copy_rates_from_pos("XAUUSD", mt5.TIMEFRAME_M1, 0, 5)
                if rates is not None and len(rates) > 0:
                    print(f"[OK] Successfully retrieved {len(rates)} XAUUSD M1 candles")
                    print(f"     Latest time: {rates[-1]['time']}")
                else:
                    print("[WARN] Could not retrieve XAUUSD data")

            else:
                print("[WARN] MT5 terminal is running but not logged in")
                print("       Please log in to your MT5 account")

            mt5.shutdown()
            print("\n[SUCCESS] MT5 test completed successfully")
            return True

        else:
            error = mt5.last_error()
            print(f"[FAIL] MT5 initialization failed: {error}")
            print("\nTroubleshooting:")
            print("  1. Make sure MT5 terminal is running")
            print("  2. Make sure you're logged in to MT5")
            print("  3. Try restarting MT5 terminal")
            print("  4. Check that MT5 path is correct")
            return False

    except ImportError:
        print("[FAIL] MetaTrader5 package not installed")
        print("       Make sure you're running this with the virtual environment Python:")
        print("       Run: .\\venv\\Scripts\\python.exe test_mt5_simple.py")
        return False
    except Exception as e:
        print(f"[ERROR] Unexpected error: {e}")
        return False

if __name__ == "__main__":
    print("=" * 50)
    print("MT5 Connectivity Test")
    print("=" * 50)
    success = test_mt5()
    print("=" * 50)
    if success:
        print("Test PASSED - MT5 should work with the backend")
        print("Now restart your backend server and try the frontend")
    else:
        print("Test FAILED - Fix MT5 issues before testing backend")
        print("Make sure MT5 terminal is running and logged in")
    print("=" * 50)
