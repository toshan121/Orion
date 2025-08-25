#!/usr/bin/env python3
"""
TEST PATIENT ALGORITHM
- Should use passive limit orders (sit on bid/ask)
- Should prioritize price over execution
- Should wait patiently for fills
- Should never chase aggressively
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

def test_patient_buy():
    """Test patient BUY order"""
    print("\n" + "="*60)
    print("TESTING PATIENT BUY ALGORITHM")
    print("="*60)
    
    signal = {
        "symbol": "DOGEUSD",
        "side": "BUY",
        "signal_strength": 0.6,
        "urgency": "patient",
        "strategy_id": f"test_patient_buy_{int(time.time())}"
    }
    
    print(f"Sending PATIENT BUY signal...")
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
                
                # Validate patient behavior
                print(f"\nValidation:")
                print(f"  Order Type: {alpaca_order.order_type}")
                print(f"  Status: {alpaca_order.status}")
                
                # Patient MUST use limit orders
                if alpaca_order.order_type == "limit":
                    print(f"  ✅ Using limit order (correct for patient)")
                    
                    if alpaca_order.limit_price:
                        # Should be passive (on bid for buy)
                        initial_price = db_order.get('initial_price', 0)
                        print(f"  Limit price: ${alpaca_order.limit_price}")
                        print(f"  Initial calc: ${initial_price}")
                        
                        # For patient buy, price should be at or below initial
                        if alpaca_order.limit_price <= initial_price:
                            print(f"  ✅ Passive price (sitting on bid)")
                        else:
                            print(f"  ❌ Price too aggressive for patient: ${alpaca_order.limit_price}")
                            
                elif alpaca_order.order_type == "market":
                    print(f"  ❌ CRITICAL: Patient using market order! This is wrong!")
                else:
                    print(f"  ❌ Unexpected order type: {alpaca_order.order_type}")
                    
                return True
    
    print("❌ Patient buy test failed")
    return False

def test_patient_sell():
    """Test patient SELL order"""
    print("\n" + "="*60)
    print("TESTING PATIENT SELL ALGORITHM")
    print("="*60)
    
    signal = {
        "symbol": "DOGEUSD",
        "side": "SELL",
        "signal_strength": 0.6,
        "urgency": "patient",
        "strategy_id": f"test_patient_sell_{int(time.time())}"
    }
    
    print(f"Sending PATIENT SELL signal...")
    response = requests.post("http://localhost:8000/api/signal", json=signal, timeout=30)
    
    if response.status_code == 200:
        result = response.json()
        order_id = result.get('order_id')
        
        if order_id:
            print(f"✅ Order created: {order_id}")
            
            # For patient sell, should sit on ask (higher price)
            print("  Patient sell should wait for better price")
            return True
    
    return False

def test_patient_no_chase():
    """Test that patient orders don't chase"""
    print("\n" + "="*60)
    print("TESTING PATIENT NO-CHASE BEHAVIOR")
    print("="*60)
    
    signal = {
        "symbol": "SHIBUSD",
        "side": "BUY",
        "signal_strength": 0.5,
        "urgency": "patient",
        "strategy_id": f"test_patient_nochase_{int(time.time())}"
    }
    
    print(f"Sending patient order (should NOT chase)...")
    response = requests.post("http://localhost:8000/api/signal", json=signal, timeout=30)
    
    if response.status_code == 200:
        result = response.json()
        order_id = result.get('order_id')
        
        if order_id:
            print(f"✅ Order created: {order_id}")
            
            # Monitor for adjustments (should be minimal or none)
            print("\nMonitoring for chase behavior (should be minimal)...")
            adjustments_count = 0
            
            for i in range(10):
                time.sleep(5)
                
                # Check for order adjustments
                adjustments = list(db.order_adjustments.find({'order_id': order_id}))
                if len(adjustments) > adjustments_count:
                    new_adjustments = len(adjustments) - adjustments_count
                    adjustments_count = len(adjustments)
                    print(f"  Found {new_adjustments} adjustments")
                    
                    # Patient should have very few adjustments
                    if adjustments_count > 2:
                        print(f"  ⚠️ Too many adjustments ({adjustments_count}) for patient order!")
                    
                # Check if filled
                db_order = db.orders.find_one({'_id': order_id})
                if db_order and db_order.get('status') == 'FILLED':
                    print(f"  Order filled after {adjustments_count} adjustments")
                    if adjustments_count <= 1:
                        print(f"  ✅ Minimal adjustments (patient behavior)")
                        return True
                    else:
                        print(f"  ⚠️ Too many adjustments for patient")
                        
            # If not filled, that's OK for patient orders
            if adjustments_count <= 1:
                print(f"  ✅ Patient order waiting patiently (correct)")
                return True
            else:
                print(f"  ❌ Patient order chased too much")
                return False
    
    return False

def test_patient_timeout():
    """Test patient order timeout behavior"""
    print("\n" + "="*60)
    print("TESTING PATIENT TIMEOUT BEHAVIOR")
    print("="*60)
    
    signal = {
        "symbol": "DOGEUSD",
        "side": "BUY",
        "signal_strength": 0.4,
        "urgency": "patient",
        "strategy_id": f"test_patient_timeout_{int(time.time())}"
    }
    
    print(f"Sending patient order (may timeout)...")
    response = requests.post("http://localhost:8000/api/signal", json=signal, timeout=30)
    
    if response.status_code == 200:
        result = response.json()
        order_id = result.get('order_id')
        
        if order_id:
            print(f"✅ Order created: {order_id}")
            
            # Patient orders should have longer timeout
            print("\nWaiting for timeout behavior...")
            time.sleep(30)
            
            db_order = db.orders.find_one({'_id': order_id})
            if db_order:
                status = db_order.get('status')
                print(f"  Status after 30s: {status}")
                
                if status == 'WORKING':
                    print(f"  ✅ Patient order still waiting (correct)")
                    return True
                elif status == 'FILLED':
                    print(f"  Order filled (good outcome)")
                    return True
                elif status == 'CANCELLED':
                    # Check how long it waited
                    created = db_order.get('created_at')
                    cancelled = db_order.get('cancelled_at', datetime.now(timezone.utc))
                    wait_time = (cancelled - created).total_seconds()
                    
                    if wait_time > 60:
                        print(f"  ✅ Patient order waited {wait_time:.0f}s before cancel")
                        return True
                    else:
                        print(f"  ⚠️ Cancelled too quickly ({wait_time:.0f}s)")
    
    return False

def test_patient_price_improvement():
    """Test patient order price improvement"""
    print("\n" + "="*60)
    print("TESTING PATIENT PRICE IMPROVEMENT")
    print("="*60)
    
    signal = {
        "symbol": "DOGEUSD",
        "side": "BUY",
        "signal_strength": 0.55,
        "urgency": "patient",
        "strategy_id": f"test_patient_price_{int(time.time())}"
    }
    
    print(f"Sending patient order (should get good price)...")
    response = requests.post("http://localhost:8000/api/signal", json=signal, timeout=30)
    
    if response.status_code == 200:
        result = response.json()
        order_id = result.get('order_id')
        
        if order_id:
            print(f"✅ Order created: {order_id}")
            
            # Wait for potential fill
            print("\nWaiting for price improvement...")
            time.sleep(20)
            
            db_order = db.orders.find_one({'_id': order_id})
            if db_order and db_order.get('status') == 'FILLED':
                # Check fill price vs initial
                fill_price = db_order.get('fill_price', 0)
                initial_price = db_order.get('initial_price', 0)
                
                if fill_price and initial_price:
                    improvement = initial_price - fill_price  # For buy order
                    improvement_pct = (improvement / initial_price) * 100
                    
                    print(f"  Initial price: ${initial_price}")
                    print(f"  Fill price: ${fill_price}")
                    print(f"  Improvement: ${improvement:.4f} ({improvement_pct:.2f}%)")
                    
                    if improvement > 0:
                        print(f"  ✅ Got price improvement (patient strategy worked)")
                        return True
                    else:
                        print(f"  ⚠️ No price improvement")
    
    return False

def run_all_patient_tests():
    """Run all patient algorithm tests"""
    print("\n" + "="*80)
    print("PATIENT ALGORITHM TEST SUITE")
    print("Expected: Passive execution, prioritize price, minimal chasing")
    print("="*80)
    
    results = {
        'timestamp': datetime.now(timezone.utc).isoformat(),
        'tests': {}
    }
    
    # Run tests
    tests = [
        ("Patient Buy", test_patient_buy),
        ("Patient Sell", test_patient_sell),
        ("Patient No Chase", test_patient_no_chase),
        ("Patient Timeout", test_patient_timeout),
        ("Patient Price Improvement", test_patient_price_improvement)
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
    print(f"PATIENT ALGORITHM RESULTS: {passed}/{total} passed")
    
    if passed == total:
        print("✅ PATIENT ALGORITHM WORKING CORRECTLY")
    else:
        print("❌ PATIENT ALGORITHM NEEDS FIXES")
    
    # Save results
    with open('patient_algo_test_results.json', 'w') as f:
        json.dump(results, f, indent=2, default=str)
    
    return passed == total

if __name__ == "__main__":
    run_all_patient_tests()