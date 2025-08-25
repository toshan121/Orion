#!/usr/bin/env python3
"""
Market Integrity Tests - Simple validation
"""

import requests

def test_market_data_basic():
    """Test basic market data availability"""
    
    # Test DOGEUSD market data (our main test symbol)
    response = requests.get("http://localhost:8000/api/market/DOGEUSD")
    assert response.status_code == 200, "Market data endpoint not responding"
    
    data = response.json()
    
    # Basic validation - should have bid/ask data
    assert 'bid' in data or 'ask' in data or 'price' in data, "No price data available"
    
    # If we have bid/ask, they should be reasonable
    if 'bid' in data and 'ask' in data:
        assert data['bid'] > 0, "Bid price should be positive"
        assert data['ask'] > 0, "Ask price should be positive"  
        assert data['ask'] >= data['bid'], "Ask should be >= bid"

def test_server_health():
    """Test that server is responding"""
    
    response = requests.get("http://localhost:8000/api/health")
    assert response.status_code == 200, "Server not responding"