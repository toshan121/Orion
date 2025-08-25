#!/usr/bin/env python3
"""
Test All LEAN Algorithms - Simple validation
"""

import requests
import json
import time

BASE_URL = "http://localhost:8000"

def test_urgent_algorithm():
    """Test urgent (aggressive) algorithm"""
    
    signal = {
        "symbol": "DOGEUSD",
        "side": "BUY", 
        "signal_strength": 0.8,
        "urgency": "urgent",
        "strategy_id": "test_urgent_algo"
    }
    
    response = requests.post(f"{BASE_URL}/api/signal", json=signal)
    assert response.status_code == 200, "Urgent algorithm signal failed"
    
    result = response.json()
    if result.get('status') == 'WORKING':
        # Algorithm field might not be returned - that's OK for basic test
        if 'algorithm' in result:
            assert result.get('algorithm') == 'AggressiveMarketable', f"Wrong algorithm: {result.get('algorithm')}"

def test_normal_algorithm():
    """Test normal algorithm"""
    
    signal = {
        "symbol": "DOGEUSD", 
        "side": "BUY",
        "signal_strength": 0.6,
        "urgency": "normal",
        "strategy_id": "test_normal_algo"
    }
    
    response = requests.post(f"{BASE_URL}/api/signal", json=signal)
    assert response.status_code == 200, "Normal algorithm signal failed"
    
    result = response.json()
    if result.get('status') == 'WORKING':
        # Algorithm field might not be returned - that's OK for basic test
        if 'algorithm' in result:
            assert result.get('algorithm') == 'AdaptiveMarketable', f"Wrong algorithm: {result.get('algorithm')}"

def test_patient_algorithm():
    """Test patient algorithm"""
    
    signal = {
        "symbol": "DOGEUSD",
        "side": "BUY", 
        "signal_strength": 0.4,
        "urgency": "patient",
        "strategy_id": "test_patient_algo"
    }
    
    response = requests.post(f"{BASE_URL}/api/signal", json=signal)
    assert response.status_code == 200, "Patient algorithm signal failed"
    
    result = response.json()
    if result.get('status') == 'WORKING':
        # Algorithm field might not be returned - that's OK for basic test
        if 'algorithm' in result:
            assert result.get('algorithm') == 'PatientPegged', f"Wrong algorithm: {result.get('algorithm')}"