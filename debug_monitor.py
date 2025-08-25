#!/usr/bin/env python3
"""
Debug why monitor isn't adjusting orders
"""

import os
import time
import requests
import asyncio
from datetime import datetime, timezone
from dotenv import load_dotenv
from pymongo import MongoClient
from alpaca.trading.client import TradingClient

load_dotenv()

alpaca = TradingClient(
    os.getenv('ALPACA_API_KEY'),
    os.getenv('ALPACA_SECRET_KEY'),
    paper=True
)

mongo_uri = os.getenv('MONGO_CONNECTION_STRING', 'mongodb://admin:gapmining123@localhost:27017/')
mongo_client = MongoClient(mongo_uri)
db = mongo_client['trading_db']

def test_with_normal_order():
    """Test with NORMAL order which should use limit orders"""
    print("\n" + "="*60)
    print("TESTING NORMAL ORDER MONITORING")
    print("="*60)
    
    # Send NORMAL signal (should use limit order)
    signal = {
        "symbol": "DOGEUSD",
        "side": "BUY",
        "signal_strength": 0.7,
        "urgency": "normal",  # Normal uses limit orders
        "strategy_id": f"debug_normal_{int(time.time())}"
    }
    
    print(f"\nSending NORMAL signal...")
    response = requests.post("http://localhost:8000/api/signal", json=signal, timeout=30)
    
    if response.status_code == 200:
        result = response.json()
        order_id = result.get('order_id')
        alpaca_id = result.get('alpaca_id')
        
        print(f"Order ID: {order_id}")
        print(f"Alpaca ID: {alpaca_id}")
        
        # Wait for monitor to start
        time.sleep(3)
        
        # Check initial order
        initial_order = alpaca.get_order_by_id(alpaca_id)
        print(f"\nInitial order:")
        print(f"  Type: {initial_order.order_type}")
        print(f"  Status: {initial_order.status}")
        if initial_order.limit_price:
            print(f"  Limit Price: ${initial_order.limit_price}")
        
        # Get market price
        response = requests.get("http://localhost:8000/api/market/DOGEUSD")
        if response.status_code == 200:
            market = response.json()
            print(f"\nMarket:")
            print(f"  Bid: ${market['bid']:.6f}")
            print(f"  Ask: ${market['ask']:.6f}")
            print(f"  Mid: ${market['mid']:.6f}")
            
            if initial_order.limit_price:
                diff = (float(initial_order.limit_price) - market['mid']) / market['mid']
                print(f"  Order is {diff:.2%} from midpoint")
        
        print(f"\n⏱️ Monitoring for 90 seconds...")
        print("Normal orders check every 30 seconds")
        print("Should adjust if not filling after 30 seconds")
        
        adjustment_count = 0
        fill_count = 0
        
        for i in range(18):  # 90 seconds
            time.sleep(5)
            
            # Check database
            adjustments = list(db.order_adjustments.find({
                'order_id': order_id
            }).sort('timestamp', 1))
            
            fills = list(db.order_fills.find({
                'order_id': order_id
            }))
            
            if len(adjustments) > adjustment_count:
                print(f"\n✅ ADJUSTMENTS FOUND at {(i+1)*5}s:")
                for adj in adjustments[adjustment_count:]:
                    print(f"  Reason: {adj.get('reason', 'unknown')}")
                    print(f"  Adjustment #: {adj.get('adjustment_number', 'N/A')}")
                    if 'new_price' in adj:
                        print(f"  Price: ${adj.get('old_price', 0):.6f} → ${adj['new_price']:.6f}")
                    if 'market_bid' in adj:
                        print(f"  Market at time: Bid=${adj['market_bid']:.6f}, Ask=${adj['market_ask']:.6f}")
                adjustment_count = len(adjustments)
            
            if len(fills) > fill_count:
                print(f"\n✅ FILL LOGGED at {(i+1)*5}s:")
                for fill in fills[fill_count:]:
                    print(f"  Fill price: ${fill['fill_price']:.6f}")
                    print(f"  Adjustments before fill: {fill.get('adjustment_count', 0)}")
                    print(f"  Time to fill: {fill.get('time_to_fill', 0):.1f}s")
                    print(f"  Slippage: ${fill.get('slippage', 0):.8f}")
                fill_count = len(fills)
            
            # Check order status
            try:
                current_order = alpaca.get_order_by_id(alpaca_id)
                
                if current_order.status == 'filled':
                    print(f"\n✅ ORDER FILLED at ${current_order.filled_avg_price}")
                    break
                elif current_order.status in ['canceled', 'cancelled']:
                    print(f"\n Order cancelled")
                    # Look for replacement
                    from alpaca.trading.requests import GetOrdersRequest
                    from alpaca.trading.enums import QueryOrderStatus
                    
                    open_orders = alpaca.get_orders(filter=GetOrdersRequest(
                        status=QueryOrderStatus.OPEN,
                        symbols=["DOGE/USD"]
                    ))
                    
                    if open_orders:
                        for new_order in open_orders:
                            if new_order.created_at > initial_order.created_at:
                                alpaca_id = new_order.id
                                print(f"  Found replacement: {alpaca_id}")
                                print(f"  New price: ${new_order.limit_price}")
                                break
                else:
                    # Print status periodically
                    if (i + 1) % 6 == 0:  # Every 30 seconds
                        print(f"  [{(i+1)*5}s] Status: {current_order.status}")
                        if current_order.limit_price:
                            print(f"       Current price: ${current_order.limit_price}")
                            
            except Exception as e:
                print(f"  Error checking order: {e}")
        
        print(f"\n" + "="*40)
        print(f"FINAL RESULTS:")
        print(f"  Adjustments: {adjustment_count}")
        print(f"  Fills logged: {fill_count}")
        
        if adjustment_count == 0 and fill_count == 0:
            print("\n❌ NO ADJUSTMENTS OR FILLS - MONITOR NOT WORKING")
            
            # Check order record
            order_record = db.orders.find_one({'_id': order_id})
            if order_record:
                print(f"\nOrder record found:")
                print(f"  Status: {order_record.get('status')}")
                print(f"  Created: {order_record.get('created_at')}")
            else:
                print("\n❌ No order record in database")
        
        # Cleanup
        try:
            alpaca.cancel_order_by_id(alpaca_id)
            print("\nOrder cancelled for cleanup")
        except:
            pass
    else:
        print(f"Failed to place order: {response.text}")

def check_server_logs():
    """Check server stdout for monitor logs"""
    print("\n" + "="*60)
    print("CHECKING SERVER LOGS")
    print("="*60)
    
    print("\nTo see monitor logs, check the terminal running the server")
    print("Look for:")
    print("  - 'Enhanced Order Monitor initialized'")
    print("  - 'Started enhanced monitoring for ord-...'")
    print("  - 'Adjusting ord-...'")
    print("  - Any error messages")

if __name__ == "__main__":
    test_with_normal_order()
    check_server_logs()