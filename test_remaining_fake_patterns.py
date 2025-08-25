#!/usr/bin/env python3
"""
TEST: Find remaining fake percentage patterns
Search for more arbitrary percentages instead of market-aware calculations
"""

def test_remaining_fake_patterns():
    print("🔍 TESTING REMAINING FAKE PATTERNS")
    print("="*60)
    
    # Read the code to find more fake patterns
    with open('/Users/toshan/PycharmProjects/Orion/complete_trading_server.py', 'r') as f:
        content = f.read()
    
    # Check for more fake percentage patterns
    fake_patterns = [
        "market['ask'] * 0.0015",  # 0.15% buffer
        "market['ask'] * 0.999",   # 0.1% discount
        "current_price * 0.999",   # 0.1% discount  
        "current_price * 1.001",   # 0.1% markup
        "market['bid'] * 1.001",   # 0.1% markup
        "state.initial_ask * 0.995",  # 0.5% threshold
        "state.current_price * 0.999",  # 0.1% threshold
        "state.current_price * 1.001",  # 0.1% threshold
        "state.initial_bid * 1.01",     # 1% threshold
        "state.initial_ask * 0.99",     # 1% threshold
        "market['bid'] * 0.01"     # 1% buffer
    ]
    
    found_fakes = []
    lines = content.split('\n')
    
    for i, line in enumerate(lines, 1):
        for pattern in fake_patterns:
            if pattern in line:
                found_fakes.append(f"Line {i}: {line.strip()}")
    
    print("REMAINING FAKE PATTERN ANALYSIS:")
    if found_fakes:
        print(f"❌ Found {len(found_fakes)} remaining fake instances:")
        for fake in found_fakes:
            print(f"  {fake}")
        
        print("\n❌ PROBLEMS WITH REMAINING FAKES:")
        print("  • Still using arbitrary percentages instead of spread-based logic")
        print("  • 0.15% buffer meaningless in 36bps spread (should be spread/4)")  
        print("  • 1% thresholds ignore actual market volatility")
        print("  • System should adapt to real market conditions, not use fixed %")
        
        print("\n❌ TEST FAILS: More fake percentage patterns found")
        print("   Fix: Replace all % with spread-based or volatility-based logic")
        return False
    else:
        print("✅ No remaining fake patterns detected")
        return True

if __name__ == "__main__":
    success = test_remaining_fake_patterns()
    exit(0 if success else 1)