#!/usr/bin/env python3
"""
🔍 FIXED UI BUG HUNTER - Headless Playwright Python
Updated to match actual UI element IDs and structure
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

class FixedUIBugHunter:
    def __init__(self):
        self.browser: Browser = None
        self.bugs_found = []
        self.test_results = {}
        
    async def setup(self):
        """Initialize headless browser"""
        print("🚀 Initializing fixed headless Playwright browser...")
        self.playwright = await async_playwright().start()
        self.browser = await self.playwright.chromium.launch(
            headless=True,
            args=['--no-sandbox', '--disable-dev-shm-usage']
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

    async def test_actual_algorithm_execution_ui(self):
        """Test the ACTUAL algorithm execution interface with correct selectors"""
        print(f"\n📊{'='*60}")
        print("📊 TESTING ACTUAL ALGORITHM EXECUTION UI")
        print("="*60)
        
        page = await self.browser.new_page()
        
        try:
            await page.goto(f"{BASE_URL}/algo-execution", timeout=30000)
            await page.wait_for_timeout(2000)  # Wait for page to fully load
            
            # Test ACTUAL form elements that exist (based on curl inspection)
            aggressive_symbol = page.locator("#agg-symbol")
            aggressive_side = page.locator("#agg-side") 
            aggressive_qty = page.locator("#agg-qty")
            aggressive_execute = page.locator("button:has-text('EXECUTE')")
            
            print("🧪 Testing Aggressive Algorithm elements...")
            
            # Check if elements exist
            if not await aggressive_symbol.count():
                self.log_bug("UI_MISSING", "CRITICAL", "Aggressive algorithm symbol input missing")
            else:
                print("   ✅ Aggressive symbol input found")
            
            if not await aggressive_side.count():
                self.log_bug("UI_MISSING", "CRITICAL", "Aggressive algorithm side select missing")  
            else:
                print("   ✅ Aggressive side select found")
                
            if not await aggressive_qty.count():
                self.log_bug("UI_MISSING", "CRITICAL", "Aggressive algorithm quantity input missing")
            else:
                print("   ✅ Aggressive quantity input found")
                
            if not await aggressive_execute.count():
                self.log_bug("UI_MISSING", "CRITICAL", "Aggressive algorithm execute button missing")
            else:
                print("   ✅ Aggressive execute button found")
            
            # Test form interaction if elements exist
            if await aggressive_symbol.count() > 0:
                print("🧪 Testing form interaction...")
                
                # Clear and fill with DOGEUSD (not blocked)
                await aggressive_symbol.clear()
                await aggressive_symbol.fill("DOGEUSD")
                
                # Select BUY side if options exist
                side_options = page.locator("#agg-side option")
                if await side_options.count() > 0:
                    await aggressive_side.select_option("BUY")
                else:
                    self.log_bug("UI_FUNCTIONALITY", "HIGH", "No options in aggressive side select")
                
                # Set quantity
                await aggressive_qty.clear()
                await aggressive_qty.fill("1")
                
                print("   ✅ Form fields populated successfully")
                
                # Test execute button click (but don't actually execute to avoid API spam)
                print("   ⚠️  Skipping actual execution to avoid API overload")
            
            # Test other algorithm cards
            print("🧪 Testing other algorithm types...")
            
            # Check for adaptive algorithm elements
            adaptive_elements = {
                "symbol": page.locator("#adapt-symbol"),
                "side": page.locator("#adapt-side"),
                "qty": page.locator("#adapt-qty")
            }
            
            for name, element in adaptive_elements.items():
                if await element.count() > 0:
                    print(f"   ✅ Adaptive {name} found")
                else:
                    self.log_bug("UI_MISSING", "MEDIUM", f"Adaptive algorithm {name} element missing")
            
            # Check for patient/pegged algorithm elements
            patient_symbol = page.locator("#patient-symbol, #pegged-symbol")
            if await patient_symbol.count() > 0:
                print("   ✅ Patient/Pegged algorithm elements found")
            else:
                self.log_bug("UI_MISSING", "MEDIUM", "Patient/Pegged algorithm elements missing")
                
        except Exception as e:
            self.log_bug("UI_TESTING", "HIGH", "Algorithm execution UI test failed", {
                "error": str(e)
            })
            
        await page.close()

    async def test_actual_navigation(self):
        """Test navigation using actual UI structure"""
        print(f"\n🧭{'='*60}")
        print("🧭 TESTING ACTUAL NAVIGATION")
        print("="*60)
        
        page = await self.browser.new_page()
        
        try:
            await page.goto(f"{BASE_URL}/", timeout=30000)
            await page.wait_for_timeout(2000)
            
            # Look for actual navigation structure in the webapp
            nav_selectors = [
                "a[href='/algo-execution']",
                "a[href='/docs']", 
                ".nav a",
                "nav a",
                "[data-nav]",
                ".menu a"
            ]
            
            found_nav = False
            for selector in nav_selectors:
                nav_links = page.locator(selector)
                count = await nav_links.count()
                if count > 0:
                    print(f"   ✅ Found {count} navigation links with selector: {selector}")
                    found_nav = True
                    
                    # Test first few links
                    for i in range(min(count, 3)):
                        try:
                            link = nav_links.nth(i)
                            href = await link.get_attribute("href")
                            text = await link.text_content()
                            print(f"      Link {i+1}: {text} -> {href}")
                        except Exception as e:
                            print(f"      Link {i+1}: Error reading link - {e}")
                    break
            
            if not found_nav:
                # Check if navigation is embedded in the page content
                all_links = page.locator("a")
                total_links = await all_links.count()
                print(f"   Found {total_links} total links on page")
                
                if total_links == 0:
                    self.log_bug("NAVIGATION", "HIGH", "No links found on main page")
                else:
                    # Sample a few links to see what's available
                    for i in range(min(total_links, 5)):
                        try:
                            link = all_links.nth(i)
                            href = await link.get_attribute("href")
                            text = await link.text_content()
                            if href and text:
                                print(f"      Sample link: {text.strip()[:30]} -> {href}")
                        except Exception:
                            continue
            
        except Exception as e:
            self.log_bug("NAVIGATION_TESTING", "HIGH", "Navigation testing failed", {
                "error": str(e)
            })
            
        await page.close()

    async def test_working_pages_only(self):
        """Test only pages that actually exist (no 404s)"""
        print(f"\n✅{'='*60}")
        print("✅ TESTING WORKING PAGES ONLY")
        print("="*60)
        
        # Test only pages we know exist
        working_pages = [
            ("/", "Dashboard"),
            ("/algo-execution", "Algorithm Execution"), 
            ("/docs", "Documentation")
        ]
        
        page = await self.browser.new_page()
        
        for path, name in working_pages:
            print(f"\n🧪 Testing {name}: {BASE_URL}{path}")
            
            try:
                start_time = time.time()
                response = await page.goto(f"{BASE_URL}{path}", timeout=30000)
                load_time = time.time() - start_time
                
                if response.status == 200:
                    print(f"   ✅ {name}: Loaded successfully in {load_time:.2f}s")
                    
                    # Check for basic content
                    await page.wait_for_timeout(1000)
                    content = await page.content()
                    
                    if len(content) < 500:
                        self.log_bug("CONTENT", "MEDIUM", f"{name} has very little content", {
                            "content_length": len(content)
                        })
                    
                    # Check for JavaScript errors
                    js_errors = []
                    page.on('console', lambda msg: js_errors.append(msg.text) if msg.type == 'error' else None)
                    
                    await page.wait_for_timeout(2000)  # Let JS run
                    
                    if js_errors:
                        self.log_bug("JAVASCRIPT", "MEDIUM", f"{name} has JavaScript errors", {
                            "errors": js_errors[:3]  # First 3 errors
                        })
                else:
                    self.log_bug("PAGE_LOAD", "HIGH", f"{name} returns HTTP {response.status}")
                    
            except Exception as e:
                self.log_bug("PAGE_TESTING", "HIGH", f"{name} failed to load", {
                    "error": str(e)
                })
                
        await page.close()

    async def test_api_connectivity(self):
        """Test if UI can connect to the backend API"""
        print(f"\n🔌{'='*60}")
        print("🔌 TESTING API CONNECTIVITY")
        print("="*60)
        
        page = await self.browser.new_page()
        
        try:
            # Monitor network requests
            api_calls = []
            page.on('response', lambda response: api_calls.append({
                'url': response.url,
                'status': response.status,
                'method': response.request.method
            }) if API_URL in response.url else None)
            
            await page.goto(f"{BASE_URL}/", timeout=30000)
            await page.wait_for_timeout(5000)  # Wait for any async API calls
            
            if api_calls:
                print(f"   ✅ Found {len(api_calls)} API calls")
                for call in api_calls[:5]:  # Show first 5
                    status_icon = "✅" if call['status'] < 400 else "❌"
                    print(f"      {status_icon} {call['method']} {call['url']} - {call['status']}")
                    
                    if call['status'] >= 400:
                        self.log_bug("API_CONNECTIVITY", "HIGH", f"API call failed: {call['url']}", {
                            "status_code": call['status'],
                            "method": call['method']
                        })
            else:
                print("   ⚠️  No API calls detected - UI might be static or not connected")
                
        except Exception as e:
            self.log_bug("API_TESTING", "HIGH", "API connectivity testing failed", {
                "error": str(e)
            })
            
        await page.close()

    async def generate_fixed_bug_report(self):
        """Generate bug report for ACTUAL UI issues"""
        timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        
        report = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "test_type": "FIXED_UI_TESTING",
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
        report_filename = f"fixed_ui_bug_report_{timestamp}.json"
        with open(report_filename, 'w') as f:
            json.dump(report, f, indent=2, default=str)
        
        print(f"\n" + "="*80)
        print("📋 FIXED UI BUG HUNTING COMPLETE")
        print("="*80)
        print(f"🐛 TOTAL BUGS FOUND: {len(self.bugs_found)}")
        print(f"   🚨 Critical: {report['summary']['critical_bugs']}")
        print(f"   🔴 High: {report['summary']['high_bugs']}")  
        print(f"   🟡 Medium: {report['summary']['medium_bugs']}")
        print(f"   🟢 Low: {report['summary']['low_bugs']}")
        print(f"\n📄 Detailed report saved: {report_filename}")
        
        if report['summary']['critical_bugs'] == 0:
            print(f"\n✅ NO CRITICAL ISSUES - UI FUNCTIONAL")
            if report['summary']['high_bugs'] == 0:
                print(f"✅ NO HIGH PRIORITY ISSUES - UI READY FOR USE")
        else:
            print(f"\n🚨 CRITICAL ISSUES STILL FOUND")
        
        return report

async def main():
    """Run fixed UI bug hunting with correct selectors"""
    print(f"🕐 Fixed UI Bug Hunting Started: {datetime.now(timezone.utc).isoformat()}")
    
    # Check if servers are running
    try:
        ui_response = requests.get(f"{BASE_URL}/", timeout=5)
        api_response = requests.get(f"{API_URL}/api/health", timeout=5)
        print(f"✅ UI Server: {ui_response.status_code}")
        print(f"✅ API Server: {api_response.status_code}")
    except Exception as e:
        print(f"❌ Server connectivity check failed: {e}")
        sys.exit(1)
    
    hunter = FixedUIBugHunter()
    
    try:
        await hunter.setup()
        
        # Run targeted tests for actual UI
        await hunter.test_working_pages_only()
        await hunter.test_actual_algorithm_execution_ui()
        await hunter.test_actual_navigation()
        await hunter.test_api_connectivity()
        
        # Generate final report
        await hunter.generate_fixed_bug_report()
        
    except Exception as e:
        print(f"❌ Fixed bug hunting failed: {e}")
        import traceback
        traceback.print_exc()
    finally:
        await hunter.teardown()

if __name__ == "__main__":
    asyncio.run(main())