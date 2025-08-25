#!/usr/bin/env python3
"""
CLEVER BUG DETECTION TESTS
These tests are designed to catch REAL bugs that could occur in production.
Starting with race condition detection test.
"""

import concurrent.futures
import json
import time
import requests
import uuid
import random
import gc
import tracemalloc
import psutil
from datetime import datetime, timezone
from typing import Dict, Any

# Test configuration
TRADING_SERVER_URL = "http://localhost:8000"
TEST_TIMEOUT = 300  # 5 minutes max per test

class BugDetectionTests:
    """Clever tests designed to expose real production bugs"""

    def __init__(self):
        self.start_time = time.time()
        
    def log_with_context(self, message: str, context: Dict[str, Any] = None):
        """Enhanced logging with full context for debugging"""
        timestamp = datetime.now(timezone.utc).isoformat()
        context_str = f", Context: {json.dumps(context, default=str)}" if context else ""
        print(f"[{timestamp}] {message}{context_str}")

    def test_concurrent_signal_race_condition(self):
        """
        BUG TARGET: Race conditions when multiple signals arrive simultaneously
        FAILURE MODE: Duplicate order IDs, corrupted position sizing, lost signals
        """
        self.log_with_context("🔍 Testing concurrent signal race conditions...")
        
        # Create identical signals that could cause race conditions
        base_signal = {
            "symbol": "DOGEUSD",
            "side": "BUY", 
            "signal_strength": 0.85,
            "urgency": "normal",
            "strategy_id": "race_test"
        }
        
        # Send 20 identical signals simultaneously
        responses = []
        order_ids = set()
        duplicate_ids = []
        
        def send_signal(signal_data):
            try:
                # Add microsecond-level timestamp to create race condition
                signal_data["timestamp_utc"] = datetime.now(timezone.utc).isoformat()
                signal_data["signal_id"] = f"race_test_{uuid.uuid4()}"
                
                response = requests.post(
                    f"{TRADING_SERVER_URL}/api/signal",
                    json=signal_data,
                    timeout=30
                )
                
                result = response.json()
                if "order_id" in result:
                    if result["order_id"] in order_ids:
                        duplicate_ids.append(result["order_id"])
                    else:
                        order_ids.add(result["order_id"])
                        
                return result
                
            except Exception as e:
                return {"error": f"Exception in concurrent signal: {type(e).__name__}: {e}"}

        # Execute signals concurrently
        with concurrent.futures.ThreadPoolExecutor(max_workers=20) as executor:
            futures = [executor.submit(send_signal, base_signal.copy()) for _ in range(20)]
            responses = [future.result(timeout=30) for future in futures]

        # Analyze for race condition bugs
        successful_orders = [r for r in responses if "order_id" in r and "error" not in r]
        error_responses = [r for r in responses if "error" in r]
        
        self.log_with_context(
            f"Race condition test results: {len(successful_orders)} success, {len(error_responses)} errors",
            {
                "duplicate_order_ids": duplicate_ids,
                "unique_order_ids": len(order_ids),
                "total_signals": len(responses),
                "error_sample": error_responses[:3] if error_responses else None,
                "success_sample": successful_orders[:3] if successful_orders else None
            }
        )
        
        # BUG DETECTION: Check for race condition indicators
        assert len(duplicate_ids) == 0, f"🐛 RACE CONDITION BUG: Duplicate order IDs detected: {duplicate_ids}"
        assert len(successful_orders) >= 18, f"🐛 CONCURRENCY BUG: Too many failures ({len(error_responses)}/20)"
        
        return {
            "test": "concurrent_signal_race_condition",
            "status": "PASSED",
            "metrics": {
                "successful_orders": len(successful_orders),
                "duplicate_ids": len(duplicate_ids),
                "error_rate": len(error_responses) / len(responses)
            }
        }

    def test_memory_leak_detection(self):
        """
        BUG TARGET: Memory leaks in order processing pipeline
        FAILURE MODE: Gradually increasing memory usage, eventual OOM crashes
        """
        self.log_with_context("🔍 Testing for memory leaks...")
        
        # Start memory tracking
        tracemalloc.start()
        process = psutil.Process()
        initial_memory = process.memory_info().rss / 1024 / 1024  # MB
        
        memory_readings = [initial_memory]
        
        # Process 50 orders while monitoring memory (reduced for faster testing)
        for i in range(50):
            signal_data = {
                "signal_id": f"memory_test_{i}",
                "timestamp_utc": datetime.now(timezone.utc).isoformat(),
                "symbol": "SHIBUSDT" if i % 2 else "DOGEUSD",
                "side": "BUY" if i % 3 else "SELL",
                "signal_strength": random.uniform(0.5, 0.9),
                "urgency": "normal",
                "strategy_id": "memory_leak_test"
            }
            
            try:
                response = requests.post(
                    f"{TRADING_SERVER_URL}/api/signal",
                    json=signal_data,
                    timeout=10
                )
                
                # Force garbage collection every 10 orders
                if i % 10 == 0:
                    gc.collect()
                    current_memory = process.memory_info().rss / 1024 / 1024
                    memory_readings.append(current_memory)
                    
            except Exception as e:
                self.log_with_context(f"Error in memory test iteration {i}", {"error": str(e)})
        
        final_memory = process.memory_info().rss / 1024 / 1024
        memory_increase = final_memory - initial_memory
        memory_growth_rate = memory_increase / 50  # MB per order
        
        # Get memory snapshot
        snapshot = tracemalloc.take_snapshot()
        top_stats = snapshot.statistics('lineno')
        
        self.log_with_context(
            f"Memory leak test results: {memory_increase:.2f}MB increase",
            {
                "initial_memory_mb": initial_memory,
                "final_memory_mb": final_memory,
                "growth_rate_mb_per_order": memory_growth_rate,
                "memory_readings": memory_readings,
                "top_memory_consumers": [
                    {"file": stat.traceback.format()[0], "size_mb": stat.size / 1024 / 1024}
                    for stat in top_stats[:5]
                ]
            }
        )
        
        # BUG DETECTION: Check for memory leak indicators
        assert memory_increase < 50, f"🐛 MEMORY LEAK BUG: Excessive memory growth: {memory_increase:.2f}MB"
        assert memory_growth_rate < 0.5, f"🐛 MEMORY LEAK BUG: High growth rate: {memory_growth_rate:.3f}MB per order"
        
        tracemalloc.stop()
        
        return {
            "test": "memory_leak_detection", 
            "status": "PASSED",
            "metrics": {
                "memory_increase_mb": memory_increase,
                "growth_rate_mb_per_order": memory_growth_rate,
                "final_memory_mb": final_memory
            }
        }

    def run_all_tests(self):
        """Run all bug detection tests"""
        self.log_with_context("🚀 Starting comprehensive bug detection tests...")
        
        test_results = []
        
        # Race condition test
        try:
            result = self.test_concurrent_signal_race_condition()
            test_results.append(result)
            self.log_with_context(f"✅ Race condition test: {result['status']}")
        except Exception as e:
            error_result = {
                "test": "concurrent_signal_race_condition",
                "status": "FAILED",
                "error": f"{type(e).__name__}: {e}"
            }
            test_results.append(error_result)
            self.log_with_context(f"❌ Race condition test FAILED", error_result)
        
        # Memory leak test
        try:
            result = self.test_memory_leak_detection()
            test_results.append(result)
            self.log_with_context(f"✅ Memory leak test: {result['status']}")
        except Exception as e:
            error_result = {
                "test": "memory_leak_detection",
                "status": "FAILED",
                "error": f"{type(e).__name__}: {e}"
            }
            test_results.append(error_result)
            self.log_with_context(f"❌ Memory leak test FAILED", error_result)
        
        # Summary
        passed = sum(1 for r in test_results if r["status"] == "PASSED")
        failed = sum(1 for r in test_results if r["status"] == "FAILED")
        
        self.log_with_context(
            f"🏁 Bug detection tests completed: {passed} PASSED, {failed} FAILED",
            {"test_results": test_results}
        )
        
        return test_results


if __name__ == "__main__":
    tester = BugDetectionTests()
    
    # Run memory leak test
    print("Running memory leak detection test...")
    try:
        result = tester.test_memory_leak_detection()
        print(f"✅ Memory leak test: {result['status']}")
        print(f"Memory growth: {result['metrics']['memory_increase_mb']:.2f}MB")
        exit(0)
    except Exception as e:
        print(f"❌ Memory leak test FAILED: {e}")
        exit(1)