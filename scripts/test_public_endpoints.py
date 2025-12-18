"""
Test public market data endpoints
"""
import requests
import json

BASE_URL = "http://localhost:8081"

def test_public_tick():
    """Test public tick endpoint."""
    print("\n=== Testing Public Tick Endpoint ===")
    
    symbols = ['XAUUSD', 'EURUSD', 'BTCUSD']
    
    for symbol in symbols:
        url = f"{BASE_URL}/api/public/market-data/{symbol}/tick"
        print(f"\nGET {url}")
        
        try:
            response = requests.get(url)
            print(f"Status: {response.status_code}")
            
            if response.status_code == 200:
                data = response.json()
                print(f"✅ {symbol}: Bid={data['bid']:.4f}, Ask={data['ask']:.4f}")
            else:
                print(f"❌ Error: {response.text}")
        except Exception as e:
            print(f"❌ Exception: {e}")

def test_public_candles():
    """Test public candles endpoint."""
    print("\n=== Testing Public Candles Endpoint ===")
    
    tests = [
        ('XAUUSD', 'M1', 10),
        ('EURUSD', 'H1', 24),
        ('BTCUSD', 'D1', 7),
    ]
    
    for symbol, timeframe, count in tests:
        url = f"{BASE_URL}/api/public/market-data/{symbol}/candles?timeframe={timeframe}&count={count}"
        print(f"\nGET {url}")
        
        try:
            response = requests.get(url)
            print(f"Status: {response.status_code}")
            
            if response.status_code == 200:
                data = response.json()
                candles = data.get('candles', [])
                print(f"✅ {symbol} ({timeframe}): Got {len(candles)} candles")
                if candles:
                    last = candles[-1]
                    print(f"   Last: O={last['open']:.2f}, H={last['high']:.2f}, L={last['low']:.2f}, C={last['close']:.2f}")
            else:
                print(f"❌ Error: {response.text}")
        except Exception as e:
            print(f"❌ Exception: {e}")

if __name__ == "__main__":
    print("Testing Public Market Data Endpoints")
    print("=" * 50)
    
    test_public_tick()
    test_public_candles()
    
    print("\n" + "=" * 50)
    print("✅ Test complete!")

