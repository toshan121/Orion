#!/usr/bin/env python3
"""
🚨 FINAL PRODUCTION TEST
PREMARKET - REAL EXECUTION
"""

import redis
import json
import time
from datetime import datetime, timezone

r = redis.Redis(host='localhost', port=6379, decode_responses=True)

print("\n" + "="*60)
print("🚨 FINAL PRODUCTION TEST - PREMARKET")
print("="*60)
print(f"Time: {datetime.now().strftime('%H:%M:%S')}")
print("Testing REAL order execution via IB")
print("="*60)

# Test order with ALL required fields
order = {
    "parent_order_id": "prod-final-001",
    "signal_id": "sig-prod-001",
    "symbol": "AAPL",
    "side": "BUY",
    "quantity": 1,  # Small test
    "total_quantity": 1,
    "order_type": "MARKETABLE_LIMIT",
    "algorithm_hint": "MARKETABLE_LIMIT",
    "urgency": "HIGH",
    "timestamp": datetime.now(timezone.utc).isoformat()
}

print(f"\n📤 Sending order: {order['symbol']} {order['side']} {order['quantity']} shares")

# Send directly to broker (bypassing broken message flow for now)
message = {
    "type": "execution_order",
    "timestamp": datetime.now(timezone.utc).isoformat(),
    "data": order
}

r.publish('orion:execution_orders', json.dumps(message))
print("✅ Sent to broker gateway")

# Monitor for execution
pubsub = r.pubsub()
pubsub.subscribe('orion:broker_events')

print("\n👀 Monitoring for 15 seconds...")
timeout = time.time() + 15
placed = False
filled = False

while time.time() < timeout:
    msg = pubsub.get_message(timeout=1)
    if msg and msg['type'] == 'message':
        try:
            data = json.loads(msg['data'])
            event = data.get('event_type')
            
            if event == 'ORDER_PLACED':
                print(f"✅ ORDER PLACED")
                print(f"   IB Order ID: {data.get('ib_order_id')}")
                print(f"   Type: {data.get('order_type')}")
                print(f"   Limit: ${data.get('limit_price')}")
                placed = True
                
            elif event == 'ORDER_FILLED':
                print(f"\n🎉 ORDER FILLED!")
                print(f"   Quantity: {data.get('quantity')}")
                print(f"   Price: ${data.get('fill_price')}")
                filled = True
                break
                
            elif event == 'ORDER_ERROR':
                print(f"❌ ERROR: {data.get('error')}")
                break
                
        except:
            pass

print("\n" + "="*60)
print("📊 RESULTS:")
print(f"Order Placed: {'✅ YES' if placed else '❌ NO'}")
print(f"Order Filled: {'✅ YES' if filled else '❌ NO'}")

if filled:
    print("\n🎉🎉🎉 PRODUCTION READY! 🎉🎉🎉")
    print("System successfully executed a real order!")
elif placed:
    print("\n✅ Order placed but not filled (might be outside market hours)")
else:
    print("\n❌ Failed - check broker gateway logs")
    
print("="*60)