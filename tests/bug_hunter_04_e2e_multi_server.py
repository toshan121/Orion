#!/usr/bin/env python3
"""
BUG HUNTER TEST #4: END-TO-END MULTI-SERVER BUG HUNTING
This test is designed to FIND BUGS across the complete system by testing
full end-to-end workflows across multiple server configurations and states.

PURPOSE: Expose integration bugs, state synchronization issues, and cross-server inconsistencies
"""

import os
import time
import json
import requests
import concurrent.futures
from datetime import datetime
from dotenv import load_dotenv
from pymongo import MongoClient
from alpaca.trading.client import TradingClient

load_dotenv()

BASE_URL = "http://localhost:8000"  # Main server
WEBAPP_URL = "http://localhost:8080"  # Web app server (if running)
mongo_uri = os.getenv('MONGO_CONNECTION_STRING', 'mongodb://admin:gapmining123@localhost:27017/')

class E2EBugHunter:
    def __init__(self):
        self.bugs_found = []
        self.tests_run = 0
        self.alpaca = TradingClient(os.getenv('ALPACA_API_KEY'), os.getenv('ALPACA_SECRET_KEY'), paper=True)
        self.cleanup_orders = []
        self.test_session_id = f"e2e_session_{int(time.time())}"
        
    def log_bug(self, category, test_name, description, evidence, severity='MEDIUM'):
        """Log a discovered bug with full context"""
        bug = {
            'category': category,
            'test': test_name,
            'description': description,
            'evidence': evidence,
            'timestamp': time.time(),
            'severity': severity,
            'session_id': self.test_session_id
        }
        self.bugs_found.append(bug)
        print(f"🐛 BUG FOUND: {category} - {test_name}")
        print(f"   Description: {description}")
        print(f"   Evidence: {evidence}")
        
    def check_server_health(self, url, name):
        """Check if server is healthy"""
        try:
            response = requests.get(f"{url}/api/system/health", timeout=5)
            return response.status_code == 200, response.json() if response.status_code == 200 else None
        except Exception:
            return False, None
            
    def test_complete_trade_lifecycle(self):
        """Hunt for bugs in complete trade lifecycle from signal to fill"""
        self.tests_run += 1
        print("\n🔍 HUNTING: Complete trade lifecycle bugs...")
        
        client = MongoClient(mongo_uri)
        db = client['orion']
        
        lifecycle_test_id = f"lifecycle_{self.test_session_id}"
        
        # Step 1: Send signal
        signal = {
            "symbol": "DOGEUSD",
            "side": "BUY",
            "signal_strength": 0.8,
            "urgency": "urgent",  # Should fill quickly
            "strategy_id": lifecycle_test_id
        }
        
        start_time = time.time()
        lifecycle_stages = {'signal_sent': False, 'order_created': False, 'order_filled': False, 'position_updated': False, 'tca_analyzed': False}
        
        try:
            # Send signal
            response = requests.post(f"{BASE_URL}/api/signal", json=signal, timeout=30)
            
            if response.status_code == 200:
                result = response.json()
                lifecycle_stages['signal_sent'] = True
                
                if 'alpaca_id' in result:
                    alpaca_id = result['alpaca_id']
                    order_id = result.get('order_id')
                    self.cleanup_orders.append(alpaca_id)
                    lifecycle_stages['order_created'] = True
                    
                    print(f"   Order created: {alpaca_id[:8]}...")
                    
                    # Step 2: Wait for fill and monitor lifecycle
                    max_wait = 30  # 30 seconds max wait
                    fill_time = None
                    
                    for wait_time in range(max_wait):
                        time.sleep(1)
                        
                        # Check if order filled
                        try:
                            alpaca_order = self.alpaca.get_order_by_id(alpaca_id)
                            
                            if alpaca_order.status == 'filled' and not lifecycle_stages['order_filled']:
                                lifecycle_stages['order_filled'] = True
                                fill_time = time.time()
                                print(f"   Order filled after {wait_time + 1}s")
                                break
                                
                        except Exception as e:
                            self.log_bug(
                                'INTEGRATION',
                                'alpaca_order_check_failed',
                                'Failed to check order status in Alpaca during lifecycle test',
                                f'Error: {e}, Order: {alpaca_id}',
                                'HIGH'
                            )
                    
                    # Step 3: Check downstream processing after fill
                    if lifecycle_stages['order_filled']:
                        time.sleep(5)  # Wait for processing
                        
                        # Check for fill record in database
                        fill_record = db.order_fills.find_one({'alpaca_order_id': alpaca_id})
                        if not fill_record:
                            self.log_bug(
                                'DATA_FLOW',
                                'fill_not_recorded_in_db',
                                'Order fill not recorded in database within 5s',
                                f'Order {alpaca_id} filled but no database record',
                                'HIGH'
                            )
                        
                        # Check for position update
                        position_update = db.position_updates.find_one({'order_id': order_id}) if order_id else None
                        if not position_update:
                            self.log_bug(
                                'POSITION_MANAGEMENT',
                                'position_not_updated_after_fill',
                                'Position not updated after order fill',
                                f'Order {alpaca_id} filled but no position update found',
                                'HIGH'
                            )
                        else:
                            lifecycle_stages['position_updated'] = True
                        
                        # Check for TCA analysis
                        tca_record = db.tca_analysis.find_one({'order_id': order_id}) if order_id else None
                        if not tca_record:
                            self.log_bug(
                                'TCA_ANALYSIS',
                                'tca_not_performed_after_fill',
                                'TCA analysis not performed after order fill',
                                f'Order {alpaca_id} filled but no TCA analysis found',
                                'MEDIUM'
                            )
                        else:
                            lifecycle_stages['tca_analyzed'] = True
                    
                    # BUG: Urgent order didn't fill within reasonable time
                    elif signal['urgency'] == 'urgent':
                        self.log_bug(
                            'ALGORITHM_EXECUTION',
                            'urgent_order_not_filled',
                            'Urgent order did not fill within 30 seconds',
                            f'Order {alpaca_id} with urgent priority unfilled after 30s',
                            'HIGH'
                        )
                
                else:
                    self.log_bug(
                        'ORDER_CREATION',
                        'signal_processed_no_order',
                        'Signal processed successfully but no order created',
                        f'Signal response: {result}',
                        'HIGH'
                    )
                    
        except Exception as e:
            self.log_bug(
                'EXCEPTION',
                'lifecycle_test_exception',
                'Exception during complete lifecycle test',
                f'Exception: {e}',
                'HIGH'
            )
        
        end_time = time.time()
        total_time = end_time - start_time
        
        # Report lifecycle completeness
        completed_stages = sum(lifecycle_stages.values())
        print(f"   Lifecycle completion: {completed_stages}/5 stages in {total_time:.1f}s")
        
        if completed_stages < 3:  # Should at least get signal->order->fill
            self.log_bug(
                'E2E_FLOW',
                'incomplete_lifecycle',
                f'Trade lifecycle only completed {completed_stages}/5 stages',
                f'Stages: {lifecycle_stages}',
                'HIGH'
            )
            
    def test_concurrent_multi_symbol_orders(self):
        """Hunt for bugs with concurrent orders across multiple symbols"""
        self.tests_run += 1
        print("\n🔍 HUNTING: Concurrent multi-symbol order bugs...")
        
        symbols = ["DOGEUSD", "ETHUSD", "BTCUSD", "SHIBUSD"]
        concurrent_orders = []
        
        def place_order(symbol, order_id):
            try:
                signal = {
                    "symbol": symbol,
                    "side": "BUY",
                    "signal_strength": 0.6,
                    "urgency": "normal",
                    "strategy_id": f"multi_symbol_{symbol}_{order_id}_{self.test_session_id}"
                }
                
                response = requests.post(f"{BASE_URL}/api/signal", json=signal, timeout=30)
                
                return {
                    'symbol': symbol,
                    'order_id': order_id,
                    'status': response.status_code,
                    'response': response.json() if response.status_code == 200 else response.text,
                    'timestamp': time.time()
                }
                
            except Exception as e:
                return {
                    'symbol': symbol,
                    'order_id': order_id,
                    'error': str(e),
                    'timestamp': time.time()
                }
        
        # Send concurrent orders for different symbols
        with concurrent.futures.ThreadPoolExecutor(max_workers=len(symbols)) as executor:
            futures = []
            for i, symbol in enumerate(symbols):
                future = executor.submit(place_order, symbol, i)
                futures.append(future)
            
            for future in concurrent.futures.as_completed(futures):
                result = future.result()
                concurrent_orders.append(result)
        
        # Analyze results for bugs
        successful_orders = [o for o in concurrent_orders if o.get('status') == 200]
        failed_orders = [o for o in concurrent_orders if 'error' in o or o.get('status') != 200]
        
        # Collect order IDs for cleanup
        for order in successful_orders:
            if 'response' in order and isinstance(order['response'], dict):
                alpaca_id = order['response'].get('alpaca_id')
                if alpaca_id:
                    self.cleanup_orders.append(alpaca_id)
        
        # BUG: Some symbols failed while others succeeded (inconsistent behavior)
        if len(failed_orders) > 0 and len(successful_orders) > 0:
            self.log_bug(
                'SYMBOL_CONSISTENCY',
                'inconsistent_symbol_handling',
                f'Inconsistent results across symbols: {len(successful_orders)} succeeded, {len(failed_orders)} failed',
                f'Successful: {[o["symbol"] for o in successful_orders]}, Failed: {[o["symbol"] for o in failed_orders]}',
                'HIGH'
            )
        
        # BUG: All concurrent orders failed
        if len(failed_orders) == len(symbols):
            self.log_bug(
                'CONCURRENCY',
                'all_concurrent_orders_failed',
                'All concurrent multi-symbol orders failed',
                f'Errors: {[o.get("error", o.get("status")) for o in failed_orders]}',
                'HIGH'
            )
        
        # Check for timing inconsistencies
        if len(successful_orders) > 1:
            timestamps = [o['timestamp'] for o in successful_orders]
            timestamps.sort()
            max_spread = max(timestamps) - min(timestamps)
            
            if max_spread > 10:  # More than 10 second spread
                self.log_bug(
                    'PERFORMANCE',
                    'excessive_order_timing_spread',
                    f'Concurrent orders had excessive timing spread: {max_spread:.1f}s',
                    f'Order timing range across symbols',
                    'MEDIUM'
                )
                
    def test_system_under_stress(self):
        """Hunt for bugs under high load stress conditions"""
        self.tests_run += 1
        print("\n🔍 HUNTING: System stress condition bugs...")
        
        stress_results = {'requests': 0, 'successes': 0, 'failures': 0, 'timeouts': 0}
        
        # Rapid-fire requests to stress test the system
        for i in range(50):  # 50 rapid requests
            try:
                if i % 10 == 0:
                    print(f"   Stress test progress: {i}/50")
                
                # Mix of different request types
                if i % 3 == 0:
                    # Signal request
                    signal = {
                        "symbol": "DOGEUSD",
                        "side": "BUY" if i % 2 == 0 else "SELL",
                        "signal_strength": 0.1,  # Small signals to avoid excessive orders
                        "urgency": "patient",
                        "strategy_id": f"stress_test_{i}_{self.test_session_id}"
                    }
                    response = requests.post(f"{BASE_URL}/api/signal", json=signal, timeout=5)
                elif i % 3 == 1:
                    # System health check
                    response = requests.get(f"{BASE_URL}/api/system/health", timeout=5)
                else:
                    # Positions check
                    response = requests.get(f"{BASE_URL}/api/positions", timeout=5)
                
                stress_results['requests'] += 1
                
                if response.status_code == 200:
                    stress_results['successes'] += 1
                    
                    # Collect orders for cleanup
                    if i % 3 == 0:  # Signal requests
                        try:
                            result = response.json()
                            if 'alpaca_id' in result:
                                self.cleanup_orders.append(result['alpaca_id'])
                        except:
                            pass
                else:
                    stress_results['failures'] += 1
                    
            except requests.exceptions.Timeout:
                stress_results['timeouts'] += 1
            except Exception as e:
                stress_results['failures'] += 1
                
                # Log if we see system degradation
                if i > 25:  # After midpoint
                    self.log_bug(
                        'STABILITY',
                        'system_degradation_under_stress',
                        f'System exception under stress at request {i}',
                        f'Exception: {e}',
                        'HIGH'
                    )
        
        # Analyze stress test results
        success_rate = stress_results['successes'] / stress_results['requests'] if stress_results['requests'] > 0 else 0
        timeout_rate = stress_results['timeouts'] / stress_results['requests'] if stress_results['requests'] > 0 else 0
        
        print(f"   Stress results: {stress_results['successes']}/{stress_results['requests']} success, {stress_results['timeouts']} timeouts")
        
        # BUG: Low success rate under stress
        if success_rate < 0.8:  # Less than 80% success
            self.log_bug(
                'PERFORMANCE',
                'low_success_rate_under_stress',
                f'System success rate dropped to {success_rate:.1%} under stress',
                f'Results: {stress_results}',
                'HIGH'
            )
        
        # BUG: High timeout rate
        if timeout_rate > 0.1:  # More than 10% timeouts
            self.log_bug(
                'PERFORMANCE',
                'high_timeout_rate_under_stress',
                f'System timeout rate increased to {timeout_rate:.1%} under stress',
                f'Timeouts: {stress_results["timeouts"]}/{stress_results["requests"]}',
                'HIGH'
            )
            
    def test_webapp_integration(self):
        """Hunt for bugs in webapp integration if available"""
        self.tests_run += 1
        print("\n🔍 HUNTING: Web application integration bugs...")
        
        # Check if webapp is running
        webapp_healthy, webapp_health = self.check_server_health(WEBAPP_URL, "WebApp")
        
        if not webapp_healthy:
            print("   Webapp not running - skipping webapp integration tests")
            return
        
        print("   Webapp detected - testing integration...")
        
        try:
            # Test webapp endpoints
            webapp_endpoints = [
                "/",
                "/api/system/health",
                "/api/positions",
                "/api/orders/active"
            ]
            
            webapp_results = {}
            
            for endpoint in webapp_endpoints:
                try:
                    response = requests.get(f"{WEBAPP_URL}{endpoint}", timeout=10)
                    webapp_results[endpoint] = {
                        'status': response.status_code,
                        'response_time': response.elapsed.total_seconds()
                    }
                except Exception as e:
                    webapp_results[endpoint] = {
                        'error': str(e)
                    }
            
            # Check for inconsistencies between main server and webapp
            main_health_response = requests.get(f"{BASE_URL}/api/system/health", timeout=10)
            webapp_health_response = requests.get(f"{WEBAPP_URL}/api/system/health", timeout=10)
            
            if main_health_response.status_code == 200 and webapp_health_response.status_code == 200:
                main_health = main_health_response.json()
                webapp_health = webapp_health_response.json()
                
                # BUG: Health status inconsistency
                if main_health.get('status') != webapp_health.get('status'):
                    self.log_bug(
                        'INTEGRATION',
                        'health_status_inconsistency',
                        'Health status differs between main server and webapp',
                        f'Main: {main_health.get("status")}, Webapp: {webapp_health.get("status")}',
                        'MEDIUM'
                    )
            
            # BUG: Webapp endpoint failures
            failed_endpoints = [ep for ep, result in webapp_results.items() if 'error' in result or result.get('status', 0) >= 400]
            if failed_endpoints:
                self.log_bug(
                    'WEBAPP',
                    'webapp_endpoint_failures',
                    f'Webapp endpoints failing: {failed_endpoints}',
                    f'Failed endpoints: {[webapp_results[ep] for ep in failed_endpoints]}',
                    'MEDIUM'
                )
            
        except Exception as e:
            self.log_bug(
                'EXCEPTION',
                'webapp_integration_exception',
                'Exception during webapp integration testing',
                f'Exception: {e}',
                'MEDIUM'
            )
            
    def test_kill_switch_system_wide(self):
        """Hunt for bugs in system-wide kill switch functionality"""
        self.tests_run += 1
        print("\n🔍 HUNTING: System-wide kill switch bugs...")
        
        try:
            # Deactivate kill switch first
            requests.post(f"{BASE_URL}/api/kill/deactivate", timeout=10)
            time.sleep(1)
            
            # Place an order before kill switch
            pre_kill_signal = {
                "symbol": "DOGEUSD",
                "side": "BUY",
                "signal_strength": 0.3,
                "urgency": "patient",
                "strategy_id": f"pre_kill_{self.test_session_id}"
            }
            
            response = requests.post(f"{BASE_URL}/api/signal", json=pre_kill_signal, timeout=30)
            pre_kill_order = None
            
            if response.status_code == 200:
                result = response.json()
                pre_kill_order = result.get('alpaca_id')
                if pre_kill_order:
                    self.cleanup_orders.append(pre_kill_order)
            
            # Activate kill switch
            kill_response = requests.post(f"{BASE_URL}/api/kill", timeout=30)
            
            if kill_response.status_code == 200:
                kill_result = kill_response.json()
                
                # Test if new orders are rejected
                post_kill_signal = {
                    "symbol": "ETHUSD",
                    "side": "BUY", 
                    "signal_strength": 0.5,
                    "urgency": "normal",
                    "strategy_id": f"post_kill_{self.test_session_id}"
                }
                
                time.sleep(1)  # Brief pause
                response = requests.post(f"{BASE_URL}/api/signal", json=post_kill_signal, timeout=30)
                
                if response.status_code == 200:
                    result = response.json()
                    
                    # BUG: Order accepted when kill switch active
                    if 'alpaca_id' in result:
                        self.cleanup_orders.append(result['alpaca_id'])
                        self.log_bug(
                            'KILL_SWITCH',
                            'kill_switch_not_working',
                            'Kill switch failed to block new order',
                            f'Order {result["alpaca_id"]} created while kill switch active',
                            'CRITICAL'
                        )
                    elif 'error' not in result:
                        self.log_bug(
                            'KILL_SWITCH',
                            'kill_switch_unclear_response',
                            'Kill switch response unclear when blocking order',
                            f'Response: {result}',
                            'MEDIUM'
                        )
                
                # Test multiple endpoints during kill switch
                endpoints_to_test = [
                    ("/api/system/health", "GET"),
                    ("/api/positions", "GET"), 
                    ("/api/orders/active", "GET")
                ]
                
                for endpoint, method in endpoints_to_test:
                    try:
                        if method == "GET":
                            resp = requests.get(f"{BASE_URL}{endpoint}", timeout=10)
                            
                            # BUG: Non-trading endpoints affected by kill switch
                            if resp.status_code != 200:
                                self.log_bug(
                                    'KILL_SWITCH',
                                    'kill_switch_affects_non_trading',
                                    f'Kill switch inappropriately affects {endpoint}',
                                    f'Status: {resp.status_code}',
                                    'MEDIUM'
                                )
                    except Exception:
                        pass
                
                # Deactivate kill switch
                requests.post(f"{BASE_URL}/api/kill/deactivate", timeout=10)
                
            else:
                self.log_bug(
                    'KILL_SWITCH',
                    'kill_switch_activation_failed',
                    'Kill switch failed to activate',
                    f'Status: {kill_response.status_code}',
                    'CRITICAL'
                )
                
        except Exception as e:
            self.log_bug(
                'EXCEPTION',
                'kill_switch_test_exception',
                'Exception during kill switch testing',
                f'Exception: {e}',
                'HIGH'
            )
            
    def cleanup_test_orders(self):
        """Clean up all test orders"""
        if not self.cleanup_orders:
            return
            
        print(f"\n🧹 Cleaning up {len(self.cleanup_orders)} E2E test orders...")
        
        for alpaca_id in self.cleanup_orders:
            try:
                self.alpaca.cancel_order_by_id(alpaca_id)
            except Exception as e:
                if 'cannot be cancelled' not in str(e).lower():
                    print(f"   Warning: Could not cancel {alpaca_id[:8]}: {e}")
                    
    def run_all_tests(self):
        """Run all E2E bug hunting tests"""
        print("\n" + "="*60)
        print("🐛 BUG HUNTER #4: END-TO-END MULTI-SERVER")
        print("="*60)
        print("Purpose: Find integration bugs, state sync issues, and cross-server inconsistencies")
        
        # Check server health first
        main_healthy, main_health = self.check_server_health(BASE_URL, "Main Server")
        webapp_healthy, webapp_health = self.check_server_health(WEBAPP_URL, "WebApp")
        
        print(f"Main Server: {'✅' if main_healthy else '❌'}")
        print(f"WebApp: {'✅' if webapp_healthy else '❌'}")
        
        if not main_healthy:
            print("❌ Main server not healthy - cannot run E2E tests")
            return False
        
        start_time = time.time()
        
        try:
            # Run all E2E bug hunting tests
            self.test_complete_trade_lifecycle()
            self.test_concurrent_multi_symbol_orders()
            self.test_system_under_stress()
            self.test_webapp_integration()
            self.test_kill_switch_system_wide()
            
        finally:
            # Always cleanup orders
            self.cleanup_test_orders()
            
        end_time = time.time()
        
        # Report results
        print("\n" + "="*60)
        print("🐛 E2E BUG HUNTING RESULTS")
        print("="*60)
        print(f"Tests run: {self.tests_run}")
        print(f"Bugs found: {len(self.bugs_found)}")
        print(f"Time taken: {end_time - start_time:.1f}s")
        
        if self.bugs_found:
            print(f"\n🚨 BUGS DISCOVERED:")
            severity_count = {'CRITICAL': 0, 'HIGH': 0, 'MEDIUM': 0, 'LOW': 0}
            
            for bug in self.bugs_found:
                severity = bug.get('severity', 'MEDIUM')
                severity_count[severity] += 1
                print(f"  [{severity}] {bug['category']}: {bug['test']}")
                print(f"      {bug['description']}")
                
            print(f"\n📊 Bug Severity Breakdown:")
            for severity, count in severity_count.items():
                if count > 0:
                    print(f"  {severity}: {count}")
                
            # Save bugs to file for follow-up
            with open('bug_report_04_e2e_multi_server.json', 'w') as f:
                json.dump(self.bugs_found, f, indent=2, default=str)
            print(f"\n📝 Detailed bug report saved to: bug_report_04_e2e_multi_server.json")
            
            return False  # Bugs found
        else:
            print("✅ No bugs found in E2E multi-server testing")
            return True  # No bugs found

if __name__ == "__main__":
    hunter = E2EBugHunter()
    success = hunter.run_all_tests()
    exit(0 if success else 1)  # Exit with error code if bugs found