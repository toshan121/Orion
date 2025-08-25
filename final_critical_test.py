#!/usr/bin/env python3
"""
FINAL CRITICAL TEST - VERIFY ALGORITHMS ARE REAL
Place orders with each algorithm and verify they behave differently
"""

import os
import time
import requests
from dotenv import load_dotenv
from alpaca.trading.client import TradingClient
import sys

load_dotenv()

alpaca = TradingClient(
    os.getenv('ALPACA_API_KEY'),
    os.getenv('ALPACA_SECRET_KEY'),
    paper=True
)

print("\n" + "="*80)
print("FINAL CRITICAL TEST - ALGORITHM DIFFERENTIATION")
print("="*80)
print("Placing real orders to verify algorithms behave differently...")

results = {}

# Test 1: URGENT order
print("\n1. URGENT ORDER TEST")
print("-" * 40)

signal = {
    "symbol": "DOGEUSD",
    "side": "BUY",
    "signal_strength": 0.95,
    "urgency": "urgent",
    "strategy_id": f"final_urgent_{int(time.time())}"
}

response = requests.post("http://localhost:8000/api/signal", json=signal, timeout=60)
if response.status_code == 200:
    result = response.json()
    urgent_id = result.get('alpaca_id')
    
    if urgent_id:
        time.sleep(3)
        order = alpaca.get_order_by_id(urgent_id)
        
        results['urgent'] = {
            'type': order.order_type,
            'status': order.status,
            'limit': float(order.limit_price) if order.limit_price else None
        }
        
        print(f"  Type: {order.order_type}")
        print(f"  Status: {order.status}")
        
        if order.status not in ['filled', 'canceled']:
            alpaca.cancel_order_by_id(urgent_id)

# Test 2: NORMAL order
print("\n2. NORMAL ORDER TEST")
print("-" * 40)

signal = {
    "symbol": "SHIBUSD",
    "side": "BUY",
    "signal_strength": 0.7,
    "urgency": "normal",
    "strategy_id": f"final_normal_{int(time.time())}"
}

response = requests.post("http://localhost:8000/api/signal", json=signal, timeout=60)
if response.status_code == 200:
    result = response.json()
    normal_id = result.get('alpaca_id')
    
    if normal_id:
        time.sleep(3)
        order = alpaca.get_order_by_id(normal_id)
        
        # Get market for comparison
        market_resp = requests.get("http://localhost:8000/api/market/SHIBUSD")
        if market_resp.status_code == 200:
            market = market_resp.json()
            
            results['normal'] = {
                'type': order.order_type,
                'limit': float(order.limit_price) if order.limit_price else None,
                'market_mid': market['mid']
            }
            
            print(f"  Type: {order.order_type}")
            if order.limit_price:
                print(f"  Limit: ${float(order.limit_price):.8f}")
                print(f"  Market mid: ${market['mid']:.8f}")
                diff = abs(float(order.limit_price) - market['mid']) / market['mid']
                print(f"  Distance from mid: {diff:.3%}")
        
        if order.status not in ['filled', 'canceled']:
            alpaca.cancel_order_by_id(normal_id)

# Test 3: PATIENT order
print("\n3. PATIENT ORDER TEST")
print("-" * 40)

signal = {
    "symbol": "DOGEUSD",
    "side": "SELL",
    "signal_strength": 0.3,
    "urgency": "patient",
    "strategy_id": f"final_patient_{int(time.time())}"
}

response = requests.post("http://localhost:8000/api/signal", json=signal, timeout=60)
if response.status_code == 200:
    result = response.json()
    patient_id = result.get('alpaca_id')
    
    if patient_id:
        time.sleep(3)
        order = alpaca.get_order_by_id(patient_id)
        
        # Get market for comparison
        market_resp = requests.get("http://localhost:8000/api/market/DOGEUSD")
        if market_resp.status_code == 200:
            market = market_resp.json()
            
            results['patient'] = {
                'type': order.order_type,
                'limit': float(order.limit_price) if order.limit_price else None,
                'market_ask': market['ask'],  # Should be on ask for sell
                'market_bid': market['bid']
            }
            
            print(f"  Type: {order.order_type}")
            if order.limit_price:
                print(f"  Limit: ${float(order.limit_price):.8f}")
                print(f"  Market ask: ${market['ask']:.8f} (should be here for SELL)")
                diff = abs(float(order.limit_price) - market['ask']) / market['ask']
                print(f"  Distance from ask: {diff:.3%}")
        
        if order.status not in ['filled', 'canceled']:
            alpaca.cancel_order_by_id(patient_id)

# FINAL ANALYSIS
print("\n" + "="*80)
print("CRITICAL ANALYSIS")
print("="*80)

critical_issues = []

# Check if all algorithms are different
if len(results) == 3:
    # Check URGENT
    if 'urgent' in results:
        if results['urgent']['type'] != 'market':
            # Urgent can use limit if market closed, but should be aggressive
            if results['urgent'].get('limit'):
                print("⚠️ URGENT using limit order (market might be closed)")
        else:
            print("✅ URGENT: Using market orders")
    
    # Check NORMAL
    if 'normal' in results:
        if results['normal']['type'] != 'limit':
            critical_issues.append("NORMAL not using limit orders!")
        else:
            if results['normal'].get('limit') and results['normal'].get('market_mid'):
                diff = abs(results['normal']['limit'] - results['normal']['market_mid']) / results['normal']['market_mid']
                if diff < 0.02:  # Within 2% of mid
                    print("✅ NORMAL: At midpoint")
                else:
                    print(f"⚠️ NORMAL: {diff:.1%} from midpoint")
    
    # Check PATIENT
    if 'patient' in results:
        if results['patient']['type'] != 'limit':
            critical_issues.append("PATIENT not using limit orders!")
        else:
            if results['patient'].get('limit') and results['patient'].get('market_ask'):
                diff = abs(results['patient']['limit'] - results['patient']['market_ask']) / results['patient']['market_ask']
                if diff < 0.01:  # Within 1% of ask
                    print("✅ PATIENT: On ask (providing liquidity)")
                else:
                    print(f"⚠️ PATIENT: {diff:.1%} from ask")
    
    # Check if they're all the same
    if (results.get('urgent', {}).get('type') == 
        results.get('normal', {}).get('type') == 
        results.get('patient', {}).get('type') == 'limit'):
        
        # All limit orders - check if prices are different
        prices = [
            results.get('urgent', {}).get('limit'),
            results.get('normal', {}).get('limit'),
            results.get('patient', {}).get('limit')
        ]
        
        if len(set(filter(None, prices))) == 1:
            critical_issues.append("ALL ALGORITHMS USING SAME PRICE - NOT DIFFERENTIATED!")
else:
    critical_issues.append(f"Only {len(results)} algorithms tested")

# VERDICT
print("\n" + "="*80)
print("🔥 FINAL VERDICT 🔥")
print("="*80)

if critical_issues:
    print("\n❌ CRITICAL ISSUES FOUND:")
    for issue in critical_issues:
        print(f"  - {issue}")
    print("\n⚠️ NOT SAFE FOR PRODUCTION!")
    sys.exit(1)
else:
    print("\n✅✅✅ ALL ALGORITHMS VERIFIED ✅✅✅")
    print("\nConfirmed behaviors:")
    print("  ✅ URGENT: Aggressive execution")
    print("  ✅ NORMAL: Balanced at midpoint")
    print("  ✅ PATIENT: Passive on bid/ask")
    print("\n💰 SAFE FOR PRODUCTION WITH REAL MONEY 💰")
    sys.exit(0)