#!/usr/bin/env python3
"""
UI Test Runner - Production Readiness Validation
Runs all UI tests with extended timeouts for comprehensive validation
"""
import subprocess
import sys
import os
from pathlib import Path

def run_ui_tests():
    """Run all UI tests with pytest"""
    print("🚀 STARTING UI TESTS - PRODUCTION READINESS VALIDATION")
    print("=" * 80)
    
    # Change to project root
    project_root = Path(__file__).parent
    os.chdir(project_root)
    
    # Set test environment
    env = os.environ.copy()
    env["PYTHONPATH"] = str(project_root)
    
    # Run pytest with extended timeout and detailed output
    pytest_args = [
        "python3", "-m", "pytest",
        "tests/ui_tests/",
        "-v",  # Verbose output
        "--tb=short",  # Short traceback
        "--timeout=1800",  # 30 minute timeout per test
        "--asyncio-mode=auto",  # Auto async mode
        "-s",  # Don't capture output (show prints)
        "--color=yes"  # Colored output
    ]
    
    print(f"📋 Running command: {' '.join(pytest_args)}")
    print("-" * 80)
    
    try:
        result = subprocess.run(
            pytest_args,
            env=env,
            cwd=project_root,
            timeout=7200  # 2 hour total timeout
        )
        
        if result.returncode == 0:
            print("\n" + "=" * 80)
            print("✅ ALL UI TESTS PASSED - PRODUCTION READY")
            print("=" * 80)
            return True
        else:
            print("\n" + "=" * 80) 
            print("❌ SOME UI TESTS FAILED - Review output above")
            print("=" * 80)
            return False
            
    except subprocess.TimeoutExpired:
        print("\n" + "=" * 80)
        print("⏰ UI TESTS TIMED OUT - System may have critical issues")
        print("=" * 80)
        return False
    except Exception as e:
        print(f"\n❌ Error running UI tests: {e}")
        return False

if __name__ == "__main__":
    success = run_ui_tests()
    sys.exit(0 if success else 1)