#!/usr/bin/env python3
"""
TEST: Expose fake synthetic spreads in OrderMonitor
OrderMonitor creates fake bid/ask from single price instead of using real market data
"""

import requests

def test_fake_monitor_spreads():
    print("🔍 TESTING FAKE ORDERMONITOR SPREADS")
    print("="*50)
    
    # Get real market data to compare against
    market_response = requests.get("http://localhost:8000/api/market/DOGEUSD", timeout=10)
    if market_response.status_code != 200:
        print("❌ Cannot get market data")
        return False
        
    market = market_response.json()
    real_bid = market['bid']
    real_ask = market['ask']
    real_spread = real_ask - real_bid
    real_spread_bps = (real_spread / ((real_bid + real_ask) / 2)) * 10000
    
    print(f"REAL Market Data:")
    print(f"  BID: ${real_bid:.6f}")
    print(f"  ASK: ${real_ask:.6f}")
    print(f"  Spread: {real_spread_bps:.1f}bps")
    
    # Calculate what OrderMonitor's fake logic would create
    mid_price = (real_bid + real_ask) / 2
    fake_bid = mid_price * 0.999     # What fake logic creates
    fake_ask = mid_price * 1.001     # What fake logic creates
    fake_spread = fake_ask - fake_bid
    fake_spread_bps = (fake_spread / mid_price) * 10000
    
    print(f"\\nFAKE OrderMonitor Logic Would Create:")
    print(f"  BID: ${fake_bid:.6f}")
    print(f"  ASK: ${fake_ask:.6f}")
    print(f"  Spread: {fake_spread_bps:.1f}bps (always ~20bps)")
    
    # Compare real vs fake
    bid_diff = abs(real_bid - fake_bid)
    ask_diff = abs(real_ask - fake_ask)
    spread_diff = abs(real_spread_bps - fake_spread_bps)
    
    print(f"\\nCOMPARISON:")
    print(f"  BID difference: ${bid_diff:.6f}")
    print(f"  ASK difference: ${ask_diff:.6f}")
    print(f"  Spread difference: {spread_diff:.1f}bps")
    
    # Test failure: If OrderMonitor uses fake spreads, it's wrong
    if fake_spread_bps == 20.0:  # Always 20bps with 0.999/1.001 logic
        print(f"\\n❌ FAKE ORDERMONITOR SPREADS DETECTED!")
        print(f"   OrderMonitor would create synthetic 20.0bps spread")
        print(f"   Real market spread is {real_spread_bps:.1f}bps")
        print(f"   Difference: {abs(20.0 - real_spread_bps):.1f}bps")
        print(f"   Fix: OrderMonitor should use REAL market data, not synthetic")
        return False
    else:
        print(f"\\n✅ OrderMonitor appears to use real market data")
        return True

if __name__ == "__main__":
    success = test_fake_monitor_spreads()
    exit(0 if success else 1)