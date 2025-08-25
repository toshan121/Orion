#!/usr/bin/env python3
"""
Test All API Endpoints - Simple validation
"""

import requests

BASE_URL = "http://localhost:8000"

def test_signal_endpoint():
    """Test signal endpoint"""
    signal = {
        "symbol": "DOGEUSD",
        "side": "BUY",
        "signal_strength": 0.5,
        "urgency": "normal", 
        "strategy_id": "test_endpoint"
    }
    
    response = requests.post(f"{BASE_URL}/api/signal", json=signal)
    assert response.status_code == 200, "Signal endpoint failed"

def test_health_endpoint():
    """Test health endpoint"""
    response = requests.get(f"{BASE_URL}/api/health")
    assert response.status_code == 200, "Health endpoint failed"

def test_market_endpoint():
    """Test market data endpoint"""
    response = requests.get(f"{BASE_URL}/api/market/DOGEUSD")
    assert response.status_code == 200, "Market endpoint failed"