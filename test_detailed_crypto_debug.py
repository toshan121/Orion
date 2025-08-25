#!/usr/bin/env python3
"""
DETAILED CRYPTO DEBUG TEST - Real-time logging validation
Tests all algorithms with comprehensive debug output validation
Shows exactly what's happening at bid/ask level during execution
"""

import requests
import pymongo
import os
import time
import json
from datetime import datetime, timezone
from dotenv import load_dotenv
load_dotenv()

MONGO_CONNECTION_STRING = os.getenv('MONGO_CONNECTION_STRING', 'mongodb://admin:gapmining123@localhost:27017/')

def test_crypto_with_detailed_logging():
    print("🔍 DETAILED CRYPTO DEBUG TEST - COMPREHENSIVE LOGGING")
    print("="*80)
    print(f"Start: {datetime.now(timezone.utc).strftime('%H:%M:%S UTC')}")
    print("Testing all algorithms with real-time market data")
    print("Validating bid/ask logging at every step")
    print("="*80)
    
    mongo_client = pymongo.MongoClient(MONGO_CONNECTION_STRING)
    db = mongo_client['orion']
    
    test_results = {
        'orders_tested': [],
        'market_snapshots': [],
        'debug_validations': [],
        'execution_analysis': []
    }
    
    # Test sequence: URGENT -> NORMAL -> PATIENT
    algorithms = [
        {'urgency': 'urgent', 'expected_behavior': 'Market order, immediate fill at/near ASK'},
        {'urgency': 'normal', 'expected_behavior': 'Limit order, reasonable fill between BID-ASK'},  
        {'urgency': 'patient', 'expected_behavior': 'Limit order near BID, wait for good price'}
    ]
    
    for i, algo in enumerate(algorithms, 1):
        print(f"\\n" + "="*60)
        print(f"🧪 TEST {i}/3: {algo['urgency'].upper()} ALGORITHM")
        print(f"Expected: {algo['expected_behavior']}")
        print("="*60)
        
        # Step 1: Get detailed market snapshot
        print("\\n📊 STEP 1: Market Data Collection")
        market_snapshot = get_detailed_market_snapshot("DOGEUSD")
        if not market_snapshot:
            print("❌ Cannot get market data - aborting test")
            continue
            
        test_results['market_snapshots'].append(market_snapshot)
        
        # Step 2: Send order with full logging capture
        print("\\n📤 STEP 2: Order Placement")
        order_result = send_and_track_order(algo['urgency'], "DOGEUSD", market_snapshot)
        test_results['orders_tested'].append(order_result)
        
        if order_result['status'] != 'ACCEPTED':
            print(f"⚠️  Order {order_result['status']}: {order_result.get('reason', 'Unknown')}")
            continue
            
        # Step 3: Monitor execution with detailed tracking
        print("\\n⏳ STEP 3: Execution Monitoring")
        execution_result = monitor_execution_detailed(order_result, market_snapshot, 120)  # 2 minutes
        test_results['execution_analysis'].append(execution_result)
        
        # Step 4: Validate algorithm behavior
        print("\\n🔍 STEP 4: Algorithm Validation")
        validation = validate_algorithm_execution(algo, execution_result, market_snapshot)
        test_results['debug_validations'].append(validation)
        
        print(f"\\n⏸️  Waiting 30s before next algorithm test...")
        time.sleep(30)
    
    # Final comprehensive analysis
    print("\\n" + "="*80)
    print("🎯 DETAILED DEBUG TEST RESULTS")
    print("="*80)
    generate_detailed_analysis(test_results)

def get_detailed_market_snapshot(symbol):
    """Get comprehensive market data with timing"""
    start_time = datetime.now(timezone.utc)
    
    try:
        response = requests.get(f"http://localhost:8000/api/market/{symbol}", timeout=10)
        end_time = datetime.now(timezone.utc)
        
        if response.status_code == 200:
            data = response.json()
            bid = float(data.get('bid', 0))
            ask = float(data.get('ask', 0))
            
            snapshot = {
                'symbol': symbol,
                'timestamp': start_time,
                'response_time_ms': (end_time - start_time).total_seconds() * 1000,
                'bid': bid,
                'ask': ask,
                'mid': (bid + ask) / 2,
                'spread': ask - bid,
                'spread_bps': ((ask - bid) / ((bid + ask) / 2)) * 10000 if bid > 0 and ask > 0 else 0
            }
            
            print(f"  📈 Market Data Retrieved:")
            print(f"     BID: ${bid:.6f}")
            print(f"     ASK: ${ask:.6f}")
            print(f"     MID: ${snapshot['mid']:.6f}")
            print(f"     Spread: {snapshot['spread_bps']:.1f} bps")
            print(f"     Response Time: {snapshot['response_time_ms']:.1f}ms")
            
            return snapshot
        else:
            print(f"  ❌ Market data HTTP error: {response.status_code}")
            return None
            
    except Exception as e:
        print(f"  ❌ Market data exception: {e}")
        return None

def send_and_track_order(urgency, symbol, market_snapshot):
    """Send order with comprehensive tracking"""
    
    signal_data = {
        "symbol": symbol,
        "side": "BUY",
        "signal_strength": 0.9,
        "urgency": urgency,
        "strategy_id": f"debug_test_{urgency}_{datetime.now().strftime('%H%M%S')}"
    }
    
    order_result = {
        'urgency': urgency,
        'symbol': symbol,
        'send_time': datetime.now(timezone.utc),
        'signal_data': signal_data,
        'market_at_send': market_snapshot,
        'status': 'UNKNOWN',
        'order_id': None,
        'reason': None
    }
    
    print(f"  🚀 Sending {urgency.upper()} order...")
    print(f"     Symbol: {symbol}")
    print(f"     Market at send: BID=${market_snapshot['bid']:.6f}, ASK=${market_snapshot['ask']:.6f}")
    
    try:
        response = requests.post("http://localhost:8000/api/signal", json=signal_data, timeout=15)
        response_time = datetime.now(timezone.utc)
        
        if response.status_code == 200:
            response_data = response.json()
            
            if response_data.get('status') == 'REJECTED':
                order_result['status'] = 'REJECTED'
                order_result['reason'] = response_data.get('error', 'Unknown rejection')
                print(f"     ❌ REJECTED: {order_result['reason']}")
            else:
                order_result['status'] = 'ACCEPTED' 
                order_result['order_id'] = response_data.get('order_id')
                order_result['response_time'] = (response_time - order_result['send_time']).total_seconds() * 1000
                print(f"     ✅ ACCEPTED: {order_result['order_id']}")
                print(f"     Response time: {order_result['response_time']:.1f}ms")
        else:
            order_result['status'] = 'HTTP_ERROR'
            order_result['reason'] = f"HTTP {response.status_code}"
            print(f"     ❌ HTTP ERROR: {response.status_code}")
            
    except Exception as e:
        order_result['status'] = 'EXCEPTION'
        order_result['reason'] = str(e)
        print(f"     ❌ EXCEPTION: {e}")
    
    return order_result

def monitor_execution_detailed(order_result, market_snapshot, timeout_seconds):
    """Monitor order execution with detailed logging"""
    
    if order_result['status'] != 'ACCEPTED':
        return {'status': 'NOT_MONITORED', 'reason': 'Order not accepted'}
    
    order_id = order_result['order_id']
    urgency = order_result['urgency']
    
    print(f"  👁️  Monitoring {urgency.upper()} order: {order_id}")
    print(f"     Expected behavior based on urgency:")
    
    if urgency == 'urgent':
        print(f"       • Should use MARKET ORDER")
        print(f"       • Should fill immediately at/near ASK: ${market_snapshot['ask']:.6f}")
    elif urgency == 'normal':
        print(f"       • Should use LIMIT ORDER")
        print(f"       • Should fill between BID-ASK: ${market_snapshot['bid']:.6f} - ${market_snapshot['ask']:.6f}")
    else:  # patient
        print(f"       • Should use LIMIT ORDER near BID")
        print(f"       • Should wait for good price near: ${market_snapshot['bid']:.6f}")
    
    mongo_client = pymongo.MongoClient(MONGO_CONNECTION_STRING)
    db = mongo_client['orion']
    
    start_monitoring = datetime.now(timezone.utc)
    check_count = 0
    
    while (datetime.now(timezone.utc) - start_monitoring).total_seconds() < timeout_seconds:
        check_count += 1
        elapsed = (datetime.now(timezone.utc) - start_monitoring).total_seconds()
        
        print(f"     Check #{check_count} at {elapsed:.1f}s...")
        
        # Check for fill
        fill_doc = db.order_fills.find_one({'order_id': order_id})
        if fill_doc:
            fill_price = fill_doc.get('fill_price', 0)
            fill_time = fill_doc.get('timestamp')
            fill_duration = (fill_time - order_result['send_time']).total_seconds() if fill_time else 0
            
            print(f"     ✅ FILLED @ ${fill_price:.6f}")
            print(f"     Fill time: {fill_duration:.1f}s after order placement")
            
            # Detailed execution analysis
            vs_bid = fill_price - market_snapshot['bid']
            vs_ask = fill_price - market_snapshot['ask'] 
            vs_mid = fill_price - market_snapshot['mid']
            
            print(f"     📊 EXECUTION ANALYSIS:")
            print(f"        vs BID: ${vs_bid:+.6f} ({vs_bid/market_snapshot['bid']*100:+.2f}%)")
            print(f"        vs ASK: ${vs_ask:+.6f} ({vs_ask/market_snapshot['ask']*100:+.2f}%)")
            print(f"        vs MID: ${vs_mid:+.6f} ({vs_mid/market_snapshot['mid']*100:+.2f}%)")
            
            return {
                'status': 'FILLED',
                'fill_price': fill_price,
                'fill_duration_seconds': fill_duration,
                'vs_bid': vs_bid,
                'vs_ask': vs_ask,
                'vs_mid': vs_mid,
                'checks_needed': check_count
            }
        
        # Check order status
        order_doc = db.orders.find_one({'order_id': order_id})
        if order_doc:
            status = order_doc.get('status', 'UNKNOWN')
            print(f"        Status: {status}")
            
            if status in ['CANCELLED', 'REJECTED', 'FAILED']:
                print(f"     ❌ Order ended with status: {status}")
                return {
                    'status': status,
                    'monitoring_duration': elapsed,
                    'checks_performed': check_count
                }
        
        time.sleep(10)  # Check every 10 seconds
    
    print(f"     ⏰ Monitoring timeout after {timeout_seconds}s")
    return {
        'status': 'TIMEOUT',
        'monitoring_duration': timeout_seconds,
        'checks_performed': check_count
    }

def validate_algorithm_execution(algo_config, execution_result, market_snapshot):
    """Validate that algorithm behaved as expected"""
    
    urgency = algo_config['urgency']
    validation = {
        'urgency': urgency,
        'expected_behavior': algo_config['expected_behavior'],
        'execution_result': execution_result,
        'validation_passed': True,
        'issues_found': []
    }
    
    if execution_result['status'] != 'FILLED':
        validation['validation_passed'] = False
        validation['issues_found'].append(f"Order did not fill: {execution_result['status']}")
        print(f"  ❌ VALIDATION FAILED: {validation['issues_found'][-1]}")
        return validation
    
    fill_price = execution_result['fill_price']
    bid = market_snapshot['bid']
    ask = market_snapshot['ask']
    mid = market_snapshot['mid']
    
    print(f"  🔍 Validating {urgency.upper()} execution...")
    
    # Algorithm-specific validation
    if urgency == 'urgent':
        # URGENT should hit ASK or pay minimal premium for immediacy
        if fill_price > ask + 0.01:  # Allow 1 cent slippage
            validation['validation_passed'] = False
            validation['issues_found'].append(f"URGENT overpaid: ${fill_price:.6f} vs ASK ${ask:.6f} (premium: ${fill_price - ask:.6f})")
        else:
            print(f"     ✅ URGENT correctly hit market (slippage: ${fill_price - ask:+.6f})")
            
    elif urgency == 'normal':
        # NORMAL should get reasonable fill, not necessarily ASK
        if fill_price > ask + 0.005:
            validation['validation_passed'] = False
            validation['issues_found'].append(f"NORMAL overpaid: ${fill_price:.6f} vs ASK ${ask:.6f}")
        else:
            print(f"     ✅ NORMAL got reasonable price (vs ASK: ${fill_price - ask:+.6f})")
            
    elif urgency == 'patient':
        # PATIENT should get excellent price
        if fill_price > mid + 0.01:
            validation['validation_passed'] = False
            validation['issues_found'].append(f"PATIENT paid too much: ${fill_price:.6f} vs MID ${mid:.6f}")
        else:
            print(f"     ✅ PATIENT got good price (vs MID: ${fill_price - mid:+.6f})")
    
    if validation['validation_passed']:
        print(f"  ✅ {urgency.upper()} VALIDATION PASSED")
    else:
        print(f"  ❌ {urgency.upper()} VALIDATION FAILED")
        for issue in validation['issues_found']:
            print(f"     • {issue}")
    
    return validation

def generate_detailed_analysis(test_results):
    """Generate comprehensive analysis of test results"""
    
    orders_tested = len(test_results['orders_tested'])
    accepted_orders = [o for o in test_results['orders_tested'] if o['status'] == 'ACCEPTED']
    filled_orders = [e for e in test_results['execution_analysis'] if e['status'] == 'FILLED']
    passed_validations = [v for v in test_results['debug_validations'] if v['validation_passed']]
    
    print(f"📊 COMPREHENSIVE ANALYSIS:")
    print(f"   Orders Tested: {orders_tested}")
    print(f"   Orders Accepted: {len(accepted_orders)}")
    print(f"   Orders Filled: {len(filled_orders)}")
    print(f"   Validations Passed: {len(passed_validations)}")
    
    if test_results['market_snapshots']:
        avg_spread = sum(s['spread_bps'] for s in test_results['market_snapshots']) / len(test_results['market_snapshots'])
        print(f"   Average Spread: {avg_spread:.1f} bps")
    
    # Algorithm-specific analysis
    print(f"\\n📈 ALGORITHM PERFORMANCE:")
    for urgency in ['urgent', 'normal', 'patient']:
        urgency_orders = [o for o in test_results['orders_tested'] if o.get('urgency') == urgency]
        urgency_validations = [v for v in test_results['debug_validations'] if v.get('urgency') == urgency]
        
        if urgency_orders:
            order = urgency_orders[0]  # Should only be one per urgency
            validation = urgency_validations[0] if urgency_validations else None
            
            print(f"   {urgency.upper()}:")
            print(f"     Status: {order['status']}")
            if validation:
                print(f"     Validation: {'PASSED' if validation['validation_passed'] else 'FAILED'}")
                if validation['issues_found']:
                    for issue in validation['issues_found']:
                        print(f"       Issue: {issue}")
    
    # Final assessment
    critical_issues = []
    for validation in test_results['debug_validations']:
        if not validation['validation_passed']:
            critical_issues.extend(validation['issues_found'])
    
    if critical_issues:
        print(f"\\n❌ CRITICAL ISSUES FOUND:")
        for i, issue in enumerate(critical_issues, 1):
            print(f"   {i}. {issue}")
        print(f"\\n❌ DETAILED DEBUG TEST FAILED")
        return False
    else:
        print(f"\\n✅ DETAILED DEBUG TEST PASSED")
        print(f"   All algorithms executed correctly with comprehensive logging")
        return True

if __name__ == "__main__":
    try:
        success = test_crypto_with_detailed_logging()
        exit(0 if success else 1)
    except KeyboardInterrupt:
        print("\\n⏹️  Test interrupted")
        exit(2)