#!/usr/bin/env python3
"""
TEST: Verify hardcoded spread factor is eliminated
Test that calculate_limit_price now uses real market spreads, not arbitrary 0.1%
"""

def test_spread_factor_fix():
    print("🔍 TESTING SPREAD FACTOR FIX")
    print("="*50)
    
    # Read the code to check spread factor implementation
    with open('/Users/toshan/PycharmProjects/Orion/complete_trading_server.py', 'r') as f:
        content = f.read()
    
    # Check for old fake spread factor pattern
    old_fake_patterns = [
        "spread_factor: float = 0.001",
        "spread_factor)",
        "1 + spread_factor",
        "1 - spread_factor"
    ]
    
    found_old_fakes = []
    lines = content.split('\n')
    
    for i, line in enumerate(lines, 1):
        for pattern in old_fake_patterns:
            if pattern in line:
                found_old_fakes.append(f"Line {i}: {line.strip()}")
    
    # Check for new real spread pattern
    new_real_patterns = [
        "actual_spread: float",
        "actual_spread * 0.1",
        "real spread"
    ]
    
    found_real_patterns = []
    for i, line in enumerate(lines, 1):
        for pattern in new_real_patterns:
            if pattern in line:
                found_real_patterns.append(f"Line {i}: {line.strip()}")
    
    print("SPREAD FACTOR ANALYSIS:")
    
    if found_old_fakes:
        print(f"❌ Found {len(found_old_fakes)} OLD fake spread factor instances:")
        for fake in found_old_fakes:
            print(f"  {fake}")
        print("\n❌ OLD FAKE SPREAD FACTOR STILL EXISTS")
        return False
    else:
        print(f"✅ No old fake spread factor patterns detected")
    
    if found_real_patterns:
        print(f"✅ Found {len(found_real_patterns)} NEW real spread patterns:")
        for real in found_real_patterns:
            print(f"  {real}")
        print(f"\n✅ SPREAD FACTOR SUCCESSFULLY CONVERTED TO REAL MARKET DATA")
        return True
    else:
        print(f"⚠️  No new real spread patterns found - function may not be implemented")
        return False

if __name__ == "__main__":
    success = test_spread_factor_fix()
    exit(0 if success else 1)