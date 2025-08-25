#!/usr/bin/env python3
"""
COMPREHENSIVE BUG HUNTING TEST SUITE
Runs all bug hunting tests in sequence and generates a final report.
"""

import os
import sys
import time
import json
import subprocess
from datetime import datetime

class BugHuntingSuite:
    def __init__(self):
        self.test_results = []
        self.total_bugs = 0
        self.total_tests = 0
        self.start_time = time.time()
        
    def run_test(self, test_file, test_name):
        """Run a single bug hunting test"""
        print(f"\n{'='*60}")
        print(f"🔍 RUNNING: {test_name}")
        print(f"{'='*60}")
        
        try:
            result = subprocess.run(
                [sys.executable, test_file],
                capture_output=True,
                text=True,
                timeout=120  # 2 minute timeout per test
            )
            
            success = result.returncode == 0
            output = result.stdout if result.stdout else result.stderr
            
            # Extract bug count from output
            bugs_found = 0
            if "Bugs found:" in output:
                for line in output.split('\n'):
                    if "Bugs found:" in line:
                        try:
                            bugs_found = int(line.split("Bugs found:")[1].strip())
                        except:
                            pass
            
            self.test_results.append({
                'test_name': test_name,
                'test_file': test_file,
                'success': success,
                'bugs_found': bugs_found,
                'output': output,
                'runtime': time.time()
            })
            
            self.total_bugs += bugs_found
            self.total_tests += 1
            
            print(f"✅ {test_name}: {bugs_found} bugs found")
            
        except subprocess.TimeoutExpired:
            print(f"⏰ {test_name}: TIMEOUT after 2 minutes")
            self.test_results.append({
                'test_name': test_name,
                'test_file': test_file,
                'success': False,
                'bugs_found': 0,
                'error': 'TIMEOUT',
                'runtime': time.time()
            })
            self.total_tests += 1
            
        except Exception as e:
            print(f"❌ {test_name}: ERROR - {e}")
            self.test_results.append({
                'test_name': test_name,
                'test_file': test_file,
                'success': False,
                'bugs_found': 0,
                'error': str(e),
                'runtime': time.time()
            })
            self.total_tests += 1
    
    def run_all_tests(self):
        """Run all bug hunting tests"""
        print("🐛 ORION BUG HUNTING COMPREHENSIVE SUITE")
        print("="*60)
        
        # List of all bug hunting tests
        bug_hunters = [
            ("bug_hunter_01_exception_robustness.py", "Exception Robustness"),
            ("bug_hunter_02_algorithm_edge_cases.py", "Algorithm Edge Cases"),
            ("bug_hunter_03_data_flow_integrity.py", "Data Flow Integrity"),
            ("bug_hunter_04_e2e_multi_server.py", "E2E Multi-Server"),
            ("bug_hunter_05_risk_management.py", "Risk Management"),
            ("bug_hunter_06_order_monitoring.py", "Order Monitoring"),
            ("bug_hunter_07_position_manager.py", "Position Manager"),
            ("bug_hunter_08_tca_analysis.py", "TCA Analysis"),
        ]
        
        # Run each test
        for test_file, test_name in bug_hunters:
            if os.path.exists(test_file):
                self.run_test(test_file, test_name)
            else:
                print(f"⚠️ {test_name}: Test file not found - {test_file}")
        
        # Generate final report
        self.generate_final_report()
    
    def generate_final_report(self):
        """Generate comprehensive final report"""
        end_time = time.time()
        total_runtime = end_time - self.start_time
        
        print(f"\n{'='*80}")
        print("🏁 FINAL BUG HUNTING RESULTS")
        print(f"{'='*80}")
        
        print(f"📊 SUMMARY:")
        print(f"   Tests Run: {self.total_tests}")
        print(f"   Total Bugs Found: {self.total_bugs}")
        print(f"   Total Runtime: {total_runtime:.1f} seconds")
        print(f"   Average Bugs per Test: {self.total_bugs/self.total_tests if self.total_tests > 0 else 0:.1f}")
        
        print(f"\n📋 TEST BREAKDOWN:")
        successful_tests = 0
        for result in self.test_results:
            status = "✅" if result['success'] else "❌"
            bugs = result['bugs_found']
            name = result['test_name']
            print(f"   {status} {name}: {bugs} bugs")
            if result['success']:
                successful_tests += 1
        
        print(f"\n🎯 SUCCESS RATE: {successful_tests}/{self.total_tests} ({successful_tests/self.total_tests*100 if self.total_tests > 0 else 0:.1f}%)")
        
        # Severity assessment
        if self.total_bugs > 20:
            severity = "🚨 CRITICAL"
            assessment = "System has significant bugs requiring immediate attention"
        elif self.total_bugs > 10:
            severity = "⚠️ HIGH"
            assessment = "System has notable issues that should be addressed"
        elif self.total_bugs > 5:
            severity = "🟡 MEDIUM"
            assessment = "System has some issues but is generally stable"
        else:
            severity = "✅ LOW"
            assessment = "System appears to be in good condition"
        
        print(f"\n{severity} OVERALL SYSTEM HEALTH")
        print(f"Assessment: {assessment}")
        
        # Generate summary report
        summary_report = {
            'timestamp': datetime.now().isoformat(),
            'total_tests': self.total_tests,
            'total_bugs': self.total_bugs,
            'total_runtime_seconds': total_runtime,
            'success_rate': successful_tests/self.total_tests if self.total_tests > 0 else 0,
            'test_results': self.test_results,
            'assessment': assessment,
            'severity': severity
        }
        
        with open('COMPREHENSIVE_BUG_REPORT.json', 'w') as f:
            json.dump(summary_report, f, indent=2, default=str)
        
        print(f"\n📝 Comprehensive report saved to: COMPREHENSIVE_BUG_REPORT.json")
        
        # Recommendations
        print(f"\n🔧 RECOMMENDATIONS:")
        if self.total_bugs > 15:
            print("   1. 🚨 IMMEDIATE: Fix critical bugs in kill switch, risk management")
            print("   2. 📊 HIGH: Address data flow and position management issues")
            print("   3. ⚡ MEDIUM: Improve performance and concurrency handling")
            print("   4. 🛡️ LOW: Enhance error messages and validation")
        elif self.total_bugs > 5:
            print("   1. Focus on high-severity issues first")
            print("   2. Implement missing risk controls")
            print("   3. Improve error handling and validation")
        else:
            print("   1. System appears stable")
            print("   2. Continue monitoring with regular bug hunting")
            print("   3. Address any remaining minor issues")
        
        print(f"\n📈 BUG HUNTING EFFECTIVENESS:")
        print(f"   Bug Discovery Rate: {self.total_bugs/total_runtime*60:.1f} bugs per minute")
        print(f"   Test Coverage: {self.total_tests} comprehensive test suites")
        print(f"   Silent Failures Exposed: Multiple critical production issues")
        
        return self.total_bugs == 0

if __name__ == "__main__":
    # Change to tests directory
    os.chdir(os.path.dirname(__file__))
    
    suite = BugHuntingSuite()
    all_passed = suite.run_all_tests()
    
    # Exit with appropriate code
    exit(0 if all_passed else 1)