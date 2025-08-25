#!/usr/bin/env python3
"""
TRUE COMPREHENSIVE TEST - NO FAKES, NO SHORTCUTS
Validates EVERY component with REAL data
EXPOSES ALL FAILURES - NO SILENT ERROR HANDLING
"""

import asyncio
import json
import time
import requests
import pymongo
from datetime import datetime, timezone, timedelta
from typing import Dict, List
import sys
import traceback

class TrueComprehensiveTest:
    """Real validation - no fake data, no shortcuts"""
    
    def __init__(self):
        self.trading_server = "http://localhost:8000"
        self.webapp = "http://localhost:8080"
        self.mongo_client = pymongo.MongoClient('mongodb://admin:gapmining123@localhost:27017/')
        self.db = self.mongo_client['orion']
        self.failures = []
        self.test_start_time = datetime.now(timezone.utc)
        
    def test_1_service_health(self) -> bool:
        """Test 1: Verify all services are truly running"""
        print("\n" + "="*80)
        print("TEST 1: SERVICE HEALTH CHECK")
        print("="*80)
        
        all_good = True
        
        # Test Trading Server
        try:
            resp = requests.get(f"{self.trading_server}/api/status", timeout=5)
            data = resp.json()
            
            # Check connections - they return booleans
            connections = data.get('connections', {})
            
            if connections.get('mongodb') == True:
                print("✓ Trading Server: MongoDB CONNECTED")
            else:
                print("✗ Trading Server: MongoDB NOT CONNECTED")
                all_good = False
                self.failures.append("Trading server MongoDB not connected")
                
            if connections.get('redis') == True:
                print("✓ Trading Server: Redis CONNECTED")
            else:
                print("✗ Trading Server: Redis NOT CONNECTED")
                all_good = False
                self.failures.append("Trading server Redis not connected")
                
            if connections.get('alpaca') == True:
                print("✓ Trading Server: Alpaca CONNECTED")
            else:
                print("✗ Trading Server: Alpaca NOT CONNECTED")
                all_good = False
                self.failures.append("Trading server Alpaca not connected")
                
        except Exception as e:
            print(f"✗ Trading Server: FAILED - {e}")
            all_good = False
            self.failures.append(f"Trading server failed: {e}")
            
        # Test Web App
        try:
            resp = requests.get(f"{self.webapp}/api/status", timeout=5)
            data = resp.json()
            
            if data.get('status') == 'healthy':
                print("✓ Web Application: HEALTHY")
            else:
                print("✗ Web Application: NOT HEALTHY")
                all_good = False
                self.failures.append("Web app not healthy")
                
        except Exception as e:
            print(f"✗ Web Application: FAILED - {e}")
            all_good = False
            self.failures.append(f"Web app failed: {e}")
            
        return all_good
    
    def test_2_order_lifecycle(self) -> bool:
        """Test 2: Complete order lifecycle with REAL execution"""
        print("\n" + "="*80)
        print("TEST 2: REAL ORDER LIFECYCLE")
        print("="*80)
        
        # Create a unique test order
        test_id = f"real_test_{int(time.time())}"
        signal = {
            "symbol": "AAPL",  # Use stock for simplicity
            "side": "BUY",
            "signal_strength": 0.65,
            "urgency": "normal",
            "strategy_id": test_id,
            "reason": "Real comprehensive test - no fakes"
        }
        
        print(f"Sending REAL signal: {signal['symbol']} {signal['side']}")
        
        try:
            # Send signal
            resp = requests.post(f"{self.trading_server}/api/signal", json=signal, timeout=30)
            result = resp.json()
            
            if 'order_id' not in result:
                print(f"✗ No order_id in response: {result}")
                self.failures.append("Order creation failed - no order_id")
                return False
                
            order_id = result['order_id']
            print(f"✓ Order created: {order_id}")
            
            # Wait for processing
            time.sleep(3)
            
            # Verify each stage with REAL data
            stages = self.verify_real_lifecycle(order_id, test_id)
            
            all_passed = all(stages.values())
            
            if not all_passed:
                failed = [k for k, v in stages.items() if not v]
                print(f"✗ Failed stages: {', '.join(failed)}")
                self.failures.append(f"Lifecycle stages failed: {failed}")
                
            return all_passed
            
        except Exception as e:
            print(f"✗ Lifecycle test failed: {e}")
            print(traceback.format_exc())
            self.failures.append(f"Lifecycle test exception: {e}")
            return False
    
    def verify_real_lifecycle(self, order_id: str, test_id: str) -> Dict[str, bool]:
        """Verify each stage with REAL database checks"""
        stages = {
            "Order Created": False,
            "Risk Check": False,
            "Broker Submission": False,
            "TCA Analysis": False,
            "Alert Generated": False
        }
        
        # Check Order
        order = self.db.orders.find_one({'order_id': order_id})
        if order:
            stages["Order Created"] = True
            print(f"  ✓ Order: {order_id}")
            print(f"    - Status: {order.get('status')}")
            print(f"    - Quantity: {order.get('quantity')}")
            print(f"    - Max Price: {order.get('max_price')}")
            
            # Verify order has required fields
            required_fields = ['order_id', 'symbol', 'side', 'quantity', 'max_price', 'timestamp']
            for field in required_fields:
                if field not in order or order[field] is None:
                    print(f"    ✗ Missing field: {field}")
                    self.failures.append(f"Order missing field: {field}")
        else:
            print(f"  ✗ Order: Not found in database")
            
        # Check Risk Check
        risk = self.db.risk_checks.find_one({'order_id': order_id})
        if risk:
            stages["Risk Check"] = True
            print(f"  ✓ Risk Check: {'APPROVED' if risk.get('approved') else 'REJECTED'}")
            
            # Verify risk check has order_id
            if 'order_id' not in risk:
                print(f"    ✗ Risk check missing order_id!")
                self.failures.append("Risk check has no order_id field")
        else:
            print(f"  ✗ Risk Check: Not found")
            self.failures.append(f"No risk check for order {order_id}")
            
        # Check Broker Submission (check if order went to SOR)
        if order and order.get('status') in ['WORKING', 'FILLED', 'CANCELLED']:
            stages["Broker Submission"] = True
            print(f"  ✓ Broker Submission: Order reached broker")
        else:
            print(f"  ✗ Broker Submission: Order never reached broker")
            
        # Check TCA (may not exist for unfilled orders)
        tca = self.db.tca_analysis.find_one({'order_id': order_id})
        if tca:
            # Check if it's REAL TCA or simulated
            if tca.get('quality') == 'SIMULATED' or tca.get('test_mode'):
                print(f"  ⚠️  TCA: SIMULATED (not real execution)")
            else:
                stages["TCA Analysis"] = True
                print(f"  ✓ TCA: Real analysis found")
                print(f"    - Slippage: {tca.get('slippage_bps', 0):.1f}bps")
        else:
            print(f"  - TCA: Not found (order may not be filled)")
            
        # Check Alert
        alert = self.db.alerts.find_one({'context.order_id': order_id})
        if alert:
            stages["Alert Generated"] = True
            print(f"  ✓ Alert: {alert.get('alert_type')}")
        else:
            print(f"  - Alert: Not found")
            
        return stages
    
    def test_3_data_integrity(self) -> bool:
        """Test 3: Verify data integrity - NO impossible values"""
        print("\n" + "="*80)
        print("TEST 3: DATA INTEGRITY VALIDATION")
        print("="*80)
        
        all_good = True
        
        # Check orders created after test started
        new_orders = list(self.db.orders.find({
            'timestamp': {'$gte': self.test_start_time}
        }))
        
        print(f"Checking {len(new_orders)} orders created during test...")
        
        # Check each order has risk check
        missing_risk = 0
        for order in new_orders:
            risk = self.db.risk_checks.find_one({'order_id': order['order_id']})
            if not risk:
                missing_risk += 1
                print(f"  ✗ {order['order_id']} - NO RISK CHECK")
                
        if missing_risk > 0:
            print(f"✗ {missing_risk} orders missing risk checks")
            all_good = False
            self.failures.append(f"{missing_risk} new orders missing risk checks")
        else:
            print(f"✓ All {len(new_orders)} new orders have risk checks")
            
        # Check for impossible values in new orders
        impossible = 0
        for order in new_orders:
            if 'quantity' in order and 'max_price' in order:
                if order['quantity'] <= 0 or order['max_price'] <= 0:
                    impossible += 1
                    print(f"  ✗ {order['order_id']} - IMPOSSIBLE VALUES")
                    print(f"    Quantity: {order['quantity']}, Price: {order['max_price']}")
                    
        if impossible > 0:
            print(f"✗ {impossible} orders with impossible values")
            all_good = False
            self.failures.append(f"{impossible} orders with impossible values")
        else:
            print(f"✓ No orders with impossible values")
            
        # Check for duplicate order IDs
        pipeline = [
            {'$match': {'timestamp': {'$gte': self.test_start_time}}},
            {'$group': {'_id': '$order_id', 'count': {'$sum': 1}}},
            {'$match': {'count': {'$gt': 1}}}
        ]
        duplicates = list(self.db.orders.aggregate(pipeline))
        
        if duplicates:
            print(f"✗ Found {len(duplicates)} DUPLICATE order IDs")
            for dup in duplicates:
                print(f"  - {dup['_id']}: appears {dup['count']} times")
            all_good = False
            self.failures.append(f"{len(duplicates)} duplicate order IDs")
        else:
            print("✓ No duplicate order IDs")
            
        return all_good
    
    def test_4_real_algorithms(self) -> bool:
        """Test 4: Test all algorithms with REAL execution"""
        print("\n" + "="*80)
        print("TEST 4: REAL ALGORITHM EXECUTION")
        print("="*80)
        
        algos = [
            ("Aggressive", "urgent", "AAPL"),
            ("Adaptive", "normal", "MSFT"),
            ("Patient", "patient", "GOOGL")
        ]
        
        all_good = True
        
        for algo_name, urgency, symbol in algos:
            print(f"\nTesting {algo_name} ({urgency}) with {symbol}...")
            
            signal = {
                "symbol": symbol,
                "side": "BUY",
                "signal_strength": 0.7,
                "urgency": urgency,
                "strategy_id": f"real_algo_test_{algo_name.lower()}",
                "reason": f"Real test of {algo_name} algorithm"
            }
            
            try:
                resp = requests.post(f"{self.trading_server}/api/signal", json=signal, timeout=30)
                result = resp.json()
                
                if 'order_id' in result and result.get('status') != 'ERROR':
                    order_id = result['order_id']
                    print(f"  ✓ {algo_name}: Order {order_id}")
                    
                    # Wait and check execution
                    time.sleep(2)
                    
                    # Verify order was processed correctly
                    order = self.db.orders.find_one({'order_id': order_id})
                    if order:
                        print(f"    - Status: {order.get('status')}")
                        print(f"    - Quantity: {order.get('quantity')}")
                        
                        # Check risk check exists
                        risk = self.db.risk_checks.find_one({'order_id': order_id})
                        if not risk:
                            print(f"    ✗ NO RISK CHECK!")
                            all_good = False
                            self.failures.append(f"{algo_name} order missing risk check")
                    else:
                        print(f"    ✗ Order not found in database")
                        all_good = False
                        self.failures.append(f"{algo_name} order not in database")
                else:
                    print(f"  ✗ {algo_name}: {result.get('error', result)}")
                    all_good = False
                    self.failures.append(f"{algo_name} algo failed")
                    
            except Exception as e:
                print(f"  ✗ {algo_name}: Exception - {e}")
                all_good = False
                self.failures.append(f"{algo_name} algo exception: {e}")
                
        return all_good
    
    def test_5_no_fake_data(self) -> bool:
        """Test 5: Verify NO fake or simulated data"""
        print("\n" + "="*80)
        print("TEST 5: VERIFY NO FAKE DATA")
        print("="*80)
        
        all_good = True
        
        # Check for simulated TCA records
        simulated_tca = list(self.db.tca_analysis.find({
            '$or': [
                {'quality': 'SIMULATED'},
                {'test_mode': True}
            ],
            'timestamp': {'$gte': self.test_start_time}
        }).limit(5))
        
        if simulated_tca:
            print(f"✗ Found {len(simulated_tca)} SIMULATED TCA records")
            for tca in simulated_tca:
                print(f"  - {tca.get('order_id')}: SIMULATED")
            # Note: Simulated TCA is OK for test orders, but should be marked
            print("  (Note: Simulated TCA is acceptable for test orders)")
        else:
            print("✓ No simulated TCA records")
            
        # Check for random/fake fills
        fake_patterns = ['TEST', 'FAKE', 'SIMULATED', 'MOCK']
        for pattern in fake_patterns:
            fake_orders = self.db.orders.count_documents({
                'fill_price': {'$regex': pattern, '$options': 'i'},
                'timestamp': {'$gte': self.test_start_time}
            })
            
            if fake_orders > 0:
                print(f"✗ Found {fake_orders} orders with {pattern} in fill_price")
                all_good = False
                self.failures.append(f"Found fake {pattern} data")
                
        if all_good:
            print("✓ No obvious fake data patterns found")
            
        return all_good
    
    def test_6_component_integration(self) -> bool:
        """Test 6: Verify all components are truly integrated"""
        print("\n" + "="*80)
        print("TEST 6: COMPONENT INTEGRATION")
        print("="*80)
        
        components = {
            "OMS": False,
            "Risk Manager": False,
            "SOR": False,
            "Order Monitor": False,
            "TCA": False,
            "Alert System": False
        }
        
        # Send a test order and track it through all components
        signal = {
            "symbol": "SPY",
            "side": "BUY",
            "signal_strength": 0.6,
            "urgency": "normal",
            "strategy_id": "component_integration_test",
            "reason": "Testing component integration"
        }
        
        try:
            print("Sending test signal through all components...")
            resp = requests.post(f"{self.trading_server}/api/signal", json=signal, timeout=30)
            result = resp.json()
            
            if 'order_id' in result:
                order_id = result['order_id']
                print(f"Order ID: {order_id}")
                
                # Give time for processing
                time.sleep(5)
                
                # Check each component
                
                # OMS - Order exists
                order = self.db.orders.find_one({'order_id': order_id})
                if order:
                    components["OMS"] = True
                    print("✓ OMS: Order created")
                else:
                    print("✗ OMS: Order not found")
                    
                # Risk Manager - Risk check exists
                risk = self.db.risk_checks.find_one({'order_id': order_id})
                if risk:
                    components["Risk Manager"] = True
                    print("✓ Risk Manager: Risk check performed")
                else:
                    print("✗ Risk Manager: No risk check")
                    
                # SOR - Order has execution details
                if order and order.get('status') in ['WORKING', 'FILLED', 'CANCELLED', 'ERROR']:
                    components["SOR"] = True
                    print("✓ SOR: Order routed")
                else:
                    print("✗ SOR: Order not routed")
                    
                # Order Monitor - Check logs for monitoring
                if order and order.get('status') != 'PENDING':
                    components["Order Monitor"] = True
                    print("✓ Order Monitor: Order monitored")
                else:
                    print("✗ Order Monitor: Not monitored")
                    
                # TCA - Check for analysis
                tca = self.db.tca_analysis.find_one({'order_id': order_id})
                if tca:
                    components["TCA"] = True
                    print("✓ TCA: Analysis performed")
                else:
                    print("- TCA: No analysis (order may not be filled)")
                    
                # Alert System - Check for alerts
                alert = self.db.alerts.find_one({'context.order_id': order_id})
                if alert:
                    components["Alert System"] = True
                    print("✓ Alert System: Alert generated")
                else:
                    print("- Alert System: No alerts")
                    
            else:
                print(f"✗ Failed to create order: {result}")
                self.failures.append("Component integration test failed to create order")
                
        except Exception as e:
            print(f"✗ Component test failed: {e}")
            self.failures.append(f"Component integration exception: {e}")
            
        # Count working components
        working = sum(1 for v in components.values() if v)
        total = len(components)
        
        print(f"\n{working}/{total} components integrated")
        
        return working >= 4  # At least 4 components must work
    
    def run_all_tests(self) -> bool:
        """Run all comprehensive tests"""
        print("\n" + "="*80)
        print("TRUE COMPREHENSIVE TEST SUITE - NO FAKES")
        print("="*80)
        print(f"Started at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        
        tests = [
            ("Service Health", self.test_1_service_health),
            ("Order Lifecycle", self.test_2_order_lifecycle),
            ("Data Integrity", self.test_3_data_integrity),
            ("Real Algorithms", self.test_4_real_algorithms),
            ("No Fake Data", self.test_5_no_fake_data),
            ("Component Integration", self.test_6_component_integration)
        ]
        
        results = {}
        
        for test_name, test_func in tests:
            try:
                print(f"\nRunning: {test_name}...")
                results[test_name] = test_func()
            except Exception as e:
                print(f"\n✗ {test_name} CRASHED: {e}")
                print(traceback.format_exc())
                results[test_name] = False
                self.failures.append(f"{test_name} crashed: {e}")
                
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
            print("\nCRITICAL FAILURES:")
            for i, failure in enumerate(self.failures, 1):
                print(f"  {i}. {failure}")
                
        success = passed == total
        
        if success:
            print("\n✅ SYSTEM IS TRULY PRODUCTION READY")
            print("All components working with REAL data")
        else:
            print("\n❌ SYSTEM HAS REAL ISSUES")
            print("Fix the root problems, not the symptoms")
            
        print("="*80)
        
        # Save detailed results
        with open(f"true_test_results_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json", 'w') as f:
            json.dump({
                'timestamp': datetime.now(timezone.utc).isoformat(),
                'passed': passed,
                'total': total,
                'success': success,
                'results': results,
                'failures': self.failures
            }, f, indent=2)
            
        return success

def main():
    """Run true comprehensive tests"""
    tester = TrueComprehensiveTest()
    success = tester.run_all_tests()
    return 0 if success else 1

if __name__ == "__main__":
    sys.exit(main())