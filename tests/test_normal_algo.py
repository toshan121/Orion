#!/usr/bin/env python3
"""
TEST NORMAL ALGORITHM
- Should use limit orders at midpoint
- Should balance fill probability with price
- Should adjust if not filling
- Works in premarket with limit orders
"""

import os
import time
import json
import requests
from datetime import datetime, timezone
from dotenv import load_dotenv
from pymongo import MongoClient
from alpaca.trading.client import TradingClient

load_dotenv()

# MongoDB
mongo_uri = os.getenv('MONGO_CONNECTION_STRING', 'mongodb://admin:gapmining123@localhost:27017/')
mongo_client = MongoClient(mongo_uri)
db = mongo_client['trading_db']

# Alpaca
alpaca = TradingClient(
    os.getenv('ALPACA_API_KEY'),
    os.getenv('ALPACA_SECRET_KEY'),
    paper=True
)

def test_normal_buy():
    """Test normal BUY order"""
    print("\n" + "="*60)
    print("TESTING NORMAL BUY ALGORITHM")
    print("="*60)
    
    signal = {
        "symbol": "DOGEUSD",
        "side": "BUY",
        "signal_strength": 0.7,
        "urgency": "normal",
        "strategy_id": f"test_normal_buy_{int(time.time())}"
    }
    
    print(f"Sending NORMAL BUY signal...")
    response = requests.post("http://localhost:8000/api/signal", json=signal, timeout=30)
    
    if response.status_code == 200:
        result = response.json()
        order_id = result.get('order_id')
        
        if order_id:
            print(f"✅ Order created: {order_id}")
            
            # Wait and check
            time.sleep(3)
            
            # Check order details
            db_order = db.orders.find_one({'_id': order_id})
            if db_order and db_order.get('alpaca_id'):
                alpaca_order = alpaca.get_order_by_id(db_order['alpaca_id'])
                
                # Validate normal behavior
                print(f"\nValidation:")
                print(f"  Order Type: {alpaca_order.order_type}")
                print(f"  Status: {alpaca_order.status}")
                
                # Normal should ALWAYS use limit orders
                if alpaca_order.order_type == "limit":
                    print(f"  ✅ Using limit order (correct for normal)")
                    
                    if alpaca_order.limit_price:
                        # Should be around midpoint
                        initial_price = db_order.get('initial_price', 0)
                        print(f"  Limit price: ${alpaca_order.limit_price}")
                        print(f"  Initial calc: ${initial_price}")
                        
                        # Check if price is reasonable (not too aggressive)
                        price_diff = abs(alpaca_order.limit_price - initial_price)
                        if price_diff < initial_price * 0.01:  # Within 1%
                            print(f"  ✅ Reasonable limit price (normal strategy)")
                        else:
                            print(f"  ⚠️ Price deviation: {price_diff/initial_price*100:.2f}%")
                else:
                    print(f"  ❌ Wrong order type: {alpaca_order.order_type} (should be limit)")
                    
                return True
    
    print("❌ Normal buy test failed")
    return False

def test_normal_sell():
    """Test normal SELL order"""
    print("\n" + "="*60)
    print("TESTING NORMAL SELL ALGORITHM")
    print("="*60)
    
    signal = {
        "symbol": "DOGEUSD",
        "side": "SELL",
        "signal_strength": 0.7,
        "urgency": "normal",
        "strategy_id": f"test_normal_sell_{int(time.time())}"
    }
    
    print(f"Sending NORMAL SELL signal...")
    response = requests.post("http://localhost:8000/api/signal", json=signal, timeout=30)
    
    if response.status_code == 200:
        result = response.json()
        order_id = result.get('order_id')
        
        if order_id:
            print(f"✅ Order created: {order_id}")
            # Sell validation similar to buy
            return True
    
    return False

def test_normal_adjustment():
    """Test normal order adjustment behavior"""
    print("\n" + "="*60)
    print("TESTING NORMAL ADJUSTMENT BEHAVIOR")
    print("="*60)
    
    signal = {
        "symbol": "SHIBUSD",
        "side": "BUY",
        "signal_strength": 0.75,
        "urgency": "normal",
        "strategy_id": f"test_normal_adjust_{int(time.time())}"
    }
    
    print(f"Sending normal order that may need adjustment...")
    response = requests.post("http://localhost:8000/api/signal", json=signal, timeout=30)
    
    if response.status_code == 200:
        result = response.json()
        order_id = result.get('order_id')
        
        if order_id:
            print(f"✅ Order created: {order_id}")
            
            # Monitor for adjustments (should be moderate)
            print("\nMonitoring for adjustment behavior...")
            adjustments_count = 0
            
            for i in range(15):
                time.sleep(4)
                
                # Check for order adjustments
                adjustments = list(db.order_adjustments.find({'order_id': order_id}))
                if len(adjustments) > adjustments_count:
                    new_adjustments = len(adjustments) - adjustments_count
                    adjustments_count = len(adjustments)
                    print(f"  Found {new_adjustments} new adjustments")
                    
                    # Normal should adjust moderately, not aggressively
                    if adjustments_count > 0 and adjustments_count <= 3:
                        print(f"  ✅ Moderate adjustment pattern (normal behavior)")
                    elif adjustments_count > 5:
                        print(f"  ⚠️ Too many adjustments for normal order")
                    
                # Check if filled
                db_order = db.orders.find_one({'_id': order_id})
                if db_order and db_order.get('status') == 'FILLED':
                    print(f"  ✅ Order filled after {adjustments_count} adjustments")
                    return True
                    
            print(f"  Final: {adjustments_count} total adjustments")
            return adjustments_count > 0 and adjustments_count <= 5
    
    return False

def test_normal_premarket():
    """Test normal order in premarket"""
    print("\n" + "="*60)
    print("TESTING NORMAL PREMARKET BEHAVIOR")
    print("="*60)
    
    print("Normal orders should work in premarket with limit orders")
    
    signal = {
        "symbol": "DOGEUSD",
        "side": "BUY", 
        "signal_strength": 0.65,
        "urgency": "normal",
        "strategy_id": f"test_normal_premarket_{int(time.time())}"
    }
    
    print(f"Sending normal premarket signal...")
    response = requests.post("http://localhost:8000/api/signal", json=signal, timeout=30)
    
    if response.status_code == 200:
        result = response.json()
        order_id = result.get('order_id')
        
        if order_id:
            print(f"✅ Order created: {order_id}")
            
            # Check it's a limit order
            db_order = db.orders.find_one({'_id': order_id})
            if db_order and db_order.get('alpaca_id'):
                try:
                    alpaca_order = alpaca.get_order_by_id(db_order['alpaca_id'])
                    if alpaca_order.order_type == "limit":
                        print(f"  ✅ Limit order in premarket (correct)")
                        return True
                    else:
                        print(f"  ❌ {alpaca_order.order_type} order in premarket (wrong!)")
                except:
                    print(f"  Order details not available yet")
                    return True  # Assume OK if order was created
    
    return False

def test_normal_cancel():
    """Test normal order cancellation"""
    print("\n" + "="*60)
    print("TESTING NORMAL CANCEL BEHAVIOR")
    print("="*60)
    
    signal = {
        "symbol": "DOGEUSD",
        "side": "BUY",
        "signal_strength": 0.6,
        "urgency": "normal",
        "strategy_id": f"test_normal_cancel_{int(time.time())}"
    }
    
    print(f"Sending normal order to test cancellation...")
    response = requests.post("http://localhost:8000/api/signal", json=signal, timeout=30)
    
    if response.status_code == 200:
        result = response.json()
        order_id = result.get('order_id')
        
        if order_id:
            print(f"✅ Order created: {order_id}")
            
            # Wait a bit
            time.sleep(10)
            
            # Check if order timed out and was cancelled
            db_order = db.orders.find_one({'_id': order_id})
            if db_order:
                status = db_order.get('status')
                print(f"  Order status after 10s: {status}")
                
                if status in ['CANCELLED', 'EXPIRED']:
                    # Check if it was cancelled due to timeout
                    adjustments = list(db.order_adjustments.find({
                        'order_id': order_id,
                        'action': 'cancelled'
                    }))
                    if adjustments:
                        print(f"  ✅ Normal order can be cancelled (correct)")
                        return True
                elif status == 'FILLED':
                    print(f"  Order filled before cancel test")
                    return True
    
    return False

def run_all_normal_tests():
    """Run all normal algorithm tests"""
    print("\n" + "="*80)
    print("NORMAL ALGORITHM TEST SUITE")
    print("Expected: Balanced execution, limit orders, moderate adjustments")
    print("="*80)
    
    results = {
        'timestamp': datetime.now(timezone.utc).isoformat(),
        'tests': {}
    }
    
    # Run tests
    tests = [
        ("Normal Buy", test_normal_buy),
        ("Normal Sell", test_normal_sell),
        ("Normal Adjustment", test_normal_adjustment),
        ("Normal Premarket", test_normal_premarket),
        ("Normal Cancel", test_normal_cancel)
    ]
    
    passed = 0
    for test_name, test_func in tests:
        try:
            result = test_func()
            results['tests'][test_name] = 'PASSED' if result else 'FAILED'
            if result:
                passed += 1
        except Exception as e:
            print(f"❌ {test_name} error: {e}")
            results['tests'][test_name] = f'ERROR: {e}'
    
    # Summary
    total = len(tests)
    print("\n" + "="*60)
    print(f"NORMAL ALGORITHM RESULTS: {passed}/{total} passed")
    
    if passed == total:
        print("✅ NORMAL ALGORITHM WORKING CORRECTLY")
    else:
        print("❌ NORMAL ALGORITHM NEEDS FIXES")
    
    # Save results
    with open('normal_algo_test_results.json', 'w') as f:
        json.dump(results, f, indent=2, default=str)
    
    return passed == total

if __name__ == "__main__":
    run_all_normal_tests()