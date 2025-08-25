#!/usr/bin/env python3
"""
TEST: Expose fake percentage-based price adjustments  
OrderMonitor uses arbitrary percentages instead of market-aware adjustments
"""

def test_fake_price_adjustments():
    print("🔍 TESTING FAKE PRICE ADJUSTMENTS")
    print("="*50)
    
    # Read the code to find fake percentage adjustments
    with open('/Users/toshan/PycharmProjects/Orion/complete_trading_server.py', 'r') as f:
        content = f.read()
    
    # Check for fake percentage-based adjustments
    fake_adjustment_patterns = [
        "market['ask'] * 1.001",
        "market['ask'] * 1.002", 
        "market['bid'] * 0.999",
        "market['bid'] * 0.998",
        "market['ask'] * 1.005",
        "market['bid'] * 0.995"
    ]
    
    found_fake_adjustments = []
    lines = content.split('\n')
    
    for i, line in enumerate(lines, 1):
        for pattern in fake_adjustment_patterns:
            if pattern in line:
                found_fake_adjustments.append(f"Line {i}: {line.strip()}")
    
    print("FAKE PRICE ADJUSTMENT ANALYSIS:")
    if found_fake_adjustments:
        print(f"❌ Found {len(found_fake_adjustments)} fake adjustment instances:")
        for fake in found_fake_adjustments:
            print(f"  {fake}")
        
        print("\n❌ PROBLEMS WITH FAKE ADJUSTMENTS:")
        print("  • Uses arbitrary percentages (0.1%, 0.2%) regardless of market")
        print("  • Ignores real spread size and market volatility")  
        print("  • 10bps adjustment meaningless in 100bps spread market")
        print("  • Should use spread-based adjustments like spread/4 or spread/2")
        
        print("\n❌ TEST FAILS: OrderMonitor has fake adjustment logic")
        print("   Fix: Use spread-based adjustments, not arbitrary percentages")
        return False
    else:
        print("✅ No fake price adjustments detected")
        return True

if __name__ == "__main__":
    success = test_fake_price_adjustments()
    exit(0 if success else 1)