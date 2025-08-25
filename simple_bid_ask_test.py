#!/usr/bin/env python3
"""
SIMPLE BID/ASK TEST
Verify PATIENT places orders correctly
"""

import os
import time
import requests
from dotenv import load_dotenv
from alpaca.trading.client import TradingClient

load_dotenv()

alpaca = TradingClient(
    os.getenv('ALPACA_API_KEY'),
    os.getenv('ALPACA_SECRET_KEY'),
    paper=True
)

print("\n" + "="*60)
print("BID/ASK PLACEMENT TEST")
print("="*60)

# Get market data first
market_response = requests.get("http://localhost:8000/api/market/DOGEUSD")
if market_response.status_code == 200:
    market = market_response.json()
    print(f"\nMarket Data:")
    print(f"  Bid: ${market['bid']:.6f}")
    print(f"  Ask: ${market['ask']:.6f}")
    print(f"  Mid: ${market['mid']:.6f}")
    spread = market['ask'] - market['bid']
    print(f"  Spread: ${spread:.6f}")

# Test PATIENT BUY
print("\n1. Testing PATIENT BUY (should be on BID):")
signal = {
    "symbol": "DOGEUSD",
    "side": "BUY",
    "signal_strength": 0.3,
    "urgency": "patient",
    "strategy_id": f"patient_buy_{int(time.time())}"
}

response = requests.post("http://localhost:8000/api/signal", json=signal, timeout=30)
if response.status_code == 200:
    result = response.json()
    order_id = result.get('order_id')
    alpaca_id = result.get('alpaca_id')
    print(f"  Order created: {order_id}")
    
    time.sleep(2)
    
    # Check the actual order
    try:
        order = alpaca.get_order_by_id(alpaca_id)
        if order.limit_price:
            limit = float(order.limit_price)
            print(f"  Placed at: ${limit:.6f}")
            
            # Compare to bid
            if abs(limit - market['bid']) < 0.0001:
                print("  ✅ CORRECT: On BID (providing liquidity)")
            elif abs(limit - market['ask']) < 0.0001:
                print("  ❌ WRONG: On ASK (taking liquidity)")
            else:
                print(f"  ⚠️ Not on bid or ask")
        
        # Cancel
        alpaca.cancel_order_by_id(alpaca_id)
    except Exception as e:
        print(f"  Error: {e}")

time.sleep(2)

# Test PATIENT SELL
print("\n2. Testing PATIENT SELL (should be on ASK):")
signal = {
    "symbol": "DOGEUSD",
    "side": "SELL",
    "signal_strength": 0.3,
    "urgency": "patient",
    "strategy_id": f"patient_sell_{int(time.time())}"
}

response = requests.post("http://localhost:8000/api/signal", json=signal, timeout=30)
if response.status_code == 200:
    result = response.json()
    order_id = result.get('order_id')
    alpaca_id = result.get('alpaca_id')
    print(f"  Order created: {order_id}")
    
    time.sleep(2)
    
    # Check the actual order
    try:
        order = alpaca.get_order_by_id(alpaca_id)
        if order.limit_price:
            limit = float(order.limit_price)
            print(f"  Placed at: ${limit:.6f}")
            
            # Compare to ask
            if abs(limit - market['ask']) < 0.0001:
                print("  ✅ CORRECT: On ASK (providing liquidity)")
            elif abs(limit - market['bid']) < 0.0001:
                print("  ❌ WRONG: On BID (taking liquidity)")
            else:
                print(f"  ⚠️ Not on bid or ask")
        
        # Cancel
        alpaca.cancel_order_by_id(alpaca_id)
    except Exception as e:
        print(f"  Error: {e}")

print("\n" + "="*60)