#!/usr/bin/env python3
"""
🐱 KITTEN-SAFE UI NAVIGATION TESTS
Test that all navigation tabs work correctly for real users
"""

import pytest
from playwright.sync_api import Page, expect

def test_navigation_tabs_exist_and_clickable(page: Page):
    """Test that all navigation tabs exist and are clickable"""
    
    # Navigate to the UI
    page.goto("http://localhost:8080/")
    
    # Should see the main title
    expect(page.locator("h1")).to_contain_text("ORION TRADING SYSTEM")
    
    # Should have all navigation buttons visible and clickable
    nav_buttons = [
        "Dashboard",
        "📖 Documentation", 
        "Algo Execution",
        "Charts",
        "Alerts",
        "🛡️ Risk Settings"
    ]
    
    for button_text in nav_buttons:
        button = page.locator(f"button:has-text('{button_text}')")
        expect(button).to_be_visible()
        expect(button).to_be_enabled()

if __name__ == '__main__':
    pytest.main([__file__, "-v"])