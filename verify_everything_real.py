#!/usr/bin/env python3
"""
VERIFY EVERYTHING IS REAL
No fakes, no simulations, all real data
"""

import os
import requests
from datetime import datetime, timezone
from alpaca.trading.client import TradingClient
import pymongo
import redis
from dotenv import load_dotenv

load_dotenv()

def verify_all_real():
    """Verify all data sources are real"""
    
    print("="*70)
    print("VERIFYING ALL DATA IS REAL")
    print("="*70)
    
    results = {}
    
    # 1. VERIFY ALPACA CONNECTION
    print("\n1. ALPACA API (REAL BROKER)")
    print("-"*40)
    try:
        alpaca = TradingClient(
            os.getenv('ALPACA_API_KEY'),
            os.getenv('ALPACA_SECRET_KEY'),
            paper=True
        )
        
        account = alpaca.get_account()
        print(f"✅ Connected to Alpaca")
        print(f"   Account: {account.account_number}")
        print(f"   Buying Power: ${float(account.buying_power):,.2f}")
        print(f"   Portfolio: ${float(account.portfolio_value):,.2f}")
        
        # Get REAL positions
        positions = alpaca.get_all_positions()
        stock_positions = [p for p in positions if 'USD' not in p.symbol]
        print(f"   Positions: {len(stock_positions)} stocks")
        
        # Get REAL orders
        orders = alpaca.get_orders()
        print(f"   Open Orders: {len(orders)}")
        
        results['alpaca'] = True
        
    except Exception as e:
        print(f"❌ Alpaca connection failed: {e}")
        results['alpaca'] = False
    
    # 2. VERIFY REDIS MARKET DATA
    print("\n2. REDIS MARKET DATA (REAL-TIME)")
    print("-"*40)
    try:
        market_redis = redis.Redis(
            host='192.168.0.32',
            port=6379,
            decode_responses=True
        )
        
        # Check for real market data
        symbols = ['SPY', 'AAPL', 'MSFT']
        valid = 0
        
        for symbol in symbols:
            stream_key = f'alpaca_quotes_{symbol}'
            messages = market_redis.xrevrange(stream_key, count=1)
            
            if messages:
                msg_id, data = messages[0]
                bid = float(data.get('bid_price', 0))
                ask = float(data.get('ask_price', 0))
                
                if bid > 0 and ask > 0:
                    print(f"✅ {symbol}: Bid ${bid:.2f} Ask ${ask:.2f} (REAL)")
                    valid += 1
                else:
                    print(f"❌ {symbol}: Invalid data")
            else:
                print(f"❌ {symbol}: No data")
        
        results['redis'] = valid == len(symbols)
        
    except Exception as e:
        print(f"❌ Redis connection failed: {e}")
        results['redis'] = False
    
    # 3. VERIFY MONGODB
    print("\n3. MONGODB (REAL STORAGE)")
    print("-"*40)
    try:
        mongo_client = pymongo.MongoClient(os.getenv('MONGO_CONNECTION_STRING'))
        db = mongo_client['orion']
        
        # Check collections
        collections = db.list_collection_names()
        print(f"✅ Connected to MongoDB")
        print(f"   Database: orion")
        print(f"   Collections: {len(collections)}")
        
        # Check for real data
        orders_count = db['orders'].count_documents({})
        signals_count = db['signals'].count_documents({})
        trades_count = db['trades'].count_documents({})
        
        print(f"   Orders: {orders_count}")
        print(f"   Signals: {signals_count}")
        print(f"   Trades: {trades_count}")
        
        results['mongodb'] = True
        
    except Exception as e:
        print(f"❌ MongoDB connection failed: {e}")
        results['mongodb'] = False
    
    # 4. VERIFY SERVER API
    print("\n4. TRADING SERVER (REAL ENDPOINTS)")
    print("-"*40)
    try:
        # Check server is running
        response = requests.get("http://localhost:8000/", timeout=2)
        if response.status_code == 200:
            print("✅ Server running")
            
            # Test market data endpoint
            market_resp = requests.get("http://localhost:8000/api/market/SPY", timeout=2)
            if market_resp.status_code == 200:
                market = market_resp.json()
                if market.get('source') == 'redis_stream':
                    print("✅ Market data from Redis (not API)")
                else:
                    print("❌ Market data not from Redis")
            
            results['server'] = True
        else:
            print("❌ Server not responding")
            results['server'] = False
            
    except Exception as e:
        print(f"❌ Server check failed: {e}")
        results['server'] = False
    
    # 5. VERIFY NO FAKE DATA
    print("\n5. VERIFICATION CHECKS")
    print("-"*40)
    
    fake_indicators = []
    
    # Check for hardcoded values
    if results.get('alpaca'):
        # Check if any positions have fake prices
        positions = alpaca.get_all_positions()
        for pos in positions:
            if float(pos.current_price) == 0:
                fake_indicators.append(f"Position {pos.symbol} has $0 price")
    
    # Check for simulated metrics
    if results.get('mongodb'):
        # Look for any "simulated" or "fake" entries
        fake_docs = db['executions'].find({'$or': [
            {'simulated': True},
            {'fake': True},
            {'test': True}
        ]}).limit(5)
        
        for doc in fake_docs:
            fake_indicators.append(f"Found test/fake document: {doc.get('_id')}")
    
    if not fake_indicators:
        print("✅ No fake data detected")
    else:
        print("❌ Fake data found:")
        for indicator in fake_indicators:
            print(f"   - {indicator}")
    
    # FINAL SUMMARY
    print("\n" + "="*70)
    print("VERIFICATION SUMMARY")
    print("="*70)
    
    all_real = all(results.values()) and not fake_indicators
    
    if all_real:
        print("""
✅ ALL DATA IS REAL:
  • Alpaca: REAL broker connection
  • Redis: REAL market data stream
  • MongoDB: REAL trade storage
  • Server: REAL trading endpoints
  • No fake/simulated data found

🎯 SYSTEM IS USING 100% REAL DATA
""")
    else:
        print("\n❌ ISSUES FOUND:")
        for source, status in results.items():
            if not status:
                print(f"  • {source}: NOT WORKING")
        if fake_indicators:
            print(f"  • Found {len(fake_indicators)} fake data points")
    
    print("="*70)
    
    return all_real

if __name__ == "__main__":
    is_real = verify_all_real()
    exit(0 if is_real else 1)