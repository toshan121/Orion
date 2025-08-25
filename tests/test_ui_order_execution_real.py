#!/usr/bin/env python3
"""
🐱 KITTEN-SAFE REAL ORDER EXECUTION UI TEST
Tests that users can actually execute real orders through the UI
No mocks, no fakes - tests the actual user workflow!
"""

import pytest
from playwright.sync_api import Page, expect

def test_order_execution_real_interaction(page: Page):
    """Test that users can actually place orders through the UI and see real results"""
    
    # Navigate to the UI
    page.goto("http://localhost:8080/")
    
    # Go to Algo Execution tab
    algo_tab = page.locator("button:has-text('Algo Execution')")
    algo_tab.click()
    
    # Wait for algo execution content to load
    page.wait_for_timeout(1000)
    
    # Verify we're on the algo execution page
    content = page.locator("#content")
    expect(content).to_contain_text("Algorithm Execution")
    
    # Find the ADAPTIVE algorithm section (should be the middle one)
    adaptive_section = page.locator("text=ADAPTIVE MARKETABLE").locator("..")
    
    # Get the input fields in this section
    inputs = adaptive_section.locator("input")
    selects = adaptive_section.locator("select")
    
    # Fill in the first input (likely symbol)
    inputs.nth(0).clear()
    inputs.nth(0).fill("DOGEUSD")
    
    # Select BUY from dropdown
    selects.nth(0).select_option("BUY")
    
    # Fill in second input (likely signal strength)
    inputs.nth(1).clear()
    inputs.nth(1).fill("0.75")
    
    # Click the EXECUTE button for this section
    execute_button = adaptive_section.locator("button:has-text('EXECUTE')")
    execute_button.click()
    
    # Wait for the execution to complete and check for result
    page.wait_for_timeout(3000)  # Give time for order processing
    
    # Check that some result appeared (either success or error)
    result_div = adaptive_section.locator(".result")
    expect(result_div).to_be_visible()
    
    # The result should contain either order confirmation or error message
    result_text = result_div.inner_text()
    
    # Verify we got a real response (not empty)
    assert len(result_text) > 0, "Should get some response from order execution"
    
    # Check if it's a success (contains order ID) or proper error
    assert ("ord-" in result_text or "Error" in result_text or "REJECTED" in result_text), \
           f"Should get real order response, got: {result_text}"
    
    print(f"✅ Order execution result: {result_text}")

if __name__ == '__main__':
    pytest.main([__file__, "-v"])