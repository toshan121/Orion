#!/usr/bin/env python3
"""
ADVANCED BUG HUNTING - DEEP TESTING WITH METRICS ANALYSIS
Focus on examining trade lifecycle metrics prints for suspicious values

Strategy:
1. Run diverse test scenarios
2. Monitor server logs for trade lifecycle metrics prints  
3. Analyze Prometheus data for anomalies
4. Test edge cases that might expose hidden bugs
5. Look for patterns in failed orders vs successful ones
"""

import asyncio
import aiohttp
import time
import json
import random
import math
from datetime import datetime, timezone
from concurrent.futures import ThreadPoolExecutor
import threading

BASE_URL = "http://localhost:8000"

async def send_test_signal(session, test_config, test_name):
    """Send signal with detailed logging for metrics analysis"""
    start_time = time.time()
    
    print(f"🧪 {test_name}")
    print(f"   Config: {test_config}")
    
    try:
        async with session.post(f"{BASE_URL}/api/signal", json=test_config, timeout=15) as response:
            response_time = time.time() - start_time
            response_text = await response.text()
            
            print(f"   Status: {response.status}")
            print(f"   Response time: {response_time:.3f}s")
            
            if response.status == 200:
                result = json.loads(response_text)
                print(f"   ✅ Order ID: {result.get('order_id', 'N/A')}")
                print(f"   ✅ Alpaca ID: {result.get('alpaca_id', 'N/A')}")
                print(f"   ✅ Initial Price: ${result.get('initial_price', 0):.6f}")
                print(f"   ✅ Status: {result.get('status', 'UNKNOWN')}")
            else:
                print(f"   ❌ Error: {response_text}")
            
            print()
            return {
                'test_name': test_name,
                'status': response.status,
                'response_time': response_time,
                'response': response_text,
                'config': test_config
            }
            
    except Exception as e:
        print(f"   💥 Exception: {e}")
        return {'test_name': test_name, 'error': str(e), 'config': test_config}

async def analyze_prometheus_metrics():
    """Deep analysis of Prometheus metrics for suspicious patterns"""
    
    print("📊" + "=" * 70)
    print("📊 DEEP PROMETHEUS METRICS ANALYSIS")
    print("=" * 70)
    
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(f"{BASE_URL}/metrics", timeout=10) as response:
                if response.status == 200:
                    metrics_text = await response.text()
                    metrics_lines = metrics_text.split('\n')
                    
                    # Categorize suspicious values
                    infinity_issues = []
                    scientific_notation = []
                    zero_values = []
                    negative_values = []
                    extreme_values = []
                    
                    for line in metrics_lines:
                        if line.strip() and not line.startswith('#') and 'orion_' in line:
                            
                            # Extract metric value
                            if ' ' in line:
                                try:
                                    value_str = line.split()[-1]
                                    value = float(value_str)
                                    
                                    # Categorize suspicious patterns
                                    if 'inf' in line.lower() or math.isinf(value):
                                        infinity_issues.append(line)
                                    elif 'e+' in value_str or 'e-' in value_str:
                                        scientific_notation.append(line)
                                    elif value == 0 and ('total' in line or 'count' in line):
                                        zero_values.append(line)
                                    elif value < 0 and ('latency' in line or 'duration' in line):
                                        negative_values.append(line)
                                    elif abs(value) > 1e10:
                                        extreme_values.append(line)
                                        
                                except (ValueError, IndexError):
                                    pass
                    
                    # Report findings
                    categories = [
                        ("🔥 INFINITY/INF VALUES", infinity_issues),
                        ("🔬 SCIENTIFIC NOTATION", scientific_notation), 
                        ("⚪ SUSPICIOUS ZEROS", zero_values),
                        ("➖ NEGATIVE VALUES", negative_values),
                        ("📈 EXTREME VALUES", extreme_values)
                    ]
                    
                    total_issues = 0
                    for category, issues in categories:
                        if issues:
                            print(f"\n{category} ({len(issues)} found):")
                            for issue in issues[:5]:  # Show first 5
                                print(f"   {issue}")
                            if len(issues) > 5:
                                print(f"   ... and {len(issues) - 5} more")
                            total_issues += len(issues)
                    
                    if total_issues == 0:
                        print("✅ NO SUSPICIOUS METRIC VALUES FOUND")
                    
                    return total_issues
                    
                else:
                    print(f"❌ Failed to fetch metrics: HTTP {response.status}")
                    return -1
                    
    except Exception as e:
        print(f"❌ Deep metrics analysis failed: {e}")
        return -1

async def advanced_bug_hunting_suite():
    """Run advanced bug hunting tests focusing on edge cases"""
    
    print("🔍" + "=" * 80)
    print("🔍 ADVANCED BUG HUNTING - DEEP METRICS ANALYSIS")
    print("=" * 80)
    
    async with aiohttp.ClientSession() as session:
        
        all_tests = []
        
        # TEST CATEGORY 1: Signal Strength Edge Cases
        print("\n📊 CATEGORY 1: SIGNAL STRENGTH EXTREMES")
        print("-" * 50)
        
        signal_edge_cases = [
            # Near-zero signal strength
            {"signal_id": "edge_signal_001", "strategy_id": "EdgeTest", "symbol": "DOGEUSD", "side": "BUY", "signal_strength": 0.0001, "urgency": "normal"},
            # Maximum signal strength  
            {"signal_id": "edge_signal_002", "strategy_id": "EdgeTest", "symbol": "DOGEUSD", "side": "SELL", "signal_strength": 0.9999, "urgency": "urgent"},
            # Exactly 0.5 signal strength
            {"signal_id": "edge_signal_003", "strategy_id": "EdgeTest", "symbol": "DOGEUSD", "side": "BUY", "signal_strength": 0.5000, "urgency": "patient"},
        ]
        
        for i, config in enumerate(signal_edge_cases):
            result = await send_test_signal(session, config, f"SIGNAL_EDGE_{i+1}")
            all_tests.append(result)
            await asyncio.sleep(2)
        
        # TEST CATEGORY 2: Symbol Variations
        print("\n🎯 CATEGORY 2: SYMBOL VARIATIONS")
        print("-" * 50)
        
        symbol_variations = [
            # Different urgency levels for same symbol
            {"signal_id": "sym_var_001", "strategy_id": "SymTest", "symbol": "ADAUSD", "side": "BUY", "signal_strength": 0.7, "urgency": "urgent"},
            {"signal_id": "sym_var_002", "strategy_id": "SymTest", "symbol": "ADAUSD", "side": "SELL", "signal_strength": 0.7, "urgency": "patient"},
            # Test SHIBUSD if available
            {"signal_id": "sym_var_003", "strategy_id": "SymTest", "symbol": "SHIBUSD", "side": "BUY", "signal_strength": 0.8, "urgency": "normal"},
        ]
        
        for i, config in enumerate(symbol_variations):
            result = await send_test_signal(session, config, f"SYMBOL_VAR_{i+1}")
            all_tests.append(result)
            await asyncio.sleep(2)
        
        # TEST CATEGORY 3: Rapid Sequential Orders (testing correlation checks)
        print("\n⚡ CATEGORY 3: RAPID SEQUENTIAL ORDERS")
        print("-" * 50)
        
        # Test rapid orders within correlation window
        for i in range(4):
            config = {
                "signal_id": f"rapid_seq_{i:03d}",
                "strategy_id": f"RapidSeq_{i}",
                "symbol": "DOGEUSD",
                "side": "BUY" if i % 2 == 0 else "SELL",
                "signal_strength": 0.6 + (i * 0.05),
                "urgency": ["urgent", "normal", "patient"][i % 3]
            }
            result = await send_test_signal(session, config, f"RAPID_SEQ_{i+1}")
            all_tests.append(result)
            await asyncio.sleep(1)  # Short delay to test rate limiting
        
        # TEST CATEGORY 4: Large Batch Testing (looking for memory/performance issues)
        print("\n📦 CATEGORY 4: BATCH PROCESSING TEST")
        print("-" * 50)
        
        batch_tasks = []
        for i in range(8):
            config = {
                "signal_id": f"batch_{i:03d}",
                "strategy_id": f"BatchTest_{i}",
                "symbol": "DOGEUSD",
                "side": "BUY" if i < 4 else "SELL",
                "signal_strength": 0.5 + (i * 0.05),
                "urgency": ["urgent", "normal", "patient"][i % 3]
            }
            task = asyncio.create_task(send_test_signal(session, config, f"BATCH_{i+1}"))
            batch_tasks.append(task)
        
        batch_results = await asyncio.gather(*batch_tasks, return_exceptions=True)
        all_tests.extend([r for r in batch_results if isinstance(r, dict)])
        
        # Wait for processing
        print("\n⏳ WAITING FOR ORDER PROCESSING...")
        print("   Monitoring server logs for trade lifecycle metrics...")
        await asyncio.sleep(20)
        
        return all_tests

async def check_server_health():
    """Check server health endpoints for any issues"""
    
    print("\n🏥 SERVER HEALTH CHECK")
    print("-" * 30)
    
    health_endpoints = [
        ("/api/system/health", "System Health"),
        ("/metrics", "Prometheus Metrics"),
        ("/api/market/DOGEUSD", "Market Data")
    ]
    
    async with aiohttp.ClientSession() as session:
        for endpoint, name in health_endpoints:
            try:
                async with session.get(f"{BASE_URL}{endpoint}", timeout=5) as response:
                    print(f"   {name}: HTTP {response.status}")
                    if response.status != 200:
                        text = await response.text()
                        print(f"      Error: {text[:100]}...")
            except Exception as e:
                print(f"   {name}: ❌ {e}")

async def main():
    """Main advanced bug hunting routine"""
    
    print(f"\n🕐 Advanced Bug Hunt Started: {datetime.now(timezone.utc).isoformat()}")
    
    # Check server health first
    await check_server_health()
    
    # Run advanced test suite
    test_results = await advanced_bug_hunting_suite()
    
    # Analyze metrics in detail
    suspicious_count = await analyze_prometheus_metrics()
    
    # Summary with analysis
    print("\n" + "=" * 80)
    print("📋 ADVANCED BUG HUNTING SUMMARY")
    print("=" * 80)
    
    # Analyze results by category
    successful_tests = [r for r in test_results if r.get('status') == 200]
    failed_tests = [r for r in test_results if r.get('status') != 200]
    error_tests = [r for r in test_results if 'error' in r]
    
    print(f"🧪 Total tests run: {len(test_results)}")
    print(f"✅ Successful: {len(successful_tests)}")
    print(f"❌ Failed: {len(failed_tests)}")  
    print(f"💥 Errors: {len(error_tests)}")
    
    # Response time analysis
    response_times = [r.get('response_time', 0) for r in test_results if 'response_time' in r]
    if response_times:
        avg_time = sum(response_times) / len(response_times)
        max_time = max(response_times)
        min_time = min(response_times)
        print(f"⏱️  Response times: {min_time:.3f}s min, {avg_time:.3f}s avg, {max_time:.3f}s max")
        
        # Flag slow responses
        slow_responses = [r for r in test_results if r.get('response_time', 0) > 5.0]
        if slow_responses:
            print(f"🐌 Slow responses (>5s): {len(slow_responses)}")
    
    if suspicious_count > 0:
        print(f"⚠️  Prometheus issues: {suspicious_count}")
    elif suspicious_count == 0:
        print("✅ No Prometheus issues found")
    
    # Error pattern analysis
    if failed_tests:
        print(f"\n❌ FAILURE ANALYSIS:")
        failure_reasons = {}
        for test in failed_tests:
            reason = "Unknown"
            if isinstance(test.get('response'), str):
                try:
                    resp_data = json.loads(test['response'])
                    reason = resp_data.get('error', resp_data.get('reason', 'Unknown'))[:50]
                except:
                    reason = test['response'][:50]
            
            failure_reasons[reason] = failure_reasons.get(reason, 0) + 1
        
        for reason, count in failure_reasons.items():
            print(f"   • {reason}: {count} times")
    
    print(f"\n🕐 Advanced Bug Hunt Completed: {datetime.now(timezone.utc).isoformat()}")
    print("\n💡 IMPORTANT: Check server logs for '📊 TRADE LIFECYCLE METRICS' prints!")
    print("   Look for suspicious values in:")
    print("   • Fill prices (negative, zero, extreme)")
    print("   • Quantities (fractional issues, zero)")  
    print("   • Timing anomalies")
    print("   • Status inconsistencies")

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n🛑 Advanced bug hunting interrupted by user")
    except Exception as e:
        print(f"❌ Advanced bug hunting failed: {e}")
        import traceback
        traceback.print_exc()