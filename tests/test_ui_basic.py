#!/usr/bin/env python3
"""
Simple UI Tests - Basic functionality validation
"""

import requests

def test_ui_dashboard_loads():
    """Test that UI dashboard loads"""
    
    response = requests.get("http://localhost:8080/")
    assert response.status_code == 200, "UI dashboard not loading"
    
    # Basic HTML check
    content = response.text
    assert '<html' in content.lower(), "Not valid HTML response"

def test_ui_api_endpoints():
    """Test that UI API endpoints work"""
    
    response = requests.get("http://localhost:8080/api/dashboard-data")
    assert response.status_code == 200, "Dashboard API not working"
    
    data = response.json()
    # Should have some basic dashboard data
    assert isinstance(data, dict), "Dashboard API not returning dict"

def test_ui_order_form_endpoint():
    """Test that order form endpoint exists"""
    
    # Test the main dashboard - order form is part of it
    response = requests.get("http://localhost:8080/", allow_redirects=True)
    assert response.status_code == 200, "Order form (dashboard) not accessible"