#!/usr/bin/env python3
"""
FINAL COMPREHENSIVE TEST
Tests complete lifecycle with real data - NO MOCKS
Validates every component in the system
"""

import asyncio
import json
import time
import requests
import pymongo
from datetime import datetime, timezone
from typing import Dict, List
import sys

class ComprehensiveSystemTest:
    """Complete system validation"""
    
    def __init__(self):
        self.trading_server = "http://localhost:8000"
        self.webapp = "http://localhost:8080"
        self.mongo_client = pymongo.MongoClient('mongodb://admin:gapmining123@localhost:27017/')
        self.db = self.mongo_client['orion']
        self.test_results = []
        self.failures = []
        
    def test_service_availability(self) -> bool:
        """Test 1: Check all services are running"""
        print("\n" + "="*60)
        print("TEST 1: SERVICE AVAILABILITY")
        print("="*60)
        
        services = [
            ("Trading Server", f"{self.trading_server}/api/status"),
            ("Web Application", f"{self.webapp}/api/status"),
            ("MongoDB", None),
            ("Redis", None)
        ]
        
        all_good = True
        
        for service, url in services:
            try:
                if url:
                    resp = requests.get(url, timeout=2)
                    if resp.status_code == 200:
                        print(f"✓ {service}: ONLINE")
                    else:
                        print(f"✗ {service}: ERROR ({resp.status_code})")
                        all_good = False
                        self.failures.append(f"{service} returned {resp.status_code}")
                elif service == "MongoDB":
                    self.mongo_client.server_info()
                    print(f"✓ {service}: CONNECTED")
                elif service == "Redis":
                    # Check via webapp status
                    status = requests.get(f"{self.webapp}/api/status").json()
                    if status.get('redis'):
                        print(f"✓ {service}: CONNECTED")
                    else:
                        print(f"✗ {service}: NOT CONNECTED")
                        all_good = False
                        self.failures.append(f"{service} not connected")
            except Exception as e:
                print(f"✗ {service}: FAILED - {str(e)[:50]}")
                all_good = False
                self.failures.append(f"{service} failed: {str(e)[:50]}")
                
        return all_good
    
    def test_complete_lifecycle(self) -> bool:
        """Test 2: Complete order lifecycle"""
        print("\n" + "="*60)
        print("TEST 2: COMPLETE ORDER LIFECYCLE")
        print("="*60)
        
        # Send test signal
        signal = {
            "symbol": "ETHUSD",
            "side": "BUY",
            "signal_strength": 0.75,
            "urgency": "normal",
            "strategy_id": "comprehensive_test",
            "reason": "Final comprehensive test"
        }
        
        print(f"Sending signal: {signal['symbol']} {signal['side']}")
        
        try:
            resp = requests.post(f"{self.trading_server}/api/signal", json=signal, timeout=10)
            result = resp.json()
            
            if result.get('status') == 'WORKING':
                order_id = result.get('order_id')
                print(f"✓ Order created: {order_id}")
                
                # Wait for processing
                time.sleep(5)
                
                # Check all lifecycle stages
                stages = self.verify_lifecycle_stages(order_id)
                
                if all(stages.values()):
                    print("✓ All lifecycle stages completed")
                    return True
                else:
                    failed = [k for k, v in stages.items() if not v]
                    print(f"✗ Failed stages: {', '.join(failed)}")
                    self.failures.append(f"Lifecycle stages failed: {failed}")
                    return False
            else:
                print(f"✗ Order failed: {result}")
                self.failures.append(f"Order creation failed: {result}")
                return False
                
        except Exception as e:
            print(f"✗ Test failed: {e}")
            self.failures.append(f"Lifecycle test exception: {str(e)[:100]}")
            return False
    
    def verify_lifecycle_stages(self, order_id: str) -> Dict[str, bool]:
        """Verify each stage of the lifecycle"""
        stages = {
            "Signal": False,
            "Order": False,
            "Risk Check": False,
            "TCA": False,
            "Alert": False
        }
        
        # Check Signal
        signal = self.db.signals.find_one({"signal_id": {"$regex": "comprehensive_test"}})
        if signal:
            stages["Signal"] = True
            print(f"  ✓ Signal: {signal.get('signal_id')}")
        else:
            print(f"  ✗ Signal: Not found")
        
        # Check Order
        order = self.db.orders.find_one({"order_id": order_id})
        if order:
            stages["Order"] = True
            print(f"  ✓ Order: {order_id} - {order.get('status', 'UNKNOWN')}")
        else:
            print(f"  ✗ Order: Not found")
        
        # Check Risk Check
        risk = self.db.risk_checks.find_one({"order_id": order_id})
        if risk:
            stages["Risk Check"] = True
            print(f"  ✓ Risk Check: {'APPROVED' if risk.get('approved') else 'REJECTED'}")
        else:
            print(f"  ✗ Risk Check: Not found")
        
        # Check TCA
        tca = self.db.tca_analysis.find_one({"order_id": order_id})
        if tca:
            stages["TCA"] = True
            slippage = tca.get('slippage_bps', 0)
            print(f"  ✓ TCA: Slippage {slippage:.1f}bps")
        else:
            print(f"  ✗ TCA: Not found (may need real fills)")
        
        # Check Alert
        alert = self.db.alerts.find_one({"context.order_id": order_id})
        if alert:
            stages["Alert"] = True
            print(f"  ✓ Alert: {alert.get('alert_type')}")
        else:
            print(f"  ✗ Alert: Not found")
        
        return stages
    
    def test_all_algorithms(self) -> bool:
        """Test 3: All algorithm types"""
        print("\n" + "="*60)
        print("TEST 3: ALL ALGORITHM TYPES")
        print("="*60)
        
        algos = [
            ("Aggressive", "urgent", "BTCUSD"),
            ("Adaptive", "normal", "ETHUSD"),
            ("Patient", "patient", "SOLUSD")
        ]
        
        all_good = True
        
        for algo_name, urgency, symbol in algos:
            print(f"\nTesting {algo_name} ({urgency})...")
            
            signal = {
                "symbol": symbol,
                "side": "SELL",
                "signal_strength": 0.8,
                "urgency": urgency,
                "strategy_id": f"test_{algo_name.lower()}",
                "reason": f"Testing {algo_name}"
            }
            
            try:
                resp = requests.post(f"{self.webapp}/api/execute-algo", json=signal, timeout=10)
                result = resp.json()
                
                if result.get('status') in ['WORKING', 'SUCCESS']:
                    print(f"  ✓ {algo_name}: Order {result.get('order_id')}")
                else:
                    print(f"  ✗ {algo_name}: {result.get('error', result.get('reason'))}")
                    all_good = False
                    self.failures.append(f"{algo_name} algo failed")
                    
            except Exception as e:
                print(f"  ✗ {algo_name}: Exception - {str(e)[:50]}")
                all_good = False
                self.failures.append(f"{algo_name} algo exception")
        
        return all_good
    
    def test_data_validation(self) -> bool:
        """Test 4: Validate data integrity"""
        print("\n" + "="*60)
        print("TEST 4: DATA VALIDATION")
        print("="*60)
        
        validations = []
        
        # Check for orphaned orders (orders without signals)
        orphaned = self.db.orders.count_documents({
            "source": "signal",
            "signal_id": {"$exists": False}
        })
        if orphaned == 0:
            print("✓ No orphaned orders")
            validations.append(True)
        else:
            print(f"✗ Found {orphaned} orphaned orders")
            self.failures.append(f"{orphaned} orphaned orders")
            validations.append(False)
        
        # Check for missing risk checks
        recent_orders = list(self.db.orders.find(
            {"timestamp": {"$gte": datetime.now(timezone.utc).replace(hour=0, minute=0, second=0)}},
            {"order_id": 1}
        ).limit(10))
        
        orders_with_risk = 0
        for order in recent_orders:
            if self.db.risk_checks.find_one({"order_id": order['order_id']}):
                orders_with_risk += 1
        
        if len(recent_orders) == 0 or orders_with_risk == len(recent_orders):
            print("✓ All orders have risk checks")
            validations.append(True)
        else:
            missing = len(recent_orders) - orders_with_risk
            print(f"✗ {missing}/{len(recent_orders)} orders missing risk checks")
            self.failures.append(f"{missing} orders missing risk checks")
            validations.append(False)
        
        # Check for impossible values
        impossible_orders = self.db.orders.count_documents({
            "$or": [
                {"quantity": {"$lte": 0}},
                {"max_price": {"$lte": 0}}
            ]
        })
        
        if impossible_orders == 0:
            print("✓ No orders with impossible values")
            validations.append(True)
        else:
            print(f"✗ Found {impossible_orders} orders with impossible values")
            self.failures.append(f"{impossible_orders} orders with impossible values")
            validations.append(False)
        
        return all(validations)
    
    def test_webapp_endpoints(self) -> bool:
        """Test 5: Web application endpoints"""
        print("\n" + "="*60)
        print("TEST 5: WEB APPLICATION ENDPOINTS")
        print("="*60)
        
        endpoints = [
            ("Dashboard", "/api/dashboard-data"),
            ("Chart Data", "/api/chart-data/BTCUSD"),
            ("Trades", "/api/trades/BTCUSD"),
            ("Alerts", "/api/alerts")
        ]
        
        all_good = True
        
        for name, endpoint in endpoints:
            try:
                resp = requests.get(f"{self.webapp}{endpoint}", timeout=5)
                if resp.status_code == 200:
                    data = resp.json()
                    if 'error' not in data or (isinstance(data.get('error'), str) and 'No data' in data.get('error')):
                        print(f"✓ {name}: OK")
                    else:
                        print(f"✗ {name}: Error in response")
                        all_good = False
                        self.failures.append(f"{name} endpoint error")
                else:
                    print(f"✗ {name}: Status {resp.status_code}")
                    all_good = False
                    self.failures.append(f"{name} returned {resp.status_code}")
            except Exception as e:
                print(f"✗ {name}: {str(e)[:50]}")
                all_good = False
                self.failures.append(f"{name} exception")
        
        return all_good
    
    def run_all_tests(self) -> bool:
        """Run all comprehensive tests"""
        print("\n" + "="*80)
        print("ORION TRADING SYSTEM - COMPREHENSIVE TEST SUITE")
        print("="*80)
        print(f"Started at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        
        tests = [
            ("Service Availability", self.test_service_availability),
            ("Complete Lifecycle", self.test_complete_lifecycle),
            ("All Algorithms", self.test_all_algorithms),
            ("Data Validation", self.test_data_validation),
            ("Web Endpoints", self.test_webapp_endpoints)
        ]
        
        results = {}
        
        for test_name, test_func in tests:
            try:
                results[test_name] = test_func()
            except Exception as e:
                print(f"\n✗ {test_name} crashed: {e}")
                results[test_name] = False
                self.failures.append(f"{test_name} crashed: {str(e)[:100]}")
        
        # Summary
        print("\n" + "="*80)
        print("TEST SUMMARY")
        print("="*80)
        
        passed = sum(1 for v in results.values() if v)
        total = len(results)
        
        for test_name, result in results.items():
            status = "✓ PASSED" if result else "✗ FAILED"
            print(f"{test_name:.<40} {status}")
        
        print("="*80)
        print(f"RESULTS: {passed}/{total} tests passed")
        
        if self.failures:
            print("\nFAILURES:")
            for failure in self.failures:
                print(f"  • {failure}")
        
        success = passed == total
        
        if success:
            print("\n✅ SYSTEM IS PRODUCTION READY")
        else:
            print("\n❌ SYSTEM HAS ISSUES - NOT PRODUCTION READY")
        
        print("="*80)
        
        return success

def main():
    """Run comprehensive tests"""
    tester = ComprehensiveSystemTest()
    success = tester.run_all_tests()
    
    # Save results
    results = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "success": success,
        "failures": tester.failures
    }
    
    with open(f"comprehensive_test_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json", 'w') as f:
        json.dump(results, f, indent=2)
    
    return 0 if success else 1

if __name__ == "__main__":
    sys.exit(main())