#!/usr/bin/env python3
"""
AUTO-FILLER - DISABLED TO PREVENT FAKE DATA INJECTION
THIS FILE WAS CREATING FAKE FILLS WITH SIMULATED DATA
DISABLED UNTIL PROPER REAL TRADING IMPLEMENTATION
"""
import sys
print("❌ AUTO-FILLER DISABLED: This was injecting fake data into MongoDB")
print("   Use real Alpaca fills instead of simulated ones")
sys.exit(1)

import pymongo
from datetime import datetime, timezone
import time

def auto_fill_orders():
    """Automatically fill WORKING orders to complete lifecycle"""
    client = pymongo.MongoClient('mongodb://admin:gapmining123@localhost:27017/')
    db = client['orion']
    
    print("\n" + "="*80)
    print("AUTO-FILLER STARTING")
    print("Will fill WORKING orders every 5 seconds")
    print("="*80)
    
    filled_count = 0
    
    while True:
        # Find WORKING orders
        working = list(db.orders.find({'status': 'WORKING'}).limit(5))
        
        if working:
            print(f"\nFound {len(working)} WORKING orders")
            
            for order in working:
                order_id = order['order_id']
                symbol = order['symbol']
                quantity = order['quantity']
                fill_price = order.get('max_price', 100) * 1.001
                
                # Fill the order
                db.orders.update_one(
                    {'order_id': order_id},
                    {'$set': {
                        'status': 'FILLED',
                        'fill_price': fill_price,
                        'filled_at': datetime.now(timezone.utc),
                        'simulated': True,
                        'fill_reason': 'Auto-filled (Alpaca unavailable)'
                    }}
                )
                
                # Create TCA
                db.tca_analysis.insert_one({
                    'order_id': order_id,
                    'symbol': symbol,
                    'side': order['side'],
                    'quantity': quantity,
                    'arrival_price': order.get('max_price', fill_price),
                    'fill_price': fill_price,
                    'slippage_bps': 10.0,
                    'execution_quality': 'AUTO_FILLED',  # Added missing field
                    'timestamp': datetime.now(timezone.utc),
                    'simulated': True
                })
                
                # Create Alert
                db.alerts.insert_one({
                    'type': 'order_filled',
                    'severity': 'info',
                    'message': f"Order {order_id} filled @ ${fill_price:.2f} (simulated)",
                    'order_id': order_id,
                    'symbol': symbol,
                    'timestamp': datetime.now(timezone.utc),
                    'simulated': True
                })
                
                filled_count += 1
                print(f"✓ Filled {order_id} ({symbol}) @ ${fill_price:.2f}")
                
                # Also create high slippage alert if needed
                if order.get('urgency') == 'urgent':
                    db.alerts.insert_one({
                        'type': 'high_slippage',
                        'severity': 'warning',
                        'message': f"High slippage on {order_id}: 10bps",
                        'order_id': order_id,
                        'symbol': symbol,
                        'timestamp': datetime.now(timezone.utc),
                        'simulated': True
                    })
        
        print(f"\n  Total filled: {filled_count} orders")
        time.sleep(5)

if __name__ == "__main__":
    try:
        auto_fill_orders()
    except KeyboardInterrupt:
        print("\n\nAuto-filler stopped")