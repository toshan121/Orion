#!/usr/bin/env python3
"""
FORCE ADJUSTMENT TEST
Place limit orders that need adjustments and verify they happen
"""

import os
import time
import requests
import asyncio
from datetime import datetime, timezone
from dotenv import load_dotenv
from pymongo import MongoClient
from alpaca.trading.client import TradingClient
import json

load_dotenv()

# Setup
alpaca = TradingClient(
    os.getenv('ALPACA_API_KEY'),
    os.getenv('ALPACA_SECRET_KEY'),
    paper=True
)

mongo_uri = os.getenv('MONGO_CONNECTION_STRING', 'mongodb://admin:gapmining123@localhost:27017/')
mongo_client = MongoClient(mongo_uri)
db = mongo_client['orion']

def force_limit_order_adjustment():
    """Force a limit order that will need adjustment"""
    print("\n" + "="*60)
    print("FORCING LIMIT ORDER ADJUSTMENTS")
    print("="*60)
    
    # Get current market price
    market_response = requests.get("http://localhost:8000/api/market/DOGEUSD")
    if market_response.status_code != 200:
        print("Failed to get market price")
        return False
        
    market = market_response.json()
    current_price = market['mid']
    
    print(f"Current DOGE midpoint: ${current_price:.6f}")
    
    # Create a NORMAL order at midpoint
    # It should adjust after 30 seconds if not filling
    signal = {
        "symbol": "DOGEUSD",
        "side": "BUY",
        "signal_strength": 0.7,
        "urgency": "normal",  # Normal waits 30s then adjusts
        "strategy_id": f"force_adjust_{int(time.time())}"
    }
    
    print("\nSending NORMAL buy signal (should place at midpoint)...")
    response = requests.post("http://localhost:8000/api/signal", json=signal, timeout=10)
    
    if response.status_code != 200:
        print(f"Failed: {response.text}")
        return False
        
    result = response.json()
    order_id = result.get('order_id')
    alpaca_id = result.get('alpaca_id')
    
    print(f"✅ Order created: {order_id}")
    
    # Wait for initial placement
    time.sleep(2)
    
    # Check initial order
    try:
        alpaca_order = alpaca.get_order_by_id(alpaca_id)
        print(f"Initial order type: {alpaca_order.order_type}")
        
        if alpaca_order.limit_price:
            initial_price = float(alpaca_order.limit_price)
            print(f"Initial limit price: ${initial_price:.6f}")
            
            # Monitor for 45 seconds (normal adjusts after 30s)
            print("\nMonitoring for adjustments (45 seconds)...")
            print("Normal orders should adjust after 30 seconds if not filling")
            
            adjustment_found = False
            for i in range(9):  # 9 x 5 = 45 seconds
                time.sleep(5)
                
                # Check database for adjustments
                adjustments = list(db.order_adjustments.find({'order_id': order_id}))
                
                if adjustments and not adjustment_found:
                    adjustment_found = True
                    print(f"\n✅ ADJUSTMENT DETECTED at {(i+1)*5} seconds!")
                    for adj in adjustments:
                        print(f"  Reason: {adj.get('reason')}")
                        if 'new_price' in adj:
                            old_price = adj.get('old_price', 0)
                            new_price = adj.get('new_price', 0)
                            print(f"  Price: ${old_price:.6f} → ${new_price:.6f}")
                            print(f"  Change: {((new_price - old_price) / old_price * 100):.2f}%")
                    
                    # Check Alpaca for the new order
                    try:
                        # Get latest order status
                        updated_order = alpaca.get_order_by_id(alpaca_id)
                        if updated_order.replaced_by:
                            print(f"  Original order replaced by: {updated_order.replaced_by}")
                            # Get the new order
                            new_order = alpaca.get_order_by_id(updated_order.replaced_by)
                            if new_order.limit_price:
                                print(f"  New order limit: ${float(new_order.limit_price):.6f}")
                    except:
                        pass
                
                elif adjustments:
                    if len(adjustments) > 1:
                        print(f"  [{(i+1)*5}s] Total adjustments: {len(adjustments)}")
                else:
                    print(f"  [{(i+1)*5}s] Waiting for adjustment...", end="\r")
            
            if not adjustment_found:
                print("\n⚠️ NO ADJUSTMENTS DETECTED - This might indicate a problem!")
            
        else:
            print("⚠️ No limit price found - order might be market type")
        
        # Cancel the order
        print("\nCancelling order for cleanup...")
        try:
            alpaca.cancel_order_by_id(alpaca_id)
            print("Order cancelled")
        except Exception as e:
            # Might be filled or already cancelled
            print(f"Cancel failed (might be filled): {e}")
            
        return adjustment_found
        
    except Exception as e:
        print(f"Error: {e}")
        return False

def test_urgent_adjustments():
    """Test URGENT algorithm adjustments (should be every 5-10s)"""
    print("\n" + "="*60)
    print("TESTING URGENT ADJUSTMENTS")
    print("="*60)
    
    signal = {
        "symbol": "SHIBUSD",
        "side": "SELL",  # Sell to avoid conflict
        "signal_strength": 0.95,
        "urgency": "urgent",
        "strategy_id": f"urgent_adjust_{int(time.time())}"
    }
    
    print("Sending URGENT sell signal...")
    response = requests.post("http://localhost:8000/api/signal", json=signal, timeout=10)
    
    if response.status_code != 200:
        print(f"Failed: {response.text}")
        return False
        
    result = response.json()
    order_id = result.get('order_id')
    alpaca_id = result.get('alpaca_id')
    
    print(f"✅ Order created: {order_id}")
    
    # Monitor for 30 seconds (urgent should adjust multiple times)
    print("\nMonitoring URGENT order for 30 seconds...")
    print("Should see adjustments every 5-10 seconds")
    
    adjustments_timeline = []
    last_count = 0
    
    for i in range(6):  # 6 x 5 = 30 seconds
        time.sleep(5)
        
        adjustments = list(db.order_adjustments.find({'order_id': order_id}))
        current_count = len(adjustments)
        
        if current_count > last_count:
            print(f"  [{(i+1)*5}s] New adjustment! Total: {current_count}")
            adjustments_timeline.append((i+1)*5)
            last_count = current_count
        else:
            print(f"  [{(i+1)*5}s] No new adjustments (total: {current_count})")
    
    # Cancel order
    try:
        alpaca.cancel_order_by_id(alpaca_id)
    except:
        pass
    
    if adjustments_timeline:
        print(f"\n✅ Adjustments occurred at: {adjustments_timeline} seconds")
        if len(adjustments_timeline) >= 2:
            print("✅ URGENT algorithm is adjusting aggressively as expected")
            return True
        else:
            print("⚠️ URGENT algorithm not adjusting frequently enough")
            return False
    else:
        print("❌ NO ADJUSTMENTS - URGENT algorithm not working!")
        return False

def main():
    print("\n" + "="*80)
    print("FORCE ADJUSTMENT TEST")
    print("="*80)
    print("Testing that limit orders actually adjust over time...")
    
    results = {
        'normal_adjusts': False,
        'urgent_adjusts': False
    }
    
    # Test NORMAL adjustments
    results['normal_adjusts'] = force_limit_order_adjustment()
    
    time.sleep(2)
    
    # Test URGENT adjustments
    results['urgent_adjusts'] = test_urgent_adjustments()
    
    # Final report
    print("\n" + "="*80)
    print("FINAL RESULTS")
    print("="*80)
    
    if results['normal_adjusts'] and results['urgent_adjusts']:
        print("✅ ALL ADJUSTMENTS WORKING")
        print("  - Normal: Adjusts after patience period")
        print("  - Urgent: Adjusts aggressively")
        return True
    else:
        print("❌ ADJUSTMENT ISSUES DETECTED")
        if not results['normal_adjusts']:
            print("  - Normal: NOT adjusting")
        if not results['urgent_adjusts']:
            print("  - Urgent: NOT adjusting frequently")
        return False

if __name__ == "__main__":
    success = main()
    exit(0 if success else 1)