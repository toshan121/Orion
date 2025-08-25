#!/usr/bin/env python3
"""
TEST: Demonstrate 1% movement thresholds fail in tight spread markets
The 100bps (1%) threshold misses significant moves that are large relative to spread
"""

import requests

def test_fake_1pct_threshold_fails():
    print("🔍 TESTING 1% THRESHOLD FAILURES IN TIGHT SPREADS")
    print("="*60)
    
    # Get real market data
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
    
    # Simulate patient order scenario - market moves significantly but less than 1%
    initial_bid = 0.230000   # Initial bid when order was placed
    initial_ask = 0.230400   # Initial ask when order was placed
    
    # Market moves up by 2x the spread (significant move, but < 1%)
    significant_bid_move = initial_bid + (spread * 2)  # Bid up by 2 spreads
    significant_ask_drop = initial_ask - (spread * 2)  # Ask down by 2 spreads
    
    bid_move_bps = ((significant_bid_move - initial_bid) / initial_bid) * 10000
    ask_move_bps = ((initial_ask - significant_ask_drop) / initial_ask) * 10000
    
    print(f"\nSIGNIFICANT MARKET MOVE SCENARIO:")
    print(f"Initial BID: ${initial_bid:.6f}, ASK: ${initial_ask:.6f}")
    print(f"BID moved to: ${significant_bid_move:.6f} (+{bid_move_bps:.1f}bps)")
    print(f"ASK dropped to: ${significant_ask_drop:.6f} (-{ask_move_bps:.1f}bps)")
    print(f"Move size: {bid_move_bps:.1f}bps = {bid_move_bps/spread_bps:.1f}x the current spread")
    
    # Test fake 1% threshold logic
    fake_bid_threshold = initial_bid * 1.01  # 100bps threshold
    fake_ask_threshold = initial_ask * 0.99  # 100bps threshold
    
    print(f"\nFAKE 1% THRESHOLD TEST:")
    print(f"Fake bid threshold: ${fake_bid_threshold:.6f} (need >{fake_bid_threshold:.6f})")
    print(f"Fake ask threshold: ${fake_ask_threshold:.6f} (need <{fake_ask_threshold:.6f})")
    
    # Check if fake thresholds would trigger on significant spread-relative moves
    bid_would_trigger = significant_bid_move > fake_bid_threshold  
    ask_would_trigger = significant_ask_drop < fake_ask_threshold
    
    print(f"\nRESULTS:")
    print(f"{bid_move_bps:.0f}bps bid move triggers 100bps threshold: {bid_would_trigger}")
    print(f"{ask_move_bps:.0f}bps ask move triggers 100bps threshold: {ask_would_trigger}")
    
    # Test should fail if 2x-spread moves don't trigger 1% threshold
    if not bid_would_trigger and not ask_would_trigger:
        print(f"\n❌ FAKE 1% THRESHOLD FAILURE!")
        print(f"   Significant {bid_move_bps:.0f}bps move (2x spread) doesn't trigger 100bps threshold")
        print(f"   In {spread_bps:.0f}bps spread market, 2x spread moves are very significant")
        print(f"   Patient orders won't adjust to meaningful market regime changes")
        print(f"   Real threshold should be ~1x spread ({spread_bps:.0f}bps) not 100bps")
        return False
    elif bid_move_bps < 100 and not bid_would_trigger:
        print(f"\n❌ FAKE 1% THRESHOLD FAILURE!")
        print(f"   {bid_move_bps:.0f}bps move is significant but missed by 100bps threshold")
        print(f"   Threshold should adapt to actual spread size ({spread_bps:.0f}bps)")
        return False
    else:
        print(f"\n✅ 1% thresholds are appropriate for current market")
        return True

if __name__ == "__main__":
    success = test_fake_1pct_threshold_fails()
    exit(0 if success else 1)