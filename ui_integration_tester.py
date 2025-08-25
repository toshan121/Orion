#!/usr/bin/env python3
"""
🔗 UI INTEGRATION TESTER - Test UI works with ResourceManager fixes
Execute actual trades through the UI to validate end-to-end functionality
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

class UIIntegrationTester:
    def __init__(self):
        self.browser: Browser = None
        self.test_results = []
        self.trades_executed = 0
        
    async def setup(self):
        """Initialize browser"""
        print("🚀 Initializing UI Integration Tester...")
        self.playwright = await async_playwright().start()
        self.browser = await self.playwright.chromium.launch(
            headless=False,  # Show browser for debugging
            args=['--no-sandbox', '--disable-dev-shm-usage'],
            slow_mo=1000  # Slow down for observation
        )
        
    async def teardown(self):
        """Cleanup browser"""
        if self.browser:
            await self.browser.close()
        if hasattr(self, 'playwright'):
            await self.playwright.stop()

    def log_result(self, test_name: str, status: str, details: dict = None):
        """Log test result"""
        result = {
            'timestamp': datetime.now(timezone.utc).isoformat(),
            'test_name': test_name,
            'status': status,
            'details': details or {}
        }
        self.test_results.append(result)
        status_icon = "✅" if status == "PASS" else "❌" if status == "FAIL" else "⚠️"
        print(f"{status_icon} {test_name}: {status}")
        if details:
            for key, value in details.items():
                print(f"   {key}: {value}")

    async def test_ui_algorithm_execution(self):
        """Test executing algorithms through the UI"""
        print(f"\n🎯{'='*60}")
        print("🎯 TESTING UI ALGORITHM EXECUTION WITH RESOURCEMANAGER")
        print("="*60)
        
        page = await self.browser.new_page()
        
        try:
            # Navigate to algorithm execution page
            await page.goto(f"{BASE_URL}/algo-execution", timeout=30000)
            await page.wait_for_timeout(2000)
            
            # Test Aggressive Algorithm execution
            print("\n🧪 Testing Aggressive Algorithm execution...")
            
            # Fill out the form
            agg_symbol = page.locator("#agg-symbol")
            agg_side = page.locator("#agg-side")
            agg_qty = page.locator("#agg-qty")
            
            await agg_symbol.clear()
            await agg_symbol.fill("DOGEUSD")  # Use allowed symbol
            
            # Select BUY if option exists
            try:
                await agg_side.select_option("BUY")
            except:
                # If no options, try to type
                await agg_side.fill("BUY")
            
            await agg_qty.clear()
            await agg_qty.fill("1")
            
            # Monitor network requests for the execution
            responses = []
            page.on('response', lambda response: responses.append({
                'url': response.url,
                'status': response.status,
                'timestamp': time.time()
            }) if 'execute-algo' in response.url or 'signal' in response.url else None)
            
            # Execute the algorithm
            execute_button = page.locator("button:has-text('EXECUTE')").first
            await execute_button.click()
            
            # Wait for response
            await page.wait_for_timeout(5000)
            
            if responses:
                latest_response = responses[-1]
                if latest_response['status'] == 200:
                    self.log_result("Aggressive Algorithm Execution", "PASS", {
                        "response_status": latest_response['status'],
                        "symbol": "DOGEUSD",
                        "response_url": latest_response['url']
                    })
                    self.trades_executed += 1
                else:
                    self.log_result("Aggressive Algorithm Execution", "FAIL", {
                        "response_status": latest_response['status'],
                        "error": "Non-200 response"
                    })
            else:
                self.log_result("Aggressive Algorithm Execution", "FAIL", {
                    "error": "No API response detected"
                })
            
            # Test Adaptive Algorithm
            print("\n🧪 Testing Adaptive Algorithm execution...")
            
            adapt_symbol = page.locator("#adapt-symbol")
            adapt_side = page.locator("#adapt-side")
            adapt_qty = page.locator("#adapt-qty")
            
            await adapt_symbol.clear()
            await adapt_symbol.fill("SOLUSD")  # Another allowed symbol
            
            try:
                await adapt_side.select_option("BUY")
            except:
                await adapt_side.fill("BUY")
            
            await adapt_qty.clear()
            await adapt_qty.fill("1")
            
            # Clear previous responses
            responses = []
            
            # Execute adaptive algorithm
            adaptive_execute = page.locator("button").filter(has_text="EXECUTE").nth(1)  # Second execute button
            await adaptive_execute.click()
            
            await page.wait_for_timeout(5000)
            
            if responses:
                latest_response = responses[-1]
                if latest_response['status'] == 200:
                    self.log_result("Adaptive Algorithm Execution", "PASS", {
                        "response_status": latest_response['status'],
                        "symbol": "SOLUSD"
                    })
                    self.trades_executed += 1
                else:
                    self.log_result("Adaptive Algorithm Execution", "FAIL", {
                        "response_status": latest_response['status']
                    })
            else:
                self.log_result("Adaptive Algorithm Execution", "FAIL", {
                    "error": "No API response detected"
                })
                
        except Exception as e:
            self.log_result("UI Algorithm Execution", "FAIL", {
                "error": str(e)
            })
            
        await page.close()

    async def test_resource_manager_throttling(self):
        """Test that ResourceManager throttling works through UI"""
        print(f"\n🚦{'='*60}")
        print("🚦 TESTING RESOURCEMANAGER THROTTLING VIA UI")
        print("="*60)
        
        page = await self.browser.new_page()
        
        try:
            await page.goto(f"{BASE_URL}/algo-execution", timeout=30000)
            await page.wait_for_timeout(2000)
            
            # Rapid-fire execution to test throttling
            print("🧪 Testing rapid execution to trigger throttling...")
            
            agg_symbol = page.locator("#agg-symbol")
            execute_button = page.locator("button:has-text('EXECUTE')").first
            
            await agg_symbol.clear()
            await agg_symbol.fill("DOGEUSD")
            
            # Execute rapidly 5 times
            throttled_count = 0
            success_count = 0
            
            for i in range(5):
                print(f"   Execution attempt {i+1}/5...")
                
                responses = []
                page.on('response', lambda response: responses.append({
                    'status': response.status,
                    'text': None
                }) if 'execute-algo' in response.url or 'signal' in response.url else None)
                
                await execute_button.click()
                await page.wait_for_timeout(2000)
                
                if responses:
                    response = responses[-1]
                    if response['status'] == 200:
                        success_count += 1
                    elif response['status'] == 429:  # Throttled
                        throttled_count += 1
                    elif 'THROTTLED' in str(response):
                        throttled_count += 1
                
                # Small delay between attempts
                await page.wait_for_timeout(500)
            
            if throttled_count > 0:
                self.log_result("ResourceManager Throttling", "PASS", {
                    "throttled_requests": throttled_count,
                    "successful_requests": success_count,
                    "total_attempts": 5,
                    "throttling_working": True
                })
            elif success_count == 5:
                self.log_result("ResourceManager Throttling", "WARN", {
                    "message": "All requests succeeded - throttling may not be active",
                    "successful_requests": success_count
                })
            else:
                self.log_result("ResourceManager Throttling", "FAIL", {
                    "error": "Unexpected behavior in throttling test"
                })
                
        except Exception as e:
            self.log_result("ResourceManager Throttling Test", "FAIL", {
                "error": str(e)
            })
            
        await page.close()

    async def test_ui_error_handling(self):
        """Test how UI handles errors from the backend"""
        print(f"\n🚨{'='*60}")
        print("🚨 TESTING UI ERROR HANDLING")
        print("="*60)
        
        page = await self.browser.new_page()
        
        try:
            await page.goto(f"{BASE_URL}/algo-execution", timeout=30000)
            await page.wait_for_timeout(2000)
            
            # Test with blocked symbol (should trigger error)
            print("🧪 Testing with blocked symbol (BTCUSD)...")
            
            agg_symbol = page.locator("#agg-symbol")
            execute_button = page.locator("button:has-text('EXECUTE')").first
            
            await agg_symbol.clear()
            await agg_symbol.fill("BTCUSD")  # This should be blocked
            
            error_displayed = False
            responses = []
            
            page.on('response', lambda response: responses.append({
                'status': response.status,
                'url': response.url
            }) if 'execute-algo' in response.url or 'signal' in response.url else None)
            
            await execute_button.click()
            await page.wait_for_timeout(3000)
            
            # Check if error message is displayed in UI
            error_selectors = [
                ".error", ".alert", ".warning", 
                "[class*='error']", "[class*='alert']",
                ".toast", ".notification"
            ]
            
            for selector in error_selectors:
                error_elements = page.locator(selector)
                if await error_elements.count() > 0:
                    error_text = await error_elements.first.text_content()
                    if error_text and len(error_text) > 0:
                        error_displayed = True
                        print(f"   ✅ Error displayed: {error_text[:100]}")
                        break
            
            if error_displayed:
                self.log_result("UI Error Display", "PASS", {
                    "error_message_shown": True,
                    "blocked_symbol": "BTCUSD"
                })
            else:
                # Check if backend rejected it
                if responses and responses[-1]['status'] >= 400:
                    self.log_result("UI Error Display", "WARN", {
                        "backend_rejected": True,
                        "ui_error_display": False,
                        "status_code": responses[-1]['status']
                    })
                else:
                    self.log_result("UI Error Display", "FAIL", {
                        "error": "No error handling detected"
                    })
                    
        except Exception as e:
            self.log_result("UI Error Handling Test", "FAIL", {
                "error": str(e)
            })
            
        await page.close()

    async def test_system_health_monitoring(self):
        """Test if UI can display system health"""
        print(f"\n💗{'='*60}")
        print("💗 TESTING SYSTEM HEALTH MONITORING IN UI")
        print("="*60)
        
        page = await self.browser.new_page()
        
        try:
            # Check main dashboard for health indicators
            await page.goto(f"{BASE_URL}/", timeout=30000)
            await page.wait_for_timeout(3000)
            
            # Look for health indicators
            health_indicators = [
                ".status", ".health", ".online", ".connected",
                "[data-status]", "[class*='health']", "[class*='status']"
            ]
            
            health_found = False
            for selector in health_indicators:
                elements = page.locator(selector)
                count = await elements.count()
                if count > 0:
                    text_content = await elements.first.text_content()
                    if text_content and len(text_content.strip()) > 0:
                        health_found = True
                        print(f"   ✅ Health indicator found: {selector} - {text_content[:50]}")
                        break
            
            # Check if there are API calls to health endpoint
            api_health_calls = []
            page.on('response', lambda response: api_health_calls.append(response.status) if '/health' in response.url else None)
            
            # Refresh to trigger any health checks
            await page.reload()
            await page.wait_for_timeout(3000)
            
            if health_found or api_health_calls:
                self.log_result("System Health Monitoring", "PASS", {
                    "health_indicators_found": health_found,
                    "health_api_calls": len(api_health_calls)
                })
            else:
                self.log_result("System Health Monitoring", "WARN", {
                    "message": "No health monitoring detected in UI"
                })
                
        except Exception as e:
            self.log_result("System Health Monitoring Test", "FAIL", {
                "error": str(e)
            })
            
        await page.close()

    async def generate_integration_report(self):
        """Generate comprehensive integration test report"""
        timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        
        passed_tests = len([r for r in self.test_results if r['status'] == 'PASS'])
        failed_tests = len([r for r in self.test_results if r['status'] == 'FAIL'])
        warned_tests = len([r for r in self.test_results if r['status'] == 'WARN'])
        
        report = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "test_type": "UI_INTEGRATION_WITH_RESOURCEMANAGER",
            "summary": {
                "total_tests": len(self.test_results),
                "passed": passed_tests,
                "failed": failed_tests,
                "warnings": warned_tests,
                "trades_executed": self.trades_executed,
                "success_rate": (passed_tests / len(self.test_results) * 100) if self.test_results else 0
            },
            "test_results": self.test_results
        }
        
        # Save report
        report_filename = f"ui_integration_report_{timestamp}.json"
        with open(report_filename, 'w') as f:
            json.dump(report, f, indent=2, default=str)
        
        print(f"\n" + "="*80)
        print("📋 UI INTEGRATION TESTING COMPLETE")
        print("="*80)
        print(f"📊 SUMMARY:")
        print(f"   ✅ Passed: {passed_tests}")
        print(f"   ❌ Failed: {failed_tests}")
        print(f"   ⚠️  Warnings: {warned_tests}")
        print(f"   🎯 Trades Executed: {self.trades_executed}")
        print(f"   📈 Success Rate: {report['summary']['success_rate']:.1f}%")
        print(f"\n📄 Detailed report saved: {report_filename}")
        
        if failed_tests == 0:
            print(f"\n✅ UI INTEGRATION SUCCESSFUL - ResourceManager fixes working!")
        else:
            print(f"\n❌ Some integration issues found")
        
        return report

async def main():
    """Run UI integration testing"""
    print(f"🕐 UI Integration Testing Started: {datetime.now(timezone.utc).isoformat()}")
    
    # Check servers
    try:
        ui_response = requests.get(f"{BASE_URL}/", timeout=5)
        api_response = requests.get(f"{API_URL}/api/health", timeout=5)
        print(f"✅ UI Server: {ui_response.status_code}")
        print(f"✅ API Server: {api_response.status_code}")
    except Exception as e:
        print(f"❌ Server check failed: {e}")
        sys.exit(1)
    
    tester = UIIntegrationTester()
    
    try:
        await tester.setup()
        
        # Run integration tests
        await tester.test_ui_algorithm_execution()
        await tester.test_resource_manager_throttling()
        await tester.test_ui_error_handling()
        await tester.test_system_health_monitoring()
        
        # Generate report
        await tester.generate_integration_report()
        
    except Exception as e:
        print(f"❌ Integration testing failed: {e}")
        import traceback
        traceback.print_exc()
    finally:
        await tester.teardown()

if __name__ == "__main__":
    asyncio.run(main())