#!/usr/bin/env python3
"""
Read live market data from Redis
Test Redis connection and data availability
"""

import redis
import json
from datetime import datetime

def test_redis_connection(port=6380):
    """Test Redis connection"""
    try:
        r = redis.Redis(host='localhost', port=port, decode_responses=True)
        r.ping()
        print(f"✅ Redis connected on port {port}")
        return r
    except:
        print(f"❌ Redis not available on port {port}")
        return None

def get_btc_quote(r):
    """Get latest BTC/USD quote"""
    stream_key = 'alpaca_quotes_BTC/USD'
    
    try:
        # Get latest message
        messages = r.xrevrange(stream_key, count=1)
        
        if messages:
            msg_id, data = messages[0]
            
            bid = float(data.get('bid_price', 0))
            ask = float(data.get('ask_price', 0))
            spread = ask - bid
            timestamp = data.get('timestamp_exchange', 'N/A')
            
            print(f"\n📊 BTC/USD Latest Quote:")
            print(f"  Time: {timestamp}")
            print(f"  Bid: ${bid:,.2f}")
            print(f"  Ask: ${ask:,.2f}")
            print(f"  Spread: ${spread:.2f}")
            
            return True
        else:
            print(f"⚠️ No data in stream {stream_key}")
            return False
            
    except Exception as e:
        print(f"❌ Error reading stream: {e}")
        return False

def list_available_streams(r):
    """List all available streams"""
    
    print("\n📋 Available Streams:")
    
    # Look for alpaca streams
    keys = r.keys('alpaca_*')
    
    if keys:
        for key in sorted(keys)[:20]:  # Show first 20
            length = r.xlen(key)
            print(f"  {key}: {length:,} messages")
    else:
        print("  No alpaca_* streams found")
        
    return len(keys) > 0

def monitor_btc(r, duration=10):
    """Monitor BTC/USD for a few seconds"""
    
    print(f"\n🔴 Monitoring BTC/USD for {duration} seconds...")
    
    stream_key = 'alpaca_quotes_BTC/USD'
    streams = {stream_key: '$'}
    
    import time
    start = time.time()
    count = 0
    
    try:
        while time.time() - start < duration:
            # Read with 1 second timeout
            result = r.xread(streams, block=1000)
            
            for stream_name, messages in result:
                for msg_id, data in messages:
                    bid = float(data.get('bid_price', 0))
                    ask = float(data.get('ask_price', 0))
                    
                    if count % 5 == 0:  # Print every 5th
                        print(f"  BTC: ${bid:,.2f} / ${ask:,.2f}")
                        
                    count += 1
                    streams[stream_name] = msg_id
                    
    except KeyboardInterrupt:
        print("\n  Stopped")
        
    print(f"✅ Received {count} quotes")
    return count > 0

def main():
    print("""
    ==========================================
    Redis Market Data Test
    ==========================================
    """)
    
    # Try port 6380 first (as mentioned in your note)
    r = test_redis_connection(6380)
    
    if not r:
        # Try default port
        r = test_redis_connection(6379)
        
    if not r:
        print("\n❌ Cannot connect to Redis")
        print("Please ensure Redis is running:")
        print("  docker run -d -p 6380:6379 redis:latest")
        return
        
    # List available streams
    has_streams = list_available_streams(r)
    
    if not has_streams:
        print("\n⚠️ No market data streams found")
        print("Make sure the data feeder is running")
        return
        
    # Get latest BTC quote
    has_btc = get_btc_quote(r)
    
    if has_btc:
        # Monitor for a bit
        monitor_btc(r, duration=5)
    else:
        print("\n⚠️ No BTC/USD data available")
        print("The market might be closed or data feeder not running")
        
    print("\n✅ Redis test complete")

if __name__ == "__main__":
    main()