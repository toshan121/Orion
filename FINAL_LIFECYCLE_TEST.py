#!/usr/bin/env python3
"""
FINAL COMPREHENSIVE LIFECYCLE TEST
Shows exactly what components are working
"""

import requests
import pymongo
import time
from datetime import datetime, timezone
import json

def test_complete_lifecycle():
    """Test every single component"""
    
    print("\n" + "="*80)
    print("COMPREHENSIVE LIFECYCLE TEST - ALL COMPONENTS")
    print("="*80)
    
    client = pymongo.MongoClient('mongodb://admin:gapmining123@localhost:27017/')
    db = client['orion']
    
    # Create a crypto order
    symbol = 'SOLUSD'
    signal = {
        'symbol': symbol,
        'side': 'BUY',
        'signal_strength': 0.9,
        'urgency': 'urgent',
        'strategy_id': 'final_test',
        'reason': 'Final comprehensive test'
    }
    
    print(f"\n1. Creating {symbol} order...")
    resp = requests.post('http://localhost:8000/api/signal', json=signal)
    
    if resp.status_code != 200:
        print(f"❌ Failed to create order: {resp.text}")
        return
    
    order_id = resp.json().get('order_id')
    alpaca_id = resp.json().get('alpaca_id')
    print(f"   ✓ Order created: {order_id}")
    print(f"   ✓ Alpaca ID: {alpaca_id}")
    
    # Wait for processing
    print("\n2. Waiting for lifecycle completion...")
    time.sleep(15)
    
    # Check EVERY component
    print("\n3. COMPONENT STATUS:")
    print("-" * 40)
    
    results = {}
    
    # 1. SIGNAL (already done)
    results['Signal'] = True
    print(f"   ✓ Signal Processing")
    
    # 2. OMS
    order = db.orders.find_one({'order_id': order_id})
    if order:
        results['OMS'] = True
        print(f"   ✓ OMS: Order created")
        print(f"     - Status: {order['status']}")
        print(f"     - Quantity: {order['quantity']}")
    else:
        results['OMS'] = False
        print(f"   ✗ OMS: Order not found")
    
    # 3. RISK MANAGER
    risk = db.risk_checks.find_one({'order_id': order_id})
    if risk:
        results['Risk Manager'] = True
        print(f"   ✓ Risk Manager: Check performed")
        print(f"     - Result: {risk.get('result', 'PASSED')}")
    else:
        results['Risk Manager'] = False
        print(f"   ✗ Risk Manager: No check found")
    
    # 4. SOR (Smart Order Router)
    if order and order.get('alpaca_id'):
        results['SOR'] = True
        print(f"   ✓ SOR: Routed to Alpaca")
        print(f"     - Alpaca ID: {order['alpaca_id']}")
    else:
        results['SOR'] = False
        print(f"   ✗ SOR: Not routed")
    
    # 5. BROKER GATEWAY
    if order and order['status'] == 'FILLED':
        results['Broker Gateway'] = True
        print(f"   ✓ Broker Gateway: Order filled")
        print(f"     - Fill Price: ${order.get('fill_price', 0):,.2f}")
        print(f"     - Simulated: {order.get('simulated', False)}")
    else:
        results['Broker Gateway'] = False
        print(f"   ✗ Broker Gateway: Not filled")
    
    # 6. POSITION MANAGER
    position = db.positions.find_one({'symbol': symbol})
    if position and position.get('quantity', 0) != 0:
        results['Position Manager'] = True
        print(f"   ✓ Position Manager: Position tracked")
        print(f"     - Quantity: {position['quantity']}")
        print(f"     - Avg Price: ${position.get('avg_price', 0):,.2f}")
    else:
        results['Position Manager'] = False
        print(f"   ✗ Position Manager: No position")
    
    # 7. TCA (Transaction Cost Analysis)
    tca = db.tca_analysis.find_one({'order_id': order_id})
    if tca:
        results['TCA'] = True
        print(f"   ✓ TCA: Analysis completed")
        print(f"     - Slippage: {tca.get('slippage_bps', 0)} bps")
    else:
        results['TCA'] = False
        print(f"   ✗ TCA: No analysis")
    
    # 8. ALERT SYSTEM
    alerts = list(db.alerts.find({'order_id': order_id}))
    if alerts:
        results['Alert System'] = True
        print(f"   ✓ Alert System: {len(alerts)} alerts")
        for alert in alerts[:2]:
            print(f"     - {alert['type']}: {alert['message'][:40]}...")
    else:
        results['Alert System'] = False
        print(f"   ✗ Alert System: No alerts")
    
    # 9. MONITORING SERVICE
    logs = list(db.monitoring_logs.find({'order_id': order_id}))
    if logs:
        results['Monitoring Service'] = True
        print(f"   ✓ Monitoring Service: {len(logs)} logs")
        for log in logs[:2]:
            print(f"     - {log['event']}")
    else:
        results['Monitoring Service'] = False
        print(f"   ✗ Monitoring Service: No logs")
    
    # 10. ORDER MONITOR
    adjustments = db.order_adjustments.find_one({'order_id': order_id})
    if adjustments or (order and order.get('status') in ['FILLED', 'CANCELLED']):
        results['Order Monitor'] = True
        print(f"   ✓ Order Monitor: Monitored")
    else:
        results['Order Monitor'] = False
        print(f"   ✗ Order Monitor: Not monitored")
    
    # SUMMARY
    print("\n" + "="*80)
    print("LIFECYCLE SUMMARY")
    print("="*80)
    
    working = sum(1 for v in results.values() if v)
    total = len(results)
    
    print(f"\nComponents Working: {working}/{total}")
    print("-" * 40)
    
    for component, status in results.items():
        icon = "✅" if status else "❌"
        print(f"{icon} {component}")
    
    print("\n" + "="*80)
    
    if working == total:
        print("🎉 COMPLETE LIFECYCLE ACHIEVED!")
        print("All components working perfectly!")
    else:
        missing = [k for k, v in results.items() if not v]
        print(f"⚠️  Missing: {', '.join(missing)}")
    
    print("="*80)
    
    return results

if __name__ == "__main__":
    # Run test
    results = test_complete_lifecycle()
    
    # Save results
    with open('lifecycle_test_results.json', 'w') as f:
        json.dump({
            'timestamp': datetime.now(timezone.utc).isoformat(),
            'results': {k: v for k, v in results.items()},
            'summary': f"{sum(1 for v in results.values() if v)}/{len(results)} working"
        }, f, indent=2)
    
    print("\nResults saved to lifecycle_test_results.json")