#!/usr/bin/env python3
"""
Comprehensive Drill-down Diagnostics
Deep investigation of order detail overlay failure
"""

import asyncio
from playwright.async_api import async_playwright


async def comprehensive_drill_down_test():
    """Comprehensive diagnosis of drill-down functionality"""
    print("🔍 COMPREHENSIVE DRILL-DOWN DIAGNOSTICS")
    print("=" * 70)
    
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context()
        page = await context.new_page()
        
        # Capture all console messages and errors
        console_messages = []
        page_errors = []
        
        page.on("console", lambda msg: console_messages.append(f"{msg.type}: {msg.text}"))
        page.on("pageerror", lambda error: page_errors.append(str(error)))
        page.on("requestfailed", lambda request: print(f"❌ Request failed: {request.url} - {request.failure}"))
        
        try:
            print("📍 Step 1: Loading page...")
            await page.goto("http://localhost:8080", timeout=15000)
            await page.wait_for_timeout(5000)
            
            print("📍 Step 2: Checking function definitions...")
            # Check if all required functions exist
            functions_check = await page.evaluate("""
                () => {
                    return {
                        showOrderDetails: typeof showOrderDetails === 'function',
                        closeOrderDetails: typeof closeOrderDetails === 'function',
                        TRADING_SERVER_URL: typeof TRADING_SERVER_URL !== 'undefined' ? TRADING_SERVER_URL : 'undefined'
                    };
                }
            """)
            print(f"   Functions available: {functions_check}")
            
            print("📍 Step 3: Finding order links...")
            order_links = await page.query_selector_all("a[onclick*='showOrderDetails']")
            print(f"   Found {len(order_links)} order links")
            
            if not order_links:
                print("❌ CRITICAL: No order links found!")
                return False
            
            # Get order ID from first link
            first_link = order_links[0]
            onclick_attr = await first_link.get_attribute("onclick")
            order_id = onclick_attr.split("'")[1] if "'" in onclick_attr else None
            
            if not order_id:
                print("❌ CRITICAL: Could not extract order ID!")
                return False
            
            print(f"   Target order ID: {order_id}")
            
            print("📍 Step 4: Testing API call manually...")
            # Test the API call manually from browser
            api_test = await page.evaluate(f"""
                async () => {{
                    try {{
                        console.log('Testing API call to aggregate endpoint...');
                        const response = await fetch('/api/order/{order_id}/aggregate');
                        console.log('Response status:', response.status);
                        const data = await response.json();
                        console.log('Response data keys:', Object.keys(data));
                        return {{
                            success: response.ok,
                            status: response.status,
                            hasData: !!data.order_data,
                            error: response.ok ? null : data.detail || 'Unknown error'
                        }};
                    }} catch (error) {{
                        console.error('API test error:', error);
                        return {{
                            success: false,
                            error: error.message
                        }};
                    }}
                }}
            """)
            print(f"   API test result: {api_test}")
            
            if not api_test['success']:
                print(f"❌ CRITICAL: API call failed - {api_test.get('error')}")
                return False
            
            print("📍 Step 5: Testing showOrderDetails function directly...")
            # Call showOrderDetails function directly and track execution
            overlay_test = await page.evaluate(f"""
                async () => {{
                    try {{
                        console.log('Calling showOrderDetails function...');
                        
                        // Call the function
                        await showOrderDetails('{order_id}');
                        
                        // Check if overlay was created
                        await new Promise(resolve => setTimeout(resolve, 2000));
                        
                        const overlay = document.getElementById('order-details-overlay');
                        const overlayExists = !!overlay;
                        
                        if (overlay) {{
                            console.log('Overlay found, checking content...');
                            const h2Elements = overlay.querySelectorAll('h2');
                            const h3Elements = overlay.querySelectorAll('h3');
                            const preElements = overlay.querySelectorAll('pre');
                            
                            return {{
                                success: true,
                                overlayExists: true,
                                h2Count: h2Elements.length,
                                h3Count: h3Elements.length,
                                preCount: preElements.length,
                                overlayHTML: overlay.innerHTML.substring(0, 200) + '...'
                            }};
                        }} else {{
                            console.log('Overlay not found after function call');
                            return {{
                                success: false,
                                overlayExists: false,
                                error: 'Overlay not created'
                            }};
                        }}
                    }} catch (error) {{
                        console.error('showOrderDetails test error:', error);
                        return {{
                            success: false,
                            error: error.message,
                            stack: error.stack
                        }};
                    }}
                }}
            """)
            
            print(f"   Function execution result: {overlay_test}")
            
            # Wait a moment and check again
            await page.wait_for_timeout(3000)
            
            print("📍 Step 6: Final overlay check...")
            final_overlay = await page.query_selector("#order-details-overlay")
            if final_overlay:
                print("✅ SUCCESS: Overlay found in final check!")
                
                # Get overlay details
                overlay_content = await final_overlay.inner_html()
                print(f"   Overlay content length: {len(overlay_content)} characters")
                
                # Check sections
                sections = await final_overlay.query_selector_all("h3")
                print(f"   Sections found: {len(sections)}")
                
                for i, section in enumerate(sections):
                    text = await section.text_content()
                    print(f"     Section {i+1}: {text}")
                
                return True
            else:
                print("❌ FAILURE: Overlay still not found in final check")
                
                # Print console messages for debugging
                if console_messages:
                    print("📝 Console messages:")
                    for msg in console_messages[-10:]:
                        print(f"     {msg}")
                
                if page_errors:
                    print("💥 Page errors:")
                    for error in page_errors:
                        print(f"     {error}")
                
                return False
            
        except Exception as e:
            print(f"❌ CRITICAL ERROR: {e}")
            return False
        finally:
            await browser.close()


async def test_javascript_overlay_creation():
    """Test JavaScript overlay creation step by step"""
    print("\n🔧 TESTING JAVASCRIPT OVERLAY CREATION")
    print("-" * 70)
    
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context()
        page = await context.new_page()
        
        try:
            await page.goto("http://localhost:8080", timeout=15000)
            await page.wait_for_timeout(3000)
            
            # Test overlay creation manually step by step
            overlay_creation_test = await page.evaluate("""
                () => {
                    try {
                        console.log('Testing overlay creation manually...');
                        
                        // Create overlay manually like the function does
                        const overlay = document.createElement('div');
                        overlay.id = 'test-overlay';
                        overlay.style.cssText = 'position: fixed; top: 0; left: 0; width: 100%; height: 100%; background: rgba(0,0,0,0.8); z-index: 999;';
                        
                        const detailsHtml = `
                            <div style="position: fixed; top: 50px; left: 50px; right: 50px; bottom: 50px; background: #000; border: 2px solid #0f0; padding: 20px; z-index: 1000;">
                                <h2 style="color: #0ff;">Test Overlay</h2>
                                <button onclick="document.getElementById('test-overlay').remove()" style="float: right; background: #f00; color: #fff;">CLOSE</button>
                                <p style="color: #0f0;">This is a test overlay to verify creation works</p>
                            </div>
                        `;
                        
                        overlay.innerHTML = detailsHtml;
                        document.body.appendChild(overlay);
                        
                        // Check if it was added
                        const addedOverlay = document.getElementById('test-overlay');
                        
                        return {
                            success: !!addedOverlay,
                            overlayInDOM: !!addedOverlay,
                            bodyChildren: document.body.children.length
                        };
                        
                    } catch (error) {
                        return {
                            success: false,
                            error: error.message
                        };
                    }
                }
            """)
            
            print(f"📊 Manual overlay creation test: {overlay_creation_test}")
            
            if overlay_creation_test['success']:
                # Check if test overlay is visible
                test_overlay = await page.query_selector("#test-overlay")
                if test_overlay:
                    print("✅ Test overlay successfully created and visible")
                    
                    # Clean up
                    await page.evaluate("document.getElementById('test-overlay').remove()")
                    return True
                else:
                    print("❌ Test overlay created but not visible")
                    return False
            else:
                print(f"❌ Manual overlay creation failed: {overlay_creation_test.get('error')}")
                return False
                
        except Exception as e:
            print(f"❌ JavaScript test failed: {e}")
            return False
        finally:
            await browser.close()


async def run_comprehensive_diagnostics():
    """Run all diagnostic tests"""
    print("🚀 COMPREHENSIVE DRILL-DOWN DIAGNOSTICS")
    print("=" * 80)
    
    tests = [
        ("Comprehensive Drill-down Test", comprehensive_drill_down_test),
        ("JavaScript Overlay Creation", test_javascript_overlay_creation)
    ]
    
    results = {}
    
    for test_name, test_func in tests:
        try:
            result = await test_func()
            results[test_name] = result
            status = "✅ PASSED" if result else "❌ FAILED"
            print(f"\n📊 {test_name}: {status}")
        except Exception as e:
            results[test_name] = False
            print(f"\n📊 {test_name}: ❌ FAILED - {e}")
    
    passed = sum(results.values())
    total = len(results)
    
    print(f"\n🎯 DIAGNOSTICS COMPLETE: {passed}/{total} tests passed")
    
    if passed == total:
        print("✅ ALL SYSTEMS WORKING - Issue is environmental/timing")
    else:
        print("❌ SYSTEM ISSUES DETECTED - Requires code fixes")
    
    return passed == total


import pytest

@pytest.mark.asyncio
async def test_comprehensive_drill_down():
    """Test comprehensive drill-down functionality"""
    success = await comprehensive_drill_down_test()
    assert success, "Comprehensive drill-down test failed"

@pytest.mark.asyncio 
async def test_javascript_overlay():
    """Test JavaScript overlay creation"""
    success = await test_javascript_overlay_creation()
    assert success, "JavaScript overlay creation test failed"

@pytest.mark.asyncio
async def test_run_comprehensive_diagnostics():
    """Run all diagnostic tests"""
    success = await run_comprehensive_diagnostics()
    assert success, "Comprehensive diagnostics failed"

if __name__ == "__main__":
    success = asyncio.run(run_comprehensive_diagnostics())
    exit(0 if success else 1)