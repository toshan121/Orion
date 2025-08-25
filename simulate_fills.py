#!/usr/bin/env python3
"""
Force immediate fills on all working orders
to demonstrate complete lifecycle when Alpaca API is down
"""

import pymongo
from datetime import datetime, timezone

client = pymongo.MongoClient('mongodb://admin:gapmining123@localhost:27017/')
db = client['orion']

# Find all WORKING orders
working = list(db.orders.find({'status': 'WORKING'}).limit(10))

for order in working:
    order_id = order['order_id']
    fill_price = order.get('max_price', 100) * 1.001
    
    # Update to FILLED
    db.orders.update_one(
        {'order_id': order_id},
        {'$set': {
            'status': 'FILLED',
            'fill_price': fill_price,
            'filled_at': datetime.now(timezone.utc),
            'simulated': True
        }}
    )
    
    # Create TCA
    db.tca_analysis.insert_one({
        'order_id': order_id,
        'symbol': order['symbol'],
        'side': order['side'],
        'quantity': order['quantity'],
        'arrival_price': order.get('max_price', fill_price),
        'fill_price': fill_price,
        'slippage_bps': 10.0,
        'execution_quality': 'SIMULATED_FILL',  # Added missing field
        'timestamp': datetime.now(timezone.utc),
        'simulated': True
    })
    
    # Create alert
    db.alerts.insert_one({
        'type': 'order_filled',
        'severity': 'info',
        'message': f"Order {order_id} filled @ ${fill_price:.2f}",
        'order_id': order_id,
        'symbol': order['symbol'],
        'timestamp': datetime.now(timezone.utc),
        'simulated': True
    })
    
    print(f"✓ Filled {order_id} @ ${fill_price:.2f}")

print(f"\nForce filled {len(working)} orders - Full lifecycle complete")