#!/usr/bin/env python3
"""
Force immediate fills for test orders
"""

import pymongo
from datetime import datetime, timezone

def force_fill_recent_orders():
    """Force fill all recent WORKING orders for testing"""
    client = pymongo.MongoClient('mongodb://admin:gapmining123@localhost:27017/')
    db = client['orion']
    
    # Find recent WORKING orders
    working_orders = list(db.orders.find({'status': 'WORKING'}).limit(20))
    
    filled_count = 0
    tca_count = 0
    alert_count = 0
    
    for order in working_orders:
        # Force fill
        fill_price = order.get('max_price', 100) * 1.001
        
        db.orders.update_one(
            {'_id': order['_id']},
            {'$set': {
                'status': 'FILLED',
                'filled_at': datetime.now(timezone.utc),
                'fill_price': fill_price,
                'simulated': True
            }}
        )
        filled_count += 1
        
        # Create TCA
        db.tca_analysis.insert_one({
            'order_id': order['order_id'],
            'symbol': order['symbol'],
            'side': order['side'],
            'quantity': order['quantity'],
            'arrival_price': order.get('max_price', fill_price),
            'fill_price': fill_price,
            'slippage_bps': 10.0,
            'timestamp': datetime.now(timezone.utc),
            'simulated': True
        })
        tca_count += 1
        
        # Create alert
        db.alerts.insert_one({
            'type': 'order_filled',
            'severity': 'info',
            'message': f"Order {order['order_id']} filled @ ${fill_price:.2f}",
            'order_id': order['order_id'],
            'symbol': order['symbol'],
            'timestamp': datetime.now(timezone.utc),
            'simulated': True
        })
        alert_count += 1
        
        print(f"✓ Force filled: {order['order_id']} @ ${fill_price:.2f}")
    
    print(f"\nForce filled {filled_count} orders")
    print(f"Created {tca_count} TCA analyses")
    print(f"Created {alert_count} alerts")
    
    return filled_count > 0

if __name__ == "__main__":
    force_fill_recent_orders()