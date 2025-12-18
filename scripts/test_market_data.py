"""
Test market data service
"""
import sys
from pathlib import Path

# Add project root to path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.market_data_service import get_market_data_service

def test_market_data():
    """Test the market data service."""
    
    service = get_market_data_service()
    
    print(f"Market data service available: {service.is_available()}")
    
    if not service.is_available():
        print("❌ yfinance not installed")
        return
    
    # Test tick data
    print("\n=== Testing Tick Data ===")
    symbols = ['XAUUSD', 'EURUSD', 'BTCUSD']
    
    for symbol in symbols:
        print(f"\nFetching tick for {symbol}...")
        tick = service.get_tick(symbol)
        if tick:
            print(f"  ✅ Bid: {tick['bid']:.4f}, Ask: {tick['ask']:.4f}")
        else:
            print(f"  ❌ No data")
    
    # Test candle data
    print("\n=== Testing Candle Data ===")
    
    print(f"\nFetching candles for XAUUSD (M1, 10 candles)...")
    candles = service.get_candles('XAUUSD', 'M1', 10)
    if candles:
        print(f"  ✅ Got {len(candles)} candles")
        if candles:
            last_candle = candles[-1]
            print(f"  Last candle: O={last_candle['open']:.2f}, H={last_candle['high']:.2f}, L={last_candle['low']:.2f}, C={last_candle['close']:.2f}")
    else:
        print(f"  ❌ No data")
    
    print(f"\nFetching candles for EURUSD (H1, 24 candles)...")
    candles = service.get_candles('EURUSD', 'H1', 24)
    if candles:
        print(f"  ✅ Got {len(candles)} candles")
        if candles:
            last_candle = candles[-1]
            print(f"  Last candle: O={last_candle['open']:.5f}, H={last_candle['high']:.5f}, L={last_candle['low']:.5f}, C={last_candle['close']:.5f}")
    else:
        print(f"  ❌ No data")
    
    print("\n✅ Market data service test complete!")

if __name__ == "__main__":
    test_market_data()

