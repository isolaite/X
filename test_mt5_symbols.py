#!/usr/bin/env python3
import os
import sys
sys.path.append('backend')
sys.path.append('core')

# Set demo credentials (you'll need to replace with actual ones)
os.environ['MT5_LOGIN'] = 'YOUR_LOGIN'
os.environ['MT5_PASSWORD'] = 'YOUR_PASSWORD'
os.environ['MT5_SERVER'] = 'ICMarketsSC-Demo'

from core.mt5_adapter import MT5Adapter
import logging
logging.basicConfig(level=logging.INFO)

def test_mt5_symbols():
    adapter = MT5Adapter()

    print("Testing MT5 connection and symbol availability...")

    if adapter.connect():
        print('Connected to MT5 successfully')

        # Test XAUUSD directly
        print('Testing XAUUSD...')
        rates = adapter.get_rates('XAUUSD', 1, 10)
        if rates and len(rates) > 0:
            print(f'Got {len(rates)} XAUUSD candles')
            print(f'   Sample: time={rates[0].time}, open={rates[0].open}, close={rates[0].close}')
        else:
            print('XAUUSD get_rates returned no data')

        # Test some other common symbols
        test_symbols = ['EURUSD', 'GBPUSD', 'USDJPY']
        for symbol in test_symbols:
            rates = adapter.get_rates(symbol, 1, 5)
            if rates and len(rates) > 0:
                print(f'{symbol}: {len(rates)} candles available')
            else:
                print(f'{symbol}: no data')

        adapter.disconnect()
    else:
        print('Failed to connect to MT5')
        print('Make sure MT5 is running and credentials are correct')

if __name__ == '__main__':
    test_mt5_symbols()
