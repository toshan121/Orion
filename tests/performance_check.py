#!/usr/bin/env python3
"""
Simple performance check - measure response times
"""

import requests
import uuid
import time
from datetime import datetime, timezone

def test_signal_response_time():
    """Test: How long does it take to process a signal?"""
    test_signal = {
        "signal_id": f"perf_test_{uuid.uuid4()}",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "symbol": "DOGEUSD",
        "side": "BUY",
        "signal_strength": 0.5,
        "urgency": "normal",
        "strategy_id": "performance_test"
    }
    
    start_time = time.time()
    response = requests.post("http://localhost:8000/api/signal", json=test_signal, timeout=30)
    end_time = time.time()
    
    response_time = end_time - start_time
    
    print(f"Response time: {response_time:.2f} seconds")
    print(f"Status: {response.status_code}")
    
    if response.status_code != 200:
        raise AssertionError(f"Signal failed: {response.text}")
    
    # Check if response time is reasonable (should be < 5 seconds per TESTING.md)
    if response_time > 5.0:
        raise AssertionError(f"Slow response: {response_time:.2f}s (expected < 5s)")
    
    return response_time, response.json()

if __name__ == "__main__":
    print("⚡ Testing signal response time...")
    try:
        response_time, result = test_signal_response_time()
        print(f"✅ Performance test PASSED: {response_time:.2f}s response time")
        print(f"Order created: {result.get('order_id', 'N/A')}")
        exit(0)
    except Exception as e:
        print(f"❌ Performance test FAILED: {e}")
        exit(1)