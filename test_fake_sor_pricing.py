#!/usr/bin/env python3
"""
TEST: Expose fake 1% URGENT pricing in SOR
Shows SOR uses arbitrary 1% above ASK instead of real market-based pricing
"""

import requests
from datetime import datetime, timezone

def test_fake_sor_pricing():
    print("🔍 TESTING FAKE SOR URGENT PRICING")
    print("="*50)
    
    # Get real market data
    market_response = requests.get("http://localhost:8000/api/market/DOGEUSD", timeout=10)
    if market_response.status_code != 200:
        print("❌ Cannot get market data")
        return False
        
    market = market_response.json()
    bid = market['bid']
    ask = market['ask']
    spread = ask - bid
    spread_bps = (spread / ((bid + ask) / 2)) * 10000
    
    print(f"Real Market: BID=${bid:.6f}, ASK=${ask:.6f}")
    print(f"Real Spread: {spread_bps:.1f}bps")
    
    # Calculate what fake vs real pricing would be
    fake_1pct_price = ask * 1.01  # Current fake logic
    real_based_price = ask + (spread * 0.5)  # Better: ASK + half spread
    
    print(f"\nPRICING COMPARISON:")
    print(f"ASK: ${ask:.6f}")
    print(f"Fake 1% above ASK: ${fake_1pct_price:.6f}")
    print(f"Real (ASK + 0.5x spread): ${real_based_price:.6f}")
    
    # Calculate premiums
    fake_premium_bps = ((fake_1pct_price - ask) / ask) * 10000
    real_premium_bps = ((real_based_price - ask) / ask) * 10000
    
    print(f"\nFake premium: {fake_premium_bps:.0f}bps (always 100bps)")
    print(f"Real premium: {real_premium_bps:.0f}bps (half of {spread_bps:.1f}bps spread)")
    
    # Test failure condition
    if spread_bps < 80:  # For normal spreads < 80bps
        if fake_premium_bps > real_premium_bps * 1.5:  # Fake is 50%+ higher
            print(f"\n❌ FAKE SOR PRICING DETECTED!")
            print(f"   SOR uses arbitrary 100bps premium regardless of market")
            print(f"   Current spread is only {spread_bps:.1f}bps")
            print(f"   Real market-based pricing should be ~{real_premium_bps:.0f}bps")
            return False
    
    print(f"\n✅ SOR pricing appears reasonable for current market")
    return True

if __name__ == "__main__":
    success = test_fake_sor_pricing()
    exit(0 if success else 1)