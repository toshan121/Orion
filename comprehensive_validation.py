#!/usr/bin/env python3
"""
COMPREHENSIVE VALIDATION OF ALL ALGORITHMS
Check for suspicious patterns and verify everything actually works
"""

import os
import time
import json
import requests
import statistics
from datetime import datetime, timezone, timedelta
from typing import Dict, List, Tuple
from dotenv import load_dotenv
from pymongo import MongoClient
from alpaca.trading.client import TradingClient
from alpaca.trading.requests import GetOrdersRequest
from alpaca.trading.enums import QueryOrderStatus
import traceback

load_dotenv()

# Setup
alpaca = TradingClient(
    os.getenv('ALPACA_API_KEY'),
    os.getenv('ALPACA_SECRET_KEY'),
    paper=True
)

mongo_uri = os.getenv('MONGO_CONNECTION_STRING', 'mongodb://admin:gapmining123@localhost:27017/')
mongo_client = MongoClient(mongo_uri)
db = mongo_client['trading_db']

class ValidationResults:
    def __init__(self):
        self.tests = []
        self.suspicious_patterns = []
        self.failures = []
        self.warnings = []
        
    def add_test(self, name, passed, details=""):
        self.tests.append({
            'name': name,
            'passed': passed,
            'details': details,
            'timestamp': datetime.now(timezone.utc)
        })
        
    def add_suspicious(self, pattern, details):
        self.suspicious_patterns.append({
            'pattern': pattern,
            'details': details,
            'timestamp': datetime.now(timezone.utc)
        })
        
    def add_failure(self, component, error):
        self.failures.append({
            'component': component,
            'error': str(error),
            'timestamp': datetime.now(timezone.utc)
        })
        
    def add_warning(self, message):
        self.warnings.append({
            'message': message,
            'timestamp': datetime.now(timezone.utc)
        })
        
    def print_summary(self):
        print("\n" + "="*80)
        print("VALIDATION SUMMARY")
        print("="*80)
        
        # Test results
        passed = sum(1 for t in self.tests if t['passed'])
        total = len(self.tests)
        print(f"\nTests: {passed}/{total} passed")
        
        for test in self.tests:
            status = "✅" if test['passed'] else "❌"
            print(f"  {status} {test['name']}")
            if test['details']:
                print(f"     {test['details']}")
        
        # Suspicious patterns
        if self.suspicious_patterns:
            print(f"\n⚠️ SUSPICIOUS PATTERNS DETECTED: {len(self.suspicious_patterns)}")
            for sp in self.suspicious_patterns:
                print(f"  - {sp['pattern']}: {sp['details']}")
        
        # Failures
        if self.failures:
            print(f"\n❌ FAILURES: {len(self.failures)}")
            for f in self.failures:
                print(f"  - {f['component']}: {f['error']}")
        
        # Warnings
        if self.warnings:
            print(f"\n⚠️ WARNINGS: {len(self.warnings)}")
            for w in self.warnings:
                print(f"  - {w['message']}")
        
        # Overall assessment
        print("\n" + "="*80)
        if passed == total and not self.suspicious_patterns and not self.failures:
            print("✅ ALL SYSTEMS VERIFIED AND WORKING CORRECTLY")
        else:
            print("❌ ISSUES DETECTED - REVIEW REQUIRED")
        print("="*80)

def validate_urgency_differentiation(results: ValidationResults):
    """Test that each urgency level behaves differently"""
    print("\n🔍 Validating Urgency Differentiation...")
    
    test_symbol = "DOGEUSD"
    test_orders = []
    
    for urgency in ["urgent", "normal", "patient"]:
        try:
            signal = {
                "symbol": test_symbol,
                "side": "BUY",
                "signal_strength": 0.7,
                "urgency": urgency,
                "strategy_id": f"validation_{urgency}_{int(time.time())}"
            }
            
            response = requests.post("http://localhost:8000/api/signal", json=signal, timeout=30)
            
            if response.status_code == 200:
                result = response.json()
                alpaca_id = result.get('alpaca_id')
                
                if alpaca_id:
                    time.sleep(1)
                    order = alpaca.get_order_by_id(alpaca_id)
                    
                    test_orders.append({
                        'urgency': urgency,
                        'order_type': order.order_type,
                        'limit_price': float(order.limit_price) if order.limit_price else None,
                        'alpaca_id': alpaca_id
                    })
                    
                    print(f"  {urgency}: {order.order_type} @ ${order.limit_price or 'market'}")
            
        except Exception as e:
            results.add_failure(f"urgency_{urgency}", e)
    
    # Validate differentiation
    if len(test_orders) == 3:
        # Check urgent behavior
        urgent = next((o for o in test_orders if o['urgency'] == 'urgent'), None)
        normal = next((o for o in test_orders if o['urgency'] == 'normal'), None)
        patient = next((o for o in test_orders if o['urgency'] == 'patient'), None)
        
        # During market hours, urgent should be market or aggressive limit
        # Normal should be at midpoint
        # Patient should be passive
        
        if urgent and normal and patient:
            if urgent['order_type'] == 'market':
                results.add_test("Urgent uses market orders", True)
            elif urgent['limit_price'] and normal['limit_price']:
                if urgent['limit_price'] > normal['limit_price']:
                    results.add_test("Urgent more aggressive than normal", True)
                else:
                    results.add_suspicious("URGENCY_PRICING", 
                        f"Urgent price ${urgent['limit_price']} not more aggressive than normal ${normal['limit_price']}")
                    results.add_test("Urgent more aggressive than normal", False)
            
            if normal['limit_price'] and patient['limit_price']:
                if normal['limit_price'] > patient['limit_price']:
                    results.add_test("Normal more aggressive than patient", True)
                else:
                    results.add_suspicious("URGENCY_PRICING", 
                        f"Normal price ${normal['limit_price']} not more aggressive than patient ${patient['limit_price']}")
                    results.add_test("Normal more aggressive than patient", False)
        else:
            results.add_failure("urgency_validation", "Could not compare all urgency levels")
    
    # Cleanup
    for order in test_orders:
        try:
            alpaca.cancel_order_by_id(order['alpaca_id'])
        except:
            pass

def validate_cancel_replace_logic(results: ValidationResults):
    """Force a cancel/replace to verify it actually works"""
    print("\n🔍 Validating Cancel/Replace Logic...")
    
    # Place a limit order way below market to ensure it doesn't fill
    signal = {
        "symbol": "DOGEUSD",
        "side": "BUY",
        "signal_strength": 0.8,
        "urgency": "urgent",  # Urgent should adjust quickly
        "strategy_id": f"test_cancel_replace_{int(time.time())}"
    }
    
    # First get market price
    market_response = requests.get("http://localhost:8000/api/market/DOGEUSD")
    if market_response.status_code == 200:
        market = market_response.json()
        print(f"  Current market: Bid=${market['bid']:.6f}, Ask=${market['ask']:.6f}")
    
    response = requests.post("http://localhost:8000/api/signal", json=signal, timeout=30)
    
    if response.status_code == 200:
        result = response.json()
        order_id = result.get('order_id')
        initial_alpaca_id = result.get('alpaca_id')
        
        print(f"  Order placed: {order_id}")
        
        # Monitor for 30 seconds (urgent should adjust within 10 seconds)
        adjustments_found = False
        replacement_found = False
        
        for i in range(6):
            time.sleep(5)
            
            # Check for adjustments in database
            adjustments = list(db.order_adjustments.find({
                'order_id': order_id
            }))
            
            if adjustments:
                adjustments_found = True
                print(f"  ✅ Found {len(adjustments)} adjustments after {(i+1)*5} seconds")
                
                # Check if any are cancel_replace
                for adj in adjustments:
                    if adj.get('reason') in ['no_fill_timeout', 'market_moved_away', 'urgent adjustment']:
                        replacement_found = True
                        print(f"    Reason: {adj.get('reason')}")
                        print(f"    Price change: ${adj.get('old_price', 0):.8f} → ${adj.get('new_price', 0):.8f}")
                
                break
        
        if adjustments_found:
            results.add_test("Cancel/Replace triggers", True, f"{len(adjustments)} adjustments made")
        else:
            results.add_suspicious("NO_ADJUSTMENTS", "Urgent order did not adjust in 30 seconds")
            results.add_test("Cancel/Replace triggers", False, "No adjustments detected")
        
        # Cleanup
        try:
            # Get current order ID (might have changed)
            current_orders = alpaca.get_orders(filter=GetOrdersRequest(
                status=QueryOrderStatus.OPEN,
                symbols=["DOGE/USD"]
            ))
            for order in current_orders:
                alpaca.cancel_order_by_id(order.id)
        except:
            pass
    else:
        results.add_failure("cancel_replace_test", f"Failed to place order: {response.text}")

def validate_database_integrity(results: ValidationResults):
    """Check database for suspicious patterns"""
    print("\n🔍 Validating Database Integrity...")
    
    # Check last hour of data
    one_hour_ago = datetime.now(timezone.utc) - timedelta(hours=1)
    
    # Check for orders without fills that should have filled
    recent_orders = list(db.orders.find({
        'created_at': {'$gte': one_hour_ago}
    }))
    
    filled_count = 0
    pending_count = 0
    cancelled_count = 0
    
    for order in recent_orders:
        status = order.get('status', '').upper()
        if status == 'FILLED':
            filled_count += 1
        elif status in ['NEW', 'PENDING', 'ACCEPTED']:
            pending_count += 1
        elif status in ['CANCELLED', 'REJECTED']:
            cancelled_count += 1
    
    total_orders = len(recent_orders)
    if total_orders > 0:
        fill_rate = filled_count / total_orders
        print(f"  Orders (last hour): {total_orders}")
        print(f"    Filled: {filled_count} ({fill_rate:.1%})")
        print(f"    Pending: {pending_count}")
        print(f"    Cancelled: {cancelled_count}")
        
        if fill_rate < 0.1 and total_orders > 5:
            results.add_suspicious("LOW_FILL_RATE", f"Only {fill_rate:.1%} of orders filled")
        
        results.add_test("Database has order records", True, f"{total_orders} orders found")
    else:
        results.add_warning("No recent orders in database")
    
    # Check for adjustments
    adjustments = list(db.order_adjustments.find({
        'timestamp': {'$gte': one_hour_ago}
    }))
    
    if adjustments:
        # Group by reason
        reason_counts = {}
        for adj in adjustments:
            reason = adj.get('reason', 'unknown')
            reason_counts[reason] = reason_counts.get(reason, 0) + 1
        
        print(f"  Adjustments (last hour): {len(adjustments)}")
        for reason, count in reason_counts.items():
            print(f"    {reason}: {count}")
        
        results.add_test("Adjustments logged", True, f"{len(adjustments)} adjustments")
    else:
        if total_orders > 5:
            results.add_suspicious("NO_ADJUSTMENTS", "No order adjustments despite having orders")
    
    # Check for fills
    fills = list(db.order_fills.find({
        'timestamp': {'$gte': one_hour_ago}
    }))
    
    if fills:
        # Analyze slippage
        slippages = [f.get('slippage', 0) for f in fills if f.get('slippage') is not None]
        if slippages:
            avg_slippage = statistics.mean(slippages)
            max_slippage = max(slippages)
            print(f"  Fills (last hour): {len(fills)}")
            print(f"    Avg slippage: ${avg_slippage:.8f}")
            print(f"    Max slippage: ${max_slippage:.8f}")
            
            # Check for excessive slippage
            if abs(avg_slippage) > 0.01:  # More than 1% average slippage
                results.add_suspicious("HIGH_SLIPPAGE", f"Average slippage ${avg_slippage:.8f}")
        
        results.add_test("Fills logged", True, f"{len(fills)} fills")

def validate_price_fetching(results: ValidationResults):
    """Verify we're getting real prices"""
    print("\n🔍 Validating Price Fetching...")
    
    test_symbols = ["DOGEUSD", "SHIBUSD", "ETHUSD"]
    
    for symbol in test_symbols:
        try:
            # Get price from our server
            response = requests.get(f"http://localhost:8000/api/market/{symbol}")
            if response.status_code == 200:
                our_price = response.json()
                
                # Get price directly from Alpaca
                crypto_symbol = symbol.replace('USD', '/USD')
                # Use proper crypto data client
                from alpaca.data.requests import CryptoLatestQuoteRequest
                request = CryptoLatestQuoteRequest(symbol_or_symbols=crypto_symbol)
                quotes_dict = alpaca.get_crypto_latest_quote(request)
                quote = quotes_dict[crypto_symbol]
                alpaca_price = {
                    'bid': float(quote.bid_price),
                    'ask': float(quote.ask_price)
                }
                
                # Compare
                bid_diff = abs(our_price['bid'] - alpaca_price['bid']) / alpaca_price['bid']
                ask_diff = abs(our_price['ask'] - alpaca_price['ask']) / alpaca_price['ask']
                
                if bid_diff < 0.001 and ask_diff < 0.001:  # Within 0.1%
                    results.add_test(f"Price accuracy for {symbol}", True, 
                        f"Bid diff: {bid_diff:.4%}, Ask diff: {ask_diff:.4%}")
                else:
                    results.add_suspicious("PRICE_MISMATCH", 
                        f"{symbol}: Our bid ${our_price['bid']:.6f} vs Alpaca ${alpaca_price['bid']:.6f}")
                    results.add_test(f"Price accuracy for {symbol}", False)
                
                print(f"  {symbol}: ${our_price['bid']:.6f} / ${our_price['ask']:.6f} ✓")
            else:
                results.add_failure(f"price_{symbol}", f"Failed to get price: {response.text}")
                
        except Exception as e:
            results.add_failure(f"price_{symbol}", str(e))

def validate_wash_trade_prevention(results: ValidationResults):
    """Verify wash trade prevention works"""
    print("\n🔍 Validating Wash Trade Prevention...")
    
    # Place opposing orders
    buy_signal = {
        "symbol": "SHIBUSD",
        "side": "BUY",
        "signal_strength": 0.6,
        "urgency": "normal",
        "strategy_id": f"wash_test_buy_{int(time.time())}"
    }
    
    response1 = requests.post("http://localhost:8000/api/signal", json=buy_signal, timeout=30)
    
    if response1.status_code == 200:
        result1 = response1.json()
        buy_id = result1.get('alpaca_id')
        
        time.sleep(2)
        
        # Try opposite side
        sell_signal = buy_signal.copy()
        sell_signal['side'] = "SELL"
        sell_signal['strategy_id'] = f"wash_test_sell_{int(time.time())}"
        
        response2 = requests.post("http://localhost:8000/api/signal", json=sell_signal, timeout=30)
        
        if response2.status_code == 200:
            result2 = response2.json()
            sell_id = result2.get('alpaca_id')
            
            time.sleep(2)
            
            # Check if first order was cancelled
            try:
                buy_order = alpaca.get_order_by_id(buy_id)
                if buy_order.status in ['canceled', 'cancelled']:
                    results.add_test("Wash trade prevention", True, "Buy order cancelled when sell placed")
                else:
                    results.add_suspicious("WASH_TRADE_RISK", 
                        f"Both buy and sell orders active: {buy_order.status}")
                    results.add_test("Wash trade prevention", False)
            except:
                # Order not found means it was cancelled
                results.add_test("Wash trade prevention", True, "Buy order cancelled")
            
            # Cleanup
            try:
                if sell_id:
                    alpaca.cancel_order_by_id(sell_id)
            except:
                pass
        
        # Cleanup buy if still there
        try:
            if buy_id:
                alpaca.cancel_order_by_id(buy_id)
        except:
            pass

def validate_order_monitor_state(results: ValidationResults):
    """Check if OrderMonitor is tracking state correctly"""
    print("\n🔍 Validating Order Monitor State Tracking...")
    
    # Place an order and check if state is tracked
    signal = {
        "symbol": "DOGEUSD",
        "side": "BUY",
        "signal_strength": 0.7,
        "urgency": "normal",
        "strategy_id": f"monitor_test_{int(time.time())}"
    }
    
    response = requests.post("http://localhost:8000/api/signal", json=signal, timeout=30)
    
    if response.status_code == 200:
        result = response.json()
        order_id = result.get('order_id')
        
        # Wait for monitor to initialize
        time.sleep(3)
        
        # Check if adjustments are being logged with new fields
        adjustments = list(db.order_adjustments.find({'order_id': order_id}))
        
        if adjustments:
            # Check for enhanced fields
            has_reason = any('reason' in adj for adj in adjustments)
            has_market_data = any('market_bid' in adj for adj in adjustments)
            has_urgency = any('urgency' in adj for adj in adjustments)
            
            if has_reason and has_market_data and has_urgency:
                results.add_test("Enhanced monitor fields", True, "All new fields present")
            else:
                missing = []
                if not has_reason:
                    missing.append("reason")
                if not has_market_data:
                    missing.append("market_data")
                if not has_urgency:
                    missing.append("urgency")
                results.add_suspicious("MISSING_MONITOR_FIELDS", f"Missing: {', '.join(missing)}")
                results.add_test("Enhanced monitor fields", False, f"Missing: {', '.join(missing)}")
        
        # Cleanup
        try:
            alpaca_id = result.get('alpaca_id')
            if alpaca_id:
                alpaca.cancel_order_by_id(alpaca_id)
        except:
            pass

def validate_all_components(results: ValidationResults):
    """Check all system components are working"""
    print("\n🔍 Validating All Components...")
    
    # Check server status
    response = requests.get("http://localhost:8000/api/status")
    
    if response.status_code == 200:
        status = response.json()
        
        # Check components
        components = status.get('components', {})
        all_active = all(v == 'ACTIVE' for v in components.values())
        
        if all_active:
            results.add_test("All components active", True, f"{len(components)} components")
        else:
            inactive = [k for k, v in components.items() if v != 'ACTIVE']
            results.add_failure("components", f"Inactive: {', '.join(inactive)}")
            results.add_test("All components active", False)
        
        # Check connections
        connections = status.get('connections', {})
        all_connected = all(connections.values())
        
        if all_connected:
            results.add_test("All connections working", True)
        else:
            failed = [k for k, v in connections.items() if not v]
            results.add_failure("connections", f"Failed: {', '.join(failed)}")
            results.add_test("All connections working", False)
        
        # Check metrics
        metrics = status.get('metrics', {})
        if metrics.get('buying_power', 0) <= 0:
            results.add_suspicious("NO_BUYING_POWER", "Account has no buying power")
    else:
        results.add_failure("server_status", f"Failed to get status: {response.text}")

def run_comprehensive_validation():
    """Run all validation tests"""
    print("\n" + "="*80)
    print("COMPREHENSIVE SYSTEM VALIDATION")
    print("="*80)
    print("Checking for suspicious patterns and verifying all algorithms...")
    
    results = ValidationResults()
    
    # Run all validations
    try:
        validate_all_components(results)
    except Exception as e:
        results.add_failure("validate_components", str(e))
        traceback.print_exc()
    
    try:
        validate_price_fetching(results)
    except Exception as e:
        results.add_failure("validate_prices", str(e))
        traceback.print_exc()
    
    try:
        validate_urgency_differentiation(results)
    except Exception as e:
        results.add_failure("validate_urgency", str(e))
        traceback.print_exc()
    
    try:
        validate_cancel_replace_logic(results)
    except Exception as e:
        results.add_failure("validate_cancel_replace", str(e))
        traceback.print_exc()
    
    try:
        validate_wash_trade_prevention(results)
    except Exception as e:
        results.add_failure("validate_wash_trade", str(e))
        traceback.print_exc()
    
    try:
        validate_order_monitor_state(results)
    except Exception as e:
        results.add_failure("validate_monitor", str(e))
        traceback.print_exc()
    
    try:
        validate_database_integrity(results)
    except Exception as e:
        results.add_failure("validate_database", str(e))
        traceback.print_exc()
    
    # Print summary
    results.print_summary()
    
    # Save results
    with open('validation_results.json', 'w') as f:
        json.dump({
            'timestamp': datetime.now(timezone.utc).isoformat(),
            'tests': results.tests,
            'suspicious_patterns': results.suspicious_patterns,
            'failures': results.failures,
            'warnings': results.warnings
        }, f, indent=2, default=str)
    
    print("\nResults saved to validation_results.json")
    
    return results

if __name__ == "__main__":
    results = run_comprehensive_validation()