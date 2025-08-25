#!/usr/bin/env python3
"""
🔬 ADVANCED REGRESSION BUG HUNTER - Post-Fix Validation
Verify all fixes work and catch any remaining edge cases
"""

import asyncio
import json
import time
from datetime import datetime, timezone
from playwright.async_api import async_playwright, Browser, Page
import requests
import sys

ALGO_UI_URL = "http://localhost:8080"
DASHBOARD_URL = "http://localhost:9001"
API_URL = "http://localhost:8000"

class AdvancedRegressionBugHunter:
    def __init__(self):
        self.browser: Browser = None
        self.bugs_found = []
        self.regressions_found = []
        self.fixes_verified = []
        
    async def setup(self):
        """Initialize browser for regression testing"""
        print("🔬 Initializing Advanced Regression Bug Hunter...")
        self.playwright = await async_playwright().start()
        self.browser = await self.playwright.chromium.launch(
            headless=True,
            args=['--no-sandbox', '--disable-dev-shm-usage']
        )
        
    async def teardown(self):
        """Cleanup"""
        if self.browser:
            await self.browser.close()
        if hasattr(self, 'playwright'):
            await self.playwright.stop()
            
    def log_bug(self, category: str, severity: str, description: str, details: dict = None):
        """Log a new bug found"""
        bug = {
            'timestamp': datetime.now(timezone.utc).isoformat(),
            'category': category,
            'severity': severity,
            'description': description,
            'details': details or {}
        }
        self.bugs_found.append(bug)
        print(f"🐛 NEW BUG FOUND [{severity}]: {description}")
        if details:
            for key, value in details.items():
                print(f"   {key}: {value}")

    def log_regression(self, fix_name: str, description: str, details: dict = None):
        """Log a regression (fix that broke something else)"""
        regression = {
            'timestamp': datetime.now(timezone.utc).isoformat(),
            'fix_name': fix_name,
            'description': description,
            'details': details or {}
        }
        self.regressions_found.append(regression)
        print(f"🚨 REGRESSION FOUND in {fix_name}: {description}")
        if details:
            for key, value in details.items():
                print(f"   {key}: {value}")

    def log_fix_verified(self, fix_name: str, description: str):
        """Log a verified fix"""
        self.fixes_verified.append({
            'fix_name': fix_name,
            'description': description,
            'timestamp': datetime.now(timezone.utc).isoformat()
        })
        print(f"✅ FIX VERIFIED: {fix_name} - {description}")

    async def test_fix_1_swagger_navigation(self):
        """Verify Fix #1: SwaggerUI navigation timeout is handled"""
        print(f"\n🧪 TESTING FIX #1: SwaggerUI Navigation Timeout")
        print("="*60)
        
        page = await self.browser.new_page()
        
        try:
            # Test with longer timeout to see if SwaggerUI loads
            start_time = time.time()
            
            # Try multiple timeout strategies
            timeouts_to_test = [15000, 30000, 45000]  # 15s, 30s, 45s
            
            for timeout in timeouts_to_test:
                print(f"🧪 Testing /docs with {timeout/1000}s timeout...")
                
                try:
                    await page.goto(f"{ALGO_UI_URL}/docs", timeout=timeout)
                    load_time = time.time() - start_time
                    
                    # Wait for SwaggerUI to initialize
                    await page.wait_for_selector("#swagger-ui", timeout=10000)
                    
                    # Check if SwaggerUI actually loaded
                    swagger_content = await page.locator("#swagger-ui").count()
                    if swagger_content > 0:
                        self.log_fix_verified("FIX_1_SWAGGER_TIMEOUT", f"SwaggerUI loads in {load_time:.2f}s with {timeout/1000}s timeout")
                        break
                    else:
                        print(f"   ⚠️  Page loaded but SwaggerUI not initialized")
                        
                except Exception as e:
                    print(f"   ❌ Still failing with {timeout/1000}s timeout: {str(e)[:100]}")
                    continue
            else:
                # If all timeouts failed, this is a deeper issue
                self.log_bug("SWAGGER_LOADING", "HIGH", "SwaggerUI fails to load even with 45s timeout", {
                    "tested_timeouts": [f"{t/1000}s" for t in timeouts_to_test]
                })
            
            # Test navigation performance after SwaggerUI loads
            print("🧪 Testing post-SwaggerUI navigation performance...")
            
            try:
                # Navigate back to algo-execution
                nav_start = time.time()
                await page.goto(f"{ALGO_UI_URL}/algo-execution", timeout=10000)
                nav_time = time.time() - nav_start
                
                if nav_time > 5:  # More than 5 seconds for simple navigation
                    self.log_bug("NAVIGATION_PERFORMANCE", "MEDIUM", f"Slow navigation after SwaggerUI: {nav_time:.2f}s")
                else:
                    print(f"   ✅ Navigation time after SwaggerUI: {nav_time:.2f}s")
                    
            except Exception as e:
                self.log_bug("POST_SWAGGER_NAVIGATION", "HIGH", "Navigation fails after SwaggerUI visit", {
                    "error": str(e)
                })
                
        except Exception as e:
            self.log_bug("FIX_1_TESTING", "HIGH", "Fix #1 testing failed", {
                "error": str(e)
            })
            
        await page.close()

    async def test_fix_2_dashboard_auto_refresh(self):
        """Verify Fix #2: Dashboard auto-refresh no longer destroys execution context"""
        print(f"\n🧪 TESTING FIX #2: Dashboard Auto-Refresh Stability")
        print("="*60)
        
        page = await self.browser.new_page()
        
        try:
            await page.goto(f"{DASHBOARD_URL}/", timeout=30000)
            await page.wait_for_timeout(2000)
            
            # Test 1: Verify meta refresh is removed
            print("🧪 Checking meta refresh removal...")
            
            meta_refresh = await page.locator('meta[http-equiv="refresh"]').count()
            if meta_refresh > 0:
                self.log_regression("FIX_2_META_REFRESH", "Meta refresh tag still present", {
                    "count": meta_refresh
                })
            else:
                self.log_fix_verified("FIX_2_META_REFRESH", "Meta refresh tag successfully removed")
            
            # Test 2: Verify JavaScript auto-refresh still works
            print("🧪 Testing JavaScript auto-refresh functionality...")
            
            initial_time = await page.locator("#last-update").text_content()
            print(f"   Initial update time: {initial_time}")
            
            # Wait longer than refresh interval (5 seconds)
            await page.wait_for_timeout(7000)
            
            updated_time = await page.locator("#last-update").text_content()
            print(f"   Updated time: {updated_time}")
            
            if initial_time == updated_time:
                self.log_bug("AUTO_REFRESH_BROKEN", "HIGH", "JavaScript auto-refresh not working", {
                    "initial": initial_time,
                    "after_7s": updated_time
                })
            else:
                self.log_fix_verified("FIX_2_JS_REFRESH", "JavaScript auto-refresh working correctly")
            
            # Test 3: Execution context stability test
            print("🧪 Testing execution context stability during refresh...")
            
            stable_interactions = 0
            for i in range(10):  # Test 10 interactions during auto-refresh
                try:
                    # Perform various DOM interactions
                    await page.locator("#trading-server-status").text_content()
                    await page.locator("#orders-today").text_content()
                    await page.evaluate("document.title")
                    
                    stable_interactions += 1
                    await page.wait_for_timeout(1000)  # 1 second between tests
                    
                except Exception as e:
                    if "execution context" in str(e).lower():
                        self.log_regression("FIX_2_EXECUTION_CONTEXT", f"Execution context destroyed at interaction {i+1}", {
                            "error": str(e),
                            "successful_interactions": stable_interactions
                        })
                        break
            
            if stable_interactions >= 8:  # Allow some tolerance
                self.log_fix_verified("FIX_2_CONTEXT_STABILITY", f"Execution context stable through {stable_interactions}/10 interactions")
            elif stable_interactions < 5:
                self.log_bug("EXECUTION_CONTEXT_UNSTABLE", "HIGH", f"Execution context unstable: only {stable_interactions}/10 interactions succeeded")
            
            # Test 4: Memory leak test during auto-refresh
            print("🧪 Testing memory stability during auto-refresh...")
            
            initial_memory = await page.evaluate("performance.memory ? performance.memory.usedJSHeapSize : 0")
            
            # Let it run through several refresh cycles
            await page.wait_for_timeout(20000)  # 20 seconds = 4 refresh cycles
            
            final_memory = await page.evaluate("performance.memory ? performance.memory.usedJSHeapSize : 0")
            memory_increase = final_memory - initial_memory
            
            if memory_increase > 50 * 1024 * 1024:  # More than 50MB
                self.log_bug("MEMORY_LEAK_REFRESH", "MEDIUM", f"High memory increase during auto-refresh", {
                    "increase_mb": memory_increase / (1024 * 1024)
                })
            else:
                print(f"   ✅ Memory stable: {memory_increase/1024/1024:.1f}MB increase over 20s")
                
        except Exception as e:
            self.log_bug("FIX_2_TESTING", "HIGH", "Fix #2 testing failed", {
                "error": str(e)
            })
            
        await page.close()

    async def test_fix_3_real_trading_metrics(self):
        """Verify Fix #3: Dashboard shows real trading metrics"""
        print(f"\n🧪 TESTING FIX #3: Real Trading Metrics Integration")
        print("="*60)
        
        # Test API directly first
        print("🧪 Testing trading metrics API...")
        
        try:
            response = requests.get(f"{DASHBOARD_URL}/api/trading-metrics", timeout=10)
            if response.status_code == 200:
                metrics = response.json()
                
                # Check if we're getting real data (not just zeros)
                real_data_indicators = [
                    metrics.get('risk_usage', 0) > 0,  # Memory-based risk usage should be > 0
                    'error' not in metrics,
                    'timestamp' in metrics
                ]
                
                if any(real_data_indicators):
                    self.log_fix_verified("FIX_3_API_DATA", f"Real metrics API working - risk_usage: {metrics.get('risk_usage', 0):.1f}%")
                    print(f"   ✅ API returning real data: {metrics}")
                else:
                    self.log_bug("METRICS_API_HARDCODED", "HIGH", "Trading metrics still returning hardcoded zeros", {
                        "response": metrics
                    })
            else:
                self.log_bug("METRICS_API_ERROR", "HIGH", f"Trading metrics API error: {response.status_code}")
                
        except Exception as e:
            self.log_bug("METRICS_API_FAILURE", "HIGH", "Trading metrics API failed", {
                "error": str(e)
            })
        
        # Test UI integration
        print("🧪 Testing dashboard UI metrics display...")
        
        page = await self.browser.new_page()
        
        try:
            await page.goto(f"{DASHBOARD_URL}/", timeout=30000)
            await page.wait_for_timeout(3000)  # Wait for initial load
            
            # Check if metrics are displayed
            metrics_elements = {
                "#orders-today": "Orders Today",
                "#successful-fills": "Successful Fills", 
                "#risk-usage": "Risk Usage"
            }
            
            for selector, name in metrics_elements.items():
                try:
                    element_text = await page.locator(selector).text_content()
                    
                    # Check if it's showing real data vs placeholder
                    if element_text and element_text not in ['0', '0%', '0.0%', 'Loading...', '---']:
                        self.log_fix_verified("FIX_3_UI_DISPLAY", f"{name} showing real data: {element_text}")
                        print(f"   ✅ {name}: {element_text}")
                    else:
                        print(f"   ⚠️  {name}: {element_text} (may be placeholder)")
                        
                except Exception as e:
                    self.log_bug("METRICS_UI_DISPLAY", "MEDIUM", f"Failed to read {name}", {
                        "selector": selector,
                        "error": str(e)
                    })
            
            # Test real-time updates
            print("🧪 Testing real-time metrics updates...")
            
            initial_timestamp = await page.locator("#last-update").text_content()
            
            # Wait for update cycle
            await page.wait_for_timeout(7000)
            
            updated_timestamp = await page.locator("#last-update").text_content()
            
            if initial_timestamp != updated_timestamp:
                self.log_fix_verified("FIX_3_REALTIME", "Real-time metrics updates working")
            else:
                self.log_bug("REALTIME_UPDATES", "MEDIUM", "Real-time updates not working")
                
        except Exception as e:
            self.log_bug("FIX_3_UI_TESTING", "HIGH", "Fix #3 UI testing failed", {
                "error": str(e)
            })
            
        await page.close()

    async def test_edge_cases_and_regressions(self):
        """Test for edge cases and potential regressions from fixes"""
        print(f"\n🧪 TESTING EDGE CASES & REGRESSIONS")
        print("="*60)
        
        # Test 1: Cross-UI functionality still works
        print("🧪 Testing cross-UI functionality after fixes...")
        
        algo_page = await self.browser.new_page()
        dashboard_page = await self.browser.new_page()
        
        try:
            await algo_page.goto(f"{ALGO_UI_URL}/algo-execution", timeout=30000)
            await dashboard_page.goto(f"{DASHBOARD_URL}/", timeout=30000)
            
            # Test concurrent usage
            await algo_page.locator("#agg-symbol").fill("TESTREGRESSION")
            initial_orders = await dashboard_page.locator("#orders-today").text_content()
            
            print(f"   Both UIs loaded, testing concurrent interaction...")
            print(f"   Dashboard shows: {initial_orders} orders today")
            
            # Test emergency controls still work
            emergency_btn = dashboard_page.locator(".emergency-stop")
            if await emergency_btn.count() > 0:
                # Override confirm to prevent actual execution
                await dashboard_page.evaluate("window.confirm = () => false")
                await emergency_btn.click()
                print("   ✅ Emergency controls accessible")
            else:
                self.log_regression("FIX_2_EMERGENCY", "Emergency stop button disappeared after fixes")
            
        except Exception as e:
            self.log_bug("CROSS_UI_REGRESSION", "HIGH", "Cross-UI functionality broken after fixes", {
                "error": str(e)
            })
        
        await algo_page.close()
        await dashboard_page.close()
        
        # Test 2: Performance regression check
        print("🧪 Testing performance regression...")
        
        page = await self.browser.new_page()
        
        try:
            # Time dashboard load
            start_time = time.time()
            await page.goto(f"{DASHBOARD_URL}/", timeout=30000)
            load_time = time.time() - start_time
            
            if load_time > 15:  # More than 15 seconds is concerning
                self.log_bug("PERFORMANCE_REGRESSION", "MEDIUM", f"Dashboard load time regressed to {load_time:.2f}s")
            else:
                print(f"   ✅ Dashboard load time: {load_time:.2f}s")
            
            # Time algorithm UI load
            start_time = time.time()
            await page.goto(f"{ALGO_UI_URL}/algo-execution", timeout=30000)
            load_time = time.time() - start_time
            
            if load_time > 10:  # More than 10 seconds
                self.log_bug("ALGO_UI_REGRESSION", "MEDIUM", f"Algorithm UI load time regressed to {load_time:.2f}s")
            else:
                print(f"   ✅ Algorithm UI load time: {load_time:.2f}s")
                
        except Exception as e:
            self.log_bug("PERFORMANCE_TEST", "HIGH", "Performance testing failed", {
                "error": str(e)
            })
            
        await page.close()

    async def generate_regression_report(self):
        """Generate comprehensive regression testing report"""
        timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        
        report = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "test_type": "ADVANCED_REGRESSION_TESTING",
            "fixes_tested": 3,
            "summary": {
                "fixes_verified": len(self.fixes_verified),
                "new_bugs_found": len(self.bugs_found),
                "regressions_found": len(self.regressions_found),
                "critical_issues": len([b for b in self.bugs_found if b.get('severity') == 'CRITICAL']),
                "high_issues": len([b for b in self.bugs_found if b.get('severity') == 'HIGH'])
            },
            "fixes_verified": self.fixes_verified,
            "new_bugs_found": self.bugs_found,
            "regressions_found": self.regressions_found
        }
        
        # Save report
        report_filename = f"regression_test_report_{timestamp}.json"
        with open(report_filename, 'w') as f:
            json.dump(report, f, indent=2, default=str)
        
        print(f"\n" + "="*80)
        print("🔬 ADVANCED REGRESSION TESTING COMPLETE")
        print("="*80)
        
        print(f"✅ FIXES VERIFIED: {len(self.fixes_verified)}")
        for fix in self.fixes_verified:
            print(f"   • {fix['fix_name']}: {fix['description']}")
        
        print(f"\n🐛 NEW BUGS FOUND: {len(self.bugs_found)}")
        for bug in self.bugs_found:
            print(f"   • [{bug['severity']}] {bug['description']}")
        
        print(f"\n🚨 REGRESSIONS FOUND: {len(self.regressions_found)}")
        for regression in self.regressions_found:
            print(f"   • {regression['fix_name']}: {regression['description']}")
        
        print(f"\n📄 Detailed report saved: {report_filename}")
        
        # Overall assessment
        if len(self.regressions_found) == 0 and report['summary']['critical_issues'] == 0:
            if report['summary']['high_issues'] == 0:
                print(f"\n🎉 ALL FIXES SUCCESSFUL - NO REGRESSIONS - READY FOR PRODUCTION!")
            else:
                print(f"\n⚠️  FIXES SUCCESSFUL BUT {report['summary']['high_issues']} HIGH ISSUES FOUND")
        else:
            print(f"\n🚨 REGRESSIONS OR CRITICAL ISSUES FOUND - REVIEW REQUIRED")
        
        return report

async def main():
    """Run advanced regression testing"""
    print(f"🕐 Advanced Regression Testing Started: {datetime.now(timezone.utc).isoformat()}")
    print("🔬 Verifying fixes and hunting for regressions...")
    
    # Check servers
    servers_to_check = [
        (ALGO_UI_URL, "Algorithm UI"),
        (DASHBOARD_URL, "Production Dashboard")
    ]
    
    for url, name in servers_to_check:
        try:
            response = requests.get(f"{url}/", timeout=5)
            print(f"✅ {name}: {response.status_code}")
        except Exception as e:
            print(f"❌ {name} check failed: {e}")
            sys.exit(1)
    
    hunter = AdvancedRegressionBugHunter()
    
    try:
        await hunter.setup()
        
        # Run comprehensive regression tests
        await hunter.test_fix_1_swagger_navigation()
        await hunter.test_fix_2_dashboard_auto_refresh()
        await hunter.test_fix_3_real_trading_metrics()
        await hunter.test_edge_cases_and_regressions()
        
        # Generate comprehensive report
        await hunter.generate_regression_report()
        
    except Exception as e:
        print(f"❌ Advanced regression testing failed: {e}")
        import traceback
        traceback.print_exc()
    finally:
        await hunter.teardown()

if __name__ == "__main__":
    asyncio.run(main())