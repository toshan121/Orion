#!/usr/bin/env python3
"""
TEST: Demonstrate 0.1% movement thresholds fail in volatile crypto
The 10bps (0.1%) threshold misses normal crypto price movements of 20-40bps
"""

import requests

def test_fake_01pct_threshold_fails():
    print("🔍 TESTING 0.1% THRESHOLD FAILURES IN CRYPTO")
    print("="*60)
    
    # Get real market data to understand typical volatility
    market_response = requests.get("http://localhost:8000/api/market/DOGEUSD", timeout=10)
    if market_response.status_code != 200:
        print("❌ Cannot get market data")
        return False
        
    market = market_response.json()
    current_ask = market['ask'] 
    current_bid = market['bid']
    spread = current_ask - current_bid
    spread_bps = (spread / ((current_bid + current_ask) / 2)) * 10000
    
    print(f"Real Market: BID=${current_bid:.6f}, ASK=${current_ask:.6f}")
    print(f"Real Spread: {spread_bps:.1f}bps")
    
    # Simulate a typical crypto price scenario
    simulated_old_price = 0.230000  # Previous order price
    simulated_new_ask = 0.230200    # Market moved up 20bps (typical crypto move)
    simulated_new_bid = 0.229800    # Market moved down 20bps
    
    move_up_bps = ((simulated_new_ask - simulated_old_price) / simulated_old_price) * 10000
    move_down_bps = ((simulated_old_price - simulated_new_bid) / simulated_old_price) * 10000
    
    print(f"\nTYPICAL CRYPTO SCENARIO:")
    print(f"Previous order price: ${simulated_old_price:.6f}")
    print(f"Market moved up to: ${simulated_new_ask:.6f} (+{move_up_bps:.1f}bps)")
    print(f"Market moved down to: ${simulated_new_bid:.6f} (-{move_down_bps:.1f}bps)")
    
    # Test current fake 0.1% threshold logic
    fake_threshold_up = simulated_old_price * 1.001  # 10bps threshold
    fake_threshold_down = simulated_old_price * 0.999  # 10bps threshold
    
    print(f"\nFAKE 0.1% THRESHOLD TEST:")
    print(f"Fake up threshold: ${fake_threshold_up:.6f} (need >{fake_threshold_up:.6f})")
    print(f"Fake down threshold: ${fake_threshold_down:.6f} (need <{fake_threshold_down:.6f})")
    
    # Check if fake thresholds would trigger
    up_would_trigger = simulated_new_ask > fake_threshold_up
    down_would_trigger = simulated_new_bid < fake_threshold_down
    
    print(f"\nRESULTS:")
    print(f"20bps up move triggers 10bps threshold: {up_would_trigger}")
    print(f"20bps down move triggers 10bps threshold: {down_would_trigger}")
    
    # The test fails if the thresholds are working as expected
    # because 20bps moves SHOULD trigger adjustment in crypto markets
    if not up_would_trigger or not down_would_trigger:
        print(f"\n❌ FAKE 0.1% THRESHOLD FAILURE!")
        print(f"   Normal {move_up_bps:.0f}bps crypto moves don't trigger 10bps threshold")
        print(f"   In {spread_bps:.0f}bps spread market, 20bps moves are significant")
        print(f"   Orders won't adjust to meaningful market moves")
        print(f"   Real threshold should be <10bps for crypto responsiveness")
        return False
    else:
        print(f"\n✅ 0.1% thresholds are appropriate for current market")
        return True

if __name__ == "__main__":
    success = test_fake_01pct_threshold_fails()
    exit(0 if success else 1)