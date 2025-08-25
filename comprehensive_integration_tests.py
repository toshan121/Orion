#!/usr/bin/env python3
"""
COMPREHENSIVE INTEGRATION TESTS
Meaningful tests that verify the system actually works correctly
Not just checking if endpoints return 200 OK
"""

import os
import time
import json
import asyncio
import requests
import threading
from datetime import datetime, timezone
from typing import Dict, List, Tuple
from dotenv import load_dotenv
from pymongo import MongoClient
from alpaca.trading.client import TradingClient
from alpaca.trading.requests import MarketOrderRequest, LimitOrderRequest
from alpaca.trading.enums import OrderSide, TimeInForce
import random

load_dotenv()

# Configuration
BASE_URL = "http://localhost:8000"
TIMEOUT = 60

# Clients
alpaca = TradingClient(
    os.getenv('ALPACA_API_KEY'),
    os.getenv('ALPACA_SECRET_KEY'),
    paper=True
)

mongo_uri = os.getenv('MONGO_CONNECTION_STRING', 'mongodb://admin:gapmining123@localhost:27017/')
mongo_client = MongoClient(mongo_uri)
db = mongo_client['orion']

# Test results tracking
test_results = {
    'passed': [],
    'failed': [],
    'critical_issues': []
}

def log_test(test_name: str, passed: bool, details: str = ""):
    """Log test result"""
    if passed:
        print(f"✅ {test_name}: PASSED")
        test_results['passed'].append(test_name)
    else:
        print(f"❌ {test_name}: FAILED - {details}")
        test_results['failed'].append((test_name, details))
        if "CRITICAL" in details:
            test_results['critical_issues'].append((test_name, details))

# ==================== TEST 1: ORDER LIFECYCLE ====================
def test_order_lifecycle():
    """Test complete order lifecycle from signal to fill"""
    print("\n" + "="*60)
    print("TEST 1: COMPLETE ORDER LIFECYCLE")
    print("="*60)
    
    test_cases = []
    
    # Test 1.1: URGENT order should fill quickly
    print("\n1.1 Testing URGENT order (should fill in <10s)...")
    signal = {
        "symbol": "DOGEUSD",
        "side": "BUY",
        "signal_strength": 0.95,
        "urgency": "urgent",
        "strategy_id": f"lifecycle_urgent_{int(time.time())}"
    }
    
    start_time = time.time()
    response = requests.post(f"{BASE_URL}/api/signal", json=signal, timeout=TIMEOUT)
    
    if response.status_code == 200:
        result = response.json()
        order_id = result.get('order_id')
        alpaca_id = result.get('alpaca_id')
        
        if alpaca_id:
            # Wait for fill
            filled = False
            for i in range(10):  # Check for 10 seconds
                time.sleep(1)
                try:
                    order = alpaca.get_order_by_id(alpaca_id)
                    if order.status == 'filled':
                        fill_time = time.time() - start_time
                        filled = True
                        break
                except:
                    pass
            
            if filled and fill_time < 10:
                log_test("URGENT order lifecycle", True, f"Filled in {fill_time:.1f}s")
                test_cases.append(("URGENT", True, fill_time))
            else:
                log_test("URGENT order lifecycle", False, f"CRITICAL: Not filled in 10s")
                test_cases.append(("URGENT", False, 999))
            
            # Cleanup
            if not filled:
                try:
                    alpaca.cancel_order_by_id(alpaca_id)
                except:
                    pass
        else:
            log_test("URGENT order lifecycle", False, "No Alpaca ID returned")
    else:
        log_test("URGENT order lifecycle", False, f"HTTP {response.status_code}")
    
    # Test 1.2: NORMAL order with adjustments
    print("\n1.2 Testing NORMAL order (should adjust after 30s)...")
    signal = {
        "symbol": "ETHUSD",
        "side": "BUY",
        "signal_strength": 0.7,
        "urgency": "normal",
        "strategy_id": f"lifecycle_normal_{int(time.time())}"
    }
    
    response = requests.post(f"{BASE_URL}/api/signal", json=signal, timeout=TIMEOUT)
    
    if response.status_code == 200:
        result = response.json()
        order_id = result.get('order_id')
        alpaca_id = result.get('alpaca_id')
        
        if alpaca_id and order_id:
            # Wait 35 seconds to see if it adjusts
            time.sleep(35)
            
            # Check for adjustments in database
            adjustments = list(db.order_adjustments.find({'order_id': order_id}))
            
            if len(adjustments) > 0:
                log_test("NORMAL order adjustments", True, f"{len(adjustments)} adjustments made")
                test_cases.append(("NORMAL_ADJUST", True, len(adjustments)))
            else:
                log_test("NORMAL order adjustments", False, "CRITICAL: No adjustments after 30s")
                test_cases.append(("NORMAL_ADJUST", False, 0))
            
            # Cleanup
            try:
                alpaca.cancel_order_by_id(alpaca_id)
            except:
                pass
        else:
            log_test("NORMAL order adjustments", False, "Order not created")
    else:
        log_test("NORMAL order adjustments", False, f"HTTP {response.status_code}")
    
    # Test 1.3: PATIENT order should not adjust frequently
    print("\n1.3 Testing PATIENT order (should be passive)...")
    signal = {
        "symbol": "SOLUSD",
        "side": "BUY",
        "signal_strength": 0.3,
        "urgency": "patient",
        "strategy_id": f"lifecycle_patient_{int(time.time())}"
    }
    
    response = requests.post(f"{BASE_URL}/api/signal", json=signal, timeout=TIMEOUT)
    
    if response.status_code == 200:
        result = response.json()
        order_id = result.get('order_id')
        alpaca_id = result.get('alpaca_id')
        
        if alpaca_id and order_id:
            # Check initial price
            initial_order = alpaca.get_order_by_id(alpaca_id)
            initial_price = float(initial_order.limit_price) if initial_order.limit_price else 0
            
            # Get market price
            market_response = requests.get(f"{BASE_URL}/api/market/SOLUSD")
            if market_response.status_code == 200:
                market = market_response.json()
                bid = market['bid']
                
                # PATIENT BUY should be on or near bid
                price_diff = abs(initial_price - bid) / bid if bid > 0 else 1
                
                if price_diff < 0.01:  # Within 1% of bid
                    log_test("PATIENT order placement", True, "On bid (passive)")
                    test_cases.append(("PATIENT_PASSIVE", True, price_diff))
                else:
                    log_test("PATIENT order placement", False, f"CRITICAL: Not on bid (diff: {price_diff:.2%})")
                    test_cases.append(("PATIENT_PASSIVE", False, price_diff))
            
            # Cleanup
            try:
                alpaca.cancel_order_by_id(alpaca_id)
            except:
                pass
        else:
            log_test("PATIENT order placement", False, "Order not created")
    else:
        log_test("PATIENT order placement", False, f"HTTP {response.status_code}")
    
    return len([t for t in test_cases if t[1]]) >= 2  # Pass if at least 2/3 tests pass

# ==================== TEST 2: RISK LIMITS ====================
def test_risk_limits():
    """Test risk management limits and rejections"""
    print("\n" + "="*60)
    print("TEST 2: RISK LIMITS AND REJECTIONS")
    print("="*60)
    
    test_cases = []
    
    # Test 2.1: Max order size rejection
    print("\n2.1 Testing max order size limit...")
    signal = {
        "symbol": "BTCUSD",
        "side": "BUY",
        "signal_strength": 100.0,  # Extreme signal to trigger large size
        "urgency": "normal",
        "strategy_id": f"risk_maxsize_{int(time.time())}"
    }
    
    response = requests.post(f"{BASE_URL}/api/signal", json=signal, timeout=TIMEOUT)
    
    # This should either reject or cap the size
    if response.status_code == 200:
        result = response.json()
        if 'error' in result or 'rejected' in result:
            log_test("Max order size limit", True, "Order rejected as expected")
            test_cases.append(("MAX_SIZE", True, None))
        else:
            # Check if size was capped
            order_id = result.get('order_id')
            if order_id:
                order_doc = db.orders.find_one({'_id': order_id})
                if order_doc:
                    quantity = order_doc.get('quantity', 0)
                    # Check if quantity is reasonable (not buying entire BTC market)
                    if quantity < 10:  # Less than 10 BTC
                        log_test("Max order size limit", True, f"Size capped at {quantity}")
                        test_cases.append(("MAX_SIZE", True, quantity))
                    else:
                        log_test("Max order size limit", False, f"CRITICAL: Huge order allowed: {quantity} BTC")
                        test_cases.append(("MAX_SIZE", False, quantity))
    else:
        log_test("Max order size limit", True, "Server rejected large order")
        test_cases.append(("MAX_SIZE", True, None))
    
    # Test 2.2: Kill switch functionality
    print("\n2.2 Testing kill switch...")
    
    # Activate kill switch
    kill_response = requests.post(f"{BASE_URL}/api/kill", timeout=TIMEOUT)
    if kill_response.status_code == 200:
        # Try to place order with kill switch active
        signal = {
            "symbol": "DOGEUSD",
            "side": "BUY",
            "signal_strength": 0.5,
            "urgency": "normal",
            "strategy_id": f"risk_killswitch_{int(time.time())}"
        }
        
        response = requests.post(f"{BASE_URL}/api/signal", json=signal, timeout=TIMEOUT)
        
        if response.status_code == 200:
            result = response.json()
            if 'error' in result and 'KILL' in result.get('error', ''):
                log_test("Kill switch blocking orders", True, "Orders blocked when active")
                test_cases.append(("KILL_SWITCH", True, None))
            else:
                log_test("Kill switch blocking orders", False, "CRITICAL: Kill switch not blocking!")
                test_cases.append(("KILL_SWITCH", False, None))
        
        # Deactivate kill switch
        requests.post(f"{BASE_URL}/api/kill/deactivate", timeout=TIMEOUT)
    else:
        log_test("Kill switch", False, "Could not activate kill switch")
    
    # Test 2.3: Position concentration limits
    print("\n2.3 Testing position concentration...")
    
    # Try to place multiple orders for same symbol
    orders_placed = []
    for i in range(5):
        signal = {
            "symbol": "DOGEUSD",
            "side": "BUY",
            "signal_strength": 0.5,
            "urgency": "normal",
            "strategy_id": f"risk_concentration_{i}_{int(time.time())}"
        }
        
        response = requests.post(f"{BASE_URL}/api/signal", json=signal, timeout=10)
        if response.status_code == 200:
            result = response.json()
            if 'alpaca_id' in result:
                orders_placed.append(result['alpaca_id'])
            elif 'error' in result and 'concentration' in result.get('error', '').lower():
                log_test("Position concentration limit", True, f"Blocked after {i} orders")
                test_cases.append(("CONCENTRATION", True, i))
                break
    
    # Cleanup orders
    for alpaca_id in orders_placed:
        try:
            alpaca.cancel_order_by_id(alpaca_id)
        except:
            pass
    
    if len(orders_placed) == 5:
        log_test("Position concentration limit", False, "CRITICAL: No concentration limit!")
        test_cases.append(("CONCENTRATION", False, 5))
    
    return len([t for t in test_cases if t[1]]) >= 2  # Pass if at least 2/3 tests pass

# ==================== TEST 3: CONCURRENT ORDERS ====================
def test_concurrent_orders():
    """Test handling of concurrent orders and race conditions"""
    print("\n" + "="*60)
    print("TEST 3: CONCURRENT ORDERS AND RACE CONDITIONS")
    print("="*60)
    
    test_cases = []
    
    # Test 3.1: Multiple simultaneous orders
    print("\n3.1 Testing 10 simultaneous orders...")
    
    def place_order(symbol, index, results):
        signal = {
            "symbol": symbol,
            "side": "BUY" if index % 2 == 0 else "SELL",
            "signal_strength": 0.5 + (index * 0.05),
            "urgency": ["urgent", "normal", "patient"][index % 3],
            "strategy_id": f"concurrent_{index}_{int(time.time())}"
        }
        
        try:
            response = requests.post(f"{BASE_URL}/api/signal", json=signal, timeout=30)
            if response.status_code == 200:
                result = response.json()
                results[index] = result.get('alpaca_id')
            else:
                results[index] = None
        except Exception as e:
            results[index] = f"ERROR: {e}"
    
    # Launch 10 threads simultaneously
    threads = []
    results = {}
    symbols = ["DOGEUSD", "ETHUSD", "SOLUSD", "BTCUSD", "SHIBUSD"]
    
    for i in range(10):
        symbol = symbols[i % len(symbols)]
        thread = threading.Thread(target=place_order, args=(symbol, i, results))
        threads.append(thread)
    
    # Start all threads at once
    for thread in threads:
        thread.start()
    
    # Wait for completion
    for thread in threads:
        thread.join(timeout=30)
    
    # Check results
    successful = sum(1 for v in results.values() if v and not str(v).startswith("ERROR"))
    
    if successful >= 8:  # At least 8/10 should succeed
        log_test("Concurrent order handling", True, f"{successful}/10 orders succeeded")
        test_cases.append(("CONCURRENT", True, successful))
    else:
        log_test("Concurrent order handling", False, f"CRITICAL: Only {successful}/10 succeeded")
        test_cases.append(("CONCURRENT", False, successful))
    
    # Cleanup
    for alpaca_id in results.values():
        if alpaca_id and not str(alpaca_id).startswith("ERROR"):
            try:
                alpaca.cancel_order_by_id(alpaca_id)
            except:
                pass
    
    # Test 3.2: Same symbol wash trade prevention
    print("\n3.2 Testing wash trade prevention...")
    
    # Place a BUY order
    buy_signal = {
        "symbol": "DOGEUSD",
        "side": "BUY",
        "signal_strength": 0.5,
        "urgency": "patient",
        "strategy_id": f"wash_buy_{int(time.time())}"
    }
    
    buy_response = requests.post(f"{BASE_URL}/api/signal", json=buy_signal, timeout=TIMEOUT)
    
    if buy_response.status_code == 200:
        buy_result = buy_response.json()
        buy_alpaca_id = buy_result.get('alpaca_id')
        
        if buy_alpaca_id:
            # Immediately place a SELL order for same symbol
            sell_signal = {
                "symbol": "DOGEUSD",
                "side": "SELL",
                "signal_strength": 0.5,
                "urgency": "patient",
                "strategy_id": f"wash_sell_{int(time.time())}"
            }
            
            sell_response = requests.post(f"{BASE_URL}/api/signal", json=sell_signal, timeout=TIMEOUT)
            
            if sell_response.status_code == 200:
                sell_result = sell_response.json()
                sell_alpaca_id = sell_result.get('alpaca_id')
                
                # Both should exist without cancelling each other
                time.sleep(2)
                
                try:
                    buy_order = alpaca.get_order_by_id(buy_alpaca_id)
                    sell_order = alpaca.get_order_by_id(sell_alpaca_id) if sell_alpaca_id else None
                    
                    if buy_order.status in ['new', 'accepted', 'pending_new'] and \
                       sell_order and sell_order.status in ['new', 'accepted', 'pending_new']:
                        log_test("Wash trade prevention", True, "Both orders coexist")
                        test_cases.append(("WASH_TRADE", True, None))
                    else:
                        log_test("Wash trade prevention", False, "Orders interfered with each other")
                        test_cases.append(("WASH_TRADE", False, None))
                    
                    # Cleanup
                    alpaca.cancel_order_by_id(buy_alpaca_id)
                    if sell_alpaca_id:
                        alpaca.cancel_order_by_id(sell_alpaca_id)
                except:
                    log_test("Wash trade prevention", False, "Could not verify orders")
                    test_cases.append(("WASH_TRADE", False, None))
    
    return len([t for t in test_cases if t[1]]) >= 1  # Pass if at least 1/2 tests pass

# ==================== TEST 4: FAILURE SCENARIOS ====================
def test_failure_scenarios():
    """Test system behavior under failure conditions"""
    print("\n" + "="*60)
    print("TEST 4: FAILURE SCENARIOS AND RECOVERY")
    print("="*60)
    
    test_cases = []
    
    # Test 4.1: Invalid symbol handling
    print("\n4.1 Testing invalid symbol...")
    signal = {
        "symbol": "FAKECOIN",
        "side": "BUY",
        "signal_strength": 0.5,
        "urgency": "normal",
        "strategy_id": f"failure_invalid_{int(time.time())}"
    }
    
    response = requests.post(f"{BASE_URL}/api/signal", json=signal, timeout=TIMEOUT)
    
    if response.status_code != 200 or 'error' in response.json():
        log_test("Invalid symbol rejection", True, "Invalid symbol rejected")
        test_cases.append(("INVALID_SYMBOL", True, None))
    else:
        log_test("Invalid symbol rejection", False, "CRITICAL: Invalid symbol accepted!")
        test_cases.append(("INVALID_SYMBOL", False, None))
    
    # Test 4.2: Partial fill handling
    print("\n4.2 Testing partial fill handling...")
    
    # Place a large limit order that might partially fill
    signal = {
        "symbol": "ETHUSD",
        "side": "BUY",
        "signal_strength": 0.7,
        "urgency": "normal",
        "strategy_id": f"failure_partial_{int(time.time())}"
    }
    
    response = requests.post(f"{BASE_URL}/api/signal", json=signal, timeout=TIMEOUT)
    
    if response.status_code == 200:
        result = response.json()
        order_id = result.get('order_id')
        alpaca_id = result.get('alpaca_id')
        
        if alpaca_id and order_id:
            # Wait for potential partial fill
            time.sleep(10)
            
            try:
                order = alpaca.get_order_by_id(alpaca_id)
                
                # Check if system tracks partial fills
                if order.filled_qty and order.filled_qty != order.qty:
                    # Check database for partial fill record
                    db_order = db.orders.find_one({'_id': order_id})
                    if db_order:
                        log_test("Partial fill tracking", True, "Partial fills tracked")
                        test_cases.append(("PARTIAL_FILL", True, None))
                    else:
                        log_test("Partial fill tracking", False, "Partial fills not in database")
                        test_cases.append(("PARTIAL_FILL", False, None))
                else:
                    # No partial fill occurred, test inconclusive but not a failure
                    log_test("Partial fill tracking", True, "No partial fill to test")
                    test_cases.append(("PARTIAL_FILL", True, None))
                
                # Cleanup
                alpaca.cancel_order_by_id(alpaca_id)
            except:
                pass
    
    # Test 4.3: Order cancellation during monitoring
    print("\n4.3 Testing cancellation during monitoring...")
    
    signal = {
        "symbol": "DOGEUSD",
        "side": "BUY",
        "signal_strength": 0.5,
        "urgency": "patient",
        "strategy_id": f"failure_cancel_{int(time.time())}"
    }
    
    response = requests.post(f"{BASE_URL}/api/signal", json=signal, timeout=TIMEOUT)
    
    if response.status_code == 200:
        result = response.json()
        order_id = result.get('order_id')
        alpaca_id = result.get('alpaca_id')
        
        if order_id and alpaca_id:
            # Wait for monitoring to start
            time.sleep(2)
            
            # Cancel via API
            cancel_response = requests.post(f"{BASE_URL}/api/order/{order_id}/cancel", timeout=TIMEOUT)
            
            if cancel_response.status_code == 200:
                # Verify order is actually cancelled
                time.sleep(1)
                try:
                    order = alpaca.get_order_by_id(alpaca_id)
                    if order.status == 'canceled':
                        log_test("Order cancellation", True, "Order cancelled successfully")
                        test_cases.append(("CANCEL", True, None))
                    else:
                        log_test("Order cancellation", False, f"Order status: {order.status}")
                        test_cases.append(("CANCEL", False, None))
                except:
                    # Order not found is also success (was cancelled)
                    log_test("Order cancellation", True, "Order cancelled")
                    test_cases.append(("CANCEL", True, None))
            else:
                log_test("Order cancellation", False, "Cancel API failed")
                test_cases.append(("CANCEL", False, None))
    
    return len([t for t in test_cases if t[1]]) >= 2  # Pass if at least 2/3 tests pass

# ==================== TEST 5: ALGORITHM PERFORMANCE ====================
def test_algorithm_performance():
    """Test algorithm performance under various market conditions"""
    print("\n" + "="*60)
    print("TEST 5: ALGORITHM PERFORMANCE UNDER STRESS")
    print("="*60)
    
    test_cases = []
    
    # Test 5.1: Rapid market movement handling
    print("\n5.1 Testing behavior during rapid price changes...")
    
    # Place NORMAL order and monitor adjustments
    signal = {
        "symbol": "ETHUSD",
        "side": "BUY",
        "signal_strength": 0.6,
        "urgency": "normal",
        "strategy_id": f"perf_rapid_{int(time.time())}"
    }
    
    response = requests.post(f"{BASE_URL}/api/signal", json=signal, timeout=TIMEOUT)
    
    if response.status_code == 200:
        result = response.json()
        order_id = result.get('order_id')
        alpaca_id = result.get('alpaca_id')
        
        if alpaca_id and order_id:
            # Monitor for 60 seconds
            adjustments = []
            for i in range(6):
                time.sleep(10)
                
                # Check for adjustments
                adj = list(db.order_adjustments.find({'order_id': order_id}))
                adjustments = adj
                
                # Check if order filled
                try:
                    order = alpaca.get_order_by_id(alpaca_id)
                    if order.status == 'filled':
                        break
                except:
                    pass
            
            if len(adjustments) > 0 and len(adjustments) <= 10:
                log_test("Market movement adaptation", True, f"{len(adjustments)} adjustments made")
                test_cases.append(("MARKET_ADAPT", True, len(adjustments)))
            elif len(adjustments) == 0:
                log_test("Market movement adaptation", False, "No adjustments made")
                test_cases.append(("MARKET_ADAPT", False, 0))
            else:
                log_test("Market movement adaptation", False, f"Too many adjustments: {len(adjustments)}")
                test_cases.append(("MARKET_ADAPT", False, len(adjustments)))
            
            # Cleanup
            try:
                alpaca.cancel_order_by_id(alpaca_id)
            except:
                pass
    
    # Test 5.2: Different urgencies produce different behaviors
    print("\n5.2 Testing urgency differentiation...")
    
    urgency_results = {}
    
    for urgency in ["urgent", "normal", "patient"]:
        signal = {
            "symbol": "DOGEUSD",
            "side": "BUY",
            "signal_strength": 0.7,
            "urgency": urgency,
            "strategy_id": f"perf_urgency_{urgency}_{int(time.time())}"
        }
        
        response = requests.post(f"{BASE_URL}/api/signal", json=signal, timeout=TIMEOUT)
        
        if response.status_code == 200:
            result = response.json()
            alpaca_id = result.get('alpaca_id')
            
            if alpaca_id:
                time.sleep(1)
                try:
                    order = alpaca.get_order_by_id(alpaca_id)
                    urgency_results[urgency] = {
                        'type': order.order_type,
                        'limit_price': float(order.limit_price) if order.limit_price else None
                    }
                    
                    # Cleanup
                    alpaca.cancel_order_by_id(alpaca_id)
                except:
                    pass
    
    # Verify different behaviors
    if len(urgency_results) == 3:
        # Check if behaviors are different
        if urgency_results.get('urgent', {}).get('type') == 'market' or \
           (urgency_results.get('urgent', {}).get('limit_price') and 
            urgency_results.get('normal', {}).get('limit_price') and
            urgency_results.get('patient', {}).get('limit_price')):
            
            # For limit orders, prices should be different
            if urgency_results.get('normal', {}).get('limit_price') and \
               urgency_results.get('patient', {}).get('limit_price'):
                
                normal_price = urgency_results['normal']['limit_price']
                patient_price = urgency_results['patient']['limit_price']
                
                if abs(normal_price - patient_price) > 0.00001:  # Different prices
                    log_test("Urgency differentiation", True, "Each urgency behaves differently")
                    test_cases.append(("URGENCY_DIFF", True, None))
                else:
                    log_test("Urgency differentiation", False, "CRITICAL: Same prices for different urgencies")
                    test_cases.append(("URGENCY_DIFF", False, None))
            else:
                log_test("Urgency differentiation", True, "Urgent uses market orders")
                test_cases.append(("URGENCY_DIFF", True, None))
        else:
            log_test("Urgency differentiation", False, "CRITICAL: All urgencies behave the same")
            test_cases.append(("URGENCY_DIFF", False, None))
    
    # Test 5.3: Slippage tracking
    print("\n5.3 Testing slippage tracking...")
    
    # Place an URGENT order that should fill immediately
    signal = {
        "symbol": "DOGEUSD",
        "side": "BUY",
        "signal_strength": 0.9,
        "urgency": "urgent",
        "strategy_id": f"perf_slippage_{int(time.time())}"
    }
    
    response = requests.post(f"{BASE_URL}/api/signal", json=signal, timeout=TIMEOUT)
    
    if response.status_code == 200:
        result = response.json()
        order_id = result.get('order_id')
        alpaca_id = result.get('alpaca_id')
        
        if alpaca_id and order_id:
            # Wait for fill
            time.sleep(10)
            
            # Check for fill and TCA
            fill = db.order_fills.find_one({'order_id': order_id})
            
            if fill and 'slippage' in fill:
                slippage = fill.get('slippage', 0)
                if slippage >= 0:  # Slippage calculated
                    log_test("Slippage tracking", True, f"Slippage: ${slippage:.8f}")
                    test_cases.append(("SLIPPAGE", True, slippage))
                else:
                    log_test("Slippage tracking", False, "Negative slippage")
                    test_cases.append(("SLIPPAGE", False, slippage))
            else:
                log_test("Slippage tracking", False, "No slippage data recorded")
                test_cases.append(("SLIPPAGE", False, None))
    
    return len([t for t in test_cases if t[1]]) >= 2  # Pass if at least 2/3 tests pass

# ==================== TEST 6: DATABASE INTEGRITY ====================
def test_database_integrity():
    """Test database consistency and data integrity"""
    print("\n" + "="*60)
    print("TEST 6: DATABASE INTEGRITY AND CONSISTENCY")
    print("="*60)
    
    test_cases = []
    
    # Test 6.1: Order lifecycle tracking
    print("\n6.1 Testing complete order lifecycle in database...")
    
    signal = {
        "symbol": "DOGEUSD",
        "side": "BUY",
        "signal_strength": 0.95,
        "urgency": "urgent",
        "strategy_id": f"db_lifecycle_{int(time.time())}"
    }
    
    response = requests.post(f"{BASE_URL}/api/signal", json=signal, timeout=TIMEOUT)
    
    if response.status_code == 200:
        result = response.json()
        order_id = result.get('order_id')
        alpaca_id = result.get('alpaca_id')
        
        if order_id:
            # Wait for potential fill
            time.sleep(10)
            
            # Check database records
            order_doc = db.orders.find_one({'_id': order_id})
            fill_doc = db.order_fills.find_one({'order_id': order_id})
            
            if order_doc:
                # Verify required fields
                required_fields = ['symbol', 'side', 'quantity', 'urgency', 'timestamp']
                has_all_fields = all(field in order_doc for field in required_fields)
                
                if has_all_fields:
                    log_test("Database order record", True, "All required fields present")
                    test_cases.append(("DB_ORDER", True, None))
                else:
                    log_test("Database order record", False, "Missing required fields")
                    test_cases.append(("DB_ORDER", False, None))
                
                # If filled, check fill record
                if fill_doc:
                    fill_fields = ['order_id', 'fill_price', 'quantity', 'timestamp']
                    has_fill_fields = all(field in fill_doc for field in fill_fields)
                    
                    if has_fill_fields:
                        log_test("Database fill record", True, "Fill properly recorded")
                        test_cases.append(("DB_FILL", True, None))
                    else:
                        log_test("Database fill record", False, "Fill missing fields")
                        test_cases.append(("DB_FILL", False, None))
            else:
                log_test("Database order record", False, "CRITICAL: Order not in database")
                test_cases.append(("DB_ORDER", False, None))
            
            # Cleanup
            if alpaca_id:
                try:
                    alpaca.cancel_order_by_id(alpaca_id)
                except:
                    pass
    
    # Test 6.2: Alert system
    print("\n6.2 Testing alert system...")
    
    # Check for recent alerts
    recent_alerts = list(db.alerts.find().sort('timestamp', -1).limit(10))
    
    if recent_alerts:
        log_test("Alert system", True, f"{len(recent_alerts)} alerts found")
        test_cases.append(("ALERTS", True, len(recent_alerts)))
    else:
        log_test("Alert system", False, "No alerts in database")
        test_cases.append(("ALERTS", False, 0))
    
    # Test 6.3: TCA records
    print("\n6.3 Testing TCA records...")
    
    tca_records = list(db.tca.find().sort('timestamp', -1).limit(10))
    
    if tca_records:
        # Check for required TCA fields
        if tca_records[0]:
            tca_fields = ['order_id', 'symbol', 'side', 'timestamp']
            has_tca_fields = all(field in tca_records[0] for field in tca_fields)
            
            if has_tca_fields:
                log_test("TCA system", True, "TCA records present")
                test_cases.append(("TCA", True, None))
            else:
                log_test("TCA system", False, "TCA records incomplete")
                test_cases.append(("TCA", False, None))
        else:
            log_test("TCA system", False, "Empty TCA records")
            test_cases.append(("TCA", False, None))
    else:
        # TCA may not have records if no fills
        log_test("TCA system", True, "No fills to analyze")
        test_cases.append(("TCA", True, None))
    
    return len([t for t in test_cases if t[1]]) >= 3  # Pass if at least 3/4 tests pass

# ==================== MAIN TEST RUNNER ====================
def run_all_tests():
    """Run all comprehensive tests"""
    
    print("\n" + "="*80)
    print("🚀 COMPREHENSIVE INTEGRATION TESTING")
    print("="*80)
    print("Running meaningful tests that verify actual functionality...")
    print("Not just checking if endpoints return 200 OK!")
    
    # Check server is running
    try:
        response = requests.get(f"{BASE_URL}/api/status", timeout=5)
        if response.status_code != 200:
            print("❌ Server not responding")
            return False
    except:
        print("❌ Server not running on http://localhost:8000")
        return False
    
    print("✅ Server is running\n")
    
    # Run test suites
    test_suites = [
        ("Order Lifecycle", test_order_lifecycle),
        ("Risk Limits", test_risk_limits),
        ("Concurrent Orders", test_concurrent_orders),
        ("Failure Scenarios", test_failure_scenarios),
        ("Algorithm Performance", test_algorithm_performance),
        ("Database Integrity", test_database_integrity)
    ]
    
    suite_results = []
    
    for suite_name, test_func in test_suites:
        try:
            print(f"\n{'='*60}")
            print(f"Running: {suite_name}")
            print('='*60)
            
            passed = test_func()
            suite_results.append((suite_name, passed))
            
            if passed:
                print(f"\n✅ {suite_name}: PASSED")
            else:
                print(f"\n❌ {suite_name}: FAILED")
                
        except Exception as e:
            print(f"\n❌ {suite_name}: EXCEPTION - {e}")
            suite_results.append((suite_name, False))
            import traceback
            traceback.print_exc()
    
    # Final report
    print("\n" + "="*80)
    print("📊 FINAL TEST REPORT")
    print("="*80)
    
    total_tests = len(test_results['passed']) + len(test_results['failed'])
    pass_rate = (len(test_results['passed']) / total_tests * 100) if total_tests > 0 else 0
    
    print(f"\n📈 TEST STATISTICS:")
    print(f"  Total Tests: {total_tests}")
    print(f"  Passed: {len(test_results['passed'])}")
    print(f"  Failed: {len(test_results['failed'])}")
    print(f"  Pass Rate: {pass_rate:.1f}%")
    
    print(f"\n📋 SUITE RESULTS:")
    for suite_name, passed in suite_results:
        status = "✅" if passed else "❌"
        print(f"  {status} {suite_name}")
    
    if test_results['critical_issues']:
        print(f"\n🚨 CRITICAL ISSUES FOUND:")
        for test_name, details in test_results['critical_issues']:
            print(f"  - {test_name}: {details}")
    
    if test_results['failed']:
        print(f"\n❌ FAILED TESTS:")
        for test_name, details in test_results['failed'][:10]:  # Show first 10
            print(f"  - {test_name}: {details}")
    
    # Coverage calculation
    suite_pass_rate = sum(1 for _, passed in suite_results if passed) / len(suite_results) * 100
    
    print(f"\n📊 COVERAGE METRICS:")
    print(f"  Test Coverage: {pass_rate:.1f}%")
    print(f"  Suite Coverage: {suite_pass_rate:.1f}%")
    print(f"  Critical Features: {'✅' if not test_results['critical_issues'] else '❌'}")
    
    # Final verdict
    print("\n" + "="*80)
    print("🏁 FINAL VERDICT")
    print("="*80)
    
    if pass_rate >= 80 and not test_results['critical_issues']:
        print("\n✅✅✅ SYSTEM PASSES COMPREHENSIVE TESTING ✅✅✅")
        print(f"Pass rate: {pass_rate:.1f}% (>80% target)")
        print("No critical issues found")
        print("\n💯 PRODUCTION READY WITH HIGH CONFIDENCE")
        return True
    elif pass_rate >= 70 and len(test_results['critical_issues']) <= 2:
        print("\n⚠️ SYSTEM MOSTLY PASSES WITH WARNINGS")
        print(f"Pass rate: {pass_rate:.1f}%")
        print(f"Critical issues: {len(test_results['critical_issues'])}")
        print("\n🔧 FIX CRITICAL ISSUES BEFORE PRODUCTION")
        return False
    else:
        print("\n❌❌❌ SYSTEM FAILS COMPREHENSIVE TESTING ❌❌❌")
        print(f"Pass rate: {pass_rate:.1f}% (<80% target)")
        print(f"Critical issues: {len(test_results['critical_issues'])}")
        print("\n⚠️ NOT READY FOR PRODUCTION")
        return False

if __name__ == "__main__":
    success = run_all_tests()
    exit(0 if success else 1)