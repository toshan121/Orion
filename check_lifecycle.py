#!/usr/bin/env python3
"""
Quick check of what lifecycle components are active
"""

import requests
import pymongo
import redis
import json
from datetime import datetime, timezone

def check_lifecycle():
    """Check what components are responding"""
    
    print("\n" + "="*60)
    print("LIFECYCLE COMPONENT CHECK")
    print("="*60)
    
    # 1. Check server endpoints
    print("\n1. SERVER ENDPOINTS:")
    endpoints = [
        ("/api/status", "Server Status"),
        ("/api/daily-summary", "Daily Summary"),
        ("/test/risk", "Risk Manager"),
        ("/test/sor", "SOR"),
        ("/test/tca", "TCA")
    ]
    
    for endpoint, name in endpoints:
        try:
            resp = requests.get(f"http://localhost:8000{endpoint}", timeout=2)
            print(f"   ✅ {name}: {resp.status_code}")
        except Exception as e:
            print(f"   ❌ {name}: {str(e)[:50]}")
    
    # 2. Check MongoDB collections
    print("\n2. MONGODB COLLECTIONS:")
    mongo_client = pymongo.MongoClient('mongodb://admin:gapmining123@localhost:27017/')
    db = mongo_client['orion']
    
    collections_to_check = [
        'signals',
        'orders', 
        'position_sizing',
        'risk_checks',
        'order_adjustments',
        'executions',
        'tca_analysis',
        'alerts',
        'system_logs'
    ]
    
    for coll_name in collections_to_check:
        count = db[coll_name].count_documents({})
        recent = db[coll_name].find_one({}, sort=[('timestamp', -1)])
        if recent and 'timestamp' in recent:
            try:
                ts = recent['timestamp']
                # Make timezone-aware if needed
                if ts.tzinfo is None:
                    ts = ts.replace(tzinfo=timezone.utc)
                age = (datetime.now(timezone.utc) - ts).total_seconds()
                print(f"   • {coll_name}: {count} docs (last: {age:.0f}s ago)")
            except:
                print(f"   • {coll_name}: {count} docs")
        else:
            print(f"   • {coll_name}: {count} docs")
    
    # 3. Check Redis
    print("\n3. REDIS DATA:")
    r = redis.Redis(host='localhost', port=6380, decode_responses=True)
    
    # Check for crypto prices
    cryptos = ['BTCUSD', 'ETHUSD', 'SOLUSD']
    for symbol in cryptos:
        price_data = r.get(f"price:{symbol}")
        if price_data:
            data = json.loads(price_data)
            print(f"   • {symbol}: ${data.get('bid', 0):.2f} / ${data.get('ask', 0):.2f}")
        else:
            print(f"   • {symbol}: No data")
    
    print("\n" + "="*60)

if __name__ == "__main__":
    check_lifecycle()