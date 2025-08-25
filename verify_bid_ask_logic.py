#!/usr/bin/env python3
"""
VERIFY BID/ASK LOGIC FOR ALL ALGORITHMS
Ensure PATIENT adds liquidity correctly on both sides
"""

import os
import time
import requests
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

def test_patient_buy_sell():
    """Test PATIENT algorithm on both BUY and SELL sides"""
    print("\n" + "="*80)
    print("TESTING PATIENT BID/ASK LOGIC")
    print("="*80)
    
    results = {}
    
    # Test PATIENT BUY (should be on BID to provide liquidity)
    print("\n1. Testing PATIENT BUY (should sit on BID)...")
    
    # Get market first
    market_response = requests.get("http://localhost:8000/api/market/DOGEUSD")
    if market_response.status_code == 200:
        market = market_response.json()
        print(f"   Market: Bid=${market['bid']:.6f}, Ask=${market['ask']:.6f}, Mid=${market['mid']:.6f}")
    
    signal = {
        "symbol": "DOGEUSD",
        "side": "BUY",
        "signal_strength": 0.3,  # Low strength for patient
        "urgency": "patient",
        "strategy_id": f"patient_buy_test_{int(time.time())}"
    }
    
    response = requests.post("http://localhost:8000/api/signal", json=signal, timeout=10)
    
    if response.status_code == 200:
        result = response.json()
        order_id = result.get('order_id')
        alpaca_id = result.get('alpaca_id')
        
        time.sleep(2)
        
        try:
            alpaca_order = alpaca.get_order_by_id(alpaca_id)
            
            if alpaca_order.limit_price:
                limit = float(alpaca_order.limit_price)
                print(f"   PATIENT BUY placed at: ${limit:.6f}")
                
                # Check if it's on BID (providing liquidity)
                if market:
                    bid_diff = abs(limit - market['bid']) / market['bid']
                    ask_diff = abs(limit - market['ask']) / market['ask']
                    
                    if bid_diff < 0.01:  # Within 1% of bid
                        print(f"   ✅ CORRECT: On BID (providing liquidity)")
                        results['patient_buy'] = 'CORRECT_ON_BID'
                    elif ask_diff < 0.01:
                        print(f"   ❌ WRONG: On ASK (taking liquidity)")
                        results['patient_buy'] = 'WRONG_ON_ASK'
                    else:
                        print(f"   ⚠️ UNCLEAR: Not clearly on bid or ask")
                        results['patient_buy'] = 'UNCLEAR'
            
            # Cancel
            try:
                alpaca.cancel_order_by_id(alpaca_id)
            except:
                pass
                
        except Exception as e:
            print(f"   Error: {e}")
    
    time.sleep(2)
    
    # Test PATIENT SELL (should be on ASK to provide liquidity)
    print("\n2. Testing PATIENT SELL (should sit on ASK)...")
    
    # Get fresh market
    market_response = requests.get("http://localhost:8000/api/market/DOGEUSD")
    if market_response.status_code == 200:
        market = market_response.json()
        print(f"   Market: Bid=${market['bid']:.6f}, Ask=${market['ask']:.6f}, Mid=${market['mid']:.6f}")
    
    signal = {
        "symbol": "DOGEUSD",
        "side": "SELL",
        "signal_strength": 0.3,
        "urgency": "patient",
        "strategy_id": f"patient_sell_test_{int(time.time())}"
    }
    
    response = requests.post("http://localhost:8000/api/signal", json=signal, timeout=10)
    
    if response.status_code == 200:
        result = response.json()
        order_id = result.get('order_id')
        alpaca_id = result.get('alpaca_id')
        
        time.sleep(2)
        
        try:
            alpaca_order = alpaca.get_order_by_id(alpaca_id)
            
            if alpaca_order.limit_price:
                limit = float(alpaca_order.limit_price)
                print(f"   PATIENT SELL placed at: ${limit:.6f}")
                
                # Check if it's on ASK (providing liquidity)
                if market:
                    bid_diff = abs(limit - market['bid']) / market['bid']
                    ask_diff = abs(limit - market['ask']) / market['ask']
                    
                    if ask_diff < 0.01:  # Within 1% of ask
                        print(f"   ✅ CORRECT: On ASK (providing liquidity)")
                        results['patient_sell'] = 'CORRECT_ON_ASK'
                    elif bid_diff < 0.01:
                        print(f"   ❌ WRONG: On BID (taking liquidity)")
                        results['patient_sell'] = 'WRONG_ON_BID'
                    else:
                        print(f"   ⚠️ UNCLEAR: Not clearly on bid or ask")
                        results['patient_sell'] = 'UNCLEAR'
            
            # Cancel
            try:
                alpaca.cancel_order_by_id(alpaca_id)
            except:
                pass
                
        except Exception as e:
            print(f"   Error: {e}")
    
    return results

def test_all_algorithms():
    """Test all algorithms for correct bid/ask behavior"""
    print("\n" + "="*80)
    print("TESTING ALL ALGORITHMS BID/ASK LOGIC")
    print("="*80)
    
    test_cases = [
        ("urgent", "BUY", 0.95, "Should be aggressive - above ASK or market"),
        ("urgent", "SELL", 0.95, "Should be aggressive - below BID or market"),
        ("normal", "BUY", 0.7, "Should be at midpoint initially"),
        ("normal", "SELL", 0.7, "Should be at midpoint initially"),
        ("patient", "BUY", 0.3, "Should be on BID (providing liquidity)"),
        ("patient", "SELL", 0.3, "Should be on ASK (providing liquidity)")
    ]
    
    results = []
    
    for urgency, side, strength, expected in test_cases:
        print(f"\nTesting {urgency.upper()} {side}:")
        print(f"  Expected: {expected}")
        
        # Get market
        market_response = requests.get("http://localhost:8000/api/market/SHIBUSD")
        if market_response.status_code == 200:
            market = market_response.json()
            print(f"  Market: Bid=${market['bid']:.8f}, Ask=${market['ask']:.8f}")
        
        signal = {
            "symbol": "SHIBUSD",
            "side": side,
            "signal_strength": strength,
            "urgency": urgency,
            "strategy_id": f"{urgency}_{side}_test_{int(time.time())}"
        }
        
        response = requests.post("http://localhost:8000/api/signal", json=signal, timeout=10)
        
        if response.status_code == 200:
            result = response.json()
            alpaca_id = result.get('alpaca_id')
            
            time.sleep(2)
            
            try:
                alpaca_order = alpaca.get_order_by_id(alpaca_id)
                
                if alpaca_order.order_type == 'market':
                    print(f"  Result: MARKET order (immediate execution)")
                    results.append({
                        'algo': urgency,
                        'side': side,
                        'type': 'MARKET',
                        'correct': urgency == 'urgent'
                    })
                    
                elif alpaca_order.limit_price:
                    limit = float(alpaca_order.limit_price)
                    print(f"  Limit: ${limit:.8f}")
                    
                    if market:
                        # Calculate positions
                        bid = market['bid']
                        ask = market['ask']
                        mid = market['mid']
                        
                        to_bid = abs(limit - bid) / bid if bid else 999
                        to_ask = abs(limit - ask) / ask if ask else 999
                        to_mid = abs(limit - mid) / mid if mid else 999
                        
                        # Determine placement
                        if to_mid < 0.01:
                            placement = "MIDPOINT"
                        elif to_bid < 0.01:
                            placement = "BID"
                        elif to_ask < 0.01:
                            placement = "ASK"
                        elif limit > ask:
                            placement = "ABOVE_ASK"
                        elif limit < bid:
                            placement = "BELOW_BID"
                        else:
                            placement = "IN_SPREAD"
                        
                        print(f"  Placement: {placement}")
                        
                        # Check correctness
                        correct = False
                        if urgency == "urgent":
                            if side == "BUY":
                                correct = placement in ["ASK", "ABOVE_ASK", "MARKET"]
                            else:
                                correct = placement in ["BID", "BELOW_BID", "MARKET"]
                        elif urgency == "normal":
                            correct = placement in ["MIDPOINT", "IN_SPREAD"]
                        elif urgency == "patient":
                            if side == "BUY":
                                correct = placement == "BID"
                            else:
                                correct = placement == "ASK"
                        
                        status = "✅" if correct else "❌"
                        print(f"  {status} {'CORRECT' if correct else 'INCORRECT'}")
                        
                        results.append({
                            'algo': urgency,
                            'side': side,
                            'placement': placement,
                            'correct': correct
                        })
                
                # Cancel
                try:
                    alpaca.cancel_order_by_id(alpaca_id)
                except:
                    pass
                    
            except Exception as e:
                print(f"  Error: {e}")
        
        time.sleep(1)
    
    return results

def main():
    print("\n" + "="*80)
    print("BID/ASK LOGIC VERIFICATION")
    print("="*80)
    
    # Test patient specifically
    patient_results = test_patient_buy_sell()
    
    # Test all algorithms
    all_results = test_all_algorithms()
    
    # Analyze results
    print("\n" + "="*80)
    print("ANALYSIS REPORT")
    print("="*80)
    
    issues = []
    
    # Check patient results
    if patient_results.get('patient_buy') != 'CORRECT_ON_BID':
        issues.append("PATIENT BUY not on BID (should provide liquidity)")
    if patient_results.get('patient_sell') != 'CORRECT_ON_ASK':
        issues.append("PATIENT SELL not on ASK (should provide liquidity)")
    
    # Check all results
    for result in all_results:
        if not result['correct']:
            issues.append(f"{result['algo'].upper()} {result['side']}: {result.get('placement', result.get('type'))}")
    
    if issues:
        print("\n❌ ISSUES FOUND:")
        for issue in issues:
            print(f"  - {issue}")
    else:
        print("\n✅ ALL ALGORITHMS CORRECT:")
        print("  - URGENT: Aggressive execution (market or aggressive limits)")
        print("  - NORMAL: Balanced at midpoint")
        print("  - PATIENT BUY: On BID (providing liquidity)")
        print("  - PATIENT SELL: On ASK (providing liquidity)")
    
    # Save report
    report = {
        'timestamp': datetime.now(timezone.utc).isoformat(),
        'patient_results': patient_results,
        'all_results': all_results,
        'issues': issues
    }
    
    with open('bid_ask_verification.json', 'w') as f:
        json.dump(report, f, indent=2, default=str)
    
    print("\nReport saved to bid_ask_verification.json")
    
    return len(issues) == 0

if __name__ == "__main__":
    success = main()
    exit(0 if success else 1)