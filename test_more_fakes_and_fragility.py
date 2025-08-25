#!/usr/bin/env python3
"""
TEST: Expose MORE fake data and test system fragility
Found more arbitrary numbers and need real functionality tests
"""

def test_more_fakes_and_fragility():
    print("🔍 TESTING MORE FAKES AND SYSTEM FRAGILITY")
    print("="*70)
    
    # Read the code to find more fake patterns
    with open('/Users/toshan/PycharmProjects/Orion/complete_trading_server.py', 'r') as f:
        content = f.read()
    
    # Check for more fake patterns
    more_fake_patterns = [
        "spread_factor: float = 0.001",      # Arbitrary spread factor
        "adjustment_threshold: float = 0.001", # 0.1% threshold
        "adjustment_threshold = 0.0005",     # 0.05% threshold  
        "timeout=2.0",                       # Arbitrary 2 second timeout
        "timeout=1.0",                       # Arbitrary 1 second timeout
        "timeout=3.0",                       # Arbitrary 3 second timeout
        "timeout_seconds: int = 300",        # Arbitrary 5 minute timeout
        "timeout_seconds = 60",              # Arbitrary 1 minute timeout
        "timeout_seconds = 900",             # Arbitrary 15 minute timeout
        "sleep(0.1)",                        # Arbitrary 100ms delay
        "sleep(0.5)",                        # Arbitrary 500ms delay
        "sleep(60)",                         # Arbitrary 60s delay
        "sleep(2)",                          # Arbitrary 2s delay
        "sleep(30)",                         # Arbitrary 30s delay
        "seconds=60",                        # Arbitrary 60s expiry
    ]
    
    found_more_fakes = []
    lines = content.split('\n')
    
    for i, line in enumerate(lines, 1):
        for pattern in more_fake_patterns:
            if pattern in line:
                found_more_fakes.append(f"Line {i}: {line.strip()}")
    
    print("MORE FAKE DATA ANALYSIS:")
    if found_more_fakes:
        print(f"❌ Found {len(found_more_fakes)} MORE fake instances:")
        for fake in found_more_fakes[:10]:  # Show first 10
            print(f"  {fake}")
        if len(found_more_fakes) > 10:
            print(f"  ... and {len(found_more_fakes) - 10} more")
        
        print("\n❌ PROBLEMS WITH MORE FAKES:")
        print("  • Arbitrary timeout values not based on market conditions")
        print("  • Fixed sleep delays ignore network latency variations")  
        print("  • Percentage thresholds still exist in OrderState")
        print("  • Spread factors hardcoded instead of market-derived")
        
        print("\n❌ SYSTEM FRAGILITY ISSUES:")
        print("  • No functional tests for order lifecycle")
        print("  • No tests for algorithm behavior in different spreads")
        print("  • No validation of real vs expected execution")
        print("  • Timeouts may be too short/long for real market conditions")
        
        print("\n❌ TEST FAILS: System has more fake data AND lacks robust tests")
        print("   Fix 1: Replace arbitrary timeouts with market-aware values")
        print("   Fix 2: Create comprehensive functional test suite")
        print("   Fix 3: Test algorithms with various spread scenarios")
        return False
    else:
        print("✅ No additional fake patterns detected")
        
        # Even if no fakes, system is still fragile without real tests
        print("\n⚠️  FRAGILITY WARNING:")
        print("  • System lacks comprehensive functional tests")
        print("  • Need real scenario testing (tight spreads, volatile markets)")
        print("  • Missing end-to-end order lifecycle validation")
        print("  • Should test algorithm behavior vs expected outcomes")
        return False  # System is fragile even without fake data

if __name__ == "__main__":
    success = test_more_fakes_and_fragility()
    exit(0 if success else 1)