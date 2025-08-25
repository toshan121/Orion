#!/usr/bin/env python3
"""
🕷️ ADVANCED INTERACTIVE UI BUG HUNTER - Headless Playwright Python
Aggressive, interactive testing to find real UI bugs and edge cases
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

BASE_URL = "http://localhost:8080"
API_URL = "http://localhost:8000"

class AdvancedUIBugHunter:
    def __init__(self):
        self.browser: Browser = None
        self.bugs_found = []
        self.interactions_tested = 0
        self.crashes_detected = 0
        
    async def setup(self):
        """Initialize headless browser"""
        print("🕷️ Initializing Advanced Interactive UI Bug Hunter...")
        self.playwright = await async_playwright().start()
        self.browser = await self.playwright.chromium.launch(
            headless=True,
            args=[
                '--no-sandbox',
                '--disable-dev-shm-usage',
                '--disable-web-security',
                '--disable-features=VizDisplayCompositor',
                '--js-flags=--expose-gc'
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
            for key, value in details.items():
                print(f"   {key}: {value}")

    def generate_edge_case_inputs(self):
        """Generate various edge case inputs for testing"""
        return [
            # Empty and whitespace
            "",
            " ",
            "   ",
            "\t",
            "\n",
            # XSS attempts
            "<script>alert('xss')</script>",
            "javascript:alert('xss')",
            "<img src=x onerror=alert('xss')>",
            "';DROP TABLE orders;--",
            # Unicode and special chars
            "🚀💰📊",
            "символ",
            "シンボル",
            # Very long strings
            "A" * 1000,
            "X" * 10000,
            # Numbers as strings
            "12345678901234567890",
            "0.000000001",
            "999999999.999",
            # Malformed JSON
            '{"symbol":"}',
            # Path traversal
            "../../../etc/passwd",
            "..\\..\\windows\\system32",
            # SQL injection
            "'; DELETE FROM trades; --",
            "1' OR '1'='1",
            # Null bytes
            "test\x00",
            # Mixed content
            "BTCUSD<script>",
            "DOGE' AND 1=1--",
        ]

    async def test_aggressive_form_fuzzing(self):
        """Aggressively test all form inputs with edge cases"""
        print(f"\n🎯{'='*60}")
        print("🎯 AGGRESSIVE FORM FUZZING")
        print("="*60)
        
        page = await self.browser.new_page()
        
        # Monitor console errors and crashes
        console_errors = []
        page.on('console', lambda msg: console_errors.append(msg.text) if msg.type == 'error' else None)
        
        try:
            await page.goto(f"{BASE_URL}/algo-execution", timeout=30000)
            await page.wait_for_timeout(2000)
            
            # Get all input fields
            input_fields = [
                {"selector": "#agg-symbol", "name": "Aggressive Symbol"},
                {"selector": "#agg-qty", "name": "Aggressive Quantity"},
                {"selector": "#adapt-symbol", "name": "Adaptive Symbol"},
                {"selector": "#adapt-qty", "name": "Adaptive Quantity"},
            ]
            
            edge_inputs = self.generate_edge_case_inputs()
            
            for field in input_fields:
                print(f"\n🧪 Fuzzing {field['name']}...")
                
                element = page.locator(field["selector"])
                if not await element.count():
                    continue
                    
                for i, test_input in enumerate(edge_inputs):
                    self.interactions_tested += 1
                    
                    try:
                        # Clear and fill with edge case input
                        await element.clear()
                        await element.fill(test_input)
                        
                        # Check if page crashes or becomes unresponsive
                        try:
                            await page.wait_for_timeout(100)
                            await element.blur()  # Trigger validation
                            await page.wait_for_timeout(200)
                        except Exception as e:
                            self.crashes_detected += 1
                            self.log_bug("UI_CRASH", "CRITICAL", f"UI crashed with input in {field['name']}", {
                                "input": repr(test_input),
                                "field": field["name"],
                                "error": str(e)
                            })
                            # Try to recover
                            await page.reload()
                            await page.wait_for_timeout(2000)
                            element = page.locator(field["selector"])
                        
                        # Check for new console errors
                        if len(console_errors) > 0:
                            new_errors = console_errors[-3:]  # Last 3 errors
                            if any("error" in err.lower() for err in new_errors):
                                self.log_bug("JAVASCRIPT_ERROR", "HIGH", f"JavaScript error with input in {field['name']}", {
                                    "input": repr(test_input)[:100],
                                    "errors": new_errors
                                })
                        
                        # Try to submit the form to see backend reaction
                        if i % 10 == 0:  # Every 10th input, try submission
                            execute_buttons = page.locator("button:has-text('EXECUTE')")
                            if await execute_buttons.count() > 0:
                                await execute_buttons.first.click()
                                await page.wait_for_timeout(1000)
                    
                    except Exception as e:
                        self.log_bug("FUZZING_ERROR", "MEDIUM", f"Error during fuzzing of {field['name']}", {
                            "input": repr(test_input)[:100],
                            "error": str(e)
                        })
                        
                print(f"   ✅ Completed fuzzing {field['name']} with {len(edge_inputs)} inputs")
                
        except Exception as e:
            self.log_bug("FORM_FUZZING", "HIGH", "Form fuzzing test failed", {
                "error": str(e)
            })
            
        await page.close()

    async def test_rapid_user_interactions(self):
        """Test rapid clicking, typing, navigation to find race conditions"""
        print(f"\n⚡{'='*60}")
        print("⚡ RAPID USER INTERACTION TESTING")
        print("="*60)
        
        page = await self.browser.new_page()
        
        try:
            await page.goto(f"{BASE_URL}/algo-execution", timeout=30000)
            await page.wait_for_timeout(2000)
            
            # Test 1: Rapid button clicking
            print("🧪 Testing rapid button clicking...")
            execute_button = page.locator("button:has-text('EXECUTE')").first
            
            if await execute_button.count():
                click_times = []
                for i in range(20):  # Rapid fire 20 clicks
                    start_time = time.time()
                    try:
                        await execute_button.click(timeout=1000)
                        click_times.append(time.time() - start_time)
                        await page.wait_for_timeout(50)  # Very short delay
                    except Exception as e:
                        self.log_bug("RAPID_CLICK", "MEDIUM", f"Button click failed on attempt {i+1}", {
                            "error": str(e)
                        })
                        break
                
                avg_click_time = sum(click_times) / len(click_times) if click_times else 0
                print(f"   ✅ Completed {len(click_times)} rapid clicks, avg time: {avg_click_time:.3f}s")
            
            # Test 2: Rapid form filling
            print("🧪 Testing rapid form filling...")
            symbol_field = page.locator("#agg-symbol")
            
            if await symbol_field.count():
                rapid_inputs = ["DOGE", "SOL", "ETH", "BTC", "ADA"] * 10
                
                for i, symbol in enumerate(rapid_inputs):
                    try:
                        await symbol_field.clear()
                        await symbol_field.fill(symbol)
                        await page.wait_for_timeout(10)  # Very rapid
                        self.interactions_tested += 1
                        
                        if i % 10 == 0:
                            # Check if field still responsive
                            current_value = await symbol_field.input_value()
                            if current_value != symbol:
                                self.log_bug("RAPID_INPUT", "MEDIUM", "Field lost value during rapid input", {
                                    "expected": symbol,
                                    "actual": current_value,
                                    "iteration": i
                                })
                    except Exception as e:
                        self.log_bug("RAPID_TYPING", "MEDIUM", f"Rapid typing failed at iteration {i}", {
                            "error": str(e)
                        })
                        break
                
                print(f"   ✅ Completed {len(rapid_inputs)} rapid inputs")
            
            # Test 3: Tab key navigation stress test
            print("🧪 Testing tab navigation...")
            try:
                await page.keyboard.press("Tab")
                await page.wait_for_timeout(100)
                
                for i in range(50):  # Rapid tab navigation
                    await page.keyboard.press("Tab")
                    await page.wait_for_timeout(50)
                    
                    # Check if focus is still within the page
                    focused_element = page.locator(":focus")
                    if not await focused_element.count():
                        self.log_bug("TAB_NAVIGATION", "LOW", f"Lost focus during tab navigation at step {i}")
                        break
                
                print("   ✅ Tab navigation completed")
                
            except Exception as e:
                self.log_bug("TAB_NAVIGATION", "MEDIUM", "Tab navigation test failed", {
                    "error": str(e)
                })
                
        except Exception as e:
            self.log_bug("RAPID_INTERACTION", "HIGH", "Rapid interaction testing failed", {
                "error": str(e)
            })
            
        await page.close()

    async def test_memory_leaks_and_performance(self):
        """Test for memory leaks and performance issues"""
        print(f"\n🧠{'='*60}")
        print("🧠 MEMORY LEAK & PERFORMANCE TESTING")
        print("="*60)
        
        page = await self.browser.new_page()
        
        try:
            await page.goto(f"{BASE_URL}/algo-execution", timeout=30000)
            await page.wait_for_timeout(2000)
            
            # Test memory usage over repeated operations
            print("🧪 Testing memory usage with repeated operations...")
            
            initial_memory = await page.evaluate("performance.memory ? performance.memory.usedJSHeapSize : 0")
            print(f"   Initial memory: {initial_memory} bytes")
            
            # Perform memory-intensive operations
            for cycle in range(10):
                print(f"   Memory test cycle {cycle + 1}/10...")
                
                # Create and destroy DOM elements rapidly
                await page.evaluate("""
                    () => {
                        const container = document.createElement('div');
                        for (let i = 0; i < 1000; i++) {
                            const element = document.createElement('div');
                            element.innerHTML = `<span>Test ${i}</span><input value="test${i}">`;
                            container.appendChild(element);
                        }
                        document.body.appendChild(container);
                        // Clean up
                        document.body.removeChild(container);
                    }
                """)
                
                # Fill and clear forms repeatedly
                symbol_field = page.locator("#agg-symbol")
                if await symbol_field.count():
                    for i in range(100):
                        await symbol_field.fill(f"TEST{i}")
                        await symbol_field.clear()
                
                # Check memory usage
                current_memory = await page.evaluate("performance.memory ? performance.memory.usedJSHeapSize : 0")
                memory_increase = current_memory - initial_memory
                
                if memory_increase > 10 * 1024 * 1024:  # More than 10MB increase
                    self.log_bug("MEMORY_LEAK", "HIGH", f"Potential memory leak detected", {
                        "initial_memory": initial_memory,
                        "current_memory": current_memory,
                        "increase_mb": memory_increase / (1024 * 1024),
                        "cycle": cycle + 1
                    })
                
                # Force garbage collection if available
                await page.evaluate("window.gc && window.gc()")
                
            final_memory = await page.evaluate("performance.memory ? performance.memory.usedJSHeapSize : 0")
            memory_delta = final_memory - initial_memory
            print(f"   Final memory: {final_memory} bytes (Δ{memory_delta:+} bytes)")
            
            # Test page load performance under stress
            print("🧪 Testing page load performance under stress...")
            
            load_times = []
            for i in range(5):
                start_time = time.time()
                await page.reload()
                await page.wait_for_load_state("networkidle")
                load_time = time.time() - start_time
                load_times.append(load_time)
                print(f"   Reload {i+1}: {load_time:.3f}s")
                
                if load_time > 10:  # More than 10 seconds
                    self.log_bug("PERFORMANCE", "MEDIUM", f"Slow page reload detected", {
                        "load_time": load_time,
                        "iteration": i+1
                    })
            
            avg_load_time = sum(load_times) / len(load_times)
            print(f"   Average load time: {avg_load_time:.3f}s")
            
        except Exception as e:
            self.log_bug("PERFORMANCE_TESTING", "HIGH", "Performance testing failed", {
                "error": str(e)
            })
            
        await page.close()

    async def test_concurrent_user_simulation(self):
        """Simulate multiple users using the UI simultaneously"""
        print(f"\n👥{'='*60}")
        print("👥 CONCURRENT USER SIMULATION")
        print("="*60)
        
        async def simulate_user(user_id: int):
            """Simulate a single user's actions"""
            try:
                page = await self.browser.new_page()
                await page.goto(f"{BASE_URL}/algo-execution", timeout=30000)
                
                # Random user behavior
                symbols = ["DOGEUSD", "SOLUSD", "ETHUSD"]
                
                for action in range(5):  # 5 actions per user
                    symbol = random.choice(symbols)
                    quantity = random.randint(1, 10)
                    
                    # Fill form
                    await page.locator("#agg-symbol").fill(symbol)
                    await page.locator("#agg-qty").fill(str(quantity))
                    
                    # Random delay to simulate human behavior
                    await page.wait_for_timeout(random.randint(500, 2000))
                    
                    # Sometimes click execute
                    if random.random() > 0.5:
                        await page.locator("button:has-text('EXECUTE')").first.click()
                        await page.wait_for_timeout(random.randint(1000, 3000))
                
                await page.close()
                return f"User {user_id} completed"
                
            except Exception as e:
                return f"User {user_id} failed: {str(e)}"
        
        try:
            # Launch 5 concurrent users
            print("🧪 Launching 5 concurrent users...")
            tasks = [simulate_user(i) for i in range(5)]
            results = await asyncio.gather(*tasks, return_exceptions=True)
            
            successful_users = 0
            failed_users = 0
            
            for i, result in enumerate(results):
                if isinstance(result, Exception):
                    failed_users += 1
                    self.log_bug("CONCURRENT_USER", "MEDIUM", f"Concurrent user {i} failed", {
                        "error": str(result)
                    })
                elif "failed" in str(result):
                    failed_users += 1
                    self.log_bug("CONCURRENT_USER", "MEDIUM", f"Concurrent user simulation failed", {
                        "result": str(result)
                    })
                else:
                    successful_users += 1
            
            print(f"   ✅ Concurrent users: {successful_users} successful, {failed_users} failed")
            
            if failed_users > successful_users:
                self.log_bug("CONCURRENT_USERS", "HIGH", "Majority of concurrent users failed", {
                    "successful": successful_users,
                    "failed": failed_users
                })
                
        except Exception as e:
            self.log_bug("CONCURRENT_SIMULATION", "HIGH", "Concurrent user simulation failed", {
                "error": str(e)
            })

    async def test_edge_case_workflows(self):
        """Test edge case user workflows"""
        print(f"\n🎭{'='*60}")
        print("🎭 EDGE CASE WORKFLOW TESTING")
        print("="*60)
        
        page = await self.browser.new_page()
        
        try:
            await page.goto(f"{BASE_URL}/algo-execution", timeout=30000)
            await page.wait_for_timeout(2000)
            
            # Workflow 1: Fill form, navigate away, come back
            print("🧪 Testing form persistence across navigation...")
            
            test_symbol = "TESTPERSIST"
            await page.locator("#agg-symbol").fill(test_symbol)
            
            # Navigate to docs and back
            await page.goto(f"{BASE_URL}/docs", timeout=10000)
            await page.wait_for_timeout(1000)
            await page.goto(f"{BASE_URL}/algo-execution", timeout=10000)
            await page.wait_for_timeout(1000)
            
            # Check if form data persisted
            current_value = await page.locator("#agg-symbol").input_value()
            if current_value != test_symbol:
                print(f"   ⚠️  Form data not persisted (expected: {test_symbol}, got: {current_value})")
            else:
                print(f"   ✅ Form data persisted correctly")
            
            # Workflow 2: Browser back/forward stress test
            print("🧪 Testing browser history navigation...")
            
            pages_visited = [
                f"{BASE_URL}/",
                f"{BASE_URL}/algo-execution", 
                f"{BASE_URL}/docs",
                f"{BASE_URL}/algo-execution"
            ]
            
            for page_url in pages_visited:
                await page.goto(page_url, timeout=10000)
                await page.wait_for_timeout(500)
            
            # Now rapidly go back and forward
            for i in range(10):
                try:
                    await page.go_back()
                    await page.wait_for_timeout(300)
                    await page.go_forward()
                    await page.wait_for_timeout(300)
                except Exception as e:
                    self.log_bug("NAVIGATION_STRESS", "MEDIUM", f"Navigation stress failed at step {i}", {
                        "error": str(e)
                    })
                    break
            
            print("   ✅ Browser navigation stress test completed")
            
            # Workflow 3: Multiple window/tab simulation
            print("🧪 Testing multiple window behavior...")
            
            try:
                # Open new page in same browser context
                new_page = await self.browser.new_page()
                await new_page.goto(f"{BASE_URL}/algo-execution", timeout=10000)
                
                # Fill different data in each page
                await page.locator("#agg-symbol").fill("PAGE1")
                await new_page.locator("#agg-symbol").fill("PAGE2")
                
                # Check if data is isolated
                page1_value = await page.locator("#agg-symbol").input_value()
                page2_value = await new_page.locator("#agg-symbol").input_value()
                
                if page1_value == "PAGE1" and page2_value == "PAGE2":
                    print("   ✅ Multiple window isolation working")
                else:
                    self.log_bug("MULTI_WINDOW", "LOW", "Multi-window data isolation issue", {
                        "page1_value": page1_value,
                        "page2_value": page2_value
                    })
                
                await new_page.close()
                
            except Exception as e:
                self.log_bug("MULTI_WINDOW_TEST", "MEDIUM", "Multi-window test failed", {
                    "error": str(e)
                })
                
        except Exception as e:
            self.log_bug("WORKFLOW_TESTING", "HIGH", "Edge case workflow testing failed", {
                "error": str(e)
            })
            
        await page.close()

    async def generate_comprehensive_report(self):
        """Generate detailed bug hunting report"""
        timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        
        report = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "test_type": "ADVANCED_INTERACTIVE_UI_BUG_HUNTING",
            "summary": {
                "total_bugs": len(self.bugs_found),
                "critical_bugs": len([b for b in self.bugs_found if b['severity'] == 'CRITICAL']),
                "high_bugs": len([b for b in self.bugs_found if b['severity'] == 'HIGH']),
                "medium_bugs": len([b for b in self.bugs_found if b['severity'] == 'MEDIUM']),
                "low_bugs": len([b for b in self.bugs_found if b['severity'] == 'LOW']),
                "interactions_tested": self.interactions_tested,
                "crashes_detected": self.crashes_detected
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
        report_filename = f"advanced_ui_bug_report_{timestamp}.json"
        with open(report_filename, 'w') as f:
            json.dump(report, f, indent=2, default=str)
        
        print(f"\n" + "="*80)
        print("🕷️ ADVANCED INTERACTIVE UI BUG HUNTING COMPLETE")
        print("="*80)
        print(f"🐛 BUGS FOUND: {len(self.bugs_found)}")
        print(f"   🚨 Critical: {report['summary']['critical_bugs']}")
        print(f"   🔴 High: {report['summary']['high_bugs']}")  
        print(f"   🟡 Medium: {report['summary']['medium_bugs']}")
        print(f"   🟢 Low: {report['summary']['low_bugs']}")
        print(f"\n📊 TESTING STATS:")
        print(f"   🎯 Interactions Tested: {self.interactions_tested}")
        print(f"   💥 Crashes Detected: {self.crashes_detected}")
        print(f"\n📄 Detailed report saved: {report_filename}")
        
        # Bug categories analysis
        if report['bugs_by_category']:
            print(f"\n📋 BUGS BY CATEGORY:")
            for category, bugs in report['bugs_by_category'].items():
                print(f"   {category}: {len(bugs)} bugs")
        
        if report['summary']['critical_bugs'] > 0:
            print(f"\n🚨 CRITICAL ISSUES FOUND - IMMEDIATE ACTION REQUIRED")
        elif report['summary']['high_bugs'] > 0:
            print(f"\n⚠️  HIGH PRIORITY ISSUES FOUND - SHOULD BE FIXED")
        else:
            print(f"\n✅ NO CRITICAL OR HIGH PRIORITY ISSUES FOUND")
        
        return report

async def main():
    """Run advanced interactive UI bug hunting"""
    print(f"🕐 Advanced Interactive UI Bug Hunting Started: {datetime.now(timezone.utc).isoformat()}")
    
    # Check servers
    try:
        ui_response = requests.get(f"{BASE_URL}/", timeout=5)
        api_response = requests.get(f"{API_URL}/api/health", timeout=5)
        print(f"✅ UI Server: {ui_response.status_code}")
        print(f"✅ API Server: {api_response.status_code}")
    except Exception as e:
        print(f"❌ Server check failed: {e}")
        sys.exit(1)
    
    hunter = AdvancedUIBugHunter()
    
    try:
        await hunter.setup()
        
        # Run comprehensive interactive tests
        await hunter.test_aggressive_form_fuzzing()
        await hunter.test_rapid_user_interactions()  
        await hunter.test_memory_leaks_and_performance()
        await hunter.test_concurrent_user_simulation()
        await hunter.test_edge_case_workflows()
        
        # Generate comprehensive report
        await hunter.generate_comprehensive_report()
        
    except Exception as e:
        print(f"❌ Advanced bug hunting failed: {e}")
        import traceback
        traceback.print_exc()
    finally:
        await hunter.teardown()

if __name__ == "__main__":
    asyncio.run(main())