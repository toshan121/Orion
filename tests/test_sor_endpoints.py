#!/usr/bin/env python3
"""
TEST SOR (SMART ORDER ROUTER) ENDPOINTS
Verifies all Smart Order Router endpoints work correctly
"""

import requests
import json
import time
from datetime import datetime
from dotenv import load_dotenv
load_dotenv()

BASE_URL = "http://localhost:8000"

class SOREndpointTest:
    def __init__(self):
        self.results = {}
        self.failures = []
        
    def test_sor_strategies(self) -> bool:
        """Test GET /api/sor/strategies"""
        print("\\n1. Testing SOR Strategies endpoint...")
        try:
            response = requests.get(f"{BASE_URL}/api/sor/strategies", timeout=10)
            if response.status_code != 200:
                print(f"  ❌ Status: {response.status_code}")
                return False
                
            data = response.json()
            required_fields = ['strategies', 'performance_today', 'total_strategies']
            for field in required_fields:
                if field not in data:
                    print(f"  ❌ Missing field: {field}")
                    return False
            
            strategies = data['strategies']
            performance = data['performance_today']
            
            print(f"  ✅ Total strategies: {data['total_strategies']}")
            print(f"  ✅ Strategies available:")
            for strategy, details in strategies.items():
                print(f"    - {strategy}: {details['name']}")
                print(f"      Fill time: {details['avg_fill_time']}")
            
            print(f"  ✅ Performance today:")
            for strategy, perf in performance.items():
                print(f"    - {strategy}: {perf['orders_today']} orders, {perf['fill_rate']:.1f}% fill rate")
            
            return True
            
        except Exception as e:
            print(f"  ❌ Error: {e}")
            return False
    
    def test_sor_performance(self) -> bool:
        """Test GET /api/sor/performance"""
        print("\\n2. Testing SOR Performance endpoint...")
        try:
            response = requests.get(f"{BASE_URL}/api/sor/performance", timeout=10)
            if response.status_code != 200:
                print(f"  ❌ Status: {response.status_code}")
                return False
                
            data = response.json()
            required_fields = ['time_period', 'overall_performance', 'strategy_performance', 'summary']
            for field in required_fields:
                if field not in data:
                    print(f"  ❌ Missing field: {field}")
                    return False
            
            overall = data['overall_performance']
            summary = data['summary']
            
            print(f"  ✅ Time period: {data['time_period']['days']} days")
            print(f"  ✅ Total orders: {overall['total_orders']}")
            print(f"  ✅ Overall fill rate: {overall['overall_fill_rate']:.1f}%")
            print(f"  ✅ Best fill rate: {summary['best_fill_rate']:.1f}%")
            print(f"  ✅ Lowest slippage: {summary['lowest_slippage']:.2f} bps")
            print(f"  ✅ Fastest execution: {summary['fastest_execution']:.1f}s")
            
            # Check strategy breakdown
            strategy_perf = data['strategy_performance']
            for strategy, perf in strategy_perf.items():
                print(f"  📊 {strategy}: {perf['total_orders']} orders, {perf['avg_slippage_bps']:.1f} bps slippage")
            
            return True
            
        except Exception as e:
            print(f"  ❌ Error: {e}")
            return False
    
    def test_sor_backtest(self) -> bool:
        """Test POST /api/sor/backtest"""
        print("\\n3. Testing SOR Backtest endpoint...")
        try:
            backtest_params = {
                "symbol": "ETHUSD",
                "quantity": 2.0,
                "side": "BUY",
                "market_conditions": "volatile"
            }
            
            response = requests.post(f"{BASE_URL}/api/sor/backtest", json=backtest_params, timeout=15)
            if response.status_code != 200:
                print(f"  ❌ Status: {response.status_code}")
                return False
                
            data = response.json()
            required_fields = ['backtest_params', 'market_data', 'simulation_results', 'recommendation']
            for field in required_fields:
                if field not in data:
                    print(f"  ❌ Missing field: {field}")
                    return False
            
            recommendation = data['recommendation']
            sim_results = data['simulation_results']
            
            print(f"  ✅ Backtest for: {backtest_params['symbol']} {backtest_params['side']}")
            print(f"  ✅ Market conditions: {backtest_params['market_conditions']}")
            print(f"  ✅ Recommended strategy: {recommendation['best_strategy']}")
            print(f"  ✅ Reason: {recommendation['reason']}")
            
            # Show simulation results
            print(f"  📊 Strategy comparison:")
            for strategy, result in sim_results.items():
                print(f"    - {strategy}: {result['estimated_fill_time_seconds']}s, {result['estimated_slippage_bps']:.1f} bps, {result['fill_probability']:.1%} prob")
            
            return True
            
        except Exception as e:
            print(f"  ❌ Error: {e}")
            return False
    
    def test_active_executions(self) -> bool:
        """Test GET /api/sor/active-executions"""
        print("\\n4. Testing Active Executions endpoint...")
        try:
            response = requests.get(f"{BASE_URL}/api/sor/active-executions", timeout=10)
            if response.status_code != 200:
                print(f"  ❌ Status: {response.status_code}")
                return False
                
            data = response.json()
            required_fields = ['active_executions', 'summary', 'timestamp']
            for field in required_fields:
                if field not in data:
                    print(f"  ❌ Missing field: {field}")
                    return False
            
            executions = data['active_executions']
            summary = data['summary']
            
            print(f"  ✅ Active executions: {summary['total_active']}")
            print(f"  ✅ Monitored executions: {summary['monitored_count']}")
            print(f"  ✅ Active symbols: {len(summary['symbols_active'])}")
            
            if summary['by_strategy']:
                print(f"  📊 By strategy:")
                for strategy, count in summary['by_strategy'].items():
                    print(f"    - {strategy}: {count}")
            
            # Show some execution details
            if executions:
                print(f"  📊 Recent executions:")
                for execution in executions[:3]:  # Show first 3
                    print(f"    - {execution['order_id']}: {execution['symbol']} {execution['strategy']} {execution['status']}")
                    if execution['monitoring']['is_monitored']:
                        print(f"      Monitored: {execution['monitoring']['filled_qty']} filled")
            
            return True
            
        except Exception as e:
            print(f"  ❌ Error: {e}")
            return False
    
    def run_all_tests(self) -> bool:
        """Run all SOR endpoint tests"""
        print("\\n" + "="*60)
        print("SOR (SMART ORDER ROUTER) ENDPOINT TESTING")
        print("="*60)
        
        tests = [
            ("SOR Strategies", self.test_sor_strategies),
            ("SOR Performance", self.test_sor_performance),
            ("SOR Backtest", self.test_sor_backtest),
            ("Active Executions", self.test_active_executions)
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
                print(f"\\n❌ {test_name} crashed: {e}")
                self.results[test_name] = False
        
        print(f"\\n" + "="*60)
        print("SOR TEST SUMMARY")
        print("="*60)
        
        for test_name, result in self.results.items():
            status = "✅ PASS" if result else "❌ FAIL"
            print(f"{test_name:.<30} {status}")
        
        print("="*60)
        print(f"RESULTS: {passed}/{total} SOR endpoints working")
        
        success = passed == total
        if success:
            print("\\n✅ ALL SOR ENDPOINTS WORKING")
        else:
            print(f"\\n❌ {total - passed} SOR ENDPOINTS FAILED")
        
        return success

def main():
    """Run SOR endpoint tests"""
    # Check if server is running
    try:
        response = requests.get(f"{BASE_URL}/api/status", timeout=5)
        if response.status_code != 200:
            print("❌ Trading server not responding.")
            return 1
    except:
        print("❌ Trading server not running.")
        return 1
    
    print("🚀 Testing SOR endpoints...")
    test = SOREndpointTest()
    success = test.run_all_tests()
    
    return 0 if success else 1

if __name__ == "__main__":
    import sys
    sys.exit(main())