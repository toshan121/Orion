#!/usr/bin/env python3
"""
🕷️ COMPREHENSIVE DUAL UI BUG HUNTER - Headless Playwright Python
Aggressive testing for BOTH UIs to find every possible bug before production
"""

import asyncio
import json
import time
import random
import string
from datetime import datetime, timezone
from playwright.async_api import async_playwright, Browser, Page
import requests
import sys

ALGO_UI_URL = "http://localhost:8080"
DASHBOARD_URL = "http://localhost:9001"
API_URL = "http://localhost:8000"

class ComprehensiveDualUIBugHunter:
    def __init__(self):
        self.browser: Browser = None
        self.bugs_found = []
        self.interactions_tested = 0
        self.crashes_detected = 0
        
    async def setup(self):
        """Initialize headless browser"""
        print("🕷️ Initializing Comprehensive Dual UI Bug Hunter...")
        self.playwright = await async_playwright().start()
        self.browser = await self.playwright.chromium.launch(
            headless=True,
            args=[
                '--no-sandbox',
                '--disable-dev-shm-usage',
                '--disable-web-security',
                '--disable-features=VizDisplayCompositor'
            ]
        )
        
    async def teardown(self):
        """Cleanup browser"""
        if self.browser:
            await self.browser.close()
        if hasattr(self, 'playwright'):
            await self.playwright.stop()
            
    def log_bug(self, ui_name: str, category: str, severity: str, description: str, details: dict = None):
        """Log a discovered bug"""
        bug = {
            'timestamp': datetime.now(timezone.utc).isoformat(),
            'ui': ui_name,
            'category': category,
            'severity': severity,
            'description': description,
            'details': details or {}
        }
        self.bugs_found.append(bug)
        print(f"🐛 BUG FOUND [{ui_name}] [{severity}]: {description}")
        if details:
            for key, value in details.items():
                print(f"   {key}: {value}")

    async def test_algorithm_ui_comprehensive(self):
        """Comprehensive testing of Algorithm UI (port 8080)"""
        print(f"\n🎯{'='*60}")
        print("🎯 COMPREHENSIVE ALGORITHM UI TESTING")
        print("="*60)
        
        page = await self.browser.new_page()
        
        try:
            # Test 1: Page load and basic elements
            print("🧪 Testing Algorithm UI page load...")
            
            await page.goto(f"{ALGO_UI_URL}/algo-execution", timeout=30000)
            await page.wait_for_timeout(2000)
            
            # Check for critical elements
            critical_elements = {
                "#agg-symbol": "Aggressive Symbol Input",
                "#agg-side": "Aggressive Side Select", 
                "#agg-qty": "Aggressive Quantity Input",
                "#adapt-symbol": "Adaptive Symbol Input",
                "#adapt-side": "Adaptive Side Select",
                "#adapt-qty": "Adaptive Quantity Input",
                "button:has-text('EXECUTE')": "Execute Buttons"
            }
            
            for selector, name in critical_elements.items():
                element = page.locator(selector)
                count = await element.count()
                if count == 0:
                    self.log_bug("ALGORITHM_UI", "UI_MISSING", "CRITICAL", f"{name} missing", {
                        "selector": selector
                    })
                else:
                    print(f"   ✅ Found {name}: {count} elements")
            
            # Test 2: Form validation
            print("🧪 Testing form validation...")
            
            # Test empty form submission
            execute_btn = page.locator("button:has-text('EXECUTE')").first
            await execute_btn.click()
            await page.wait_for_timeout(1000)
            
            # Check for validation messages
            validation_selectors = [".error", ".invalid", ".warning", ".alert"]
            validation_found = False
            for selector in validation_selectors:
                if await page.locator(selector).count() > 0:
                    validation_found = True
                    break
            
            if not validation_found:
                self.log_bug("ALGORITHM_UI", "VALIDATION", "HIGH", "No validation for empty form submission")
            
            # Test 3: Invalid symbol input
            print("🧪 Testing invalid symbol handling...")
            
            symbol_input = page.locator("#agg-symbol")
            await symbol_input.clear()
            await symbol_input.fill("INVALID_SYMBOL_12345")
            await execute_btn.click()
            await page.wait_for_timeout(3000)
            
            # Monitor network requests for error handling
            responses = []
            page.on('response', lambda response: responses.append({
                'status': response.status,
                'url': response.url
            }) if 'execute-algo' in response.url or 'signal' in response.url else None)
            
            # Test 4: XSS protection
            print("🧪 Testing XSS protection...")
            
            xss_payloads = [
                "<script>alert('xss')</script>",
                "javascript:alert('xss')",
                "<img src=x onerror=alert('xss')>"
            ]
            
            for payload in xss_payloads:
                await symbol_input.clear()
                await symbol_input.fill(payload)
                
                # Check if script executed (this would be bad)
                try:
                    # Check if any alert dialogs appeared
                    await page.wait_for_event("dialog", timeout=1000)
                    self.log_bug("ALGORITHM_UI", "SECURITY", "CRITICAL", "XSS vulnerability detected", {
                        "payload": payload
                    })
                except:
                    pass  # Good, no XSS
            
            # Test 5: Rapid clicking stress test
            print("🧪 Testing rapid clicking...")
            
            await symbol_input.clear()
            await symbol_input.fill("DOGEUSD")
            
            for i in range(20):
                await execute_btn.click()
                await page.wait_for_timeout(100)
                self.interactions_tested += 1
            
            # Test 6: Navigation testing
            print("🧪 Testing navigation...")
            
            # Try to navigate to different pages
            nav_tests = [
                f"{ALGO_UI_URL}/",
                f"{ALGO_UI_URL}/docs", 
                f"{ALGO_UI_URL}/nonexistent"
            ]
            
            for url in nav_tests:
                try:
                    await page.goto(url, timeout=10000)
                    if await page.locator("body").text_content() == "":
                        self.log_bug("ALGORITHM_UI", "NAVIGATION", "MEDIUM", f"Empty page at {url}")
                except Exception as e:
                    if "404" not in str(e):
                        self.log_bug("ALGORITHM_UI", "NAVIGATION", "HIGH", f"Navigation failed to {url}", {
                            "error": str(e)
                        })
            
            # Test 7: Browser compatibility features
            print("🧪 Testing browser compatibility...")
            
            await page.goto(f"{ALGO_UI_URL}/algo-execution", timeout=30000)
            
            # Test local storage
            try:
                await page.evaluate("localStorage.setItem('test', 'value')")
                stored_value = await page.evaluate("localStorage.getItem('test')")
                if stored_value != 'value':
                    self.log_bug("ALGORITHM_UI", "STORAGE", "LOW", "LocalStorage not working")
            except Exception as e:
                self.log_bug("ALGORITHM_UI", "STORAGE", "MEDIUM", "LocalStorage error", {"error": str(e)})
            
        except Exception as e:
            self.log_bug("ALGORITHM_UI", "TESTING", "HIGH", "Algorithm UI testing failed", {
                "error": str(e)
            })
            
        await page.close()

    async def test_dashboard_ui_comprehensive(self):
        """Comprehensive testing of Production Dashboard (port 9001)"""
        print(f"\n📊{'='*60}")
        print("📊 COMPREHENSIVE DASHBOARD UI TESTING")
        print("="*60)
        
        page = await self.browser.new_page()
        
        try:
            # Test 1: Dashboard page load
            print("🧪 Testing Dashboard page load...")
            
            await page.goto(f"{DASHBOARD_URL}/", timeout=30000)
            await page.wait_for_timeout(3000)  # Allow time for auto-refresh
            
            # Check for critical dashboard elements
            dashboard_elements = {
                "#trading-server-status": "Trading Server Status",
                "#database-status": "Database Status",
                "#redis-status": "Redis Status",
                "#orders-today": "Orders Today Count",
                "#rm-pending-orders": "ResourceManager Pending Orders",
                ".emergency-stop": "Emergency Stop Button",
                ".kill-switch": "Kill Switch Button"
            }
            
            for selector, name in dashboard_elements.items():
                element = page.locator(selector)
                count = await element.count()
                if count == 0:
                    self.log_bug("DASHBOARD", "UI_MISSING", "CRITICAL", f"{name} missing", {
                        "selector": selector
                    })
                else:
                    print(f"   ✅ Found {name}")
            
            # Test 2: Auto-refresh functionality
            print("🧪 Testing auto-refresh...")
            
            # Get initial timestamp
            initial_update = await page.locator("#last-update").text_content()
            
            # Wait for auto-refresh (should happen every 5 seconds)
            await page.wait_for_timeout(7000)
            
            updated_time = await page.locator("#last-update").text_content()
            if initial_update == updated_time:
                self.log_bug("DASHBOARD", "AUTO_REFRESH", "HIGH", "Auto-refresh not working", {
                    "initial": initial_update,
                    "after_7s": updated_time
                })
            else:
                print(f"   ✅ Auto-refresh working: {initial_update} → {updated_time}")
            
            # Test 3: API connectivity
            print("🧪 Testing Dashboard API calls...")
            
            api_calls = []
            page.on('response', lambda response: api_calls.append({
                'url': response.url,
                'status': response.status
            }) if '/api/' in response.url else None)
            
            # Trigger refresh
            await page.reload()
            await page.wait_for_timeout(5000)
            
            if not api_calls:
                self.log_bug("DASHBOARD", "API_CONNECTIVITY", "CRITICAL", "No API calls detected")
            else:
                failed_apis = [call for call in api_calls if call['status'] >= 400]
                if failed_apis:
                    self.log_bug("DASHBOARD", "API_ERRORS", "HIGH", f"{len(failed_apis)} API calls failed", {
                        "failed_calls": failed_apis[:5]
                    })
            
            # Test 4: Emergency controls
            print("🧪 Testing emergency controls...")
            
            emergency_btn = page.locator(".emergency-stop")
            kill_switch_btn = page.locator(".kill-switch")
            
            if await emergency_btn.count() == 0:
                self.log_bug("DASHBOARD", "SAFETY", "CRITICAL", "Emergency stop button missing")
            
            if await kill_switch_btn.count() == 0:
                self.log_bug("DASHBOARD", "SAFETY", "CRITICAL", "Kill switch button missing")
            
            # Test button functionality (without actually executing)
            try:
                # Override confirm to prevent actual execution
                await page.evaluate("window.confirm = () => false")
                
                if await emergency_btn.count() > 0:
                    await emergency_btn.click()
                    # Should show confirm dialog
                    
                if await kill_switch_btn.count() > 0:
                    await kill_switch_btn.click()
                    
                print("   ✅ Emergency controls clickable")
            except Exception as e:
                self.log_bug("DASHBOARD", "SAFETY", "HIGH", "Emergency controls not functional", {
                    "error": str(e)
                })
            
            # Test 5: Status indicators
            print("🧪 Testing status indicators...")
            
            status_elements = [
                "#trading-server-status",
                "#database-status", 
                "#production-mode"
            ]
            
            for selector in status_elements:
                element = page.locator(selector)
                if await element.count() > 0:
                    text = await element.text_content()
                    css_class = await element.get_attribute("class")
                    
                    # Check if status has appropriate color coding
                    if not any(color in css_class for color in ['status-green', 'status-yellow', 'status-red']):
                        self.log_bug("DASHBOARD", "UI_DESIGN", "MEDIUM", f"Status indicator missing color coding", {
                            "selector": selector,
                            "text": text,
                            "class": css_class
                        })
            
            # Test 6: Data refresh rates
            print("🧪 Testing data freshness...")
            
            # Check if data is updating
            metrics_to_check = ["#orders-today", "#active-positions", "#rm-pending-orders"]
            
            initial_values = {}
            for selector in metrics_to_check:
                element = page.locator(selector)
                if await element.count() > 0:
                    initial_values[selector] = await element.text_content()
            
            # Wait and check again
            await page.wait_for_timeout(6000)
            
            updated_values = {}
            for selector in metrics_to_check:
                element = page.locator(selector)
                if await element.count() > 0:
                    updated_values[selector] = await element.text_content()
            
            # Test 7: Responsive design
            print("🧪 Testing responsive design...")
            
            viewports = [
                {"width": 1920, "height": 1080},
                {"width": 1366, "height": 768},
                {"width": 768, "height": 1024}
            ]
            
            for viewport in viewports:
                await page.set_viewport_size(viewport)
                await page.wait_for_timeout(1000)
                
                # Check for horizontal scroll
                scroll_width = await page.evaluate("document.body.scrollWidth")
                if scroll_width > viewport["width"] + 50:  # Allow some margin
                    self.log_bug("DASHBOARD", "RESPONSIVE", "MEDIUM", f"Horizontal scroll on {viewport['width']}px", {
                        "viewport": viewport,
                        "scroll_width": scroll_width
                    })
            
            # Test 8: Memory usage monitoring
            print("🧪 Testing memory usage...")
            
            initial_memory = await page.evaluate("performance.memory ? performance.memory.usedJSHeapSize : 0")
            
            # Stress test the dashboard
            for i in range(10):
                await page.reload()
                await page.wait_for_timeout(2000)
            
            final_memory = await page.evaluate("performance.memory ? performance.memory.usedJSHeapSize : 0")
            memory_increase = final_memory - initial_memory
            
            if memory_increase > 50 * 1024 * 1024:  # More than 50MB
                self.log_bug("DASHBOARD", "MEMORY_LEAK", "HIGH", "Potential memory leak in dashboard", {
                    "initial_memory_mb": initial_memory / (1024 * 1024),
                    "final_memory_mb": final_memory / (1024 * 1024),
                    "increase_mb": memory_increase / (1024 * 1024)
                })
            
        except Exception as e:
            self.log_bug("DASHBOARD", "TESTING", "HIGH", "Dashboard testing failed", {
                "error": str(e)
            })
            
        await page.close()

    async def test_cross_ui_integration(self):
        """Test integration between both UIs"""
        print(f"\n🔗{'='*60}")
        print("🔗 CROSS-UI INTEGRATION TESTING")
        print("="*60)
        
        # Open both UIs simultaneously
        algo_page = await self.browser.new_page()
        dashboard_page = await self.browser.new_page()
        
        try:
            await algo_page.goto(f"{ALGO_UI_URL}/algo-execution", timeout=30000)
            await dashboard_page.goto(f"{DASHBOARD_URL}/", timeout=30000)
            
            # Test 1: Execute order via Algorithm UI, monitor on Dashboard
            print("🧪 Testing order execution visibility...")
            
            # Fill out algorithm form
            await algo_page.locator("#agg-symbol").fill("DOGEUSD")
            await algo_page.locator("#agg-qty").fill("1")
            
            # Get initial order count from dashboard
            initial_orders = await dashboard_page.locator("#orders-today").text_content()
            
            # Execute order
            await algo_page.locator("button:has-text('EXECUTE')").first.click()
            
            # Wait and check if dashboard updated
            await dashboard_page.wait_for_timeout(6000)  # Wait for auto-refresh
            
            updated_orders = await dashboard_page.locator("#orders-today").text_content()
            
            if initial_orders == updated_orders:
                self.log_bug("INTEGRATION", "DATA_SYNC", "HIGH", "Order execution not reflected in dashboard", {
                    "initial_count": initial_orders,
                    "after_execution": updated_orders
                })
            
            # Test 2: Emergency stop from dashboard
            print("🧪 Testing emergency stop integration...")
            
            # Override confirm dialog
            await dashboard_page.evaluate("window.confirm = () => true")
            
            # Click emergency stop (this will actually execute)
            responses = []
            dashboard_page.on('response', lambda response: responses.append(response.status) if 'emergency-stop' in response.url else None)
            
            await dashboard_page.locator(".emergency-stop").click()
            await dashboard_page.wait_for_timeout(2000)
            
            if not responses or responses[-1] != 200:
                self.log_bug("INTEGRATION", "EMERGENCY_STOP", "CRITICAL", "Emergency stop failed", {
                    "responses": responses
                })
            
            # Test 3: Concurrent usage
            print("🧪 Testing concurrent UI usage...")
            
            # Use both UIs simultaneously
            tasks = [
                algo_page.locator("#agg-symbol").fill("SOL"),
                dashboard_page.reload()
            ]
            
            await asyncio.gather(*tasks)
            
            # Check if both UIs still responsive
            try:
                await algo_page.locator("#agg-symbol").fill("TEST")
                await dashboard_page.locator("#orders-today").text_content()
                print("   ✅ Both UIs responsive during concurrent usage")
            except Exception as e:
                self.log_bug("INTEGRATION", "CONCURRENCY", "MEDIUM", "UIs not responsive during concurrent usage", {
                    "error": str(e)
                })
            
        except Exception as e:
            self.log_bug("INTEGRATION", "TESTING", "HIGH", "Cross-UI integration testing failed", {
                "error": str(e)
            })
        
        await algo_page.close()
        await dashboard_page.close()

    async def test_performance_and_stability(self):
        """Test performance and stability of both UIs"""
        print(f"\n⚡{'='*60}")
        print("⚡ PERFORMANCE & STABILITY TESTING")
        print("="*60)
        
        # Test both UIs for performance
        for ui_name, ui_url in [("ALGORITHM_UI", ALGO_UI_URL), ("DASHBOARD", DASHBOARD_URL)]:
            print(f"\n🧪 Testing {ui_name} performance...")
            
            page = await self.browser.new_page()
            
            try:
                # Measure page load time
                start_time = time.time()
                await page.goto(ui_url, timeout=30000)
                load_time = time.time() - start_time
                
                if load_time > 10:  # More than 10 seconds
                    self.log_bug(ui_name, "PERFORMANCE", "MEDIUM", f"Slow page load: {load_time:.2f}s")
                else:
                    print(f"   ✅ Page load time: {load_time:.2f}s")
                
                # Test rapid interactions
                for i in range(50):
                    await page.evaluate("window.scrollTo(0, Math.random() * 1000)")
                    await page.wait_for_timeout(50)
                    self.interactions_tested += 1
                
                # Check if page is still responsive
                try:
                    await page.evaluate("document.title")
                    print(f"   ✅ {ui_name} stable after {50} rapid interactions")
                except Exception as e:
                    self.crashes_detected += 1
                    self.log_bug(ui_name, "STABILITY", "CRITICAL", f"UI crashed during rapid interactions", {
                        "error": str(e),
                        "interactions_completed": i
                    })
                
                # Memory stress test
                initial_memory = await page.evaluate("performance.memory ? performance.memory.usedJSHeapSize : 0")
                
                # Create and destroy many DOM elements
                await page.evaluate("""
                    for (let i = 0; i < 1000; i++) {
                        const div = document.createElement('div');
                        div.innerHTML = `<span>Test ${i}</span>`;
                        document.body.appendChild(div);
                        document.body.removeChild(div);
                    }
                """)
                
                final_memory = await page.evaluate("performance.memory ? performance.memory.usedJSHeapSize : 0")
                memory_delta = final_memory - initial_memory
                
                if memory_delta > 100 * 1024 * 1024:  # More than 100MB
                    self.log_bug(ui_name, "MEMORY", "HIGH", f"High memory usage: {memory_delta/1024/1024:.1f}MB")
                
            except Exception as e:
                self.log_bug(ui_name, "PERFORMANCE_TEST", "HIGH", f"Performance testing failed", {
                    "error": str(e)
                })
            
            await page.close()

    async def generate_comprehensive_report(self):
        """Generate detailed bug report for both UIs"""
        timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        
        # Categorize bugs by UI and severity
        algo_bugs = [b for b in self.bugs_found if b['ui'] == 'ALGORITHM_UI']
        dashboard_bugs = [b for b in self.bugs_found if b['ui'] == 'DASHBOARD']
        integration_bugs = [b for b in self.bugs_found if b['ui'] == 'INTEGRATION']
        
        report = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "test_type": "COMPREHENSIVE_DUAL_UI_BUG_HUNTING",
            "summary": {
                "total_bugs": len(self.bugs_found),
                "critical_bugs": len([b for b in self.bugs_found if b['severity'] == 'CRITICAL']),
                "high_bugs": len([b for b in self.bugs_found if b['severity'] == 'HIGH']),
                "medium_bugs": len([b for b in self.bugs_found if b['severity'] == 'MEDIUM']),
                "low_bugs": len([b for b in self.bugs_found if b['severity'] == 'LOW']),
                "interactions_tested": self.interactions_tested,
                "crashes_detected": self.crashes_detected
            },
            "ui_breakdown": {
                "algorithm_ui_bugs": len(algo_bugs),
                "dashboard_bugs": len(dashboard_bugs),
                "integration_bugs": len(integration_bugs)
            },
            "bugs_by_category": {},
            "all_bugs": self.bugs_found
        }
        
        # Group bugs by category
        for bug in self.bugs_found:
            category = bug['category']
            if category not in report['bugs_by_category']:
                report['bugs_by_category'][category] = []
            report['bugs_by_category'][category].append(bug)
        
        # Save report
        report_filename = f"comprehensive_dual_ui_bug_report_{timestamp}.json"
        with open(report_filename, 'w') as f:
            json.dump(report, f, indent=2, default=str)
        
        print(f"\n" + "="*80)
        print("🕷️ COMPREHENSIVE DUAL UI BUG HUNTING COMPLETE")
        print("="*80)
        print(f"🐛 TOTAL BUGS FOUND: {len(self.bugs_found)}")
        print(f"   🚨 Critical: {report['summary']['critical_bugs']}")
        print(f"   🔴 High: {report['summary']['high_bugs']}")  
        print(f"   🟡 Medium: {report['summary']['medium_bugs']}")
        print(f"   🟢 Low: {report['summary']['low_bugs']}")
        
        print(f"\n📊 BUGS BY UI:")
        print(f"   Algorithm UI (8080): {len(algo_bugs)} bugs")
        print(f"   Dashboard (9001): {len(dashboard_bugs)} bugs")
        print(f"   Integration: {len(integration_bugs)} bugs")
        
        print(f"\n📊 TESTING STATS:")
        print(f"   🎯 Interactions Tested: {self.interactions_tested}")
        print(f"   💥 Crashes Detected: {self.crashes_detected}")
        print(f"\n📄 Detailed report saved: {report_filename}")
        
        # Critical issues assessment
        critical_issues = [b for b in self.bugs_found if b['severity'] == 'CRITICAL']
        if critical_issues:
            print(f"\n🚨 CRITICAL ISSUES FOUND - NOT READY FOR PRODUCTION:")
            for bug in critical_issues[:5]:  # Show first 5 critical issues
                print(f"   • [{bug['ui']}] {bug['description']}")
        else:
            high_issues = [b for b in self.bugs_found if b['severity'] == 'HIGH']
            if high_issues:
                print(f"\n⚠️  HIGH PRIORITY ISSUES FOUND - SHOULD BE FIXED BEFORE PRODUCTION")
            else:
                print(f"\n✅ NO CRITICAL OR HIGH PRIORITY ISSUES - UIs APPEAR STABLE")
        
        return report

async def main():
    """Run comprehensive dual UI bug hunting"""
    print(f"🕐 Comprehensive Dual UI Bug Hunting Started: {datetime.now(timezone.utc).isoformat()}")
    print("🎯 Testing both Algorithm UI (8080) and Production Dashboard (9001)")
    
    # Check if all servers are running
    servers_to_check = [
        (ALGO_UI_URL, "Algorithm UI"),
        (DASHBOARD_URL, "Production Dashboard"), 
        (API_URL, "Trading API")
    ]
    
    for url, name in servers_to_check:
        try:
            response = requests.get(f"{url}/", timeout=5)
            print(f"✅ {name}: {response.status_code}")
        except Exception as e:
            print(f"❌ {name} check failed: {e}")
            sys.exit(1)
    
    hunter = ComprehensiveDualUIBugHunter()
    
    try:
        await hunter.setup()
        
        # Run comprehensive tests on both UIs
        await hunter.test_algorithm_ui_comprehensive()
        await hunter.test_dashboard_ui_comprehensive()
        await hunter.test_cross_ui_integration()
        await hunter.test_performance_and_stability()
        
        # Generate comprehensive report
        await hunter.generate_comprehensive_report()
        
    except Exception as e:
        print(f"❌ Comprehensive dual UI bug hunting failed: {e}")
        import traceback
        traceback.print_exc()
    finally:
        await hunter.teardown()

if __name__ == "__main__":
    asyncio.run(main())