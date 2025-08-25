#!/usr/bin/env python3
"""
Main Test Runner
Executes all test modules with proper timeout and reporting
"""

import sys
import time
import json
from datetime import datetime
from typing import Dict, List

# Import all test modules
from test_market_data import MarketDataTests
from test_algorithms import AlgorithmTests
from test_order_lifecycle import OrderLifecycleTests
from test_risk_management import RiskManagementTests
from test_performance import PerformanceTests
from test_edge_cases import EdgeCaseTests


class TestRunner:
    """Main test runner that executes all test modules"""
    
    def __init__(self):
        self.start_time = time.time()
        self.all_results = []
        self.test_modules = [
            MarketDataTests,
            AlgorithmTests,
            OrderLifecycleTests,
            RiskManagementTests,
            PerformanceTests,
            EdgeCaseTests
        ]
    
    def run_all_tests(self):
        """Run all test modules and collect results"""
        print("\n" + "="*80)
        print("ORION TRADING SYSTEM - COMPREHENSIVE TEST SUITE")
        print("="*80)
        print(f"Started at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print(f"Running {len(self.test_modules)} test modules...")
        print("="*80)
        
        for test_class in self.test_modules:
            try:
                print(f"\n{'='*60}")
                print(f"Starting {test_class.__name__}...")
                print('='*60)
                
                test = test_class()
                results = test.run()
                self.all_results.append(results)
                
                # Brief pause between test modules
                time.sleep(2)
                
            except Exception as e:
                print(f"\n❌ ERROR in {test_class.__name__}: {e}")
                self.all_results.append({
                    'test_name': test_class.__name__,
                    'passed': 0,
                    'failed': 1,
                    'warnings': 0,
                    'error': str(e)
                })
        
        self.print_final_summary()
        self.save_results()
    
    def print_final_summary(self):
        """Print comprehensive summary of all tests"""
        elapsed = time.time() - self.start_time
        
        total_passed = sum(r['passed'] for r in self.all_results)
        total_failed = sum(r['failed'] for r in self.all_results)
        total_warnings = sum(r['warnings'] for r in self.all_results)
        total_tests = total_passed + total_failed
        
        print("\n" + "="*80)
        print("FINAL TEST SUMMARY")
        print("="*80)
        
        print("\nModule Results:")
        print("-"*60)
        for result in self.all_results:
            name = result['test_name']
            passed = result['passed']
            failed = result['failed']
            warnings = result['warnings']
            
            status = "✅ PASS" if failed == 0 else "❌ FAIL"
            print(f"{name:30} {status:10} P:{passed:3} F:{failed:3} W:{warnings:3}")
        
        print("\n" + "-"*60)
        print(f"Total Tests Run:     {total_tests}")
        print(f"Total Passed:        {total_passed} ✅")
        print(f"Total Failed:        {total_failed} ❌")
        print(f"Total Warnings:      {total_warnings} ⚠️")
        
        if total_tests > 0:
            pass_rate = (total_passed / total_tests) * 100
            print(f"Overall Pass Rate:   {pass_rate:.1f}%")
        
        print(f"Total Time:          {elapsed:.1f} seconds ({elapsed/60:.1f} minutes)")
        
        if total_failed == 0:
            print("\n" + "🎉"*20)
            print("✅ ALL TESTS PASSED! System is production ready!")
            print("🎉"*20)
        else:
            print("\n" + "⚠️"*20)
            print(f"❌ {total_failed} TESTS FAILED - Review and fix issues")
            print("⚠️"*20)
    
    def save_results(self):
        """Save test results to JSON file"""
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        filename = f'test_results_{timestamp}.json'
        
        results_data = {
            'timestamp': datetime.now().isoformat(),
            'total_runtime': time.time() - self.start_time,
            'modules': self.all_results,
            'summary': {
                'total_passed': sum(r['passed'] for r in self.all_results),
                'total_failed': sum(r['failed'] for r in self.all_results),
                'total_warnings': sum(r['warnings'] for r in self.all_results)
            }
        }
        
        with open(filename, 'w') as f:
            json.dump(results_data, f, indent=2, default=str)
        
        print(f"\n📁 Results saved to: {filename}")


def main():
    """Main entry point"""
    print("\n🚀 Starting Orion Trading System Test Suite")
    print("⏱️  This will run for up to 30 minutes as requested")
    print("📊 Testing with REAL market data from Redis (192.168.0.32:6379)")
    print("🔍 NO fake or simulated data will be used")
    
    runner = TestRunner()
    
    try:
        runner.run_all_tests()
        return 0
    except KeyboardInterrupt:
        print("\n\n⚠️  Tests interrupted by user")
        return 1
    except Exception as e:
        print(f"\n\n❌ Fatal error: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())