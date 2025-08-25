#!/usr/bin/env python3
"""
PERFORMANCE TESTING - Find and fix latency bottlenecks
"""

import time
import requests
import statistics
import concurrent.futures
from datetime import datetime

def test_single_request_latency():
    """Test individual request latency"""
    print("📊 TESTING SINGLE REQUEST LATENCY")
    print("-" * 40)
    
    latencies = []
    
    for i in range(20):
        start = time.time()
        try:
            response = requests.get("http://localhost:8000/api/status", timeout=5)
            end = time.time()
            
            if response.status_code == 200:
                latency = (end - start) * 1000  # ms
                latencies.append(latency)
                print(f"Request {i+1:2d}: {latency:.1f}ms")
            else:
                print(f"Request {i+1:2d}: Failed ({response.status_code})")
        except Exception as e:
            print(f"Request {i+1:2d}: Error ({e})")
        
        time.sleep(0.1)  # Small delay between requests
    
    if latencies:
        avg = statistics.mean(latencies)
        median = statistics.median(latencies)
        p95 = sorted(latencies)[int(len(latencies) * 0.95)]
        
        print(f"\n📈 LATENCY STATISTICS:")
        print(f"   Average: {avg:.1f}ms")
        print(f"   Median:  {median:.1f}ms")
        print(f"   95th %:  {p95:.1f}ms")
        print(f"   Min:     {min(latencies):.1f}ms")
        print(f"   Max:     {max(latencies):.1f}ms")
        
        if avg > 100:
            print(f"🚨 PERFORMANCE ISSUE: Average {avg:.1f}ms > 100ms target")
        else:
            print(f"✅ PERFORMANCE OK: Average {avg:.1f}ms < 100ms target")
        
        return avg
    
    return 999

def test_concurrent_request_latency():
    """Test concurrent request handling"""
    print("\n📊 TESTING CONCURRENT REQUEST LATENCY")
    print("-" * 40)
    
    def single_request():
        start = time.time()
        try:
            response = requests.get("http://localhost:8000/api/status", timeout=10)
            end = time.time()
            
            if response.status_code == 200:
                return (end - start) * 1000
            else:
                return None
        except Exception as e:
            return None
    
    # Test with 10 concurrent requests
    with concurrent.futures.ThreadPoolExecutor(max_workers=10) as executor:
        futures = [executor.submit(single_request) for _ in range(10)]
        results = [f.result() for f in futures]
    
    # Filter out None results
    latencies = [r for r in results if r is not None]
    
    success_rate = len(latencies) / len(results) * 100
    
    print(f"Success rate: {success_rate:.1f}% ({len(latencies)}/10)")
    
    if latencies:
        avg = statistics.mean(latencies)
        max_lat = max(latencies)
        
        print(f"Average latency: {avg:.1f}ms")
        print(f"Max latency: {max_lat:.1f}ms")
        
        if success_rate < 80:
            print("🚨 CONCURRENCY ISSUE: <80% success rate")
        elif avg > 100:
            print(f"🚨 LATENCY ISSUE: {avg:.1f}ms under load")
        else:
            print("✅ CONCURRENCY OK")
        
        return avg, success_rate
    
    return 999, 0

def test_endpoint_specific_latency():
    """Test latency of different endpoints"""
    print("\n📊 TESTING ENDPOINT-SPECIFIC LATENCY")
    print("-" * 40)
    
    endpoints = [
        "/api/status",
        "/api/oms/active-orders",
        "/api/risk/limits",
        "/api/tca/algorithms"
    ]
    
    endpoint_results = {}
    
    for endpoint in endpoints:
        latencies = []
        
        for i in range(5):
            start = time.time()
            try:
                response = requests.get(f"http://localhost:8000{endpoint}", timeout=5)
                end = time.time()
                
                if response.status_code == 200:
                    latency = (end - start) * 1000
                    latencies.append(latency)
            except Exception as e:
                pass
        
        if latencies:
            avg = statistics.mean(latencies)
            endpoint_results[endpoint] = avg
            print(f"{endpoint:25s}: {avg:6.1f}ms")
        else:
            print(f"{endpoint:25s}: FAILED")
    
    # Find slowest endpoint
    if endpoint_results:
        slowest = max(endpoint_results.items(), key=lambda x: x[1])
        print(f"\n🐌 Slowest endpoint: {slowest[0]} ({slowest[1]:.1f}ms)")
    
    return endpoint_results

def test_order_submission_latency():
    """Test order submission performance"""
    print("\n📊 TESTING ORDER SUBMISSION LATENCY")
    print("-" * 40)
    
    order_signal = {
        "symbol": "AAPL",
        "side": "BUY",
        "signal_strength": 0.05,
        "urgency": "normal",
        "strategy_id": "perf_test",
        "reason": "Performance testing"
    }
    
    latencies = []
    
    for i in range(5):
        start = time.time()
        try:
            response = requests.post(
                "http://localhost:8000/api/signal",
                json=order_signal,
                headers={"Content-Type": "application/json"},
                timeout=10
            )
            end = time.time()
            
            if response.status_code == 200:
                latency = (end - start) * 1000
                latencies.append(latency)
                print(f"Order {i+1}: {latency:.1f}ms")
            else:
                print(f"Order {i+1}: Failed ({response.status_code})")
        except Exception as e:
            print(f"Order {i+1}: Error ({e})")
        
        time.sleep(1)  # Delay between orders
    
    if latencies:
        avg = statistics.mean(latencies)
        print(f"\nOrder submission average: {avg:.1f}ms")
        
        if avg > 200:
            print("🚨 ORDER LATENCY ISSUE: >200ms for trading")
        else:
            print("✅ ORDER LATENCY OK")
        
        return avg
    
    return 999

def main():
    print("🚀 PERFORMANCE ANALYSIS - FINDING BOTTLENECKS")
    print("=" * 60)
    
    # Test 1: Basic latency
    single_avg = test_single_request_latency()
    
    # Test 2: Concurrent latency
    concurrent_avg, success_rate = test_concurrent_request_latency()
    
    # Test 3: Endpoint comparison
    endpoint_results = test_endpoint_specific_latency()
    
    # Test 4: Order submission
    order_avg = test_order_submission_latency()
    
    # Summary
    print("\n" + "=" * 60)
    print("📋 PERFORMANCE SUMMARY")
    print("=" * 60)
    
    print(f"Single request latency:     {single_avg:.1f}ms")
    print(f"Concurrent request latency: {concurrent_avg:.1f}ms")
    print(f"Concurrent success rate:    {success_rate:.1f}%")
    print(f"Order submission latency:   {order_avg:.1f}ms")
    
    # Performance recommendations
    print("\n💡 RECOMMENDATIONS:")
    
    if single_avg > 100:
        print("• Optimize basic request handling")
    
    if concurrent_avg > single_avg * 1.5:
        print("• Add connection pooling")
        print("• Optimize database connection handling")
    
    if success_rate < 90:
        print("• Fix concurrency issues")
        print("• Add request queuing")
    
    if order_avg > 500:
        print("• Optimize order processing pipeline")
    
    # Overall assessment
    if single_avg < 100 and success_rate > 90:
        print("\n✅ SYSTEM PERFORMANCE: GOOD")
    elif single_avg < 200 and success_rate > 80:
        print("\n⚠️ SYSTEM PERFORMANCE: ACCEPTABLE")
    else:
        print("\n🚨 SYSTEM PERFORMANCE: NEEDS OPTIMIZATION")

if __name__ == "__main__":
    main()