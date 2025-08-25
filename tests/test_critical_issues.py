#!/usr/bin/env python3
"""
TEST CRITICAL ISSUES FOUND IN COMPREHENSIVE TESTS
Focus on the 3 critical failures
"""

import os
import time
import requests
from dotenv import load_dotenv
from pymongo import MongoClient
from alpaca.trading.client import TradingClient

load_dotenv()

BASE_URL = "http://localhost:8000"

alpaca = TradingClient(
    os.getenv('ALPACA_API_KEY'),
    os.getenv('ALPACA_SECRET_KEY'),
    paper=True
)

mongo_uri = os.getenv('MONGO_CONNECTION_STRING', 'mongodb://admin:gapmining123@localhost:27017/')
mongo_client = MongoClient(mongo_uri)
db = mongo_client['orion']

print("\n" + "="*60)
print("TESTING CRITICAL ISSUES")
print("="*60)

# TEST 1: KILL SWITCH
print("\n1. TESTING KILL SWITCH...")
print("-" * 40)

# First deactivate if active
requests.post(f"{BASE_URL}/api/kill/deactivate")
time.sleep(1)

# Place an order before activating kill switch
signal = {
    "symbol": "DOGEUSD",
    "side": "BUY",
    "signal_strength": 0.3,
    "urgency": "patient",
    "strategy_id": f"test_before_kill_{int(time.time())}"
}

response = requests.post(f"{BASE_URL}/api/signal", json=signal, timeout=30)
if response.status_code == 200:
    result = response.json()
    before_kill_id = result.get('alpaca_id')
    print(f"✅ Order placed before kill switch: {before_kill_id}")
else:
    print(f"❌ Failed to place order before kill switch")
    before_kill_id = None

# Activate kill switch
print("\nActivating kill switch...")
kill_response = requests.post(f"{BASE_URL}/api/kill", timeout=30)
if kill_response.status_code == 200:
    kill_result = kill_response.json()
    print(f"Kill switch response: {kill_result.get('action')}")
    print(f"Cancelled: {kill_result.get('total_cancelled')} orders")
    
    # Now try to place an order with kill switch active
    print("\nTrying to place order with kill switch active...")
    signal = {
        "symbol": "ETHUSD",
        "side": "BUY",
        "signal_strength": 0.5,
        "urgency": "normal",
        "strategy_id": f"test_during_kill_{int(time.time())}"
    }
    
    response = requests.post(f"{BASE_URL}/api/signal", json=signal, timeout=30)
    if response.status_code == 200:
        result = response.json()
        print(f"Response: {result}")
        
        if 'error' in result:
            if 'KILL' in str(result.get('error', '')):
                print("✅ KILL SWITCH WORKING: Order rejected with KILL error")
            else:
                print(f"⚠️ Order rejected but not due to kill switch: {result['error']}")
        elif 'alpaca_id' in result:
            print("❌ CRITICAL: KILL SWITCH NOT WORKING - Order was placed!")
            # Cancel the order
            try:
                alpaca.cancel_order_by_id(result['alpaca_id'])
            except:
                pass
        else:
            print(f"⚠️ Unexpected response: {result}")
    else:
        print(f"⚠️ HTTP error: {response.status_code}")
    
    # Deactivate kill switch
    print("\nDeactivating kill switch...")
    requests.post(f"{BASE_URL}/api/kill/deactivate", timeout=30)
else:
    print(f"❌ Failed to activate kill switch: {kill_response.status_code}")

# Cleanup
if before_kill_id:
    try:
        alpaca.cancel_order_by_id(before_kill_id)
    except:
        pass

# TEST 2: NORMAL ORDER ADJUSTMENTS
print("\n2. TESTING NORMAL ORDER ADJUSTMENTS...")
print("-" * 40)

signal = {
    "symbol": "ETHUSD",
    "side": "BUY",
    "signal_strength": 0.6,
    "urgency": "normal",
    "strategy_id": f"test_normal_adjust_{int(time.time())}"
}

response = requests.post(f"{BASE_URL}/api/signal", json=signal, timeout=30)
if response.status_code == 200:
    result = response.json()
    order_id = result.get('order_id')
    alpaca_id = result.get('alpaca_id')
    
    if order_id and alpaca_id:
        print(f"NORMAL order placed: {order_id}")
        print("Waiting 35 seconds for adjustment...")
        
        # Check initial price
        initial_order = alpaca.get_order_by_id(alpaca_id)
        initial_price = float(initial_order.limit_price) if initial_order.limit_price else 0
        print(f"Initial price: ${initial_price:.2f}")
        
        # Wait for adjustment
        time.sleep(35)
        
        # Check for adjustments in database
        adjustments = list(db.order_adjustments.find({'order_id': order_id}))
        
        if adjustments:
            print(f"✅ ADJUSTMENTS WORKING: {len(adjustments)} adjustments found")
            for adj in adjustments:
                print(f"  - Adjusted at {adj.get('timestamp')}: {adj.get('reason')}")
        else:
            # Check if order filled instead
            try:
                order = alpaca.get_order_by_id(alpaca_id)
                if order.status == 'filled':
                    print("✅ Order filled before adjustment needed")
                else:
                    print(f"❌ CRITICAL: No adjustments after 35s (status: {order.status})")
            except:
                print("❌ Order not found")
        
        # Cleanup
        try:
            alpaca.cancel_order_by_id(alpaca_id)
        except:
            pass
    else:
        print(f"❌ Failed to place NORMAL order")
else:
    print(f"❌ HTTP error: {response.status_code}")

# TEST 3: POSITION CONCENTRATION
print("\n3. TESTING POSITION CONCENTRATION LIMITS...")
print("-" * 40)

# Try to place many orders for same symbol
orders_placed = []
rejected = False

for i in range(10):
    signal = {
        "symbol": "DOGEUSD",
        "side": "BUY",
        "signal_strength": 0.5,
        "urgency": "patient",
        "strategy_id": f"test_concentration_{i}_{int(time.time())}"
    }
    
    response = requests.post(f"{BASE_URL}/api/signal", json=signal, timeout=30)
    if response.status_code == 200:
        result = response.json()
        
        if 'error' in result:
            if 'concentration' in result['error'].lower() or 'position' in result['error'].lower():
                print(f"✅ CONCENTRATION LIMIT WORKING: Rejected after {i} orders")
                print(f"  Reason: {result['error']}")
                rejected = True
                break
            else:
                print(f"  Order {i+1} rejected: {result['error']}")
                break
        elif 'alpaca_id' in result:
            orders_placed.append(result['alpaca_id'])
            print(f"  Order {i+1} placed: {result['alpaca_id'][:8]}...")
        else:
            print(f"  Order {i+1} unexpected response")
    else:
        print(f"  Order {i+1} HTTP error: {response.status_code}")
        break

# Cleanup orders
for alpaca_id in orders_placed:
    try:
        alpaca.cancel_order_by_id(alpaca_id)
    except:
        pass

if not rejected and len(orders_placed) >= 5:
    print(f"❌ CRITICAL: NO CONCENTRATION LIMIT - Placed {len(orders_placed)} orders!")
elif rejected:
    print("✅ Position concentration limit is working")
else:
    print(f"⚠️ Test inconclusive - only {len(orders_placed)} orders placed")

print("\n" + "="*60)
print("CRITICAL ISSUES TEST COMPLETE")
print("="*60)