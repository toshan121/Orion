#!/usr/bin/env python3
"""
TEST TCA (TRADE COST ANALYSIS) ENDPOINTS
Verifies all TCA endpoints work correctly with real data only
"""

import requests
import json
import time
from datetime import datetime
from dotenv import load_dotenv
load_dotenv()

BASE_URL = "http://localhost:8000"

class TCAEndpointTest:
    def __init__(self):
        self.results = {}
        self.failures = []
        
    def test_slippage_analysis(self) -> bool:
        """Test GET /api/tca/slippage"""
        print("\n1. Testing TCA Slippage Analysis endpoint...")
        try:
            response = requests.get(f"{BASE_URL}/api/tca/slippage", timeout=15)
            if response.status_code != 200:
                print(f"  ❌ Status: {response.status_code}")
                return False
                
            data = response.json()
            required_fields = ['slippage_analysis', 'summary', 'time_period']
            for field in required_fields:
                if field not in data:
                    print(f"  ❌ Missing field: {field}")
                    return False
            
            analysis = data['slippage_analysis']
            summary = data['summary']
            
            print(f"  ✅ Total trades analyzed: {summary['total_trades']}")
            print(f"  ✅ Avg slippage: {summary['avg_slippage_bps']:.2f} bps")
            print(f"  ✅ Worst slippage: {summary['worst_slippage_bps']:.2f} bps")
            print(f"  ✅ Best slippage: {summary['best_slippage_bps']:.2f} bps")
            print(f"  ✅ Positive slippage rate: {summary['positive_slippage_rate']:.1f}%")
            
            if data.get('note'):
                print(f"  ℹ️  {data['note']}")
            
            # Show some real slippage data if available
            if analysis:
                print(f"  📊 Recent slippage data:")
                for trade in analysis[:3]:  # Show first 3 trades
                    symbol = trade.get('symbol', 'N/A')
                    slippage = trade.get('slippage_bps', 0)
                    side = trade.get('side', 'N/A')
                    print(f"    - {symbol} {side}: {slippage:+.2f} bps")
            else:
                print(f"  ℹ️  No execution data available (real data only)")
            
            return True
            
        except Exception as e:
            print(f"  ❌ Error: {e}")
            return False
    
    def test_tca_by_algorithm(self) -> bool:
        """Test GET /api/tca/by-algorithm"""
        print("\n2. Testing TCA By Algorithm endpoint...")
        try:
            response = requests.get(f"{BASE_URL}/api/tca/by-algorithm", timeout=15)
            if response.status_code != 200:
                print(f"  ❌ Status: {response.status_code}")
                return False
                
            data = response.json()
            required_fields = ['algorithm_performance', 'total_algorithms_tested', 'time_period', 'data_source']
            for field in required_fields:
                if field not in data:
                    print(f"  ❌ Missing field: {field}")
                    return False
            
            algo_performance = data['algorithm_performance']
            
            print(f"  ✅ Algorithms tested: {data['total_algorithms_tested']}")
            print(f"  ✅ Data source: {data['data_source']}")
            
            # Show algorithm performance breakdown
            if algo_performance:
                print(f"  📊 Algorithm performance (real executions):")
                for algo, perf in algo_performance.items():
                    trades = perf.get('trade_count', 0)
                    avg_slip = perf.get('avg_slippage_bps', 0)
                    fill_time = perf.get('avg_fill_time_seconds', 0)
                    volume = perf.get('total_volume', 0)
                    print(f"    - {algo}: {trades} trades, {avg_slip:+.2f} bps, {fill_time:.1f}s fill, ${volume:,.0f} volume")
            else:
                print(f"  ℹ️  No algorithm execution data available")
            
            return True
            
        except Exception as e:
            print(f"  ❌ Error: {e}")
            return False
    
    def test_tca_by_time(self) -> bool:
        """Test GET /api/tca/by-time"""
        print("\n3. Testing TCA By Time endpoint...")
        try:
            response = requests.get(f"{BASE_URL}/api/tca/by-time", timeout=15)
            if response.status_code != 200:
                print(f"  ❌ Status: {response.status_code}")
                return False
                
            data = response.json()
            required_fields = ['hourly_performance', 'insights', 'time_period']
            for field in required_fields:
                if field not in data:
                    print(f"  ❌ Missing field: {field}")
                    return False
            
            hourly = data['hourly_performance']
            insights = data['insights']
            
            print(f"  ✅ Trading hours analyzed: {insights['total_trading_hours']}")
            print(f"  ✅ Best execution hour: {insights['best_execution_hour'] or 'N/A'}")
            print(f"  ✅ Worst execution hour: {insights['worst_execution_hour'] or 'N/A'}")
            print(f"  ✅ Most active hour: {insights['most_active_hour'] or 'N/A'}")
            
            # Show hourly breakdown
            if hourly:
                print(f"  📊 Hourly execution performance:")
                # Show up to 5 most active hours
                sorted_hours = sorted(hourly.items(), key=lambda x: x[1]['trade_count'], reverse=True)
                for hour, perf in sorted_hours[:5]:
                    trades = perf.get('trade_count', 0)
                    slippage = perf.get('avg_slippage_bps', 0)
                    fill_time = perf.get('avg_fill_time_seconds', 0)
                    print(f"    - {hour}: {trades} trades, {slippage:+.2f} bps, {fill_time:.1f}s")
            else:
                print(f"  ℹ️  No hourly execution data available")
            
            return True
            
        except Exception as e:
            print(f"  ❌ Error: {e}")
            return False
    
    def test_comprehensive_report(self) -> bool:
        """Test GET /api/tca/report"""
        print("\n4. Testing TCA Comprehensive Report endpoint...")
        try:
            response = requests.get(f"{BASE_URL}/api/tca/report", timeout=15)
            if response.status_code != 200:
                print(f"  ❌ Status: {response.status_code}")
                return False
                
            data = response.json()
            required_fields = ['executive_summary', 'cost_breakdown', 'performance_vs_benchmarks', 'recommendations', 'data_quality']
            for field in required_fields:
                if field not in data:
                    print(f"  ❌ Missing field: {field}")
                    return False
            
            summary = data['executive_summary']
            cost_breakdown = data['cost_breakdown']
            benchmarks = data['performance_vs_benchmarks']
            recommendations = data['recommendations']
            
            print(f"  ✅ Total trades: {summary['total_trades']}")
            print(f"  ✅ Total volume: ${summary['total_volume']:,.2f}")
            print(f"  ✅ Avg execution cost: {summary['avg_execution_cost_bps']:.2f} bps")
            print(f"  ✅ Fill rate: {summary['fill_rate']:.1f}%")
            print(f"  ✅ Data quality: {data['data_quality']}")
            
            # Show cost breakdown by algorithm
            if cost_breakdown:
                print(f"  📊 Cost breakdown by algorithm:")
                for algo, costs in cost_breakdown.items():
                    avg_cost = costs.get('avg_cost_bps', 0)
                    trades = costs.get('trades', 0)
                    total_cost = costs.get('total_cost_bps', 0)
                    print(f"    - {algo}: {avg_cost:+.2f} bps avg, {trades} trades, {total_cost:+.2f} bps total")
            else:
                print(f"  ℹ️  No cost breakdown data available")
            
            # Show benchmark performance
            if benchmarks:
                print(f"  📊 Benchmark performance:")
                for benchmark, perf in benchmarks.items():
                    avg_diff = perf.get('avg_diff_bps', 0)
                    samples = perf.get('samples', 0)
                    print(f"    - {benchmark}: {avg_diff:+.2f} bps avg, {samples} samples")
            else:
                print(f"  ℹ️  No benchmark comparison data available")
            
            # Show recommendations
            print(f"  💡 Recommendations:")
            for rec in recommendations:
                print(f"    - {rec}")
            
            return True
            
        except Exception as e:
            print(f"  ❌ Error: {e}")
            return False
    
    def run_all_tests(self) -> bool:
        """Run all TCA endpoint tests"""
        print("\n" + "="*60)
        print("TCA (TRADE COST ANALYSIS) ENDPOINT TESTING")
        print("="*60)
        print("Note: All data is from actual executions - no mock data")
        
        tests = [
            ("Slippage Analysis", self.test_slippage_analysis),
            ("TCA By Algorithm", self.test_tca_by_algorithm),
            ("TCA By Time", self.test_tca_by_time),
            ("Comprehensive Report", self.test_comprehensive_report)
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
        print("TCA TEST SUMMARY")
        print("="*60)
        
        for test_name, result in self.results.items():
            status = "✅ PASS" if result else "❌ FAIL"
            print(f"{test_name:.<30} {status}")
        
        print("="*60)
        print(f"RESULTS: {passed}/{total} TCA endpoints working")
        
        success = passed == total
        if success:
            print("\n✅ ALL TCA ENDPOINTS WORKING")
        else:
            print(f"\n❌ {total - passed} TCA ENDPOINTS FAILED")
        
        return success

def main():
    """Run TCA endpoint tests"""
    # Check if server is running
    try:
        response = requests.get(f"{BASE_URL}/api/status", timeout=5)
        if response.status_code != 200:
            print("❌ Trading server not responding.")
            return 1
    except:
        print("❌ Trading server not running.")
        return 1
    
    print("🚀 Testing TCA endpoints...")
    test = TCAEndpointTest()
    success = test.run_all_tests()
    
    return 0 if success else 1

if __name__ == "__main__":
    import sys
    sys.exit(main())