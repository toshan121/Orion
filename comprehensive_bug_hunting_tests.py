#!/usr/bin/env python3
"""
COMPREHENSIVE BUG HUNTING TESTS
Run multiple test scenarios and examine metrics prints for suspicious values

Focus Areas:
1. Edge case values (very large, very small, negative)  
2. Concurrent order scenarios
3. Market data edge cases
4. Error conditions that might expose issues
5. Examine Prometheus metrics for anomalies
"""

import asyncio
import aiohttp
import time
import json
import random
from datetime import datetime, timezone
from concurrent.futures import ThreadPoolExecutor
import threading

BASE_URL = "http://localhost:8000"

async def send_signal(session, signal_data, test_name):
    """Send signal and capture response time"""
    start_time = time.time()
    try:
        async with session.post(f"{BASE_URL}/api/signal", json=signal_data, timeout=10) as response:
            response_time = time.time() - start_time
            response_text = await response.text()
            
            print(f"🧪 {test_name}")
            print(f"   Status: {response.status}")
            print(f"   Response time: {response_time:.3f}s")
            
            if response.status == 200:
                result = json.loads(response_text)
                print(f"   Order ID: {result.get('order_id', 'N/A')}")
                print(f"   Initial Price: ${result.get('initial_price', 0):.6f}")
            else:
                print(f"   Error: {response_text}")
            print()
            
            return {
                'test_name': test_name,
                'status': response.status,
                'response_time': response_time,
                'response': response_text
            }
            
    except Exception as e:
        print(f"❌ {test_name} FAILED: {e}")
        return {'test_name': test_name, 'error': str(e)}

async def bug_hunting_test_suite():
    """Run comprehensive bug hunting tests"""
    
    print("🔍" + "=" * 80)
    print("🐛 COMPREHENSIVE BUG HUNTING TEST SUITE")
    print("   Looking for suspicious values in metrics prints")
    print("=" * 80 + "\n")
    
    async with aiohttp.ClientSession() as session:
        
        tests = []
        
        # TEST 1: Edge Case Values
        print("📊 TEST 1: EDGE CASE VALUES")
        print("-" * 40)
        
        edge_cases = [
            # Very small values
            {
                "signal_id": "edge_tiny_001", 
                "strategy_id": "TinyValueTest",
                "symbol": "DOGEUSD", 
                "side": "BUY", 
                "signal_strength": 0.001,
                "urgency": "normal"
            },
            # Very large signal strength
            {
                "signal_id": "edge_huge_001",
                "strategy_id": "HugeValueTest", 
                "symbol": "DOGEUSD",
                "side": "SELL",
                "signal_strength": 0.999,
                "urgency": "urgent"  
            },
            # Different symbols
            {
                "signal_id": "edge_btc_001",
                "strategy_id": "BTCTest",
                "symbol": "BTCUSD",
                "side": "BUY", 
                "signal_strength": 0.75,
                "urgency": "patient"
            }
        ]
        
        for i, signal in enumerate(edge_cases):
            result = await send_signal(session, signal, f"EDGE_CASE_{i+1}")
            tests.append(result)
            await asyncio.sleep(1)  # Space out requests
        
        # TEST 2: Rapid Fire Orders
        print("⚡ TEST 2: RAPID FIRE ORDERS")
        print("-" * 40)
        
        rapid_fire_tasks = []
        for i in range(5):
            signal = {
                "signal_id": f"rapid_{i:03d}",
                "strategy_id": f"RapidFire_{i}",
                "symbol": "DOGEUSD",
                "side": "BUY" if i % 2 == 0 else "SELL",
                "signal_strength": 0.5 + (i * 0.1),
                "urgency": ["urgent", "normal", "patient"][i % 3]
            }
            task = asyncio.create_task(send_signal(session, signal, f"RAPID_{i+1}"))
            rapid_fire_tasks.append(task)
        
        rapid_results = await asyncio.gather(*rapid_fire_tasks, return_exceptions=True)
        tests.extend([r for r in rapid_results if isinstance(r, dict)])
        
        print("⏰ Waiting for orders to process...")
        await asyncio.sleep(10)  # Let orders process
        
        # TEST 3: Market Data Stress  
        print("📈 TEST 3: DIFFERENT SYMBOLS STRESS")
        print("-" * 40)
        
        symbols = ["DOGEUSD", "BTCUSD", "ETHUSD", "ADAUSD", "SOLUSD"]
        symbol_tasks = []
        
        for symbol in symbols:
            signal = {
                "signal_id": f"symbol_{symbol.lower()}",
                "strategy_id": f"Symbol_{symbol}",
                "symbol": symbol,
                "side": "BUY",
                "signal_strength": 0.6 + random.uniform(-0.1, 0.1),
                "urgency": "normal"
            }
            task = asyncio.create_task(send_signal(session, signal, f"SYMBOL_{symbol}"))
            symbol_tasks.append(task)
        
        symbol_results = await asyncio.gather(*symbol_tasks, return_exceptions=True)
        tests.extend([r for r in symbol_results if isinstance(r, dict)])
        
        await asyncio.sleep(5)
        
        # TEST 4: Error Condition Tests
        print("💥 TEST 4: ERROR CONDITIONS")
        print("-" * 40)
        
        error_tests = [
            # Invalid symbol
            {
                "signal_id": "error_symbol",
                "strategy_id": "ErrorTest",
                "symbol": "FAKECOIN", 
                "side": "BUY",
                "signal_strength": 0.5,
                "urgency": "normal"
            },
            # Invalid side
            {
                "signal_id": "error_side",
                "strategy_id": "ErrorTest",
                "symbol": "DOGEUSD",
                "side": "INVALID_SIDE",
                "signal_strength": 0.5, 
                "urgency": "normal"
            }
        ]
        
        for i, signal in enumerate(error_tests):
            result = await send_signal(session, signal, f"ERROR_{i+1}")
            tests.append(result)
            await asyncio.sleep(1)
    
    return tests

async def analyze_metrics():
    """Fetch and analyze current Prometheus metrics for suspicious values"""
    
    print("📊 ANALYZING PROMETHEUS METRICS FOR SUSPICIOUS VALUES")
    print("=" * 60)
    
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(f"{BASE_URL}/metrics", timeout=10) as response:
                if response.status == 200:
                    metrics_text = await response.text()
                    metrics_lines = metrics_text.split('\n')
                    
                    # Look for trading-specific metrics
                    suspicious_patterns = []
                    key_metrics = {}
                    
                    for line in metrics_lines:
                        if line.strip() and not line.startswith('#'):
                            # Check for suspicious values
                            if 'orion_' in line:
                                # Look for extreme values
                                if 'inf' in line.lower() or 'nan' in line.lower():
                                    suspicious_patterns.append(f"⚠️  INFINITY/NAN: {line}")
                                elif any(val in line for val in ['1e+', '1e-', '-1e']):
                                    suspicious_patterns.append(f"⚠️  SCIENTIFIC NOTATION: {line}")
                                elif line.endswith(' 0') or line.endswith(' 0.0'):
                                    # Many zeros might indicate missing data
                                    if 'orion_orders_total' in line or 'orion_memory_usage' in line:
                                        key_metrics[line.split('{')[0]] = line
                                else:
                                    # Collect key metrics
                                    if any(metric in line for metric in ['orion_orders_total', 'orion_memory_usage', 'orion_system_uptime']):
                                        key_metrics[line.split('{')[0]] = line
                    
                    print("🔍 KEY METRICS FOUND:")
                    for metric_name, line in key_metrics.items():
                        print(f"   {line}")
                    
                    if suspicious_patterns:
                        print(f"\n⚠️  SUSPICIOUS VALUES DETECTED ({len(suspicious_patterns)}):")
                        for pattern in suspicious_patterns:
                            print(f"   {pattern}")
                    else:
                        print("\n✅ NO SUSPICIOUS VALUES DETECTED")
                    
                    return len(suspicious_patterns)
                    
                else:
                    print(f"❌ Failed to fetch metrics: HTTP {response.status}")
                    return -1
                    
    except Exception as e:
        print(f"❌ Metrics analysis failed: {e}")
        return -1

def wait_for_order_completions():
    """Wait for orders to complete and watch logs"""
    print("\n⏳ WAITING FOR ORDER COMPLETIONS...")
    print("   Monitoring logs for trade lifecycle metrics prints...")
    print("   (Check server output for 📊 TRADE LIFECYCLE METRICS)")
    time.sleep(30)  # Give time for orders to fill and metrics to print

async def main():
    """Main bug hunting routine"""
    
    print(f"\n🕐 Bug Hunting Started: {datetime.now(timezone.utc).isoformat()}")
    
    # Run test suite
    test_results = await bug_hunting_test_suite()
    
    # Wait for orders to process 
    wait_for_order_completions()
    
    # Analyze metrics
    suspicious_count = await analyze_metrics()
    
    # Summary
    print("\n" + "=" * 80)
    print("📋 BUG HUNTING SUMMARY")
    print("=" * 80)
    print(f"🧪 Tests run: {len(test_results)}")
    
    success_count = len([r for r in test_results if r.get('status') == 200])
    error_count = len([r for r in test_results if r.get('status') != 200])
    
    print(f"✅ Successful: {success_count}")
    print(f"❌ Errors: {error_count}")
    
    if suspicious_count > 0:
        print(f"⚠️  Suspicious metrics: {suspicious_count}")
    elif suspicious_count == 0:
        print("✅ No suspicious metrics found")
    
    # Show response times
    response_times = [r.get('response_time', 0) for r in test_results if 'response_time' in r]
    if response_times:
        avg_time = sum(response_times) / len(response_times)
        max_time = max(response_times)
        print(f"⏱️  Avg response time: {avg_time:.3f}s")
        print(f"⏱️  Max response time: {max_time:.3f}s")
    
    print(f"\n🕐 Bug Hunting Completed: {datetime.now(timezone.utc).isoformat()}")
    print("\n💡 CHECK SERVER LOGS for '📊 TRADE LIFECYCLE METRICS' prints!")
    print("   Look for suspicious values in Symbol, Price, Quantity, etc.")

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n🛑 Bug hunting interrupted by user")
    except Exception as e:
        print(f"❌ Bug hunting failed: {e}")