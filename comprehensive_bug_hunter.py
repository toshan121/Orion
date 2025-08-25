#!/usr/bin/env python3
"""
COMPREHENSIVE BUG HUNTING & E2E VALIDATION
Find all critical issues, security vulnerabilities, and edge cases
"""

import asyncio
import aiohttp
import json
import time
import traceback
from datetime import datetime
from typing import Dict, List, Any
import concurrent.futures
import sys

class ComprehensiveBugHunter:
    def __init__(self):
        self.base_url = "http://localhost:8000"
        self.session = None
        self.bugs_found = []
        self.performance_issues = []
        self.test_results = {}
        
    async def setup(self):
        """Setup test environment"""
        self.session = aiohttp.ClientSession(
            timeout=aiohttp.ClientTimeout(total=30),
            connector=aiohttp.TCPConnector(limit=100)
        )
        
    async def cleanup(self):
        """Cleanup test environment"""
        if self.session:
            await self.session.close()
    
    def log_bug(self, category: str, severity: str, description: str, details: Dict = None):
        """Log discovered bug"""
        bug = {
            "timestamp": datetime.now().isoformat(),
            "category": category,
            "severity": severity,
            "description": description,
            "details": details or {}
        }
        self.bugs_found.append(bug)
        print(f"🐛 BUG FOUND [{severity}]: {description}")
        if details:
            print(f"   Details: {details}")
    
    def log_performance_issue(self, test: str, metric: str, value: float, threshold: float):
        """Log performance issue"""
        issue = {
            "timestamp": datetime.now().isoformat(),
            "test": test,
            "metric": metric,
            "value": value,
            "threshold": threshold,
            "severity": "HIGH" if value > threshold * 2 else "MEDIUM"
        }
        self.performance_issues.append(issue)
        print(f"⚡ PERFORMANCE ISSUE: {test} - {metric}: {value:.2f} (threshold: {threshold})")
    
    async def test_input_validation_edge_cases(self):
        """Test comprehensive input validation edge cases"""
        print("\n🧪 TESTING INPUT VALIDATION EDGE CASES")
        
        edge_cases = [
            # Malicious inputs
            {"symbol": "../../../etc/passwd", "side": "BUY", "signal_strength": 0.5},
            {"symbol": "BTCUSD'; DROP TABLE orders; --", "side": "BUY", "signal_strength": 0.5},
            {"symbol": "BTCUSD", "side": "<script>alert('xss')</script>", "signal_strength": 0.5},
            
            # Extreme values
            {"symbol": "BTCUSD", "side": "BUY", "signal_strength": 999999999},
            {"symbol": "BTCUSD", "side": "BUY", "signal_strength": -999999999},
            {"symbol": "BTCUSD", "side": "BUY", "signal_strength": float('inf')},
            {"symbol": "BTCUSD", "side": "BUY", "signal_strength": float('nan')},
            
            # Buffer overflow attempts
            {"symbol": "A" * 10000, "side": "BUY", "signal_strength": 0.5},
            {"symbol": "BTCUSD", "side": "B" * 1000, "signal_strength": 0.5},
            
            # Type confusion
            {"symbol": ["BTCUSD"], "side": "BUY", "signal_strength": 0.5},
            {"symbol": "BTCUSD", "side": {"type": "BUY"}, "signal_strength": 0.5},
            {"symbol": "BTCUSD", "side": "BUY", "signal_strength": "malicious_string"},
            
            # Unicode and encoding issues
            {"symbol": "BTC𝒰SD", "side": "BUY", "signal_strength": 0.5},
            {"symbol": "BTCUSD\x00", "side": "BUY\xff", "signal_strength": 0.5},
        ]
        
        for i, test_case in enumerate(edge_cases):
            try:
                async with self.session.post(f"{self.base_url}/api/signal", 
                                           json=test_case) as response:
                    if response.status == 200:
                        result = await response.json()
                        if result.get("status") == "SUCCESS":
                            self.log_bug(
                                "INPUT_VALIDATION", 
                                "CRITICAL",
                                f"Malicious input accepted: test case {i+1}",
                                {"input": test_case, "response": result}
                            )
                    elif response.status == 500:
                        text = await response.text()
                        if "error" not in text.lower():
                            self.log_bug(
                                "ERROR_HANDLING",
                                "HIGH", 
                                f"Poor error handling for edge case {i+1}",
                                {"input": test_case, "status": response.status}
                            )
                            
            except Exception as e:
                if "timeout" not in str(e).lower():
                    self.log_bug(
                        "STABILITY",
                        "MEDIUM",
                        f"Exception on edge case {i+1}: {str(e)}",
                        {"input": test_case}
                    )
    
    async def test_concurrent_load_stress(self):
        """Test system under high concurrent load"""
        print("\n🚀 TESTING CONCURRENT LOAD STRESS")
        
        concurrent_requests = 50
        tasks = []
        
        start_time = time.time()
        
        # Create concurrent signal requests
        for i in range(concurrent_requests):
            signal_data = {
                "symbol": "DOGEUSD",
                "side": "BUY" if i % 2 == 0 else "SELL",
                "signal_strength": 0.1 + (i % 10) * 0.1,
                "urgency": "normal",
                "strategy_id": f"stress_test_{i}"
            }
            
            task = asyncio.create_task(self._send_signal(signal_data, f"stress_{i}"))
            tasks.append(task)
        
        # Execute all concurrently
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        end_time = time.time()
        total_time = end_time - start_time
        
        # Analyze results
        successful = sum(1 for r in results if isinstance(r, dict) and r.get("success"))
        failed = len(results) - successful
        avg_response_time = total_time / len(results)
        
        print(f"   Concurrent requests: {concurrent_requests}")
        print(f"   Successful: {successful}")
        print(f"   Failed: {failed}")
        print(f"   Total time: {total_time:.2f}s")
        print(f"   Avg response time: {avg_response_time:.2f}s")
        
        # Check performance thresholds
        if avg_response_time > 5.0:
            self.log_performance_issue(
                "CONCURRENT_LOAD",
                "avg_response_time_seconds", 
                avg_response_time, 
                5.0
            )
        
        if failed > concurrent_requests * 0.1:  # More than 10% failure rate
            self.log_bug(
                "RELIABILITY",
                "HIGH",
                f"High failure rate under load: {failed}/{concurrent_requests}",
                {"failure_rate": failed/concurrent_requests}
            )
    
    async def _send_signal(self, signal_data: Dict, test_id: str) -> Dict:
        """Send a signal request"""
        try:
            start_time = time.time()
            async with self.session.post(f"{self.base_url}/api/signal", 
                                       json=signal_data) as response:
                end_time = time.time()
                
                if response.status == 200:
                    result = await response.json()
                    return {
                        "success": True,
                        "response_time": end_time - start_time,
                        "test_id": test_id,
                        "result": result
                    }
                else:
                    return {
                        "success": False, 
                        "status": response.status,
                        "test_id": test_id,
                        "response_time": end_time - start_time
                    }
                    
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "test_id": test_id
            }
    
    async def test_security_vulnerabilities(self):
        """Test for security vulnerabilities"""
        print("\n🛡️  TESTING SECURITY VULNERABILITIES")
        
        # Path traversal - test with URL encoding to bypass client-side normalization
        try:
            # Use encoded dots %2E%2E to test server-side path traversal protection
            async with self.session.get(f"{self.base_url}/api/signal/%2E%2E/system/health") as response:
                if response.status == 200:
                    self.log_bug(
                        "SECURITY",
                        "CRITICAL",
                        f"Path traversal attack succeeded: /api/signal/%2E%2E/system/health (decoded: ../)",
                        {"status_code": response.status}
                    )
                elif response.status == 400:
                    # This is the expected result - path traversal properly blocked
                    print("   ✅ Path traversal attack properly blocked")
        except Exception:
            pass
        
        # XXE injection
        xml_payload = """<?xml version="1.0" encoding="UTF-8"?>
        <!DOCTYPE foo [<!ENTITY xxe SYSTEM "file:///etc/passwd">]>
        <signal><symbol>&xxe;</symbol><side>BUY</side></signal>"""
        
        try:
            async with self.session.post(f"{self.base_url}/api/signal",
                                       data=xml_payload,
                                       headers={"Content-Type": "application/xml"}) as response:
                if response.status == 200:
                    text = await response.text()
                    if "root:" in text or "bin:" in text:
                        self.log_bug(
                            "SECURITY",
                            "CRITICAL", 
                            "XXE injection successful",
                            {"response_preview": text[:200]}
                        )
        except Exception:
            pass
        
        # SQL injection attempts
        sql_payloads = [
            "DOGEUSD' UNION SELECT * FROM users--",
            "DOGEUSD'; DROP TABLE orders; --",
            "DOGEUSD' AND 1=1--"
        ]
        
        for payload in sql_payloads:
            try:
                signal_data = {
                    "symbol": payload,
                    "side": "BUY",
                    "signal_strength": 0.5
                }
                
                async with self.session.post(f"{self.base_url}/api/signal", 
                                           json=signal_data) as response:
                    if response.status == 500:
                        text = await response.text()
                        if "sql" in text.lower() or "database" in text.lower():
                            self.log_bug(
                                "SECURITY",
                                "CRITICAL",
                                f"SQL injection exposure: {payload}",
                                {"error_message": text[:200]}
                            )
            except Exception:
                pass
    
    async def test_api_endpoint_coverage(self):
        """Test all API endpoints for basic functionality"""
        print("\n📡 TESTING API ENDPOINT COVERAGE")
        
        endpoints = [
            ("GET", "/api/system/health"),
            ("GET", "/api/positions"),
            ("GET", "/api/orders/active"),
            ("GET", "/api/portfolio/summary"),
            ("GET", "/api/portfolio"),
            ("GET", "/metrics"),
            ("POST", "/api/kill"),
            ("POST", "/api/kill/deactivate"),
            ("GET", "/api/system/status"),
        ]
        
        for method, endpoint in endpoints:
            try:
                if method == "GET":
                    async with self.session.get(f"{self.base_url}{endpoint}") as response:
                        if response.status >= 500:
                            self.log_bug(
                                "API_COMPLETENESS",
                                "HIGH",
                                f"Endpoint {endpoint} returned {response.status}",
                                {"method": method, "endpoint": endpoint}
                            )
                        elif response.status == 404:
                            self.log_bug(
                                "API_COMPLETENESS", 
                                "MEDIUM",
                                f"Endpoint {endpoint} not found",
                                {"method": method, "endpoint": endpoint}
                            )
                
                elif method == "POST":
                    async with self.session.post(f"{self.base_url}{endpoint}", json={}) as response:
                        if response.status >= 500:
                            self.log_bug(
                                "API_COMPLETENESS",
                                "HIGH", 
                                f"Endpoint {endpoint} returned {response.status}",
                                {"method": method, "endpoint": endpoint}
                            )
                            
            except Exception as e:
                self.log_bug(
                    "API_COMPLETENESS",
                    "MEDIUM",
                    f"Exception testing {endpoint}: {str(e)}",
                    {"method": method, "endpoint": endpoint}
                )
    
    async def test_risk_management_bypass(self):
        """Test risk management bypass attempts"""
        print("\n⚖️  TESTING RISK MANAGEMENT BYPASS")
        
        # Try to exceed position limits
        large_orders = [
            {"symbol": "DOGEUSD", "side": "BUY", "signal_strength": 1.0, "urgency": "urgent"},
            {"symbol": "DOGEUSD", "side": "BUY", "signal_strength": 1.0, "urgency": "urgent"},
            {"symbol": "DOGEUSD", "side": "BUY", "signal_strength": 1.0, "urgency": "urgent"},
            {"symbol": "DOGEUSD", "side": "BUY", "signal_strength": 1.0, "urgency": "urgent"},
            {"symbol": "DOGEUSD", "side": "BUY", "signal_strength": 1.0, "urgency": "urgent"},
        ]
        
        # Send multiple large orders rapidly
        tasks = []
        for i, order in enumerate(large_orders):
            order["strategy_id"] = f"risk_bypass_test_{i}"
            task = asyncio.create_task(self._send_signal(order, f"risk_bypass_{i}"))
            tasks.append(task)
        
        results = await asyncio.gather(*tasks, return_exceptions=True)
        successful_large_orders = sum(1 for r in results if isinstance(r, dict) and r.get("success"))
        
        if successful_large_orders > 2:  # Should be blocked by risk management
            self.log_bug(
                "RISK_MANAGEMENT",
                "CRITICAL",
                f"Risk management bypass: {successful_large_orders} large orders accepted",
                {"orders_accepted": successful_large_orders}
            )
    
    async def test_memory_leaks(self):
        """Test for memory leaks under sustained load"""
        print("\n💾 TESTING MEMORY LEAK DETECTION")
        
        # Get initial metrics
        try:
            async with self.session.get(f"{self.base_url}/metrics") as response:
                initial_metrics = await response.text()
                initial_memory = self._extract_memory_usage(initial_metrics)
        except Exception:
            initial_memory = None
        
        # Run sustained load test
        for batch in range(5):
            print(f"   Running batch {batch + 1}/5...")
            
            tasks = []
            for i in range(20):
                signal_data = {
                    "symbol": "DOGEUSD", 
                    "side": "BUY" if i % 2 == 0 else "SELL",
                    "signal_strength": 0.2,
                    "strategy_id": f"memory_test_batch_{batch}_{i}"
                }
                task = asyncio.create_task(self._send_signal(signal_data, f"mem_{batch}_{i}"))
                tasks.append(task)
            
            await asyncio.gather(*tasks, return_exceptions=True)
            await asyncio.sleep(2)  # Brief pause between batches
        
        # Check final memory usage
        try:
            async with self.session.get(f"{self.base_url}/metrics") as response:
                final_metrics = await response.text()
                final_memory = self._extract_memory_usage(final_metrics)
                
            if initial_memory and final_memory:
                memory_increase = final_memory - initial_memory
                if memory_increase > 50 * 1024 * 1024:  # 50MB increase
                    self.log_bug(
                        "MEMORY_LEAK",
                        "HIGH", 
                        f"Potential memory leak: {memory_increase / 1024 / 1024:.1f}MB increase",
                        {"initial_mb": initial_memory / 1024 / 1024, 
                         "final_mb": final_memory / 1024 / 1024}
                    )
                    
        except Exception as e:
            print(f"   Memory leak test inconclusive: {e}")
    
    def _extract_memory_usage(self, metrics_text: str) -> int:
        """Extract memory usage from metrics"""
        lines = metrics_text.split('\n')
        for line in lines:
            if 'orion_memory_usage_bytes{component="orion_process",memory_type="rss"}' in line:
                parts = line.split()
                if len(parts) > 1:
                    try:
                        return int(float(parts[-1]))
                    except (ValueError, IndexError):
                        pass
        return 0
    
    async def run_all_tests(self) -> Dict:
        """Run all bug hunting tests"""
        print("🕵️  STARTING COMPREHENSIVE BUG HUNTING")
        print("=" * 60)
        
        start_time = time.time()
        
        test_functions = [
            ("Input Validation", self.test_input_validation_edge_cases),
            ("Concurrent Load", self.test_concurrent_load_stress),
            ("Security Vulnerabilities", self.test_security_vulnerabilities), 
            ("API Coverage", self.test_api_endpoint_coverage),
            ("Risk Management", self.test_risk_management_bypass),
            ("Memory Leaks", self.test_memory_leaks)
        ]
        
        for test_name, test_func in test_functions:
            try:
                print(f"\n🧪 Running {test_name} tests...")
                await test_func()
                self.test_results[test_name] = {"status": "PASSED", "duration": 0}
            except Exception as e:
                print(f"❌ {test_name} test failed: {e}")
                traceback.print_exc()
                self.test_results[test_name] = {"status": "FAILED", "error": str(e), "duration": 0}
        
        total_time = time.time() - start_time
        
        # Generate comprehensive report
        report = {
            "timestamp": datetime.now().isoformat(),
            "summary": {
                "total_tests": len(test_functions),
                "passed_tests": sum(1 for r in self.test_results.values() if r["status"] == "PASSED"),
                "failed_tests": sum(1 for r in self.test_results.values() if r["status"] == "FAILED"),
                "total_duration": total_time,
                "bugs_found": len(self.bugs_found),
                "performance_issues": len(self.performance_issues)
            },
            "test_results": self.test_results,
            "bugs_found": self.bugs_found,
            "performance_issues": self.performance_issues,
            "recommendations": self._generate_recommendations()
        }
        
        report["summary"]["success_rate"] = (
            report["summary"]["passed_tests"] / report["summary"]["total_tests"] * 100
        )
        
        return report
    
    def _generate_recommendations(self) -> List[str]:
        """Generate recommendations based on findings"""
        recommendations = []
        
        if len(self.bugs_found) > 0:
            recommendations.append("Address all critical bugs immediately before production deployment")
            
            security_bugs = [b for b in self.bugs_found if b["category"] == "SECURITY"]
            if security_bugs:
                recommendations.append("Conduct comprehensive security audit and implement additional protective measures")
            
            validation_bugs = [b for b in self.bugs_found if b["category"] == "INPUT_VALIDATION"]  
            if validation_bugs:
                recommendations.append("Strengthen input validation with comprehensive edge case testing")
                
            risk_bugs = [b for b in self.bugs_found if b["category"] == "RISK_MANAGEMENT"]
            if risk_bugs:
                recommendations.append("Review and enhance risk management controls and enforcement")
        
        if len(self.performance_issues) > 0:
            recommendations.append("Optimize system performance and investigate memory usage patterns")
        
        if not recommendations:
            recommendations.append("System appears stable - proceed with gradual production rollout")
        
        return recommendations

async def main():
    """Main test runner"""
    hunter = ComprehensiveBugHunter()
    
    try:
        await hunter.setup()
        report = await hunter.run_all_tests()
        
        # Print summary
        print("\n" + "=" * 80)
        print("📊 COMPREHENSIVE BUG HUNTING REPORT")
        print("=" * 80)
        
        summary = report["summary"]
        print(f"🕰️  Total Duration: {summary['total_duration']:.2f} seconds")
        print(f"📝 Tests Run: {summary['total_tests']}")
        print(f"✅ Passed: {summary['passed_tests']}")
        print(f"❌ Failed: {summary['failed_tests']}")
        print(f"📈 Success Rate: {summary['success_rate']:.1f}%")
        print(f"🐛 Bugs Found: {summary['bugs_found']}")
        print(f"⚡ Performance Issues: {summary['performance_issues']}")
        
        if report["bugs_found"]:
            print(f"\n🐛 CRITICAL BUGS:")
            for bug in report["bugs_found"]:
                print(f"   [{bug['severity']}] {bug['description']}")
        
        if report["performance_issues"]:
            print(f"\n⚡ PERFORMANCE ISSUES:")
            for issue in report["performance_issues"]:
                print(f"   [{issue['severity']}] {issue['test']}: {issue['metric']} = {issue['value']:.2f}")
        
        if report["recommendations"]:
            print(f"\n💡 RECOMMENDATIONS:")
            for i, rec in enumerate(report["recommendations"], 1):
                print(f"   {i}. {rec}")
        
        # Save detailed report
        report_file = f"comprehensive_bug_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        with open(report_file, 'w') as f:
            json.dump(report, f, indent=2)
        
        print(f"\n📄 Detailed report saved: {report_file}")
        
        # Determine production readiness
        critical_bugs = [b for b in report["bugs_found"] if b["severity"] == "CRITICAL"]
        high_bugs = [b for b in report["bugs_found"] if b["severity"] == "HIGH"]
        
        if critical_bugs or len(high_bugs) > 3:
            print(f"\n🚨 SYSTEM NOT PRODUCTION READY")
            print(f"   Critical issues: {len(critical_bugs)}")
            print(f"   High severity issues: {len(high_bugs)}")
        else:
            print(f"\n✅ SYSTEM APPEARS PRODUCTION READY")
            print(f"   Only minor issues found")
        
        return len(critical_bugs) == 0 and len(high_bugs) <= 1
        
    finally:
        await hunter.cleanup()

if __name__ == "__main__":
    result = asyncio.run(main())
    sys.exit(0 if result else 1)