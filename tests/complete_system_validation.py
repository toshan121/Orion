#!/usr/bin/env python3
"""
MODERNIZED SYSTEM VALIDATION TEST
Integration with advanced bug hunting and comprehensive validation
"""

import sys
import time
from pathlib import Path

# Add the tests directory to the Python path
sys.path.insert(0, str(Path(__file__).parent))

from advanced_bug_hunter import AdvancedBugHunter

def main():
    """Run comprehensive system validation using advanced bug hunter"""
    print("🚀 MODERNIZED SYSTEM VALIDATION")
    print("=" * 60)
    print("Using Advanced Bug Hunter for comprehensive validation")
    
    # Initialize and run bug hunter
    hunter = AdvancedBugHunter()
    success = hunter.run_all_tests()
    
    if success:
        print("\n✅ SYSTEM VALIDATION: PASSED")
        print("All components are functioning correctly")
        return 0
    else:
        print("\n❌ SYSTEM VALIDATION: FAILED") 
        print(f"Found {len(hunter.bugs_found)} bugs that need attention")
        return 1

if __name__ == "__main__":
    exit(main())
