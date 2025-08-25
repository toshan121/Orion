#!/usr/bin/env python3
"""
🛡️ RISK SETTINGS UI TEST
Tests that risk management interface works correctly
"""

import pytest
from playwright.sync_api import Page, expect

def test_risk_settings_ui_functionality(page: Page):
    """Test that risk settings UI displays current limits and allows viewing"""
    
    # Navigate to the UI
    page.goto("http://localhost:8080/")
    
    # Go to Risk Settings tab
    risk_tab = page.locator("button:has-text('🛡️ Risk Settings')")
    risk_tab.click()
    
    # Wait for content to load
    page.wait_for_timeout(1000)
    
    # Risk Settings shows actual risk management interface
    content = page.locator("#content")
    expect(content).to_contain_text("🛡️ Risk Settings")
    
    # Should show risk configuration information
    risk_info_elements = [
        "Configure risk management parameters",
        "Max Order Value",
        "USD"
    ]
    
    for element_text in risk_info_elements:
        expect(content).to_contain_text(element_text)
    
    print("✅ Risk settings UI functional and displaying limits")

if __name__ == '__main__':
    pytest.main([__file__, "-v"])