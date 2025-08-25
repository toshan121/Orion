#!/usr/bin/env python3
"""
Production Load Test
Tests system performance under realistic production load
"""

import asyncio
import requests
import json
import time
import concurrent.futures
from datetime import datetime
from typing import Dict, List

BASE_URL = "http://localhost:8000"

def place_order(order_num: int, symbol: str, side: str, algo: str) -> Dict:
    """Place a single order"""
    signal = {
        "symbol": symbol,
        "side": side,
        "signal_strength": 0.5,
        "urgency": algo,
        "strategy_id": f"load_test_{order_num}_{int(time.time())}"
    }
    
    try:
        start_time = time.time()
        response = requests.post(f"{BASE_URL}/api/signal", json=signal, timeout=30)
        response_time = time.time() - start_time
        
        success = response.status_code == 200
        order_id = None
        if success:
            data = response.json()
            order_id = data.get("order_id")
        
        return {
            "order_num": order_num,
            "symbol": symbol,
            "side": side,
            "algorithm": algo,
            "success": success,
            "order_id": order_id,
            "response_time": response_time,
            "status_code": response.status_code,
            "timestamp": datetime.now().isoformat()
        }
    except Exception as e:
        return {
            "order_num": order_num,
            "symbol": symbol,
            "side": side,
            "algorithm": algo,
            "success": False,
            "error": str(e),
            "timestamp": datetime.now().isoformat()
        }

def main():
    """Run production load test"""
    print("=" * 80)
    print("🚀 PRODUCTION LOAD TEST")
    print("=" * 80)
    
    # Test configuration - spread across multiple symbols to avoid risk limits
    symbols = ["DOGEUSD", "ETHUSD", "BTCUSD", "SOLUSD"]
    algorithms = ["urgent", "normal", "patient"]
    orders_per_symbol = 3  # 3 orders per symbol = 12 total per batch
    
    print(f"📊 Configuration:")
    print(f"   Symbols: {symbols}")
    print(f"   Algorithms: {algorithms}")
    print(f"   Orders per symbol: {orders_per_symbol}")
    print(f"   Total orders: {len(symbols) * len(algorithms) * orders_per_symbol}")
    
    results = []
    start_time = time.time()
    
    # Use thread pool for concurrent execution
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as executor:
        futures = []
        order_num = 0
        
        for algo in algorithms:
            for symbol in symbols:
                for _ in range(orders_per_symbol):
                    side = "BUY" if order_num % 2 == 0 else "SELL"
                    future = executor.submit(place_order, order_num, symbol, side, algo)
                    futures.append(future)
                    order_num += 1
        
        print(f"\n🔄 Placing {len(futures)} orders concurrently...")
        
        # Collect results as they complete
        for i, future in enumerate(concurrent.futures.as_completed(futures)):
            result = future.result()
            results.append(result)
            
            status = "✅" if result["success"] else "❌"
            print(f"  {i+1}/{len(futures)}: {status} {result['algorithm'].upper()} {result['symbol']} {result['side']}")
    
    total_time = time.time() - start_time
    
    # Analyze results
    successful = [r for r in results if r["success"]]
    failed = [r for r in results if not r["success"]]
    
    print("\n" + "=" * 80)
    print("📊 LOAD TEST RESULTS")
    print("=" * 80)
    
    print(f"\nPerformance:")
    print(f"  • Total time: {total_time:.2f}s")
    print(f"  • Orders attempted: {len(results)}")
    print(f"  • Successful orders: {len(successful)}")
    print(f"  • Failed orders: {len(failed)}")
    print(f"  • Success rate: {len(successful)/len(results)*100:.1f}%")
    
    if successful:
        response_times = [r["response_time"] for r in successful]
        print(f"  • Average response time: {sum(response_times)/len(response_times):.2f}s")
        print(f"  • Max response time: {max(response_times):.2f}s")
        print(f"  • Min response time: {min(response_times):.2f}s")
    
    # Algorithm breakdown
    print(f"\nAlgorithm Performance:")
    for algo in algorithms:
        algo_results = [r for r in results if r["algorithm"] == algo]
        algo_successful = [r for r in algo_results if r["success"]]
        success_rate = len(algo_successful) / len(algo_results) * 100 if algo_results else 0
        print(f"  • {algo.upper()}: {len(algo_successful)}/{len(algo_results)} ({success_rate:.1f}%)")
    
    # Symbol breakdown  
    print(f"\nSymbol Performance:")
    for symbol in symbols:
        symbol_results = [r for r in results if r["symbol"] == symbol]
        symbol_successful = [r for r in symbol_results if r["success"]]
        success_rate = len(symbol_successful) / len(symbol_results) * 100 if symbol_results else 0
        print(f"  • {symbol}: {len(symbol_successful)}/{len(symbol_results)} ({success_rate:.1f}%)")
    
    # Failure analysis
    if failed:
        print(f"\nFailure Analysis:")
        failure_reasons = {}
        for result in failed:
            reason = result.get("error", "Unknown error")
            if "Too many open orders" in reason:
                reason = "Risk limit: Too many open orders"
            failure_reasons[reason] = failure_reasons.get(reason, 0) + 1
        
        for reason, count in failure_reasons.items():
            print(f"  • {reason}: {count} orders")
    
    # Determine if test passed
    success_threshold = 80.0  # 80% success rate required
    test_passed = (len(successful) / len(results) * 100) >= success_threshold
    
    print("\n" + "=" * 80)
    if test_passed:
        print("🎉 LOAD TEST PASSED - PRODUCTION READY!")
        print(f"   Success rate {len(successful)/len(results)*100:.1f}% meets {success_threshold}% threshold")
    else:
        print("⚠️  LOAD TEST FAILED - NEEDS OPTIMIZATION")
        print(f"   Success rate {len(successful)/len(results)*100:.1f}% below {success_threshold}% threshold")
    print("=" * 80)
    
    # Save detailed report
    report = {
        "timestamp": datetime.now().isoformat(),
        "test_config": {
            "symbols": symbols,
            "algorithms": algorithms, 
            "orders_per_symbol": orders_per_symbol,
            "total_orders": len(results)
        },
        "results": results,
        "performance": {
            "total_time": total_time,
            "successful_orders": len(successful),
            "failed_orders": len(failed),
            "success_rate": len(successful)/len(results)*100,
            "avg_response_time": sum([r["response_time"] for r in successful])/len(successful) if successful else 0
        },
        "test_passed": test_passed
    }
    
    with open("load_test_report.json", "w") as f:
        json.dump(report, f, indent=2)
    
    print(f"\n📄 Detailed report saved to: load_test_report.json")
    
    return 0 if test_passed else 1

if __name__ == "__main__":
    exit(main())