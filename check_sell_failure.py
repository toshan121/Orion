#!/usr/bin/env python3
"""
CHECK SELL FAILURE REASON
Get the exact error message for why SELL orders fail
"""

import sys
import time
import redis
import json
import uuid
from datetime import datetime
from pymongo import MongoClient

sys.path.append('/Users/toshan/PycharmProjects/Orion')
from services.market_data.alpaca_realtime_prices import get_realtime_price

# Connect to MongoDB to check error logs
mongo = MongoClient('mongodb://localhost:27017/')
db = mongo['orion']

# Test a SELL order and capture the exact error
symbol = 'QQQ'
order_id = f"test_sell_{uuid.uuid4()}"

# Get real price
try:
    current_price = get_realtime_price(symbol)
    print(f"📊 Real-time price for {symbol}: ${current_price:.2f}")
except:
    current_price = 575.0

# Create SELL order
order = {
    "parent_order_id": order_id,
    "child_order_id": f"child_{uuid.uuid4()}",
    "symbol": symbol,
    "side": "SELL",
    "quantity": 1,
    "venue": "IB_MARKETABLE_LIMIT",
    "order_params": {
        "type": "MARKETABLE_LIMIT",
        "urgency": "urgent"
    }
}

# Send via Redis
r = redis.Redis(host='localhost', port=6379, decode_responses=True)

message = {
    "type": "execution_order",
    "data": order
}

print(f"\n📤 Sending SELL order for {symbol}")
print(f"   Order ID: {order_id}")
r.publish("orion:execution_orders", json.dumps(message))

# Monitor for response
print("\n⏳ Monitoring for response and error details...")
pubsub = r.pubsub()
pubsub.subscribe("orion:broker_events")

start = time.time()
error_msg = None
status = None

for msg in pubsub.listen():
    if msg['type'] == 'message':
        try:
            data = json.loads(msg['data'])
            if 'data' in data:
                event = data['data']
                if event.get('order_id') == order_id:
                    status = event.get('status')
                    error_msg = event.get('error_message', 'No error message provided')
                    print(f"\n📨 Event received:")
                    print(f"   Status: {status}")
                    print(f"   Action: {event.get('action')}")
                    if error_msg and error_msg != 'No error message provided':
                        print(f"   Error: {error_msg}")
                    if status in ['FAILED', 'ERROR', 'SUCCESS']:
                        break
        except Exception as e:
            print(f"  Parse error: {e}")
    
    if time.time() - start > 10:
        print("⏰ Timeout after 10 seconds")
        break

pubsub.unsubscribe()

# Check MongoDB for more details
print("\n🔍 Checking MongoDB for trade details...")
time.sleep(1)  # Give it a moment to write to DB

# Check trades collection
trade = db.trades.find_one({'_id': order_id})
if trade:
    print(f"\n📄 Trade record found:")
    print(f"   Status: {trade.get('status')}")
    print(f"   Error: {trade.get('error_message', 'None')}")
    print(f"   Requested Qty: {trade.get('requested_quantity')}")
    print(f"   Filled Qty: {trade.get('filled_quantity', 0)}")

# Check system logs
log = db.system_logs.find_one({'order_id': order_id})
if log:
    print(f"\n📝 System log found:")
    print(f"   Message: {log.get('message')}")
    print(f"   Details: {log.get('details')}")

# Check IB specific error codes
if error_msg:
    print(f"\n❌ SELL FAILURE REASON:")
    print(f"   {error_msg}")
    
    if "201" in str(error_msg) or "not allowed" in str(error_msg).lower():
        print("\n💡 EXPLANATION: IB Error 201 - Order rejected, no security definition found")
        print("   This means we're trying to SELL but have no position to sell")
        print("   IB paper trading does NOT allow short selling by default")
    elif "position" in str(error_msg).lower() or "insufficient" in str(error_msg).lower():
        print("\n💡 EXPLANATION: No position available to sell")
        print("   Cannot sell what we don't own (no short selling configured)")
    else:
        print(f"\n💡 Error needs investigation: {error_msg}")

print(f"\n✅ Check complete in {time.time() - start:.1f}s")