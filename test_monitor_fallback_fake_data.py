#!/usr/bin/env python3
"""
TEST: Expose fake data in OrderMonitor fallback logic
When real market data fails, OrderMonitor creates synthetic spreads instead of failing gracefully
"""

def test_monitor_fallback_fake_data():
    print("🔍 TESTING ORDERMONITOR FALLBACK FAKE DATA")
    print("="*60)
    
    # Read the code to analyze the fallback behavior
    with open('/Users/toshan/PycharmProjects/Orion/complete_trading_server.py', 'r') as f:
        content = f.read()
    
    # Check for the problematic fallback logic
    fake_fallback_patterns = [
        "'bid': price * 0.999",
        "'ask': price * 1.001", 
        "'spread': price * 0.002"
    ]
    
    found_fake_fallbacks = []
    lines = content.split('\n')
    
    for i, line in enumerate(lines, 1):
        for pattern in fake_fallback_patterns:
            if pattern in line:
                found_fake_fallbacks.append(f"Line {i}: {line.strip()}")
    
    print("FALLBACK FAKE DATA ANALYSIS:")
    if found_fake_fallbacks:
        print(f"❌ Found {len(found_fake_fallbacks)} fake fallback instances:")
        for fake in found_fake_fallbacks:
            print(f"  {fake}")
        
        print("\\n❌ PROBLEMS WITH FAKE FALLBACK DATA:")
        print("  • Creates artificial 20bps spread (price * 0.002)")
        print("  • BID/ASK don't reflect real market liquidity")
        print("  • OrderMonitor makes wrong adjustment decisions")
        print("  • Better to FAIL and alert than use fake data")
        
        print("\\n❌ TEST FAILS: OrderMonitor has fake fallback data")
        print("   Fix: Remove fake data fallback, use real error handling")
        return False
    else:
        print("✅ No fake fallback data detected")
        return True

if __name__ == "__main__":
    success = test_monitor_fallback_fake_data()
    exit(0 if success else 1)