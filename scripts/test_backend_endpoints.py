"""
Test backend endpoints to verify they work
"""
import requests
import json

BASE_URL = "http://localhost:8081"

print("=" * 60)
print("Testing Backend Endpoints")
print("=" * 60)

# Test 1: Health check
print("\n1. Testing health endpoint...")
try:
    r = requests.get(f"{BASE_URL}/health")
    print(f"   Status: {r.status_code}")
    print(f"   Response: {r.json()}")
except Exception as e:
    print(f"   ❌ Error: {e}")

# Test 2: Public tick endpoint
print("\n2. Testing public tick endpoint (XAUUSD)...")
try:
    r = requests.get(f"{BASE_URL}/api/public/market-data/XAUUSD/tick")
    print(f"   Status: {r.status_code}")
    if r.status_code == 200:
        data = r.json()
        print(f"   ✅ Bid: {data.get('bid')}, Ask: {data.get('ask')}")
    else:
        print(f"   Response: {r.text[:200]}")
except Exception as e:
    print(f"   ❌ Error: {e}")

# Test 3: Public candles endpoint
print("\n3. Testing public candles endpoint (XAUUSD, M1, 10)...")
try:
    r = requests.get(f"{BASE_URL}/api/public/market-data/XAUUSD/candles?timeframe=M1&count=10")
    print(f"   Status: {r.status_code}")
    if r.status_code == 200:
        data = r.json()
        candles = data.get('candles', [])
        print(f"   ✅ Got {len(candles)} candles")
        if candles:
            last = candles[-1]
            print(f"   Last candle: O={last.get('open')}, H={last.get('high')}, L={last.get('low')}, C={last.get('close')}")
    else:
        print(f"   Response: {r.text[:200]}")
except Exception as e:
    print(f"   ❌ Error: {e}")

# Test 4: Try EURUSD
print("\n4. Testing public tick endpoint (EURUSD)...")
try:
    r = requests.get(f"{BASE_URL}/api/public/market-data/EURUSD/tick")
    print(f"   Status: {r.status_code}")
    if r.status_code == 200:
        data = r.json()
        print(f"   ✅ Bid: {data.get('bid')}, Ask: {data.get('ask')}")
    else:
        print(f"   Response: {r.text[:200]}")
except Exception as e:
    print(f"   ❌ Error: {e}")

print("\n" + "=" * 60)
print("Test complete!")
print("=" * 60)

