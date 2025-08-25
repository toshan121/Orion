#!/usr/bin/env python3
"""
BUG HUNTER TEST #1: EXCEPTION ROBUSTNESS
This test is designed to FIND BUGS by triggering edge cases and invalid conditions
that could cause silent failures or unhandled exceptions.

PURPOSE: Expose exception handling failures, race conditions, and silent bugs
"""

import os
import time
import json
import requests
import random
import concurrent.futures
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv()

BASE_URL = "http://localhost:8000"
mongo_uri = os.getenv('MONGO_CONNECTION_STRING', 'mongodb://admin:gapmining123@localhost:27017/')

class BugHunter:
    def __init__(self):
        self.bugs_found = []
        self.tests_run = 0
        self.silent_failures = 0
        
    def log_bug(self, category, test_name, description, evidence):
        """Log a discovered bug with full context"""
        bug = {
            'category': category,
            'test': test_name,
            'description': description,
            'evidence': evidence,
            'timestamp': time.time(),
            'severity': 'HIGH' if 'silent' in description.lower() else 'MEDIUM'
        }
        self.bugs_found.append(bug)
        print(f"🐛 BUG FOUND: {category} - {test_name}")
        print(f"   Description: {description}")
        print(f"   Evidence: {evidence}")
        
    def test_malformed_signals(self):
        """Hunt for bugs in signal validation - send malformed data"""
        self.tests_run += 1
        print("\n🔍 HUNTING: Malformed signal validation bugs...")
        
        malformed_signals = [
            # Missing required fields
            {"symbol": "ETHUSD"},  # Missing side, signal_strength
            {"side": "BUY"},  # Missing symbol, signal_strength
            {"signal_strength": 0.5},  # Missing symbol, side
            
            # Invalid data types
            {"symbol": 123, "side": "BUY", "signal_strength": 0.5},
            {"symbol": "ETHUSD", "side": 456, "signal_strength": 0.5},
            {"symbol": "ETHUSD", "side": "BUY", "signal_strength": "invalid"},
            
            # Extreme values
            {"symbol": "ETHUSD", "side": "BUY", "signal_strength": -999},
            {"symbol": "ETHUSD", "side": "BUY", "signal_strength": 999},
            {"symbol": "ETHUSD", "side": "BUY", "signal_strength": float('inf')},
            {"symbol": "ETHUSD", "side": "BUY", "signal_strength": float('-inf')},
            
            # SQL injection attempts
            {"symbol": "'; DROP TABLE orders; --", "side": "BUY", "signal_strength": 0.5},
            
            # Very long strings
            {"symbol": "A" * 10000, "side": "BUY", "signal_strength": 0.5},
            
            # Empty/null values
            {"symbol": "", "side": "BUY", "signal_strength": 0.5},
            {"symbol": None, "side": "BUY", "signal_strength": 0.5},
            {"symbol": "ETHUSD", "side": "", "signal_strength": 0.5},
            {"symbol": "ETHUSD", "side": None, "signal_strength": 0.5},
        ]
        
        for i, signal in enumerate(malformed_signals):
            try:
                response = requests.post(f"{BASE_URL}/api/signal", json=signal, timeout=5)
                
                # BUG: If server returns 200 for malformed data, it's a validation bug
                if response.status_code == 200:
                    result = response.json()
                    if 'error' not in result:
                        self.log_bug(
                            'VALIDATION',
                            'malformed_signal_accepted',
                            f'Server accepted malformed signal #{i}: {signal}',
                            f'HTTP 200 response: {result}'
                        )
                
                # BUG: If server crashes (500) instead of proper validation
                elif response.status_code == 500:
                    self.log_bug(
                        'EXCEPTION_HANDLING',
                        'server_crash_on_malformed',
                        f'Server crashed on malformed signal #{i}: {signal}',
                        f'HTTP 500 response'
                    )
                
                # BUG: Check for silent failures in logs
                try:
                    result = response.json()
                    if isinstance(result, dict) and not result.get('error') and response.status_code != 200:
                        self.silent_failures += 1
                except:
                    pass
                    
            except requests.exceptions.Timeout:
                self.log_bug(
                    'PERFORMANCE',
                    'timeout_on_malformed',
                    f'Server timeout on malformed signal #{i}',
                    f'Timeout after 5s: {signal}'
                )
            except requests.exceptions.ConnectionError:
                self.log_bug(
                    'CRITICAL',
                    'server_crash_connection_lost',
                    f'Server connection lost on signal #{i}',
                    f'Connection error: {signal}'
                )
                break
            except Exception as e:
                self.log_bug(
                    'CLIENT_EXCEPTION',
                    'client_side_exception',
                    f'Client exception on signal #{i}',
                    f'Exception: {e}, Signal: {signal}'
                )
                
    def test_race_conditions(self):
        """Hunt for race condition bugs with concurrent requests"""
        self.tests_run += 1
        print("\n🔍 HUNTING: Race condition bugs...")
        
        # Create identical signals to trigger race conditions
        base_signal = {
            "symbol": "DOGEUSD",
            "side": "BUY", 
            "signal_strength": 0.7,
            "urgency": "urgent",
            "strategy_id": f"race_test_{time.time()}"
        }
        
        results = []
        errors = []
        
        def send_signal(signal_id):
            try:
                signal = base_signal.copy()
                signal['strategy_id'] = f"{base_signal['strategy_id']}_{signal_id}"
                response = requests.post(f"{BASE_URL}/api/signal", json=signal, timeout=10)
                return {
                    'id': signal_id,
                    'status': response.status_code,
                    'response': response.json() if response.status_code == 200 else response.text,
                    'timestamp': time.time()
                }
            except Exception as e:
                errors.append({'id': signal_id, 'error': str(e)})
                return None
        
        # Send 20 concurrent identical requests
        with concurrent.futures.ThreadPoolExecutor(max_workers=20) as executor:
            futures = [executor.submit(send_signal, i) for i in range(20)]
            for future in concurrent.futures.as_completed(futures):
                result = future.result()
                if result:
                    results.append(result)
        
        # Analyze results for race condition bugs
        success_count = sum(1 for r in results if r['status'] == 200)
        orders_created = []
        
        for result in results:
            if result['status'] == 200:
                try:
                    data = result['response'] if isinstance(result['response'], dict) else json.loads(result['response'])
                    if 'alpaca_id' in data:
                        orders_created.append(data['alpaca_id'])
                except:
                    pass
        
        # BUG: All requests succeeded (potential duplicate orders)
        if success_count > 15:
            self.log_bug(
                'RACE_CONDITION',
                'potential_duplicate_orders',
                f'Too many concurrent orders succeeded: {success_count}/20',
                f'Orders created: {len(orders_created)}'
            )
        
        # BUG: Server errors during concurrent load
        if errors:
            self.log_bug(
                'CONCURRENCY',
                'concurrent_request_failures',
                f'Concurrent request errors: {len(errors)}/20',
                f'Errors: {errors[:3]}'  # First 3 errors
            )
        
        # Cleanup orders
        from alpaca.trading.client import TradingClient
        alpaca = TradingClient(os.getenv('ALPACA_API_KEY'), os.getenv('ALPACA_SECRET_KEY'), paper=True)
        for order_id in orders_created:
            try:
                alpaca.cancel_order_by_id(order_id)
            except:
                pass
                
    def test_memory_leak_patterns(self):
        """Hunt for memory leak bugs with repetitive operations"""
        self.tests_run += 1
        print("\n🔍 HUNTING: Memory leak patterns...")
        
        # Send many small requests to detect memory accumulation
        for i in range(100):
            try:
                # Mix of different endpoints to stress different components
                if i % 4 == 0:
                    requests.get(f"{BASE_URL}/api/system/health", timeout=2)
                elif i % 4 == 1:
                    requests.get(f"{BASE_URL}/api/positions", timeout=2)
                elif i % 4 == 2:
                    requests.get(f"{BASE_URL}/api/orders/active", timeout=2)
                else:
                    requests.post(f"{BASE_URL}/api/signal", json={
                        "symbol": "invalid_test", "side": "BUY", "signal_strength": 0.1
                    }, timeout=2)
                    
                # Check for slowdown (potential memory issue)
                if i == 50:
                    start_time = time.time()
                elif i == 99:
                    end_time = time.time()
                    if end_time - start_time > 5:  # Last 50 requests took >5s
                        self.log_bug(
                            'MEMORY_LEAK',
                            'request_slowdown_pattern',
                            'Server response time degraded during repetitive requests',
                            f'Last 50 requests took {end_time - start_time:.2f}s'
                        )
                        
            except requests.exceptions.Timeout:
                if i > 50:  # Timeouts in second half indicate degradation
                    self.log_bug(
                        'MEMORY_LEAK',
                        'timeout_pattern_late',
                        f'Timeout at request #{i} indicates server degradation',
                        'Timeout after repetitive requests'
                    )
            except Exception as e:
                self.log_bug(
                    'STABILITY',
                    'repeated_request_failure',
                    f'Exception during repetitive requests at #{i}',
                    f'Exception: {e}'
                )
                
    def test_database_consistency(self):
        """Hunt for database consistency bugs"""
        self.tests_run += 1
        print("\n🔍 HUNTING: Database consistency bugs...")
        
        try:
            client = MongoClient(mongo_uri)
            db = client['orion']
            
            # Check for orphaned records
            orders = list(db.orders.find().limit(10))
            signals = list(db.signals.find().limit(10))
            
            for order in orders:
                # BUG: Order without corresponding signal
                if 'signal_id' in order:
                    signal = db.signals.find_one({'_id': order['signal_id']})
                    if not signal:
                        self.log_bug(
                            'DATA_CONSISTENCY',
                            'orphaned_order_record',
                            f'Order {order.get("_id")} references non-existent signal',
                            f'Signal ID: {order["signal_id"]}'
                        )
            
            # Check for duplicate strategy IDs
            strategies = db.signals.aggregate([
                {"$group": {"_id": "$strategy_id", "count": {"$sum": 1}}},
                {"$match": {"count": {"$gt": 1}}}
            ])
            
            duplicate_strategies = list(strategies)
            if duplicate_strategies:
                self.log_bug(
                    'DATA_CONSISTENCY', 
                    'duplicate_strategy_ids',
                    f'Found {len(duplicate_strategies)} duplicate strategy IDs',
                    f'Duplicates: {[s["_id"] for s in duplicate_strategies[:3]]}'
                )
            
            # Check for invalid timestamps
            invalid_timestamps = db.signals.find({
                "$or": [
                    {"timestamp_utc": {"$exists": False}},
                    {"timestamp_utc": None},
                    {"timestamp_utc": ""}
                ]
            }).limit(5)
            
            invalid_count = len(list(invalid_timestamps))
            if invalid_count > 0:
                self.log_bug(
                    'DATA_QUALITY',
                    'invalid_timestamps',
                    f'Found {invalid_count} records with invalid timestamps',
                    'Missing or invalid timestamp_utc fields'
                )
                
        except Exception as e:
            self.log_bug(
                'DATABASE',
                'database_access_failure',
                'Failed to connect to database for consistency checks',
                f'Exception: {e}'
            )
            
    def test_api_error_handling(self):
        """Hunt for API error handling bugs"""
        self.tests_run += 1
        print("\n🔍 HUNTING: API error handling bugs...")
        
        # Test invalid endpoints
        invalid_endpoints = [
            "/api/nonexistent",
            "/api/signal/invalid/path", 
            "/api/../../../etc/passwd",
            "/api/signal/../system/health",
            "/api/orders/" + "A" * 1000,  # Very long path
        ]
        
        for endpoint in invalid_endpoints:
            try:
                response = requests.get(f"{BASE_URL}{endpoint}", timeout=5)
                
                # BUG: 200 response for invalid endpoint
                if response.status_code == 200:
                    self.log_bug(
                        'ROUTING',
                        'invalid_endpoint_success',
                        f'Invalid endpoint returned 200: {endpoint}',
                        f'Response: {response.text[:200]}'
                    )
                
                # BUG: Server error instead of 404
                elif response.status_code == 500:
                    self.log_bug(
                        'ERROR_HANDLING',
                        'server_error_invalid_endpoint',
                        f'Server error on invalid endpoint: {endpoint}',
                        'Should return 404, got 500'
                    )
                    
            except Exception as e:
                if 'timeout' not in str(e).lower():
                    self.log_bug(
                        'API_STABILITY',
                        'exception_on_invalid_endpoint',
                        f'Exception accessing invalid endpoint: {endpoint}',
                        f'Exception: {e}'
                    )
                    
    def run_all_tests(self):
        """Run all bug hunting tests"""
        print("\n" + "="*60)
        print("🐛 BUG HUNTER #1: EXCEPTION ROBUSTNESS")
        print("="*60)
        print("Purpose: Find silent failures, race conditions, and exception handling bugs")
        
        start_time = time.time()
        
        # Run all bug hunting tests
        self.test_malformed_signals()
        self.test_race_conditions()
        self.test_memory_leak_patterns()
        self.test_database_consistency()
        self.test_api_error_handling()
        
        end_time = time.time()
        
        # Report results
        print("\n" + "="*60)
        print("🐛 BUG HUNTING RESULTS")
        print("="*60)
        print(f"Tests run: {self.tests_run}")
        print(f"Bugs found: {len(self.bugs_found)}")
        print(f"Silent failures detected: {self.silent_failures}")
        print(f"Time taken: {end_time - start_time:.1f}s")
        
        if self.bugs_found:
            print(f"\n🚨 BUGS DISCOVERED:")
            for bug in self.bugs_found:
                print(f"  [{bug['severity']}] {bug['category']}: {bug['test']}")
                print(f"      {bug['description']}")
                
            # Save bugs to file for follow-up
            with open('bug_report_01.json', 'w') as f:
                json.dump(self.bugs_found, f, indent=2, default=str)
            print(f"\n📝 Detailed bug report saved to: bug_report_01.json")
            
            return False  # Bugs found
        else:
            print("✅ No bugs found in exception robustness testing")
            return True  # No bugs found

if __name__ == "__main__":
    hunter = BugHunter()
    success = hunter.run_all_tests()
    exit(0 if success else 1)  # Exit with error code if bugs found