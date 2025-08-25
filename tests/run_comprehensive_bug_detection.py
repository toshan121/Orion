#!/usr/bin/env python3
"""
COMPREHENSIVE BUG DETECTION TEST SUITE
Runs all tests with enhanced bug detection and 30+ minute timeouts
Designed to catch real bugs, not just pass basic functionality
"""

import subprocess
import sys
import time
import requests
import os
from datetime import datetime
from typing import List, Dict

BASE_URL = "http://localhost:8000"
TEST_TIMEOUT = 1800  # 30 minutes per test

class ComprehensiveBugDetector:
    def __init__(self):
        self.test_dir = os.path.dirname(os.path.abspath(__file__))
        self.results = {}
        self.bugs_found = []
        
        # Enhanced test suite - all tests should catch real bugs
        self.critical_tests = [
            ("Concurrent Orders Bug Detection", "test_concurrent_orders_fix.py"),
            ("Crypto Stress Test Bug Detection", "crypto_stress_test_all_algos.py"), 
            ("OMS Endpoints Bug Detection", "test_oms_endpoints.py"),
            ("Risk Management Bug Detection", "test_risk_endpoints.py"),
            ("System Validation Bug Detection", "complete_system_validation.py")
        ]
        
    def check_server_health(self) -> bool:
        """Verify server is ready for comprehensive testing"""
        print("🏥 CHECKING SERVER HEALTH FOR BUG DETECTION...")
        try:
            # Basic connectivity
            response = requests.get(f"{BASE_URL}/api/status", timeout=60)
            if response.status_code != 200:
                print(f"❌ Server status check failed: {response.status_code}")
                return False
            
            # Check all critical components are healthy
            health_response = requests.get(f"{BASE_URL}/api/monitoring/health", timeout=60)
            if health_response.status_code == 200:
                health_data = health_response.json()
                if health_data.get('overall_status') != 'healthy':
                    print(f"⚠️ System health status: {health_data.get('overall_status')}")
                    
            print("✅ Server is ready for comprehensive bug detection")
            return True
            
        except Exception as e:
            print(f"❌ Server health check failed: {type(e).__name__}: {e}")
            print(f"📍 DEBUG CONTEXT: Base URL: {BASE_URL}")
            print(f"📍 DEBUG CONTEXT: Current working directory: {os.getcwd()}")
            print(f"📍 DEBUG CONTEXT: Time: {datetime.now().isoformat()}")
            
            # Try different endpoints for more context
            try:
                import socket
                print(f"📍 DEBUG CONTEXT: DNS resolution test for localhost: {socket.gethostbyname('localhost')}")
            except Exception as dns_err:
                print(f"📍 DEBUG CONTEXT: DNS resolution failed: {dns_err}")
                
            import traceback
            print(f"📍 DEBUG STACK TRACE:")
            traceback.print_exc()
            return False
    
    def run_bug_detection_test(self, test_name: str, test_file: str) -> Dict:
        """Run individual test with bug detection focus"""
        print(f"\n🐛 RUNNING BUG DETECTION: {test_name.upper()}")
        print("=" * 80)
        print(f"⏰ Timeout: {TEST_TIMEOUT/60:.0f} minutes")
        print(f"🎯 Goal: Find and expose real bugs, not just pass tests")
        
        start_time = time.time()
        
        try:
            test_path = os.path.join(self.test_dir, test_file)
            result = subprocess.run(
                [sys.executable, test_path], 
                capture_output=True, 
                text=True, 
                timeout=TEST_TIMEOUT  # 30 minute timeout
            )
            
            duration = time.time() - start_time
            success = result.returncode == 0
            
            # Enhanced output analysis for bug detection
            output_lines = result.stdout.split('\n')
            bugs_detected = []
            warnings = []
            
            for line in output_lines:
                if "🐛 BUG DETECTED:" in line or "CRITICAL BUG:" in line:
                    bugs_detected.append(line.strip())
                elif "⚠️" in line or "WARNING:" in line:
                    warnings.append(line.strip())
            
            # Print the actual test output
            print(result.stdout)
            if result.stderr:
                print("STDERR:", result.stderr)
            
            # Report bugs found
            if bugs_detected:
                print(f"\n🚨 BUGS DETECTED IN {test_name}:")
                for bug in bugs_detected:
                    print(f"  {bug}")
                    self.bugs_found.append(f"{test_name}: {bug}")
            
            if warnings:
                print(f"\n⚠️ WARNINGS IN {test_name}:")
                for warning in warnings[:5]:  # Show first 5 warnings
                    print(f"  {warning}")
            
            print(f"\n🕒 Test duration: {duration:.1f} seconds")
            
            return {
                "success": success,
                "duration": duration,
                "bugs_detected": bugs_detected,
                "warnings": warnings,
                "output": result.stdout,
                "error": result.stderr if result.stderr else None
            }
            
        except subprocess.TimeoutExpired as timeout_error:
            duration = TEST_TIMEOUT
            print(f"\n⏰ {test_name} timed out after {TEST_TIMEOUT/60:.0f} minutes")
            print("🐛 TIMEOUT BUG: Test taking >30min indicates serious performance issues")
            print(f"📍 DEBUG CONTEXT: Test file: {test_file}")
            print(f"📍 DEBUG CONTEXT: Working directory: {os.getcwd()}")
            print(f"📍 DEBUG CONTEXT: Python executable: {sys.executable}")
            print(f"📍 DEBUG CONTEXT: Test started at: {datetime.fromtimestamp(start_time).strftime('%H:%M:%S')}")
            
            # Try to get server status for debugging
            try:
                server_response = requests.get(f"{BASE_URL}/api/status", timeout=5)
                print(f"📍 DEBUG CONTEXT: Server status: {server_response.status_code} - {server_response.text[:200]}")
            except Exception as server_err:
                print(f"📍 DEBUG CONTEXT: Server unreachable during timeout: {server_err}")
                
            self.bugs_found.append(f"{test_name}: TIMEOUT BUG - Test exceeded 30 minute limit")
            return {
                "success": False,
                "duration": duration,
                "bugs_detected": ["TIMEOUT BUG: Test exceeded 30 minute limit"],
                "warnings": [],
                "output": "",
                "error": f"Test timed out - indicates performance bug. Context: {str(timeout_error)}"
            }
        except Exception as e:
            duration = time.time() - start_time
            print(f"\n💥 {test_name} crashed with exception: {type(e).__name__}: {e}")
            print(f"📍 DEBUG CONTEXT: Test file: {test_file}")
            print(f"📍 DEBUG CONTEXT: Test duration before crash: {duration:.2f}s")
            print(f"📍 DEBUG CONTEXT: Working directory: {os.getcwd()}")
            print(f"📍 DEBUG CONTEXT: Python path: {sys.path[0]}")
            
            # Get server status for debugging
            try:
                server_response = requests.get(f"{BASE_URL}/api/status", timeout=5)
                print(f"📍 DEBUG CONTEXT: Server status during crash: {server_response.status_code}")
                server_data = server_response.json() if server_response.status_code == 200 else {}
                print(f"📍 DEBUG CONTEXT: Server components: {server_data.get('components', 'N/A')}")
            except Exception as server_err:
                print(f"📍 DEBUG CONTEXT: Server unreachable during crash: {server_err}")
            
            # Import traceback for full stack trace
            import traceback
            print(f"📍 DEBUG STACK TRACE:")
            traceback.print_exc()
            
            self.bugs_found.append(f"{test_name}: CRASH BUG - {type(e).__name__}: {str(e)}")
            return {
                "success": False,
                "duration": duration,
                "bugs_detected": [f"CRASH BUG: {type(e).__name__}: {str(e)}"],
                "warnings": [],
                "output": "",
                "error": f"Test crashed: {type(e).__name__}: {str(e)}"
            }
    
    def run_comprehensive_bug_detection(self) -> bool:
        """Run complete bug detection test suite"""
        start_time = time.time()
        
        print("🚀 STARTING COMPREHENSIVE BUG DETECTION SUITE")
        print("=" * 80)
        print(f"🎯 Mission: Expose real bugs in the trading system")
        print(f"⏰ Maximum time per test: {TEST_TIMEOUT/60:.0f} minutes")
        print(f"📅 Start time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print("=" * 80)
        
        # 1. Check server health
        if not self.check_server_health():
            print("\n❌ BUG DETECTION FAILED: Server not ready")
            return False
        
        # 2. Run all critical bug detection tests
        passed_tests = 0
        total_tests = len(self.critical_tests)
        
        for test_name, test_file in self.critical_tests:
            result = self.run_bug_detection_test(test_name, test_file)
            self.results[test_name] = result
            
            if result['success']:
                passed_tests += 1
        
        # 3. Generate comprehensive bug report
        end_time = time.time()
        total_duration = end_time - start_time
        
        print("\n\n" + "=" * 80)
        print("🐛 COMPREHENSIVE BUG DETECTION REPORT")
        print("=" * 80)
        
        print(f"\n📊 OVERALL RESULTS:")
        print(f"  • Total duration: {total_duration/60:.1f} minutes")
        print(f"  • Tests run: {total_tests}")
        print(f"  • Tests passed: {passed_tests}")
        print(f"  • Tests failed: {total_tests - passed_tests}")
        print(f"  • Success rate: {(passed_tests/total_tests*100):.1f}%")
        
        print(f"\n🧪 TEST BREAKDOWN:")
        for test_name, result in self.results.items():
            status = "✅ PASS" if result['success'] else "❌ FAIL"
            duration = f"{result['duration']:.1f}s"
            bugs = len(result['bugs_detected'])
            warnings = len(result['warnings'])
            print(f"  {status} {test_name:.<40} {duration:>8} | {bugs} bugs, {warnings} warnings")
        
        # Critical bug summary
        if self.bugs_found:
            print(f"\n🚨 CRITICAL BUGS FOUND ({len(self.bugs_found)}):")
            for i, bug in enumerate(self.bugs_found, 1):
                print(f"  {i:2d}. {bug}")
        else:
            print(f"\n🎉 NO CRITICAL BUGS DETECTED")
        
        # Performance analysis
        print(f"\n⚡ PERFORMANCE ANALYSIS:")
        long_tests = [name for name, result in self.results.items() if result['duration'] > 300]  # >5 min
        if long_tests:
            print(f"  • Slow tests (>5min): {', '.join(long_tests)}")
        else:
            print(f"  • All tests completed in reasonable time")
        
        # Final assessment
        no_critical_bugs = len(self.bugs_found) == 0
        acceptable_pass_rate = passed_tests >= total_tests * 0.8  # 80% pass rate minimum
        
        print(f"\n" + "=" * 80)
        if no_critical_bugs and acceptable_pass_rate:
            print("🎉 BUG DETECTION SUITE: ✅ SYSTEM APPEARS STABLE")
            print("   No critical bugs detected, system ready for production testing")
        else:
            print("🚨 BUG DETECTION SUITE: ❌ BUGS FOUND")
            print(f"   {len(self.bugs_found)} bugs detected, system needs fixes")
            
        print("=" * 80)
        
        # Save detailed report
        self.save_bug_report()
        
        return no_critical_bugs and acceptable_pass_rate
    
    def save_bug_report(self):
        """Save comprehensive bug detection report"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"bug_detection_report_{timestamp}.json"
        
        report_data = {
            "timestamp": datetime.now().isoformat(),
            "test_results": self.results,
            "bugs_found": self.bugs_found,
            "summary": {
                "total_tests": len(self.critical_tests),
                "passed_tests": sum(1 for r in self.results.values() if r['success']),
                "total_bugs": len(self.bugs_found),
                "critical_bugs": [bug for bug in self.bugs_found if "CRITICAL" in bug]
            }
        }
        
        try:
            import json
            report_path = os.path.join(self.test_dir, filename)
            with open(report_path, 'w') as f:
                json.dump(report_data, f, indent=2)
            print(f"\n📄 Comprehensive bug report saved to: {report_path}")
        except Exception as e:
            print(f"\n⚠️ Could not save bug report: {e}")

def main():
    """Run comprehensive bug detection suite"""
    detector = ComprehensiveBugDetector()
    
    try:
        success = detector.run_comprehensive_bug_detection()
        return 0 if success else 1
        
    except KeyboardInterrupt as kb_interrupt:
        print("\n\n⚠️ Bug detection interrupted by user")
        print(f"📍 DEBUG CONTEXT: Interruption occurred at: {datetime.now().isoformat()}")
        print(f"📍 DEBUG CONTEXT: Current working directory: {os.getcwd()}")
        if hasattr(detector, 'results'):
            print(f"📍 DEBUG CONTEXT: Tests completed before interrupt: {list(detector.results.keys())}")
        return 1
    except Exception as e:
        print(f"\n❌ Bug detection failed with error: {type(e).__name__}: {e}")
        print(f"📍 DEBUG CONTEXT: Main function crash at: {datetime.now().isoformat()}")
        print(f"📍 DEBUG CONTEXT: Current working directory: {os.getcwd()}")
        print(f"📍 DEBUG CONTEXT: Python executable: {sys.executable}")
        print(f"📍 DEBUG CONTEXT: Python version: {sys.version}")
        
        import traceback
        print(f"📍 DEBUG STACK TRACE:")
        traceback.print_exc()
        return 1

if __name__ == "__main__":
    sys.exit(main())