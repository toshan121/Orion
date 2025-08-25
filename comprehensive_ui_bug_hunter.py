#!/usr/bin/env python3
"""
🔍 COMPREHENSIVE UI BUG HUNTER - Headless Playwright Python
Find bugs in the trading webapp UI with aggressive testing
"""

import asyncio
import json
import time
from datetime import datetime, timezone
from playwright.async_api import async_playwright, Browser, Page
import requests
import sys

BASE_URL = "http://localhost:8080"
API_URL = "http://localhost:8000"

class UIBugHunter:
    def __init__(self):
        self.browser: Browser = None
        self.bugs_found = []
        self.test_results = {}
        
    async def setup(self):
        """Initialize headless browser"""
        print("🚀 Initializing headless Playwright browser...")
        self.playwright = await async_playwright().start()
        self.browser = await self.playwright.chromium.launch(
            headless=True,  # Headless mode as requested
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
            
    def log_bug(self, category: str, severity: str, description: str, details: dict = None):
        """Log a discovered bug"""
        bug = {
            'timestamp': datetime.now(timezone.utc).isoformat(),
            'category': category,
            'severity': severity,
            'description': description,
            'details': details or {}
        }
        self.bugs_found.append(bug)
        print(f"🐛 BUG FOUND [{severity}]: {description}")
        if details:
            print(f"   Details: {details}")

    async def test_page_load_performance(self):
        """Test all pages load without errors and measure performance"""
        print(f"\n🔍{'='*60}")
        print("🔍 TESTING PAGE LOAD PERFORMANCE & ERRORS")
        print("="*60)
        
        pages_to_test = [
            ("/", "Dashboard"),
            ("/algo-execution", "Algorithm Execution"),
            ("/monitoring", "System Monitoring"),
            ("/docs", "Documentation"),
            ("/portfolio", "Portfolio Management"),
            ("/alerts", "Alert Management")
        ]
        
        page = await self.browser.new_page()
        
        for path, name in pages_to_test:
            print(f"\n🧪 Testing {name}: {BASE_URL}{path}")
            
            try:
                # Monitor console errors
                console_errors = []
                page.on('console', lambda msg: console_errors.append(msg.text) if msg.type == 'error' else None)
                
                # Monitor network failures
                network_failures = []
                page.on('response', lambda response: network_failures.append(f"{response.status}: {response.url}") if response.status >= 400 else None)
                
                start_time = time.time()
                response = await page.goto(f"{BASE_URL}{path}", timeout=30000)
                load_time = time.time() - start_time
                
                if response.status != 200:
                    self.log_bug("PAGE_LOAD", "CRITICAL", f"{name} returns HTTP {response.status}", {
                        "url": f"{BASE_URL}{path}",
                        "status_code": response.status
                    })
                
                # Check for JavaScript errors
                if console_errors:
                    self.log_bug("JAVASCRIPT", "HIGH", f"{name} has console errors", {
                        "errors": console_errors[:5],  # First 5 errors
                        "total_errors": len(console_errors)
                    })
                
                # Check for failed network requests
                if network_failures:
                    self.log_bug("NETWORK", "MEDIUM", f"{name} has failed network requests", {
                        "failures": network_failures[:5],
                        "total_failures": len(network_failures)
                    })
                
                # Performance check
                if load_time > 10:  # More than 10 seconds
                    self.log_bug("PERFORMANCE", "MEDIUM", f"{name} loads slowly", {
                        "load_time_seconds": load_time
                    })
                
                print(f"   ✅ {name}: Loaded in {load_time:.2f}s")
                
                # Wait for dynamic content
                await page.wait_for_timeout(2000)
                
            except Exception as e:
                self.log_bug("PAGE_LOAD", "CRITICAL", f"{name} failed to load", {
                    "error": str(e),
                    "error_type": type(e).__name__
                })
                
        await page.close()

    async def test_algorithm_execution_ui(self):
        """Test the algorithm execution interface thoroughly"""
        print(f"\n📊{'='*60}")
        print("📊 TESTING ALGORITHM EXECUTION UI")
        print("="*60)
        
        page = await self.browser.new_page()
        
        try:
            await page.goto(f"{BASE_URL}/algo-execution", timeout=30000)
            
            # Test form elements exist
            symbol_input = page.locator("#symbol")
            side_select = page.locator("#side") 
            urgency_select = page.locator("#urgency")
            execute_button = page.locator("button:has-text('Execute Algorithm')")
            
            if not await symbol_input.count():
                self.log_bug("UI_MISSING", "CRITICAL", "Symbol input field missing")
            
            if not await side_select.count():
                self.log_bug("UI_MISSING", "CRITICAL", "Side select field missing")
                
            if not await urgency_select.count():
                self.log_bug("UI_MISSING", "CRITICAL", "Urgency select field missing")
                
            if not await execute_button.count():
                self.log_bug("UI_MISSING", "CRITICAL", "Execute button missing")
            
            # Test form submission with valid data
            print("🧪 Testing algorithm execution with valid data...")
            
            await symbol_input.fill("DOGEUSD")
            await side_select.select_option("BUY")
            await urgency_select.select_option("normal")
            
            # Monitor network requests
            response_promise = page.wait_for_response(f"{API_URL}/api/signal")
            await execute_button.click()
            
            try:
                response = await response_promise
                response_text = await response.text()
                print(f"   API Response: {response.status}")
                
                if response.status != 200:
                    try:
                        error_data = json.loads(response_text)
                        print(f"   Error Details: {error_data}")
                    except:
                        print(f"   Raw Response: {response_text[:200]}")
                        
            except Exception as e:
                self.log_bug("API_INTEGRATION", "HIGH", "Algorithm execution API call failed", {
                    "error": str(e)
                })
            
            # Test invalid inputs
            print("🧪 Testing with invalid inputs...")
            
            # Empty symbol
            await symbol_input.fill("")
            await execute_button.click()
            await page.wait_for_timeout(1000)
            
            # Check if validation message appears
            validation_msgs = page.locator(".error, .invalid, .warning")
            if not await validation_msgs.count():
                self.log_bug("VALIDATION", "MEDIUM", "No validation error shown for empty symbol")
            
        except Exception as e:
            self.log_bug("UI_TESTING", "HIGH", "Algorithm execution UI test failed", {
                "error": str(e)
            })
            
        await page.close()

    async def test_real_time_updates(self):
        """Test real-time updates and websockets"""
        print(f"\n⚡{'='*60}")
        print("⚡ TESTING REAL-TIME UPDATES & WEBSOCKETS")
        print("="*60)
        
        page = await self.browser.new_page()
        
        try:
            await page.goto(f"{BASE_URL}/", timeout=30000)
            
            # Monitor websocket connections
            ws_connections = []
            page.on('websocket', lambda ws: ws_connections.append(ws.url))
            
            # Wait for page to establish connections
            await page.wait_for_timeout(5000)
            
            if not ws_connections:
                self.log_bug("WEBSOCKET", "HIGH", "No WebSocket connections established")
            else:
                print(f"   ✅ WebSocket connections: {len(ws_connections)}")
                
            # Look for real-time data elements
            real_time_elements = [
                ".price-update",
                ".status-update", 
                ".live-data",
                "[data-realtime]",
                ".ws-connected"
            ]
            
            for selector in real_time_elements:
                elements = page.locator(selector)
                if await elements.count() > 0:
                    print(f"   ✅ Found real-time elements: {selector}")
                    break
            else:
                self.log_bug("REALTIME", "MEDIUM", "No real-time update elements found")
            
            # Test manual refresh to see if data updates
            initial_content = await page.content()
            await page.reload()
            await page.wait_for_timeout(3000)
            updated_content = await page.content()
            
            if initial_content == updated_content:
                print("   ⚠️  Page content identical after reload - may indicate stale data")
                
        except Exception as e:
            self.log_bug("REALTIME_TESTING", "HIGH", "Real-time update testing failed", {
                "error": str(e)
            })
            
        await page.close()

    async def test_responsive_design(self):
        """Test UI responsiveness on different screen sizes"""
        print(f"\n📱{'='*60}")
        print("📱 TESTING RESPONSIVE DESIGN")
        print("="*60)
        
        viewports = [
            (1920, 1080, "Desktop"),
            (1366, 768, "Laptop"), 
            (768, 1024, "Tablet"),
            (375, 667, "Mobile")
        ]
        
        for width, height, device_type in viewports:
            print(f"\n🧪 Testing {device_type}: {width}x{height}")
            
            page = await self.browser.new_page()
            await page.set_viewport_size({"width": width, "height": height})
            
            try:
                await page.goto(f"{BASE_URL}/", timeout=30000)
                
                # Check for horizontal scroll (usually indicates responsiveness issues)
                scroll_width = await page.evaluate("document.body.scrollWidth")
                if scroll_width > width + 20:  # Allow small margin
                    self.log_bug("RESPONSIVE", "MEDIUM", f"Horizontal scroll on {device_type}", {
                        "viewport": f"{width}x{height}",
                        "scroll_width": scroll_width
                    })
                
                # Check if critical elements are visible
                critical_selectors = [
                    "button", "input", "select", ".main-nav", ".content"
                ]
                
                for selector in critical_selectors:
                    elements = page.locator(selector)
                    if await elements.count() > 0:
                        # Check if first element is in viewport
                        first_element = elements.first
                        is_visible = await first_element.is_visible()
                        if not is_visible:
                            self.log_bug("RESPONSIVE", "HIGH", f"{selector} not visible on {device_type}", {
                                "viewport": f"{width}x{height}",
                                "selector": selector
                            })
                
            except Exception as e:
                self.log_bug("RESPONSIVE_TESTING", "MEDIUM", f"Responsive test failed for {device_type}", {
                    "error": str(e),
                    "viewport": f"{width}x{height}"
                })
                
            await page.close()

    async def test_data_accuracy(self):
        """Test that UI displays accurate data from API"""
        print(f"\n📊{'='*60}")
        print("📊 TESTING DATA ACCURACY")
        print("="*60)
        
        page = await self.browser.new_page()
        
        try:
            # Get data directly from API
            print("🧪 Fetching API data directly...")
            try:
                health_response = requests.get(f"{API_URL}/api/health", timeout=10)
                api_health_data = health_response.json() if health_response.status_code == 200 else {}
            except Exception as e:
                api_health_data = {}
                self.log_bug("API_ACCESS", "HIGH", "Cannot fetch API health data", {
                    "error": str(e)
                })
            
            # Load UI and compare
            await page.goto(f"{BASE_URL}/monitoring", timeout=30000)
            await page.wait_for_timeout(3000)  # Wait for data to load
            
            # Check if health status matches
            if api_health_data.get('status'):
                ui_status_element = page.locator("[data-status], .status, .health-status")
                if await ui_status_element.count() > 0:
                    ui_status_text = await ui_status_element.first.text_content()
                    api_status = api_health_data['status']
                    
                    if api_status.lower() not in ui_status_text.lower():
                        self.log_bug("DATA_ACCURACY", "HIGH", "UI health status doesn't match API", {
                            "api_status": api_status,
                            "ui_status": ui_status_text
                        })
                else:
                    self.log_bug("DATA_DISPLAY", "MEDIUM", "No health status displayed in UI")
            
            # Test portfolio data if available
            try:
                portfolio_response = requests.get(f"{API_URL}/api/portfolio", timeout=10)
                if portfolio_response.status_code == 200:
                    portfolio_data = portfolio_response.json()
                    print(f"   API Portfolio: {len(portfolio_data.get('positions', []))} positions")
                    
                    # Check if UI shows portfolio data
                    portfolio_elements = page.locator(".position, .portfolio-item, [data-position]")
                    ui_positions_count = await portfolio_elements.count()
                    print(f"   UI Portfolio: {ui_positions_count} position elements")
                    
            except Exception as e:
                print(f"   Portfolio data test skipped: {e}")
                
        except Exception as e:
            self.log_bug("DATA_ACCURACY_TESTING", "HIGH", "Data accuracy testing failed", {
                "error": str(e)
            })
            
        await page.close()

    async def test_error_handling(self):
        """Test how UI handles errors and edge cases"""
        print(f"\n🚨{'='*60}")
        print("🚨 TESTING ERROR HANDLING & EDGE CASES")
        print("="*60)
        
        page = await self.browser.new_page()
        
        try:
            await page.goto(f"{BASE_URL}/algo-execution", timeout=30000)
            
            # Test XSS protection
            print("🧪 Testing XSS protection...")
            symbol_input = page.locator("#symbol")
            if await symbol_input.count():
                xss_payload = "<script>alert('xss')</script>"
                await symbol_input.fill(xss_payload)
                
                # Check if script tag is sanitized
                input_value = await symbol_input.input_value()
                if "<script>" in input_value:
                    self.log_bug("SECURITY", "CRITICAL", "XSS vulnerability in symbol input", {
                        "payload": xss_payload,
                        "result": input_value
                    })
            
            # Test very long inputs
            print("🧪 Testing long input handling...")
            long_input = "A" * 10000
            await symbol_input.fill(long_input)
            
            # Check if page crashes or becomes unresponsive
            try:
                await page.wait_for_timeout(2000)
                await page.evaluate("window.scrollTo(0, 0)")  # Test if page is still responsive
            except Exception:
                self.log_bug("INPUT_HANDLING", "HIGH", "UI becomes unresponsive with long input")
            
            # Test rapid clicking
            print("🧪 Testing rapid button clicking...")
            execute_button = page.locator("button:has-text('Execute Algorithm')")
            if await execute_button.count():
                # Click rapidly
                for i in range(10):
                    await execute_button.click()
                    await page.wait_for_timeout(100)
                
                # Check if multiple requests were sent inappropriately
                # This would be visible in network logs
                
        except Exception as e:
            self.log_bug("ERROR_HANDLING_TESTING", "HIGH", "Error handling testing failed", {
                "error": str(e)
            })
            
        await page.close()

    async def test_navigation_flows(self):
        """Test navigation between different pages"""
        print(f"\n🧭{'='*60}")
        print("🧭 TESTING NAVIGATION FLOWS")
        print("="*60)
        
        page = await self.browser.new_page()
        
        try:
            await page.goto(f"{BASE_URL}/", timeout=30000)
            
            # Find navigation links
            nav_links = page.locator("a[href^='/'], nav a, .nav-link")
            nav_count = await nav_links.count()
            print(f"   Found {nav_count} navigation links")
            
            if nav_count == 0:
                self.log_bug("NAVIGATION", "HIGH", "No navigation links found")
                return
            
            # Test each navigation link
            for i in range(min(nav_count, 10)):  # Limit to first 10 links
                try:
                    link = nav_links.nth(i)
                    href = await link.get_attribute("href")
                    link_text = await link.text_content()
                    
                    if href and href.startswith('/'):
                        print(f"🧪 Testing navigation: {link_text} -> {href}")
                        
                        await link.click()
                        await page.wait_for_timeout(2000)
                        
                        current_url = page.url
                        if href not in current_url:
                            self.log_bug("NAVIGATION", "MEDIUM", f"Navigation failed for {link_text}", {
                                "expected_href": href,
                                "actual_url": current_url,
                                "link_text": link_text
                            })
                        
                except Exception as e:
                    self.log_bug("NAVIGATION", "LOW", f"Navigation test failed for link {i}", {
                        "error": str(e)
                    })
            
            # Test browser back/forward
            print("🧪 Testing browser history navigation...")
            await page.go_back()
            await page.wait_for_timeout(1000)
            await page.go_forward()
            await page.wait_for_timeout(1000)
            
        except Exception as e:
            self.log_bug("NAVIGATION_TESTING", "HIGH", "Navigation flow testing failed", {
                "error": str(e)
            })
            
        await page.close()

    async def generate_bug_report(self):
        """Generate comprehensive bug report"""
        timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        
        report = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "summary": {
                "total_bugs": len(self.bugs_found),
                "critical_bugs": len([b for b in self.bugs_found if b['severity'] == 'CRITICAL']),
                "high_bugs": len([b for b in self.bugs_found if b['severity'] == 'HIGH']),
                "medium_bugs": len([b for b in self.bugs_found if b['severity'] == 'MEDIUM']),
                "low_bugs": len([b for b in self.bugs_found if b['severity'] == 'LOW'])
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
        report_filename = f"ui_bug_report_{timestamp}.json"
        with open(report_filename, 'w') as f:
            json.dump(report, f, indent=2, default=str)
        
        print(f"\n" + "="*80)
        print("📋 UI BUG HUNTING COMPLETE")
        print("="*80)
        print(f"🐛 TOTAL BUGS FOUND: {len(self.bugs_found)}")
        print(f"   🚨 Critical: {report['summary']['critical_bugs']}")
        print(f"   🔴 High: {report['summary']['high_bugs']}")  
        print(f"   🟡 Medium: {report['summary']['medium_bugs']}")
        print(f"   🟢 Low: {report['summary']['low_bugs']}")
        print(f"\n📄 Detailed report saved: {report_filename}")
        
        if report['summary']['critical_bugs'] > 0:
            print(f"\n🚨 CRITICAL ISSUES FOUND - UI NOT PRODUCTION READY")
        elif report['summary']['high_bugs'] > 0:
            print(f"\n⚠️  HIGH PRIORITY ISSUES FOUND - REQUIRES FIXES")
        else:
            print(f"\n✅ No critical issues - UI appears stable")
        
        return report

async def main():
    """Run comprehensive UI bug hunting"""
    print(f"🕐 UI Bug Hunting Started: {datetime.now(timezone.utc).isoformat()}")
    
    # Check if servers are running
    try:
        ui_response = requests.get(f"{BASE_URL}/", timeout=5)
        api_response = requests.get(f"{API_URL}/api/health", timeout=5)
        print(f"✅ UI Server: {ui_response.status_code}")
        print(f"✅ API Server: {api_response.status_code}")
    except Exception as e:
        print(f"❌ Server connectivity check failed: {e}")
        sys.exit(1)
    
    hunter = UIBugHunter()
    
    try:
        await hunter.setup()
        
        # Run all tests
        await hunter.test_page_load_performance()
        await hunter.test_algorithm_execution_ui()
        await hunter.test_real_time_updates()
        await hunter.test_responsive_design()
        await hunter.test_data_accuracy()
        await hunter.test_error_handling()
        await hunter.test_navigation_flows()
        
        # Generate final report
        await hunter.generate_bug_report()
        
    except Exception as e:
        print(f"❌ Bug hunting failed: {e}")
        import traceback
        traceback.print_exc()
    finally:
        await hunter.teardown()

if __name__ == "__main__":
    asyncio.run(main())