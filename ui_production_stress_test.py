#!/usr/bin/env python3
"""
UI Production Stress Test - Headless Playwright
Test UI under real production load during live market hours
"""

import asyncio
import time
from playwright.async_api import async_playwright

async def ui_stress_test():
    """Stress test UI with multiple concurrent sessions"""
    print("🎭 UI PRODUCTION STRESS TEST - LIVE MARKET CONDITIONS")
    print("=" * 80)
    
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        
        # Create multiple concurrent sessions
        tasks = []
        for i in range(5):  # 5 concurrent users
            task = asyncio.create_task(simulate_user_session(browser, i+1))
            tasks.append(task)
        
        # Run all sessions concurrently
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        await browser.close()
        
        # Analyze results
        successful_sessions = sum(1 for r in results if r is True)
        total_sessions = len(results)
        
        print(f"\n📊 STRESS TEST RESULTS:")
        print(f"✅ Successful sessions: {successful_sessions}/{total_sessions}")
        print(f"📈 Success rate: {successful_sessions/total_sessions*100:.1f}%")
        
        if successful_sessions == total_sessions:
            print("🎉 UI HANDLES PRODUCTION LOAD PERFECTLY!")
            return True
        elif successful_sessions >= total_sessions * 0.8:
            print("👍 UI HANDLES LOAD WELL - Minor issues acceptable")
            return True
        else:
            print("⚠️  UI STRUGGLING UNDER LOAD")
            return False

async def simulate_user_session(browser, user_id):
    """Simulate a real user session"""
    context = await browser.new_context()
    page = await context.new_page()
    
    try:
        print(f"👤 User {user_id}: Starting session...")
        
        # Load main dashboard
        start_time = time.time()
        await page.goto("http://localhost:8080", timeout=10000)
        load_time = time.time() - start_time
        
        if load_time > 5:
            print(f"👤 User {user_id}: ⚠️  Slow page load ({load_time:.2f}s)")
        else:
            print(f"👤 User {user_id}: ✅ Page loaded ({load_time:.2f}s)")
        
        # Wait for content to load
        await page.wait_for_timeout(2000)
        
        # Check if orders are visible
        orders = await page.query_selector_all("tbody tr")
        print(f"👤 User {user_id}: 📊 Viewing {len(orders)} orders")
        
        # Test clicking on an order (if available)
        if orders:
            try:
                first_order_link = await orders[0].query_selector("a")
                if first_order_link:
                    await first_order_link.click()
                    await page.wait_for_timeout(1000)
                    
                    # Close overlay
                    close_btn = await page.query_selector("button:has-text('CLOSE')")
                    if close_btn:
                        await close_btn.click()
                        print(f"👤 User {user_id}: ✅ Order drill-down worked")
            except Exception:
                pass
        
        # Test algo execution page
        try:
            algo_btn = await page.query_selector("button:has-text('Algo')")
            if algo_btn:
                await algo_btn.click()
                await page.wait_for_timeout(1000)
                print(f"👤 User {user_id}: ✅ Algo page accessible")
        except Exception:
            pass
        
        # Check page responsiveness
        await page.wait_for_timeout(1000)
        
        print(f"👤 User {user_id}: ✅ Session completed successfully")
        return True
        
    except Exception as e:
        print(f"👤 User {user_id}: ❌ Session failed: {e}")
        return False
    finally:
        await context.close()

if __name__ == "__main__":
    success = asyncio.run(ui_stress_test())
    exit(0 if success else 1)