#!/usr/bin/env python3
"""
Read Redis Market Data with Proper Timezone Handling
- Crypto: Display in UTC
- Stocks: Convert to ET
"""

import redis
import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from datetime import datetime
from services.common.timezone_handler import MarketTimezone

def check_redis_data():
    """Check Redis data with proper timezone handling"""
    
    r = redis.Redis(host='localhost', port=6380, decode_responses=True)
    
    print("=" * 70)
    print("MARKET DATA STATUS WITH TIMEZONE HANDLING")
    print("=" * 70)
    
    # Get all quote streams
    keys = r.keys('alpaca_quotes_*')
    
    if not keys:
        print("❌ No market data streams found")
        return
        
    # Separate crypto and stocks
    crypto_symbols = []
    stock_symbols = []
    
    for key in sorted(keys):
        symbol = key.replace('alpaca_quotes_', '')
        
        # Determine asset type
        if symbol.endswith('USD') and not symbol.startswith('USD'):
            # Crypto pairs like BTCUSD, ETHUSD
            crypto_symbols.append(symbol)
        else:
            # Regular stocks
            stock_symbols.append(symbol)
            
    # Display crypto data (UTC)
    if crypto_symbols:
        print("\n🔷 CRYPTO DATA (24/7 - UTC)")
        print("-" * 70)
        print(f"{'Symbol':<10} {'Last Update (UTC)':<25} {'Age':<8} {'Bid':<12} {'Ask':<12} {'Spread':<10}")
        print("-" * 70)
        
        for symbol in crypto_symbols[:10]:  # Show first 10
            stream_key = f'alpaca_quotes_{symbol}'
            messages = r.xrevrange(stream_key, count=1)
            
            if messages:
                msg_id, data = messages[0]
                
                timestamp_str = data.get('timestamp_exchange', '')
                bid = float(data.get('bid_price', 0))
                ask = float(data.get('ask_price', 0))
                spread = ask - bid
                spread_bps = (spread / ((bid + ask) / 2)) * 10000 if bid > 0 else 0
                
                if timestamp_str:
                    # Parse and display in UTC
                    dt = MarketTimezone.parse_timestamp(timestamp_str, 'crypto')
                    display_time = dt.strftime('%Y-%m-%d %H:%M:%S')
                    age_sec, age_str = MarketTimezone.get_data_age(timestamp_str, 'crypto')
                    
                    # Color code based on age
                    if age_sec < 60:
                        status = "🟢"  # Fresh
                    elif age_sec < 300:
                        status = "🟡"  # Recent
                    else:
                        status = "🔴"  # Stale
                        
                    print(f"{symbol:<10} {display_time:<25} {status} {age_str:<6} ${bid:<11.2f} ${ask:<11.2f} {spread_bps:<8.1f}bps")
                    
    # Display stock data (ET)
    if stock_symbols:
        print("\n📈 STOCK DATA (Market Hours - ET)")
        print("-" * 70)
        
        # Check market status
        stock_info = MarketTimezone.get_session_info('stock')
        print(f"Market Status: {stock_info['session']} - {stock_info['current_time']}")
        
        if not stock_info['is_open'] and 'hours_until_open' in stock_info:
            print(f"Next Open: {stock_info['next_open']} ({stock_info['hours_until_open']:.1f} hours)")
            
        print("-" * 70)
        print(f"{'Symbol':<10} {'Last Update (ET)':<25} {'Age':<8} {'Bid':<12} {'Ask':<12} {'Spread':<10}")
        print("-" * 70)
        
        for symbol in stock_symbols[:10]:  # Show first 10
            stream_key = f'alpaca_quotes_{symbol}'
            messages = r.xrevrange(stream_key, count=1)
            
            if messages:
                msg_id, data = messages[0]
                
                timestamp_str = data.get('timestamp_exchange', '')
                bid = float(data.get('bid_price', 0))
                ask = float(data.get('ask_price', 0))
                spread = ask - bid
                spread_bps = (spread / ((bid + ask) / 2)) * 10000 if bid > 0 else 0
                
                if timestamp_str:
                    # Parse and convert to ET
                    dt = MarketTimezone.parse_timestamp(timestamp_str, 'stock')
                    display_time = dt.strftime('%Y-%m-%d %H:%M:%S')
                    age_sec, age_str = MarketTimezone.get_data_age(timestamp_str, 'stock')
                    
                    # Color code based on age
                    if age_sec < 60:
                        status = "🟢"  # Fresh
                    elif age_sec < 300:
                        status = "🟡"  # Recent
                    else:
                        status = "🔴"  # Stale
                        
                    print(f"{symbol:<10} {display_time:<25} {status} {age_str:<6} ${bid:<11.2f} ${ask:<11.2f} {spread_bps:<8.1f}bps")
                    
    # Summary
    print("\n" + "=" * 70)
    print("SUMMARY")
    print("=" * 70)
    
    total_crypto = len(crypto_symbols)
    total_stocks = len(stock_symbols)
    
    print(f"Total Crypto Pairs: {total_crypto} (Trading 24/7 in UTC)")
    print(f"Total Stock Symbols: {total_stocks} (Trading in ET market hours)")
    
    # Get freshness stats
    fresh_count = 0
    stale_count = 0
    
    for symbols, asset_type in [(crypto_symbols, 'crypto'), (stock_symbols, 'stock')]:
        for symbol in symbols:
            stream_key = f'alpaca_quotes_{symbol}'
            messages = r.xrevrange(stream_key, count=1)
            
            if messages:
                msg_id, data = messages[0]
                timestamp_str = data.get('timestamp_exchange', '')
                
                if timestamp_str:
                    age_sec, _ = MarketTimezone.get_data_age(timestamp_str, asset_type)
                    if age_sec < 300:  # Less than 5 minutes
                        fresh_count += 1
                    else:
                        stale_count += 1
                        
    print(f"\nData Freshness:")
    print(f"  Fresh (<5min): {fresh_count}")
    print(f"  Stale (>5min): {stale_count}")
    
    # Trading recommendations
    print("\n📊 TRADING RECOMMENDATIONS")
    print("-" * 70)
    
    if crypto_symbols and any(s in crypto_symbols for s in ['ETHUSD', 'BTCUSD', 'SOLUSD']):
        print("✅ Crypto trading available 24/7")
        print("   Recommended pairs: ETHUSD, BTCUSD, SOLUSD")
        
    if stock_info['is_open']:
        print(f"✅ Stock market is OPEN ({stock_info['session']})")
        if stock_info['session'] == 'PRE_MARKET':
            print("   ⚠️ Pre-market: Expect wide spreads")
        elif stock_info['session'] == 'AFTER_HOURS':
            print("   ⚠️ After-hours: Limited liquidity")
    else:
        print(f"❌ Stock market is CLOSED")
        if 'hours_until_open' in stock_info:
            print(f"   Opens in {stock_info['hours_until_open']:.1f} hours")
            
def monitor_with_tz(symbol: str, duration: int = 30):
    """Monitor a symbol with proper timezone display"""
    
    r = redis.Redis(host='localhost', port=6380, decode_responses=True)
    
    # Determine asset type
    if symbol.endswith('USD') and not symbol.startswith('USD'):
        asset_type = 'crypto'
        tz_label = 'UTC'
    else:
        asset_type = 'stock'
        tz_label = 'ET'
        
    print(f"\n📊 Monitoring {symbol} ({tz_label}) for {duration} seconds...")
    print("=" * 60)
    
    stream_key = f'alpaca_quotes_{symbol}'
    
    # Get last message ID
    messages = r.xrevrange(stream_key, count=1)
    if messages:
        last_id = messages[0][0]
    else:
        last_id = '$'
        
    streams = {stream_key: last_id}
    
    import time
    start_time = time.time()
    count = 0
    
    try:
        while time.time() - start_time < duration:
            # Read with timeout
            result = r.xread(streams, block=1000)
            
            for stream_name, messages in result:
                for msg_id, data in messages:
                    timestamp_str = data.get('timestamp_exchange', '')
                    bid = float(data.get('bid_price', 0))
                    ask = float(data.get('ask_price', 0))
                    
                    if timestamp_str:
                        dt = MarketTimezone.parse_timestamp(timestamp_str, asset_type)
                        display_time = MarketTimezone.format_display_time(dt, asset_type)
                        
                        print(f"{display_time}: Bid=${bid:.2f} Ask=${ask:.2f}")
                        count += 1
                        
                    streams[stream_name] = msg_id
                    
            # If no new data, show waiting message every 5 seconds
            if count == 0 and int(time.time() - start_time) % 5 == 0:
                print(f"  Waiting for new data... ({int(time.time() - start_time)}s)")
                
    except KeyboardInterrupt:
        print("\nStopped by user")
        
    print(f"\n✅ Received {count} updates")

if __name__ == "__main__":
    import sys
    
    if len(sys.argv) > 1:
        if sys.argv[1] == "monitor":
            symbol = sys.argv[2] if len(sys.argv) > 2 else "ETHUSD"
            duration = int(sys.argv[3]) if len(sys.argv) > 3 else 30
            monitor_with_tz(symbol, duration)
        else:
            check_redis_data()
    else:
        check_redis_data()