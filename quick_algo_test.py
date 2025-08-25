#!/usr/bin/env python3
"""
QUICK ALGORITHM DIFFERENTIATION TEST
Verify all 3 algorithms work with proper behavior differences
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

def test_algorithm(urgency, symbol="DOGEUSD"):
    """Test a single algorithm and verify behavior"""
    print(f"\n{'='*60}")
    print(f"TESTING {urgency.upper()} ALGORITHM")
    print(f"{'='*60}")
    
    # Create signal with appropriate strength
    strength_map = {
        'urgent': 0.95,
        'normal': 0.7,
        'patient': 0.4
    }
    
    signal = {
        "symbol": symbol,
        "side": "BUY",
        "signal_strength": strength_map[urgency],
        "urgency": urgency,
        "strategy_id": f"{urgency}_test_{int(time.time())}"
    }
    
    print(f"Sending {urgency} signal...")
    response = requests.post("http://localhost:8000/api/signal", json=signal, timeout=30)
    
    if response.status_code != 200:
        print(f"❌ Failed: {response.text}")
        return None
        
    result = response.json()
    order_id = result.get('order_id')
    alpaca_id = result.get('alpaca_id')
    
    print(f"✅ Order created: {order_id}")
    
    # Wait a moment for order to process
    time.sleep(2)
    
    # Get the Alpaca order
    try:
        alpaca_order = alpaca.get_order_by_id(alpaca_id)
        
        # Get market prices for comparison
        market_response = requests.get(f"http://localhost:8000/api/market/{symbol}")
        market = market_response.json() if market_response.status_code == 200 else {}
        
        print(f"\nOrder Details:")
        print(f"  Type: {alpaca_order.order_type}")
        print(f"  Status: {alpaca_order.status}")
        
        if alpaca_order.order_type == 'limit' and alpaca_order.limit_price:
            limit = float(alpaca_order.limit_price)
            print(f"  Limit Price: ${limit:.6f}")
            
            if market:
                bid = market.get('bid', 0)
                ask = market.get('ask', 0)
                mid = market.get('mid', 0)
                
                print(f"\nMarket Prices:")
                print(f"  Bid: ${bid:.6f}")
                print(f"  Mid: ${mid:.6f}")
                print(f"  Ask: ${ask:.6f}")
                
                # Verify placement logic
                if urgency == 'urgent':
                    # Should be aggressive - closer to ask for buy
                    expected = ask
                    diff = abs(limit - expected) / expected if expected else 0
                    print(f"\n  Placement: {diff:.2%} from ask (should be close)")
                    
                elif urgency == 'normal':
                    # Should be at midpoint
                    expected = mid
                    diff = abs(limit - expected) / expected if expected else 0
                    print(f"\n  Placement: {diff:.2%} from midpoint (should be close)")
                    
                elif urgency == 'patient':
                    # Should be at bid for buy
                    expected = bid
                    diff = abs(limit - expected) / expected if expected else 0
                    print(f"\n  Placement: {diff:.2%} from bid (should be close)")
        
        # Monitor for adjustments (briefly)
        print(f"\nMonitoring for adjustments (15 seconds)...")
        initial_limit = float(alpaca_order.limit_price) if alpaca_order.limit_price else None
        
        time.sleep(15)
        
        # Check for adjustments in database
        adjustments = list(db.order_adjustments.find({'order_id': order_id}))
        
        if adjustments:
            print(f"✅ Found {len(adjustments)} adjustment(s)")
            for adj in adjustments:
                print(f"  - Reason: {adj.get('reason')}")
                if 'new_price' in adj:
                    print(f"    Price: ${adj.get('old_price', 0):.6f} → ${adj.get('new_price', 0):.6f}")
        else:
            if urgency == 'urgent':
                print("⚠️ No adjustments (urgent should adjust quickly)")
            else:
                print("No adjustments yet")
        
        # Cancel the order
        try:
            alpaca.cancel_order_by_id(alpaca_id)
            print("Order cancelled for cleanup")
        except:
            pass
            
        return {
            'order_id': order_id,
            'type': alpaca_order.order_type,
            'initial_limit': initial_limit,
            'adjustments': len(adjustments),
            'status': alpaca_order.status
        }
        
    except Exception as e:
        print(f"Error checking order: {e}")
        return None

def analyze_results(results):
    """Analyze test results for correctness"""
    print(f"\n{'='*80}")
    print("ANALYSIS REPORT")
    print(f"{'='*80}")
    
    issues = []
    
    # Check URGENT
    urgent = results.get('urgent')
    if urgent:
        print(f"\nURGENT Algorithm:")
        print(f"  Order Type: {urgent['type']}")
        print(f"  Adjustments: {urgent['adjustments']}")
        
        if urgent['type'] == 'limit' and urgent['adjustments'] == 0:
            issues.append("URGENT: No adjustments detected (should adjust every 5-10s)")
        print(f"  ✅ Behavior: {'Aggressive' if urgent['adjustments'] > 0 else 'Passive (WARNING)'}")
    else:
        issues.append("URGENT: Failed to create order")
    
    # Check NORMAL
    normal = results.get('normal')
    if normal:
        print(f"\nNORMAL Algorithm:")
        print(f"  Order Type: {normal['type']}")
        print(f"  Adjustments: {normal['adjustments']}")
        print(f"  ✅ Behavior: Balanced")
    else:
        issues.append("NORMAL: Failed to create order")
    
    # Check PATIENT
    patient = results.get('patient')
    if patient:
        print(f"\nPATIENT Algorithm:")
        print(f"  Order Type: {patient['type']}")
        print(f"  Adjustments: {patient['adjustments']}")
        
        if patient['adjustments'] > 2:
            issues.append(f"PATIENT: Too many adjustments ({patient['adjustments']})")
        print(f"  ✅ Behavior: {'Passive' if patient['adjustments'] <= 1 else 'Too Active (WARNING)'}")
    else:
        issues.append("PATIENT: Failed to create order")
    
    # Check differentiation
    if urgent and normal and patient:
        if urgent['type'] == normal['type'] == patient['type'] == 'limit':
            # All using limits is OK, but behavior should differ
            if urgent['adjustments'] <= normal['adjustments']:
                issues.append("DIFFERENTIATION: Urgent not more aggressive than normal")
            if normal['adjustments'] <= patient['adjustments']:
                issues.append("DIFFERENTIATION: Normal not more active than patient")
    
    # Final verdict
    print(f"\n{'='*80}")
    if issues:
        print("❌ ISSUES DETECTED:")
        for issue in issues:
            print(f"  - {issue}")
    else:
        print("✅ ALL ALGORITHMS WORKING CORRECTLY")
        print("  - Urgent: Aggressive execution")
        print("  - Normal: Balanced approach")
        print("  - Patient: Passive waiting")
    print(f"{'='*80}")
    
    return len(issues) == 0

def check_database_health():
    """Quick database health check"""
    print("\nDatabase Check:")
    
    # Check recent activity
    recent_orders = db.orders.count_documents({
        'timestamp': {'$gte': datetime.now(timezone.utc).replace(hour=0, minute=0, second=0)}
    })
    
    recent_fills = db.order_fills.count_documents({
        'timestamp': {'$gte': datetime.now(timezone.utc).replace(hour=0, minute=0, second=0)}
    })
    
    recent_adjustments = db.order_adjustments.count_documents({
        'timestamp': {'$gte': datetime.now(timezone.utc).replace(hour=0, minute=0, second=0)}
    })
    
    print(f"  Orders today: {recent_orders}")
    print(f"  Fills today: {recent_fills}")
    print(f"  Adjustments today: {recent_adjustments}")
    
    if recent_adjustments > 0:
        # Show a sample adjustment
        sample = db.order_adjustments.find_one({}, sort=[('timestamp', -1)])
        if sample:
            print(f"\n  Latest adjustment:")
            print(f"    Order: {sample.get('order_id')}")
            print(f"    Reason: {sample.get('reason')}")

def main():
    print("\n" + "="*80)
    print("QUICK ALGORITHM DIFFERENTIATION TEST")
    print("="*80)
    print("Testing urgent, normal, and patient algorithms...")
    print("This will take about 1 minute.")
    
    results = {}
    
    # Test each algorithm
    for urgency in ['urgent', 'normal', 'patient']:
        result = test_algorithm(urgency)
        if result:
            results[urgency] = result
        time.sleep(2)  # Brief pause between tests
    
    # Analyze results
    success = analyze_results(results)
    
    # Check database
    check_database_health()
    
    # Save results
    report = {
        'timestamp': datetime.now(timezone.utc).isoformat(),
        'results': results,
        'success': success
    }
    
    with open('quick_test_results.json', 'w') as f:
        json.dump(report, f, indent=2, default=str)
    
    print(f"\nResults saved to quick_test_results.json")
    
    return success

if __name__ == "__main__":
    success = main()
    exit(0 if success else 1)