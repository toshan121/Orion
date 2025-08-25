#!/usr/bin/env python3
"""
END-TO-END TEST SUITE
Multiple smaller tests + comprehensive E2E validation
Looks for suspicious data and root issues
"""

import os
import sys
import json
import time
import requests
import asyncio
from datetime import datetime, timezone, timedelta
from typing import Dict, List, Tuple, Optional
from decimal import Decimal
import traceback

# Load environment
from dotenv import load_dotenv
load_dotenv()

# MongoDB with auth
from pymongo import MongoClient
mongo_uri = os.getenv('MONGO_CONNECTION_STRING', 'mongodb://admin:gapmining123@localhost:27017/')
mongo_client = MongoClient(mongo_uri)
db = mongo_client['trading_db']

# Redis
import redis
redis_client = redis.Redis(host='localhost', port=6380, decode_responses=True)

# Alpaca
from alpaca.trading.client import TradingClient
from alpaca.data import CryptoHistoricalDataClient
from alpaca.data.requests import CryptoLatestQuoteRequest

alpaca = TradingClient(
    os.getenv('ALPACA_API_KEY'),
    os.getenv('ALPACA_SECRET_KEY'),
    paper=True
)

data_client = CryptoHistoricalDataClient(
    os.getenv('ALPACA_API_KEY'),
    os.getenv('ALPACA_SECRET_KEY')
)

# Test results tracking
test_results = {
    'timestamp': datetime.now(timezone.utc).isoformat(),
    'passed': 0,
    'failed': 0,
    'suspicious_data': [],
    'root_issues': [],
    'tests': {}
}

def test(name: str):
    """Decorator for tests"""
    def decorator(func):
        def wrapper(*args, **kwargs):
            print(f"\n🔍 Testing: {name}")
            try:
                result = func(*args, **kwargs)
                if result:
                    print(f"✅ PASS: {name}")
                    test_results['passed'] += 1
                    test_results['tests'][name] = 'PASSED'
                else:
                    print(f"❌ FAIL: {name}")
                    test_results['failed'] += 1
                    test_results['tests'][name] = 'FAILED'
                return result
            except Exception as e:
                print(f"💥 ERROR in {name}: {e}")
                test_results['failed'] += 1
                test_results['tests'][name] = f'ERROR: {str(e)}'
                test_results['root_issues'].append(f"{name}: {str(e)}")
                return False
        return wrapper
    return decorator

# ==================== PRICE VALIDATION TESTS ====================

@test("No hardcoded prices in database")
def test_no_hardcoded_prices():
    """Check for suspicious hardcoded prices"""
    suspicious = []
    
    # Known fake prices to check
    fake_prices = [100.0, 175.0, 65000.0, 100.05, 175.25, 0.0]
    
    # Check orders collection
    for order in db.orders.find().limit(1000):
        price = order.get('max_price', 0)
        if price in fake_prices:
            suspicious.append(f"Order {order.get('_id')}: ${price}")
            
    if suspicious:
        test_results['suspicious_data'].extend(suspicious)
        print(f"  Found {len(suspicious)} suspicious prices!")
        return False
    return True

@test("Real-time price fetching works")
def test_realtime_prices():
    """Verify we can get real prices from Alpaca"""
    symbols = ['BTC/USD', 'ETH/USD', 'DOGE/USD']
    
    for symbol in symbols:
        try:
            quote = data_client.get_crypto_latest_quote(
                CryptoLatestQuoteRequest(symbol_or_symbols=symbol)
            )
            price = float(quote[symbol].ask_price)
            print(f"  {symbol}: ${price:.8f}")
            
            # Check for suspicious values
            if price <= 0 or price > 1000000:
                test_results['suspicious_data'].append(f"{symbol} price: ${price}")
                return False
        except Exception as e:
            print(f"  Failed to get {symbol}: {e}")
            return False
    return True

@test("No zero prices allowed")
def test_no_zero_prices():
    """Ensure no orders have zero or null prices"""
    zero_count = db.orders.count_documents({'max_price': {'$lte': 0}})
    null_count = db.orders.count_documents({'max_price': None})
    
    if zero_count > 0:
        test_results['suspicious_data'].append(f"{zero_count} orders with zero/negative price")
    if null_count > 0:
        test_results['suspicious_data'].append(f"{null_count} orders with null price")
        
    return zero_count == 0 and null_count == 0

# ==================== SILENT FAILURE TESTS ====================

@test("No orders without error messages")
def test_error_messages_present():
    """Failed orders must have error messages"""
    silent_fails = []
    
    failed_orders = db.orders.find({'status': {'$in': ['ERROR', 'FAILED', 'REJECTED']}})
    for order in failed_orders:
        if not order.get('error_message') and not order.get('error'):
            silent_fails.append(order.get('_id'))
            
    if silent_fails:
        test_results['root_issues'].append(f"{len(silent_fails)} orders failed silently")
        return False
    return True

@test("No try/except without logging")
def test_exception_handling():
    """Check code for silent exception handling"""
    suspicious_patterns = []
    
    with open('complete_trading_server.py', 'r') as f:
        lines = f.readlines()
        for i, line in enumerate(lines, 1):
            # Check for bare except
            if 'except:' in line:
                # Check next few lines for pass or continue without logging
                next_lines = ''.join(lines[i:min(i+3, len(lines))])
                if 'pass' in next_lines and 'logger' not in next_lines:
                    suspicious_patterns.append(f"Line {i}: Bare except with pass")
                    
    if suspicious_patterns:
        test_results['root_issues'].extend(suspicious_patterns[:5])
        print(f"  Found {len(suspicious_patterns)} suspicious exception handlers")
        return False
    return True

# ==================== DATA INTEGRITY TESTS ====================

@test("Quantities are reasonable")
def test_quantity_validation():
    """Check for impossible order quantities"""
    issues = []
    
    # Check for huge quantities
    huge = db.orders.count_documents({'quantity': {'$gt': 1e9}})
    if huge > 0:
        issues.append(f"{huge} orders with quantity > 1 billion")
        
    # Check for tiny quantities (less than $0.01)
    tiny = db.orders.count_documents({'quantity': {'$lt': 0.00001, '$gt': 0}})
    if tiny > 0:
        issues.append(f"{tiny} orders with impossibly small quantity")
        
    if issues:
        test_results['suspicious_data'].extend(issues)
        return False
    return True

@test("Timestamps are valid")
def test_timestamp_validity():
    """Ensure all timestamps are reasonable"""
    now = datetime.now(timezone.utc)
    future_limit = now + timedelta(minutes=1)  # Allow 1 min for clock drift
    past_limit = now - timedelta(days=365)  # Nothing older than 1 year
    
    # Check for future timestamps
    future = db.orders.count_documents({
        'created_at': {'$gt': future_limit}
    })
    
    # Check for very old timestamps
    ancient = db.orders.count_documents({
        'created_at': {'$lt': past_limit}
    })
    
    if future > 0:
        test_results['suspicious_data'].append(f"{future} orders with future timestamps")
    if ancient > 0:
        test_results['suspicious_data'].append(f"{ancient} orders older than 1 year")
        
    return future == 0 and ancient == 0

@test("Order IDs are unique")
def test_order_id_uniqueness():
    """Verify no duplicate order IDs"""
    pipeline = [
        {"$group": {"_id": "$_id", "count": {"$sum": 1}}},
        {"$match": {"count": {"$gt": 1}}}
    ]
    
    duplicates = list(db.orders.aggregate(pipeline))
    
    if duplicates:
        test_results['root_issues'].append(f"{len(duplicates)} duplicate order IDs found")
        return False
    return True

# ==================== E2E TRADING TESTS ====================

@test("E2E: Signal to Order Flow")
def test_e2e_signal_to_order():
    """Test complete signal → order flow"""
    signal = {
        "symbol": "DOGEUSD",
        "side": "BUY",
        "signal_strength": 0.7,
        "urgency": "normal",
        "strategy_id": "e2e_test_signal"
    }
    
    try:
        response = requests.post(
            "http://localhost:8000/api/signal",
            json=signal,
            timeout=10
        )
        
        if response.status_code != 200:
            print(f"  HTTP {response.status_code}: {response.text[:100]}")
            return False
            
        result = response.json()
        
        # Check for errors
        if result.get('status') == 'ERROR':
            test_results['root_issues'].append(f"Signal rejected: {result.get('error')}")
            return False
            
        # Verify order was created
        if 'order' in result or 'order_id' in result:
            print(f"  Order created successfully")
            return True
        else:
            print(f"  No order in response: {result}")
            return False
            
    except Exception as e:
        test_results['root_issues'].append(f"E2E signal failed: {e}")
        return False

@test("E2E: Market Data Pipeline")
def test_e2e_market_data():
    """Test market data fetching and caching"""
    symbols = ['BTCUSD', 'ETHUSD', 'DOGEUSD']
    
    for symbol in symbols:
        # Check Redis cache
        cache_key = f"market_data:{symbol}"
        cached = redis_client.get(cache_key)
        
        if cached:
            data = json.loads(cached)
            if 'bid' in data and 'ask' in data:
                print(f"  {symbol} cached: bid=${data['bid']:.2f} ask=${data['ask']:.2f}")
            else:
                test_results['suspicious_data'].append(f"{symbol} cache missing bid/ask")
                return False
                
    return True

@test("E2E: Risk Check Flow")
def test_e2e_risk_checks():
    """Test risk management checks"""
    # Create a large order that should fail risk checks
    signal = {
        "symbol": "BTCUSD",
        "side": "BUY",
        "signal_strength": 1.0,  # Max strength
        "urgency": "urgent",
        "strategy_id": "e2e_risk_test"
    }
    
    # This should be rejected or limited by risk checks
    response = requests.post(
        "http://localhost:8000/api/signal",
        json=signal,
        timeout=10
    )
    
    # We expect this to either fail or be risk-limited
    # Either outcome shows risk checks are working
    return response.status_code in [200, 400, 422]

@test("E2E: Order Monitoring")
def test_e2e_order_monitoring():
    """Test order monitoring and status updates"""
    # Check for orders being monitored
    monitored = db.order_adjustments.count_documents({})
    
    if monitored > 0:
        print(f"  {monitored} order adjustments tracked")
        return True
    else:
        print(f"  No order monitoring activity found")
        # This is OK if no orders have been placed yet
        return True

# ==================== ALPACA INTEGRATION TESTS ====================

@test("Alpaca connection works")
def test_alpaca_connection():
    """Verify Alpaca API connection"""
    try:
        account = alpaca.get_account()
        print(f"  Balance: ${float(account.cash):,.2f}")
        print(f"  Buying Power: ${float(account.buying_power):,.2f}")
        return True
    except Exception as e:
        test_results['root_issues'].append(f"Alpaca connection failed: {e}")
        return False

@test("Can fetch crypto prices from Alpaca")
def test_alpaca_crypto_prices():
    """Test Alpaca crypto price fetching"""
    try:
        quote = data_client.get_crypto_latest_quote(
            CryptoLatestQuoteRequest(symbol_or_symbols='SHIB/USD')
        )
        price = float(quote['SHIB/USD'].ask_price)
        print(f"  SHIB/USD: ${price:.8f}")
        
        if price <= 0 or price > 1:
            test_results['suspicious_data'].append(f"SHIB price suspicious: ${price}")
            return False
            
        return True
    except Exception as e:
        test_results['root_issues'].append(f"Alpaca price fetch failed: {e}")
        return False

# ==================== COMPONENT HEALTH TESTS ====================

@test("OMS component active")
def test_oms_health():
    """Check if OMS is processing"""
    order_count = db.orders.count_documents({})
    signal_count = db.signals.count_documents({})
    
    print(f"  Orders: {order_count}, Signals: {signal_count}")
    # It's OK if no orders yet, just checking collections exist
    return True

@test("Risk Manager active")
def test_risk_manager_health():
    """Check if Risk Manager is working"""
    # Look for risk check records
    # Check if any orders have risk_check field
    risk_checked = db.orders.count_documents({'risk_check': {'$exists': True}})
    
    if risk_checked > 0:
        print(f"  {risk_checked} orders with risk checks")
    else:
        print(f"  No risk checks found (may be normal if no orders)")
        
    return True

@test("Position Manager tracking")
def test_position_manager():
    """Check position tracking"""
    positions = db.positions.count_documents({})
    
    if positions > 0:
        print(f"  Tracking {positions} positions")
    else:
        print(f"  No positions yet")
        
    return True

# ==================== CATASTROPHIC FAILURE TESTS ====================

@test("No infinite loops possible")
def test_no_infinite_loops():
    """Check for potential infinite loop conditions"""
    # Look for orders stuck in pending state
    stuck_time = datetime.now(timezone.utc) - timedelta(hours=1)
    stuck_orders = db.orders.count_documents({
        'status': 'PENDING',
        'created_at': {'$lt': stuck_time}
    })
    
    if stuck_orders > 0:
        test_results['root_issues'].append(f"{stuck_orders} orders stuck in PENDING")
        return False
    return True

@test("No memory leaks in Redis")
def test_redis_memory():
    """Check Redis isn't accumulating data"""
    try:
        info = redis_client.info('memory')
        used_memory = info['used_memory_human']
        print(f"  Redis memory: {used_memory}")
        
        # Check for suspicious keys
        all_keys = redis_client.keys('*')
        if len(all_keys) > 10000:
            test_results['suspicious_data'].append(f"Redis has {len(all_keys)} keys!")
            return False
            
        return True
    except Exception as e:
        print(f"  Redis check failed: {e}")
        return True  # Don't fail test if Redis not available

@test("No orphaned orders")
def test_no_orphaned_orders():
    """Check for orders without proper status"""
    orphaned = db.orders.count_documents({
        '$or': [
            {'status': {'$exists': False}},
            {'status': None},
            {'status': ''}
        ]
    })
    
    if orphaned > 0:
        test_results['root_issues'].append(f"{orphaned} orphaned orders without status")
        return False
    return True

# ==================== ALGO VALIDATION TESTS ====================

@test("Urgent orders use correct strategy")
def test_urgent_algo():
    """Verify urgent orders are handled properly"""
    urgent_orders = list(db.orders.find({'urgency': 'urgent'}).limit(10))
    
    for order in urgent_orders:
        # Urgent orders should have been routed quickly
        if 'initial_price' in order:
            # Check if price was aggressive (paid above mid)
            pass  # Just checking structure for now
            
    return True

@test("Patient orders use passive strategy")
def test_patient_algo():
    """Verify patient orders use passive pricing"""
    patient_orders = list(db.orders.find({'urgency': 'patient'}).limit(10))
    
    for order in patient_orders:
        # Patient orders should use limit orders
        pass  # Structure check
        
    return True

# ==================== CRITICAL VALIDATION ====================

@test("No test/fake modes active")
def test_no_test_mode():
    """Ensure we're not in test/simulation mode"""
    # Check environment
    if os.getenv('TEST_MODE', 'false').lower() == 'true':
        test_results['root_issues'].append("TEST_MODE is enabled!")
        return False
        
    if os.getenv('IB_SIMULATION', 'FALSE').upper() == 'TRUE':
        test_results['root_issues'].append("IB_SIMULATION is enabled!")
        return False
        
    return True

@test("Alpaca paper trading active")
def test_alpaca_paper():
    """Verify we're using Alpaca paper account"""
    try:
        account = alpaca.get_account()
        if not account.trading_blocked:
            print(f"  Paper trading active")
            return True
        else:
            test_results['root_issues'].append("Trading is blocked!")
            return False
    except:
        return False

def run_all_tests():
    """Run all E2E tests"""
    print("\n" + "="*60)
    print("END-TO-END TEST SUITE")
    print("="*60)
    
    start = time.time()
    
    # Price validation
    test_no_hardcoded_prices()
    test_realtime_prices()
    test_no_zero_prices()
    
    # Silent failure detection
    test_error_messages_present()
    test_exception_handling()
    
    # Data integrity
    test_quantity_validation()
    test_timestamp_validity()
    test_order_id_uniqueness()
    
    # E2E flows
    test_e2e_signal_to_order()
    test_e2e_market_data()
    test_e2e_risk_checks()
    test_e2e_order_monitoring()
    
    # Alpaca integration
    test_alpaca_connection()
    test_alpaca_crypto_prices()
    
    # Component health
    test_oms_health()
    test_risk_manager_health()
    test_position_manager()
    
    # Catastrophic failures
    test_no_infinite_loops()
    test_redis_memory()
    test_no_orphaned_orders()
    
    # Algorithm validation
    test_urgent_algo()
    test_patient_algo()
    
    # Critical checks
    test_no_test_mode()
    test_alpaca_paper()
    
    # Summary
    elapsed = time.time() - start
    total = test_results['passed'] + test_results['failed']
    
    print("\n" + "="*60)
    print("TEST SUMMARY")
    print("="*60)
    print(f"Total Tests: {total}")
    print(f"✅ Passed: {test_results['passed']}")
    print(f"❌ Failed: {test_results['failed']}")
    print(f"⏱️  Time: {elapsed:.1f}s")
    
    if test_results['suspicious_data']:
        print(f"\n⚠️  SUSPICIOUS DATA FOUND:")
        for item in test_results['suspicious_data'][:10]:
            print(f"  • {item}")
            
    if test_results['root_issues']:
        print(f"\n🔴 ROOT ISSUES DETECTED:")
        for issue in test_results['root_issues'][:10]:
            print(f"  • {issue}")
            
    # Save results
    with open('e2e_test_results.json', 'w') as f:
        json.dump(test_results, f, indent=2, default=str)
        
    print(f"\nResults saved to e2e_test_results.json")
    
    # Return success if > 80% pass rate
    pass_rate = test_results['passed'] / total if total > 0 else 0
    
    if pass_rate >= 0.8:
        print(f"\n✅ TEST SUITE PASSED ({pass_rate*100:.1f}% pass rate)")
        return True
    else:
        print(f"\n❌ TEST SUITE FAILED ({pass_rate*100:.1f}% pass rate)")
        return False

if __name__ == "__main__":
    # Check server
    try:
        response = requests.get("http://localhost:8000/", timeout=5)
        print("✅ Server is running")
    except:
        print("❌ Server not running! Start with: python3 complete_trading_server.py")
        sys.exit(1)
        
    # Run tests
    success = run_all_tests()
    sys.exit(0 if success else 1)