#!/usr/bin/env python3
"""
TEST ORDER MONITOR ENDPOINTS
Verifies all Order Monitor endpoints work correctly
"""

import requests
import json
import time
from datetime import datetime
from dotenv import load_dotenv
load_dotenv()

BASE_URL = "http://localhost:8000"

class OrderMonitorEndpointTest:
    def __init__(self):
        self.results = {}
        self.failures = []
        
    def test_order_adjustments(self) -> bool:
        """Test GET /api/monitor/adjustments"""
        print("\n1. Testing Order Adjustments endpoint...")
        try:
            response = requests.get(f"{BASE_URL}/api/monitor/adjustments", timeout=15)
            if response.status_code != 200:
                print(f"  ❌ Status: {response.status_code}")
                return False
                
            data = response.json()
            required_fields = ['adjustments', 'statistics', 'active_monitoring', 'timestamp']
            for field in required_fields:
                if field not in data:
                    print(f"  ❌ Missing field: {field}")
                    return False
            
            stats = data['statistics']
            active = data['active_monitoring']
            adjustments = data['adjustments']
            
            print(f"  ✅ Total adjustments (7 days): {stats['total_adjustments']}")
            print(f"  ✅ Success rate: {stats['success_rate_pct']:.1f}%")
            print(f"  ✅ Currently monitored: {active['currently_monitored']}")
            print(f"  ✅ Monitor enabled: {active['monitor_enabled']}")
            
            # Show adjustment breakdown
            if stats.get('by_reason'):
                print(f"  📊 Adjustments by reason:")
                for reason, count in stats['by_reason'].items():
                    print(f"    - {reason}: {count}")
            
            # Show some recent adjustments
            if adjustments:
                print(f"  📊 Recent adjustments:")
                for adj in adjustments[:3]:  # Show first 3
                    symbol = adj.get('symbol', 'N/A')
                    reason = adj.get('reason', 'N/A')
                    success = "✅" if adj.get('success', False) else "❌"
                    print(f"    {success} {symbol}: {reason}")
            
            return True
            
        except Exception as e:
            print(f"  ❌ Error: {e}")
            return False
    
    def test_monitor_performance(self) -> bool:
        """Test GET /api/monitor/performance"""
        print("\n2. Testing Monitor Performance endpoint...")
        try:
            response = requests.get(f"{BASE_URL}/api/monitor/performance", timeout=15)
            if response.status_code != 200:
                print(f"  ❌ Status: {response.status_code}")
                return False
                
            data = response.json()
            required_fields = ['performance_metrics', 'monitoring_effectiveness', 'current_state', 'time_period']
            for field in required_fields:
                if field not in data:
                    print(f"  ❌ Missing field: {field}")
                    return False
            
            perf = data['performance_metrics']
            effectiveness = data['monitoring_effectiveness']
            current = data['current_state']
            
            print(f"  ✅ Monitored orders: {perf['monitored_orders']}")
            print(f"  ✅ Fill rate: {perf['fill_rate_pct']:.1f}%")
            print(f"  ✅ Avg fill time: {perf['avg_fill_time_seconds']:.1f}s")
            print(f"  ✅ Adjustment rate: {perf['adjustment_rate_pct']:.1f}%")
            print(f"  ✅ Total adjustments: {perf['total_adjustments']}")
            print(f"  ✅ Active monitors: {current['active_monitors']}")
            
            # Show effectiveness metrics
            print(f"  📊 Monitoring effectiveness:")
            print(f"    - Orders requiring adjustments: {effectiveness['orders_requiring_adjustments']}")
            print(f"    - Successful fills after adjustment: {effectiveness['successful_fills_after_adjustment']}")
            print(f"    - Timeout rate: {effectiveness['timeout_rate_pct']:.1f}%")
            
            return True
            
        except Exception as e:
            print(f"  ❌ Error: {e}")
            return False
    
    def test_active_monitoring(self) -> bool:
        """Test GET /api/monitor/active"""
        print("\n3. Testing Active Monitoring endpoint...")
        try:
            response = requests.get(f"{BASE_URL}/api/monitor/active", timeout=15)
            if response.status_code != 200:
                print(f"  ❌ Status: {response.status_code}")
                return False
                
            data = response.json()
            required_fields = ['active_monitoring', 'summary', 'monitor_status', 'timestamp']
            for field in required_fields:
                if field not in data:
                    print(f"  ❌ Missing field: {field}")
                    return False
            
            active_sessions = data['active_monitoring']
            summary = data['summary']
            status = data['monitor_status']
            
            print(f"  ✅ Total active sessions: {summary['total_active']}")
            print(f"  ✅ Symbols monitored: {summary['symbols_monitored']}")
            print(f"  ✅ Total adjustments: {summary['total_adjustments']}")
            print(f"  ✅ Monitor enabled: {status['enabled']}")
            print(f"  ✅ Thread running: {status['thread_running']}")
            
            # Show some active monitoring sessions
            if active_sessions:
                print(f"  📊 Active monitoring sessions:")
                for session in active_sessions[:3]:  # Show first 3
                    symbol = session.get('symbol', 'N/A')
                    side = session.get('side', 'N/A')
                    filled = session.get('filled_qty', 0)
                    adjustments = session.get('adjustments_made', 0)
                    print(f"    - {symbol} {side}: {filled} filled, {adjustments} adjustments")
            else:
                print(f"  ℹ️  No active monitoring sessions")
            
            return True
            
        except Exception as e:
            print(f"  ❌ Error: {e}")
            return False
    
    def test_force_adjustment(self) -> bool:
        """Test POST /api/monitor/force-adjust/{order_id}"""
        print("\n4. Testing Force Adjustment endpoint...")
        try:
            # First try to get an active order to test with
            active_response = requests.get(f"{BASE_URL}/api/monitor/active", timeout=10)
            test_order_id = None
            
            if active_response.status_code == 200:
                active_data = active_response.json()
                active_sessions = active_data.get('active_monitoring', [])
                if active_sessions:
                    test_order_id = active_sessions[0]['order_id']
                    print(f"  ℹ️  Testing with active order: {test_order_id}")
            
            if not test_order_id:
                # No active orders, test with a non-existent order
                test_order_id = "nonexistent-order-id"
                print(f"  ℹ️  No active orders, testing with non-existent order")
            
            response = requests.post(f"{BASE_URL}/api/monitor/force-adjust/{test_order_id}", timeout=15)
            
            if response.status_code == 404:
                # Expected for non-existent order
                print(f"  ✅ Endpoint correctly returned 404 for non-existent order")
                return True
            elif response.status_code == 400:
                # Order exists but not active
                data = response.json()
                print(f"  ✅ Endpoint correctly returned 400: {data.get('error', 'Order not active')}")
                return True
            elif response.status_code == 200:
                # Adjustment was attempted
                data = response.json()
                required_fields = ['order_id', 'symbol', 'adjustment_applied', 'timestamp']
                for field in required_fields:
                    if field not in data:
                        print(f"  ❌ Missing field: {field}")
                        return False
                
                print(f"  ✅ Force adjustment tested for {data['order_id']}")
                print(f"  ✅ Symbol: {data['symbol']}")
                print(f"  ✅ Adjustment applied: {data['adjustment_applied']}")
                
                if data['adjustment_applied']:
                    print(f"  ✅ New price: ${data.get('new_price', 0):.4f}")
                    print(f"  ✅ Market price: ${data.get('current_market_price', 0):.4f}")
                else:
                    print(f"  ℹ️  Reason: {data.get('reason', 'Unknown')}")
                
                return True
            else:
                print(f"  ❌ Status: {response.status_code}")
                return False
            
        except Exception as e:
            print(f"  ❌ Error: {e}")
            return False
    
    def run_all_tests(self) -> bool:
        """Run all Order Monitor endpoint tests"""
        print("\n" + "="*60)
        print("ORDER MONITOR ENDPOINT TESTING")
        print("="*60)
        
        tests = [
            ("Order Adjustments", self.test_order_adjustments),
            ("Monitor Performance", self.test_monitor_performance),
            ("Active Monitoring", self.test_active_monitoring),
            ("Force Adjustment", self.test_force_adjustment)
        ]
        
        passed = 0
        total = len(tests)
        
        for test_name, test_func in tests:
            try:
                success = test_func()
                self.results[test_name] = success
                if success:
                    passed += 1
            except Exception as e:
                print(f"\n❌ {test_name} crashed: {e}")
                self.results[test_name] = False
        
        print(f"\n" + "="*60)
        print("ORDER MONITOR TEST SUMMARY")
        print("="*60)
        
        for test_name, result in self.results.items():
            status = "✅ PASS" if result else "❌ FAIL"
            print(f"{test_name:.<30} {status}")
        
        print("="*60)
        print(f"RESULTS: {passed}/{total} Order Monitor endpoints working")
        
        success = passed == total
        if success:
            print("\n✅ ALL ORDER MONITOR ENDPOINTS WORKING")
        else:
            print(f"\n❌ {total - passed} ORDER MONITOR ENDPOINTS FAILED")
        
        return success

def main():
    """Run Order Monitor endpoint tests"""
    # Check if server is running
    try:
        response = requests.get(f"{BASE_URL}/api/status", timeout=5)
        if response.status_code != 200:
            print("❌ Trading server not responding.")
            return 1
    except:
        print("❌ Trading server not running.")
        return 1
    
    print("🚀 Testing Order Monitor endpoints...")
    test = OrderMonitorEndpointTest()
    success = test.run_all_tests()
    
    return 0 if success else 1

if __name__ == "__main__":
    import sys
    sys.exit(main())