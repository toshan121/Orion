#!/usr/bin/env python3
"""
TEST RISK MANAGER ENDPOINTS
Verifies all Risk Manager endpoints work correctly
"""

import requests
import json
import time
from datetime import datetime
from dotenv import load_dotenv
load_dotenv()

BASE_URL = "http://localhost:8000"

class RiskEndpointTest:
    def __init__(self):
        self.results = {}
        self.failures = []
        
    def test_risk_limits(self) -> bool:
        """Test GET /api/risk/limits"""
        print("\\n1. Testing Risk Limits endpoint...")
        try:
            response = requests.get(f"{BASE_URL}/api/risk/limits", timeout=10)
            if response.status_code != 200:
                print(f"  ❌ Status: {response.status_code}")
                return False
                
            data = response.json()
            required_fields = ['limits', 'description']
            for field in required_fields:
                if field not in data:
                    print(f"  ❌ Missing field: {field}")
                    return False
            
            limits = data['limits']
            print(f"  ✅ Max order value: ${limits.get('max_order_value', 0):,}")
            print(f"  ✅ Max daily trades: {limits.get('max_daily_trades', 'N/A')}")
            print(f"  ✅ Daily loss limit: ${limits.get('daily_loss_limit', 0):,}")
            print(f"  ✅ Kill switch: {'ACTIVE' if limits.get('kill_switch_active') else 'INACTIVE'}")
            print(f"  ✅ Daily P&L: ${limits.get('daily_pnl', 0):.2f}")
            
            return True
            
        except Exception as e:
            print(f"  ❌ Error: {e}")
            return False
    
    def test_update_limits(self) -> bool:
        """Test PUT /api/risk/limits"""
        print("\\n2. Testing Update Risk Limits endpoint...")
        try:
            # First get current limits
            current_response = requests.get(f"{BASE_URL}/api/risk/limits", timeout=10)
            current_limits = current_response.json()['limits']
            original_max_trades = current_limits.get('max_daily_trades', 100)
            
            # Update one limit
            new_limits = {
                "max_daily_trades": original_max_trades + 10  # Increase by 10
            }
            
            response = requests.put(f"{BASE_URL}/api/risk/limits", json=new_limits, timeout=10)
            if response.status_code != 200:
                print(f"  ❌ Status: {response.status_code}")
                return False
                
            data = response.json()
            required_fields = ['updated', 'timestamp', 'message']
            for field in required_fields:
                if field not in data:
                    print(f"  ❌ Missing field: {field}")
                    return False
            
            print(f"  ✅ Updated limits: {data['updated']}")
            print(f"  ✅ Message: {data['message']}")
            
            # Verify the change took effect
            verify_response = requests.get(f"{BASE_URL}/api/risk/limits", timeout=10)
            verify_limits = verify_response.json()['limits']
            
            if verify_limits.get('max_daily_trades') == new_limits['max_daily_trades']:
                print(f"  ✅ Limit update verified")
            else:
                print(f"  ❌ Limit update not reflected")
                return False
            
            # Restore original limit
            restore_limits = {"max_daily_trades": original_max_trades}
            requests.put(f"{BASE_URL}/api/risk/limits", json=restore_limits, timeout=10)
            print(f"  🧹 Restored original limit")
            
            return True
            
        except Exception as e:
            print(f"  ❌ Error: {e}")
            return False
    
    def test_violations(self) -> bool:
        """Test GET /api/risk/violations"""
        print("\\n3. Testing Risk Violations endpoint...")
        try:
            response = requests.get(f"{BASE_URL}/api/risk/violations", timeout=10)
            if response.status_code != 200:
                print(f"  ❌ Status: {response.status_code}")
                return False
                
            data = response.json()
            required_fields = ['violations', 'rejected_orders', 'violation_count', 'rejection_count', 'date']
            for field in required_fields:
                if field not in data:
                    print(f"  ❌ Missing field: {field}")
                    return False
            
            print(f"  ✅ Violations today: {data['violation_count']}")
            print(f"  ✅ Rejected orders: {data['rejection_count']}")
            print(f"  ✅ Date: {data['date']}")
            
            # Show some details if there are violations
            if data['violation_count'] > 0:
                print(f"  📊 Recent violations:")
                for violation in data['violations'][:3]:  # Show first 3
                    print(f"    - {violation.get('alert_type', 'N/A')}: {violation.get('message', 'N/A')}")
            
            return True
            
        except Exception as e:
            print(f"  ❌ Error: {e}")
            return False
    
    def test_daily_exposure(self) -> bool:
        """Test GET /api/risk/daily-exposure"""
        print("\\n4. Testing Daily Exposure endpoint...")
        try:
            response = requests.get(f"{BASE_URL}/api/risk/daily-exposure", timeout=10)
            if response.status_code != 200:
                print(f"  ❌ Status: {response.status_code}")
                return False
                
            data = response.json()
            required_fields = ['daily_metrics', 'current_exposure', 'risk_utilization', 'alerts']
            for field in required_fields:
                if field not in data:
                    print(f"  ❌ Missing field: {field}")
                    return False
            
            daily = data['daily_metrics']
            exposure = data['current_exposure']
            utilization = data['risk_utilization']
            
            print(f"  ✅ Total volume today: ${daily.get('total_volume', 0):,.2f}")
            print(f"  ✅ Trades today: {daily.get('trade_count', 0)}")
            print(f"  ✅ Symbols traded: {daily.get('symbols_count', 0)}")
            print(f"  ✅ Open orders: {exposure.get('open_orders', 0)}")
            print(f"  ✅ Buying power used: {exposure.get('buying_power_used_pct', 0):.1f}%")
            print(f"  ✅ Daily trades used: {utilization.get('daily_trades_pct', 0):.1f}%")
            
            # Check for alerts
            alerts = data['alerts']
            if alerts.get('approaching_limits'):
                print(f"  ⚠️  Approaching limits: {alerts['approaching_limits']}")
            
            return True
            
        except Exception as e:
            print(f"  ❌ Error: {e}")
            return False
    
    def test_risk_check(self) -> bool:
        """Test POST /api/risk/check"""
        print("\\n5. Testing Risk Check endpoint...")
        try:
            # Test a valid order
            test_order = {
                "symbol": "DOGEUSD",
                "side": "BUY",
                "quantity": 1000,
                "max_price": 1.0,
                "urgency": "normal",
                "strategy_id": "risk_check_test"
            }
            
            response = requests.post(f"{BASE_URL}/api/risk/check", json=test_order, timeout=15)
            if response.status_code != 200:
                print(f"  ❌ Status: {response.status_code}")
                return False
                
            data = response.json()
            required_fields = ['test_order', 'risk_check_result', 'current_limits', 'timestamp']
            for field in required_fields:
                if field not in data:
                    print(f"  ❌ Missing field: {field}")
                    return False
            
            result = data['risk_check_result']
            print(f"  ✅ Test order: {test_order['symbol']} {test_order['side']}")
            print(f"  ✅ Risk check approved: {result['approved']}")
            print(f"  ✅ Reason: {result['reason']}")
            
            # Test an order that should be rejected (very large)
            large_order = {
                "symbol": "DOGEUSD",
                "side": "BUY",
                "quantity": 100000000,  # Very large
                "max_price": 1.0,
                "urgency": "urgent"
            }
            
            large_response = requests.post(f"{BASE_URL}/api/risk/check", json=large_order, timeout=10)
            if large_response.status_code == 200:
                large_data = large_response.json()
                large_result = large_data['risk_check_result']
                print(f"  ✅ Large order rejected: {not large_result['approved']}")
                if not large_result['approved']:
                    print(f"  ✅ Rejection reason: {large_result['reason']}")
            
            return True
            
        except Exception as e:
            print(f"  ❌ Error: {e}")
            return False
    
    def run_all_tests(self) -> bool:
        """Run all Risk Manager endpoint tests"""
        print("\\n" + "="*60)
        print("RISK MANAGER ENDPOINT TESTING")
        print("="*60)
        
        tests = [
            ("Risk Limits", self.test_risk_limits),
            ("Update Limits", self.test_update_limits),
            ("Risk Violations", self.test_violations),
            ("Daily Exposure", self.test_daily_exposure),
            ("Risk Check", self.test_risk_check)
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
        print("RISK MANAGER TEST SUMMARY")
        print("="*60)
        
        for test_name, result in self.results.items():
            status = "✅ PASS" if result else "❌ FAIL"
            print(f"{test_name:.<30} {status}")
        
        print("="*60)
        print(f"RESULTS: {passed}/{total} Risk Manager endpoints working")
        
        success = passed == total
        if success:
            print("\\n✅ ALL RISK MANAGER ENDPOINTS WORKING")
        else:
            print(f"\\n❌ {total - passed} RISK MANAGER ENDPOINTS FAILED")
        
        return success

def main():
    """Run Risk Manager endpoint tests"""
    # Check if server is running
    try:
        response = requests.get(f"{BASE_URL}/api/status", timeout=5)
        if response.status_code != 200:
            print("❌ Trading server not responding.")
            return 1
    except:
        print("❌ Trading server not running.")
        return 1
    
    print("🚀 Testing Risk Manager endpoints...")
    test = RiskEndpointTest()
    success = test.run_all_tests()
    
    return 0 if success else 1

if __name__ == "__main__":
    import sys
    sys.exit(main())