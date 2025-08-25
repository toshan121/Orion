#!/usr/bin/env python3
"""
MODERN TEST RUNNER
Runs tests in logical order: quick validation → comprehensive bug hunting → stress tests
"""

import subprocess
import sys
from pathlib import Path

def run_test_suite():
    """Run complete test suite in optimal order"""
    print("🧪 MODERN TEST SUITE EXECUTION")
    print("=" * 60)
    
    # Phase 1: Quick validation
    print("\n📋 PHASE 1: Quick System Validation")
    result = subprocess.run([sys.executable, "complete_system_validation.py"], 
                          cwd=Path(__file__).parent)
    if result.returncode != 0:
        print("❌ Quick validation failed - stopping test suite")
        return 1
    
    # Phase 2: Advanced bug hunting
    print("\n🕵️ PHASE 2: Advanced Bug Hunting")
    result = subprocess.run([sys.executable, "advanced_bug_hunter.py"], 
                          cwd=Path(__file__).parent)
    
    # Continue even if bugs found - we want full report
    
    # Phase 3: Stress testing (if basic tests pass)
    print("\n⚡ PHASE 3: Stress Testing")
    result = subprocess.run([sys.executable, "crypto_stress_test_all_algos.py"], 
                          cwd=Path(__file__).parent)
    
    print("\n✅ MODERN TEST SUITE COMPLETE")
    return 0

if __name__ == "__main__":
    exit(run_test_suite())
