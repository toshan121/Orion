#!/usr/bin/env python3
"""
TEST: Expose hardcoded fallback prices in Risk Manager
Risk Manager uses fake $50,000 BTC and $3,000 ETH prices instead of failing cleanly
"""

def test_fake_hardcoded_prices():
    print("🔍 TESTING FAKE HARDCODED PRICES")
    print("="*50)
    
    # Read the code to find hardcoded price fallbacks
    with open('/Users/toshan/PycharmProjects/Orion/complete_trading_server.py', 'r') as f:
        content = f.read()
    
    # Check for hardcoded fallback prices
    fake_price_patterns = [
        "50000.0 if 'BTC'",
        "3000.0 if 'ETH'", 
        "return 150.0"
    ]
    
    found_fake_prices = []
    lines = content.split('\n')
    
    for i, line in enumerate(lines, 1):
        for pattern in fake_price_patterns:
            if pattern in line:
                found_fake_prices.append(f"Line {i}: {line.strip()}")
    
    print("HARDCODED PRICE ANALYSIS:")
    if found_fake_prices:
        print(f"❌ Found {len(found_fake_prices)} hardcoded price instances:")
        for fake in found_fake_prices:
            print(f"  {fake}")
        
        print("\n❌ PROBLEMS WITH HARDCODED PRICES:")
        print("  • $50,000 BTC price from 2021, real price changes daily")
        print("  • $3,000 ETH price from 2020, real price changes daily")  
        print("  • Risk Manager makes wrong position sizing decisions")
        print("  • Better to FAIL and require real data than use stale prices")
        
        print("\n❌ TEST FAILS: Risk Manager has hardcoded fallback prices")
        print("   Fix: Remove hardcoded prices, fail cleanly when no real data")
        return False
    else:
        print("✅ No hardcoded fallback prices detected")
        return True

if __name__ == "__main__":
    success = test_fake_hardcoded_prices()
    exit(0 if success else 1)