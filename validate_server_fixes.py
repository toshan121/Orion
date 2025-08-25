#!/usr/bin/env python3
"""
SERVER FIXES VALIDATION TEST
Tests the server stability fixes with monitoring of resource usage
"""

import asyncio
import requests
import json
import time
from datetime import datetime
from typing import List, Dict, Any

BASE_URL = "http://localhost:8000"

class ServerValidationTest:
    def __init__(self):
        self.results = {
            "orders_placed": [],
            "health_snapshots": [],
            "performance_metrics": {},
            "start_time": None,
            "end_time": None,
            "test_passed": False
        }
        self.placed_order_ids = []
        
    def log_event(self, event_type: str, data: Dict[Any, Any]):
        """Log test events"""
        print(f"📊 {event_type}: {json.dumps(data, indent=2)}")
        
    def get_system_health(self) -> Dict:
        """Get system health metrics"""
        try:
            response = requests.get(f"{BASE_URL}/api/system/health", timeout=10)
            return response.json() if response.status_code == 200 else {}
        except Exception as e:
            return {"error": str(e)}
    
    def place_test_order(self, order_num: int) -> Dict:
        """Place a single test order"""
        signal = {
            "symbol": "DOGEUSD",
            "side": "BUY" if order_num % 2 == 0 else "SELL",
            "signal_strength": 0.4,
            "urgency": "normal",
            "strategy_id": f"validation_test_{order_num}_{int(time.time())}"
        }
        
        try:
            start_time = time.time()
            response = requests.post(f"{BASE_URL}/api/signal", json=signal, timeout=30)
            response_time = time.time() - start_time
            
            result = {
                "order_num": order_num,
                "success": response.status_code == 200,
                "response_time": response_time,
                "timestamp": datetime.now().isoformat()
            }
            
            if result["success"]:
                data = response.json()
                result["order_id"] = data.get("order_id")
                if result["order_id"]:
                    self.placed_order_ids.append(result["order_id"])
                    
            return result
            
        except Exception as e:
            return {
                "order_num": order_num,
                "success": False,
                "error": str(e),
                "timestamp": datetime.now().isoformat()
            }
    
    def cleanup_orders(self):
        """Cancel all test orders"""
        for order_id in self.placed_order_ids:
            try:
                requests.post(f"{BASE_URL}/api/orders/{order_id}/cancel", timeout=10)
                print(f"🧹 Cancelled {order_id}")
            except:
                pass
    
    async def run_validation_test(self):
        """Run the validation test"""
        print("🚀 SERVER STABILITY VALIDATION TEST")
        print("=" * 50)
        
        self.results["start_time"] = datetime.now().isoformat()
        
        # Get initial health
        initial_health = self.get_system_health()
        self.results["health_snapshots"].append(("initial", initial_health))
        self.log_event("INITIAL_HEALTH", initial_health)
        
        # Test parameters - focused on the critical failure point
        target_orders = 100  # Test beyond the previous failure point of ~88
        
        print(f"📊 Placing {target_orders} orders to test stability fixes...")
        
        successful_orders = 0
        failed_orders = 0
        
        for i in range(1, target_orders + 1):
            print(f"  Order {i}/{target_orders}:", end=" ", flush=True)
            
            # Place order
            result = self.place_test_order(i)
            self.results["orders_placed"].append(result)
            
            if result["success"]:
                successful_orders += 1
                print(f"✅ {result.get('response_time', 0):.2f}s")
            else:
                failed_orders += 1
                print(f"❌ {result.get('error', 'Failed')}")
            
            # Monitor health every 20 orders
            if i % 20 == 0:
                health = self.get_system_health()
                self.results["health_snapshots"].append((f"order_{i}", health))
                
                print(f"📊 Health check at order {i}:")
                print(f"   Active tasks: {health.get('resources', {}).get('active_monitoring_tasks', 0)}")
                print(f"   Memory: {health.get('system', {}).get('memory_mb', 0)}MB")
                print(f"   Status: {health.get('status', 'unknown')}")
                
                # Check for warnings
                warnings = health.get('warnings', [])
                if warnings:
                    print(f"   ⚠️  Warnings: {warnings}")
            
            # Brief delay to not overwhelm the server
            await asyncio.sleep(0.5)
        
        # Final health check
        final_health = self.get_system_health()
        self.results["health_snapshots"].append(("final", final_health))
        self.log_event("FINAL_HEALTH", final_health)
        
        # Calculate metrics
        self.results["performance_metrics"] = {
            "total_orders": target_orders,
            "successful_orders": successful_orders,
            "failed_orders": failed_orders,
            "success_rate": (successful_orders / target_orders) * 100,
            "initial_memory_mb": initial_health.get('system', {}).get('memory_mb', 0),
            "final_memory_mb": final_health.get('system', {}).get('memory_mb', 0),
            "memory_growth_mb": final_health.get('system', {}).get('memory_mb', 0) - initial_health.get('system', {}).get('memory_mb', 0),
            "initial_tasks": initial_health.get('resources', {}).get('active_monitoring_tasks', 0),
            "final_tasks": final_health.get('resources', {}).get('active_monitoring_tasks', 0)
        }
        
        self.results["end_time"] = datetime.now().isoformat()
        
        # Determine if test passed
        metrics = self.results["performance_metrics"]
        self.results["test_passed"] = (
            metrics["success_rate"] >= 80 and  # At least 80% success
            metrics["memory_growth_mb"] < 100 and  # Less than 100MB growth
            final_health.get("status") != "error" and  # Server still healthy
            metrics["final_tasks"] < 150  # Reasonable task count
        )
        
        print("\n" + "=" * 50)
        print("📊 VALIDATION TEST RESULTS")
        print("=" * 50)
        print(f"Orders placed: {metrics['total_orders']}")
        print(f"Successful: {metrics['successful_orders']} ({metrics['success_rate']:.1f}%)")
        print(f"Failed: {metrics['failed_orders']}")
        print(f"Memory growth: {metrics['memory_growth_mb']:.1f}MB")
        print(f"Active tasks: {metrics['initial_tasks']} → {metrics['final_tasks']}")
        print(f"Server status: {final_health.get('status', 'unknown')}")
        
        if self.results["test_passed"]:
            print("\n🎉 TEST PASSED - Server stability fixes are working!")
        else:
            print("\n❌ TEST FAILED - Server stability issues remain")
            
        print(f"\nServer health endpoint: {BASE_URL}/api/system/health")
        
        # Cleanup
        print(f"\n🧹 Cleaning up {len(self.placed_order_ids)} test orders...")
        self.cleanup_orders()
        
        return self.results["test_passed"]

async def main():
    test = ServerValidationTest()
    success = await test.run_validation_test()
    return 0 if success else 1

if __name__ == "__main__":
    import sys
    result = asyncio.run(main())
    sys.exit(result)