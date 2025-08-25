#!/usr/bin/env python3
"""Debug historical bars issue"""

import os
from datetime import datetime, timedelta

os.environ['APCA_API_KEY_ID'] = 'PKM16GRC47UFPGPN08S4'
os.environ['APCA_API_SECRET_KEY'] = 'EuMPLk95piKD9k8xnEnGY6cBXoDQEeiq5wijT8Kr'

from alpaca.data.historical import StockHistoricalDataClient
from alpaca.data.requests import StockBarsRequest
from alpaca.data.timeframe import TimeFrame, TimeFrameUnit

client = StockHistoricalDataClient(
    os.environ['APCA_API_KEY_ID'],
    os.environ['APCA_API_SECRET_KEY']
)

symbol = 'SPY'
end_time = datetime.now()
start_time = end_time - timedelta(minutes=10)

print(f'Requesting bars from {start_time} to {end_time}')

request = StockBarsRequest(
    symbol_or_symbols=symbol,
    timeframe=TimeFrame(1, TimeFrameUnit.Minute),
    start=start_time,
    end=end_time
)

try:
    bars = client.get_stock_bars(request)
    
    if symbol in bars:
        bars_list = list(bars[symbol])
        print(f'✅ Got {len(bars_list)} bars')
        if bars_list:
            print(f'   Latest: {bars_list[-1].timestamp} @ ${bars_list[-1].close}')
    else:
        print(f'❌ No bars for {symbol} in response')
        print(f'   Response: {bars}')
except Exception as e:
    print(f'❌ Error: {e}')
    import traceback
    traceback.print_exc()