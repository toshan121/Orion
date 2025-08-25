#!/usr/bin/env python3
"""
ADVANCED BUG HUNTER TEST SUITE
Comprehensive test suite designed to find bugs across all 8 root cause categories we previously fixed.
Tests are specifically designed to catch regressions and identify new edge cases.
"""

import asyncio
import concurrent.futures
import json
import os
import pymongo
import redis
import requests
import time
import uuid
from datetime import datetime, timezone
from typing import Dict, List, Any, Optional
from concurrent.futures import ThreadPoolExecutor
import gc
import psutil
import threading

class AdvancedBugHunter:
    """Advanced test suite to hunt bugs across all system components"""
    
    def __init__(self):
        self.base_url = "http://localhost:8000"
        self.webapp_url = "http://localhost:8080" 
        self.results = []
        self.bugs_found = []
        self.performance_issues = []
        self.memory_leaks = []
        self.security_issues = []
        
        # Test configuration
        self.test_timeout = 300  # 5 minutes per test
        self.concurrent_load = 20  # concurrent requests for stress testing
        self.memory_threshold_mb = 100  # memory leak threshold
        
        # Database connections for validation
        try:
            self.mongo_client = pymongo.MongoClient('mongodb://admin:gapmining123@localhost:27017/')
            self.db = self.mongo_client['orion']
        except:
            self.mongo_client = None
            self.db = None
        
        try:
            self.redis_client = redis.Redis(host='192.168.0.32', port=6379, decode_responses=True)
        except:
            self.redis_client = None
    
    def log_bug(self, category: str, severity: str, description: str, details: Dict = None):
        """Log a discovered bug"""
        bug = {
            'timestamp': datetime.now().isoformat(),
            'category': category,
            'severity': severity, 
            'description': description,
            'details': details or {}
        }
        self.bugs_found.append(bug)
        print(f"🐛 {severity.upper()} BUG FOUND [{category}]: {description}")
        if details:
            print(f"   Details: {details}")
    
    def log_performance_issue(self, test: str, metric: str, value: float, threshold: float):
        """Log a performance issue"""
        issue = {
            'timestamp': datetime.now().isoformat(),
            'test': test,
            'metric': metric,
            'value': value,
            'threshold': threshold,
            'severity': 'HIGH' if value > threshold * 2 else 'MEDIUM'
        }
        self.performance_issues.append(issue)
        print(f"⚡ PERFORMANCE ISSUE [{test}]: {metric} = {value} (threshold: {threshold})")
    
    def get_memory_usage(self) -> float:
        """Get current memory usage in MB"""
        process = psutil.Process()
        return process.memory_info().rss / 1024 / 1024

    # ROOT CAUSE 1: INPUT VALIDATION BUGS
    def test_signal_validation_edge_cases(self):
        """Test comprehensive signal validation with edge cases that previously caused bugs"""
        print("\n🔍 Testing Signal Validation Edge Cases...")
        
        edge_cases = [
            # Boundary value testing
            {'symbol': 'BTCUSD', 'side': 'BUY', 'signal_strength': 0.0, 'urgency': 'normal', 'strategy_id': 'test'},
            {'symbol': 'BTCUSD', 'side': 'BUY', 'signal_strength': 1.0, 'urgency': 'normal', 'strategy_id': 'test'},
            {'symbol': 'BTCUSD', 'side': 'BUY', 'signal_strength': 1.1, 'urgency': 'normal', 'strategy_id': 'test'},
            {'symbol': 'BTCUSD', 'side': 'BUY', 'signal_strength': -0.1, 'urgency': 'normal', 'strategy_id': 'test'},
            
            # Invalid field types
            {'symbol': 'BTCUSD', 'side': 'BUY', 'signal_strength': '0.5', 'urgency': 'normal', 'strategy_id': 'test'},
            {'symbol': 'BTCUSD', 'side': 'BUY', 'signal_strength': None, 'urgency': 'normal', 'strategy_id': 'test'},
            
            # Invalid enum values
            {'symbol': 'BTCUSD', 'side': 'INVALID', 'signal_strength': 0.5, 'urgency': 'normal', 'strategy_id': 'test'},
            {'symbol': 'BTCUSD', 'side': 'BUY', 'signal_strength': 0.5, 'urgency': 'invalid', 'strategy_id': 'test'},
            
            # Missing required fields
            {'side': 'BUY', 'signal_strength': 0.5, 'urgency': 'normal', 'strategy_id': 'test'},
            {'symbol': 'BTCUSD', 'signal_strength': 0.5, 'urgency': 'normal', 'strategy_id': 'test'},
            
            # SQL injection attempts in string fields
            {'symbol': 'BTCUSD\'; DROP TABLE orders; --', 'side': 'BUY', 'signal_strength': 0.5, 'urgency': 'normal', 'strategy_id': 'test'},
            
            # Very long strings
            {'symbol': 'A' * 1000, 'side': 'BUY', 'signal_strength': 0.5, 'urgency': 'normal', 'strategy_id': 'test'},
        ]
        
        validation_bugs = 0
        for i, signal_data in enumerate(edge_cases):
            try:
                response = requests.post(f"{self.base_url}/api/signal", json=signal_data, timeout=10)
                
                # These should all return 422 (validation error) or 400 (bad request)
                if i < 4:  # Boundary cases - some may be valid
                    if response.status_code not in [200, 422, 400]:
                        self.log_bug('INPUT_VALIDATION', 'MEDIUM', 
                                   f'Unexpected status code {response.status_code} for boundary test {i}',
                                   {'signal': signal_data, 'response': response.text})
                        validation_bugs += 1
                else:  # Invalid cases - should all be rejected
                    if response.status_code == 200:
                        self.log_bug('INPUT_VALIDATION', 'HIGH',
                                   f'Invalid signal accepted: test case {i}',
                                   {'signal': signal_data, 'response': response.text})
                        validation_bugs += 1
                        
            except Exception as e:
                self.log_bug('INPUT_VALIDATION', 'HIGH',
                           f'Signal validation test {i} caused exception: {str(e)}',
                           {'signal': signal_data})
                validation_bugs += 1
        
        return validation_bugs == 0

    # ROOT CAUSE 2: RISK MANAGEMENT BUGS  
    def test_risk_management_enforcement(self):
        """Test that risk management controls are properly enforced"""
        print("\n🛡️ Testing Risk Management Enforcement...")
        
        # Test position concentration limits
        large_signal = {
            'symbol': 'BTCUSD',
            'side': 'BUY',
            'signal_strength': 1.0,  # Maximum signal
            'urgency': 'urgent',
            'strategy_id': f'risk_test_{uuid.uuid4()}'
        }
        
        risk_bugs = 0
        
        # Submit multiple large orders to test concentration limits
        for i in range(5):  # Should trigger concentration limit
            try:
                response = requests.post(f"{self.base_url}/api/signal", json=large_signal, timeout=10)
                if response.status_code == 200:
                    result = response.json()
                    if 'error' not in result:
                        # Check if risk limits kicked in after multiple orders
                        if i > 2:  # After 3rd order, should be risk-controlled
                            self.log_bug('RISK_MANAGEMENT', 'HIGH',
                                       f'Concentration limits not enforced after {i+1} large orders',
                                       {'response': result})
                            risk_bugs += 1
                            
            except Exception as e:
                self.log_bug('RISK_MANAGEMENT', 'MEDIUM',
                           f'Risk management test {i} failed with exception: {str(e)}')
                risk_bugs += 1
        
        # Test daily loss limit enforcement
        try:
            response = requests.get(f"{self.base_url}/api/risk/limits", timeout=10)
            if response.status_code == 200:
                limits = response.json()
                if 'daily_loss_limit' not in limits:
                    self.log_bug('RISK_MANAGEMENT', 'HIGH',
                               'Daily loss limit not configured in risk limits')
                    risk_bugs += 1
            else:
                self.log_bug('RISK_MANAGEMENT', 'MEDIUM',
                           'Cannot access risk limits endpoint')
                risk_bugs += 1
        except Exception as e:
            self.log_bug('RISK_MANAGEMENT', 'HIGH',
                       f'Risk limits endpoint failed: {str(e)}')
            risk_bugs += 1
        
        return risk_bugs == 0

    # ROOT CAUSE 3: ORDER MONITORING BUGS
    def test_order_lifecycle_monitoring(self):
        """Test order monitoring for memory leaks and lifecycle issues"""
        print("\n👀 Testing Order Lifecycle Monitoring...")
        
        initial_memory = self.get_memory_usage()
        monitoring_bugs = 0
        
        # Create multiple orders and monitor memory usage
        orders_created = []
        for i in range(20):
            signal_data = {
                'symbol': 'ETHUSD',
                'side': 'BUY',
                'signal_strength': 0.1,  # Small orders
                'urgency': 'patient',
                'strategy_id': f'monitor_test_{uuid.uuid4()}'
            }
            
            try:
                response = requests.post(f"{self.base_url}/api/signal", json=signal_data, timeout=15)
                if response.status_code == 200:
                    result = response.json()
                    if 'order_id' in result:
                        orders_created.append(result['order_id'])
                        
                # Check memory usage every 5 orders
                if i % 5 == 0:
                    current_memory = self.get_memory_usage()
                    memory_growth = current_memory - initial_memory
                    if memory_growth > self.memory_threshold_mb:
                        self.log_performance_issue('ORDER_MONITORING', 'memory_growth_mb', 
                                                 memory_growth, self.memory_threshold_mb)
                        monitoring_bugs += 1
                        
            except Exception as e:
                self.log_bug('ORDER_MONITORING', 'MEDIUM',
                           f'Order monitoring test {i} failed: {str(e)}')
                monitoring_bugs += 1
        
        # Wait for order monitoring to process
        time.sleep(10)
        
        # Check final memory usage
        final_memory = self.get_memory_usage()
        total_growth = final_memory - initial_memory
        if total_growth > self.memory_threshold_mb * 2:
            self.log_bug('ORDER_MONITORING', 'HIGH',
                       f'Significant memory growth detected: {total_growth:.1f}MB',
                       {'initial_mb': initial_memory, 'final_mb': final_memory})
            monitoring_bugs += 1
        
        return monitoring_bugs == 0

    # ROOT CAUSE 4: DATA FLOW BUGS
    def test_data_flow_integrity(self):
        """Test data flow between components for integrity issues"""
        print("\n🔄 Testing Data Flow Integrity...")
        
        if self.db is None:
            print("   ⚠️ MongoDB not available, skipping data flow tests")
            return True
            
        data_flow_bugs = 0
        
        # Clear any existing test orders
        test_strategy = f'data_flow_test_{int(time.time())}'
        
        # Create a signal and track its flow through the system
        signal_data = {
            'symbol': 'DOGEUSD',
            'side': 'BUY', 
            'signal_strength': 0.3,
            'urgency': 'normal',
            'strategy_id': test_strategy
        }
        
        try:
            # Submit signal
            response = requests.post(f"{self.base_url}/api/signal", json=signal_data, timeout=15)
            if response.status_code == 200:
                result = response.json()
                order_id = result.get('order_id')
                
                if order_id:
                    time.sleep(5)  # Allow processing
                    
                    # Check signal was recorded
                    signals = list(self.db.signals.find({'strategy_id': test_strategy}))
                    if not signals:
                        self.log_bug('DATA_FLOW', 'HIGH',
                                   'Signal not recorded in signals collection',
                                   {'strategy_id': test_strategy})
                        data_flow_bugs += 1
                    
                    # Check order was created with order_id field
                    orders = list(self.db.orders.find({'order_id': order_id}))
                    if not orders:
                        self.log_bug('DATA_FLOW', 'CRITICAL',
                                   'Order not found with order_id field',
                                   {'order_id': order_id})
                        data_flow_bugs += 1
                    else:
                        order = orders[0]
                        required_fields = ['order_id', 'symbol', 'side', 'quantity', 'status']
                        missing_fields = [f for f in required_fields if f not in order]
                        if missing_fields:
                            self.log_bug('DATA_FLOW', 'HIGH',
                                       'Order missing required fields',
                                       {'order_id': order_id, 'missing_fields': missing_fields})
                            data_flow_bugs += 1
                    
                    # Check risk checks were recorded
                    risk_checks = list(self.db.risk_checks.find({'order_id': order_id}))
                    if not risk_checks:
                        self.log_bug('DATA_FLOW', 'MEDIUM',
                                   'No risk checks recorded for order',
                                   {'order_id': order_id})
                        data_flow_bugs += 1
                        
        except Exception as e:
            self.log_bug('DATA_FLOW', 'HIGH',
                       f'Data flow integrity test failed: {str(e)}')
            data_flow_bugs += 1
        
        return data_flow_bugs == 0

    # ROOT CAUSE 5: DATA INTEGRITY BUGS
    def test_database_integrity(self):
        """Test for database integrity issues like duplicates and orphaned records"""
        print("\n🗄️ Testing Database Integrity...")
        
        if self.db is None:
            print("   ⚠️ MongoDB not available, skipping database integrity tests")
            return True
            
        integrity_bugs = 0
        
        # Check for duplicate orders
        duplicate_orders = list(self.db.orders.aggregate([
            {'$group': {'_id': '$order_id', 'count': {'$sum': 1}}},
            {'$match': {'count': {'$gt': 1}}}
        ]))
        
        if duplicate_orders:
            self.log_bug('DATA_INTEGRITY', 'HIGH',
                       f'Found {len(duplicate_orders)} duplicate order_id entries',
                       {'duplicates': duplicate_orders[:5]})
            integrity_bugs += 1
        
        # Check for orders without order_id field
        orders_without_id = self.db.orders.count_documents({'order_id': {'$exists': False}})
        if orders_without_id > 0:
            self.log_bug('DATA_INTEGRITY', 'CRITICAL',
                       f'Found {orders_without_id} orders without order_id field')
            integrity_bugs += 1
        
        # Check for orphaned risk_checks (risk checks without corresponding orders)
        all_risk_order_ids = set([doc['order_id'] for doc in self.db.risk_checks.find({}, {'order_id': 1}) if 'order_id' in doc])
        all_order_ids = set([doc['order_id'] for doc in self.db.orders.find({}, {'order_id': 1}) if 'order_id' in doc])
        
        orphaned_risk_checks = all_risk_order_ids - all_order_ids
        if orphaned_risk_checks:
            self.log_bug('DATA_INTEGRITY', 'MEDIUM',
                       f'Found {len(orphaned_risk_checks)} orphaned risk checks',
                       {'sample_orphans': list(orphaned_risk_checks)[:5]})
            integrity_bugs += 1
        
        # Check for missing indexes
        collections_to_check = ['orders', 'signals', 'risk_checks', 'order_fills']
        for collection_name in collections_to_check:
            if collection_name in self.db.list_collection_names():
                indexes = self.db[collection_name].list_indexes()
                index_names = [idx['name'] for idx in indexes]
                
                # Check for basic indexes
                expected_indexes = ['order_id_1', 'timestamp_-1', 'symbol_1']
                missing_indexes = [idx for idx in expected_indexes if idx not in index_names]
                
                if missing_indexes:
                    self.log_bug('DATA_INTEGRITY', 'MEDIUM',
                               f'Collection {collection_name} missing indexes',
                               {'missing': missing_indexes})
                    integrity_bugs += 1
        
        return integrity_bugs == 0

    # ROOT CAUSE 6: PERFORMANCE BUGS
    def test_concurrent_performance(self):
        """Test system performance under concurrent load"""
        print("\n⚡ Testing Concurrent Performance...")
        
        performance_bugs = 0
        initial_memory = self.get_memory_usage()
        
        def send_concurrent_signal(thread_id: int):
            """Send a signal from a worker thread"""
            signal_data = {
                'symbol': 'SOLUSD',
                'side': 'BUY',
                'signal_strength': 0.1,
                'urgency': 'normal',
                'strategy_id': f'perf_test_{thread_id}_{uuid.uuid4()}'
            }
            
            start_time = time.time()
            try:
                response = requests.post(f"{self.base_url}/api/signal", 
                                       json=signal_data, timeout=30)
                end_time = time.time()
                response_time = end_time - start_time
                
                return {
                    'thread_id': thread_id,
                    'status_code': response.status_code,
                    'response_time': response_time,
                    'success': response.status_code == 200
                }
            except Exception as e:
                end_time = time.time()
                return {
                    'thread_id': thread_id,
                    'status_code': 0,
                    'response_time': end_time - start_time,
                    'success': False,
                    'error': str(e)
                }
        
        # Execute concurrent requests
        with ThreadPoolExecutor(max_workers=self.concurrent_load) as executor:
            futures = [executor.submit(send_concurrent_signal, i) 
                      for i in range(self.concurrent_load)]
            
            results = []
            for future in concurrent.futures.as_completed(futures, timeout=120):
                results.append(future.result())
        
        # Analyze results
        successful_requests = [r for r in results if r['success']]
        failed_requests = [r for r in results if not r['success']]
        
        success_rate = len(successful_requests) / len(results)
        if success_rate < 0.95:  # Less than 95% success rate
            self.log_performance_issue('CONCURRENT_LOAD', 'success_rate', 
                                     success_rate, 0.95)
            performance_bugs += 1
        
        # Check response times
        if successful_requests:
            avg_response_time = sum(r['response_time'] for r in successful_requests) / len(successful_requests)
            max_response_time = max(r['response_time'] for r in successful_requests)
            
            if avg_response_time > 5.0:  # Average > 5 seconds
                self.log_performance_issue('CONCURRENT_LOAD', 'avg_response_time_seconds',
                                         avg_response_time, 5.0)
                performance_bugs += 1
                
            if max_response_time > 15.0:  # Max > 15 seconds
                self.log_performance_issue('CONCURRENT_LOAD', 'max_response_time_seconds',
                                         max_response_time, 15.0)
                performance_bugs += 1
        
        # Check memory usage after load
        time.sleep(5)  # Allow cleanup
        final_memory = self.get_memory_usage()
        memory_growth = final_memory - initial_memory
        
        if memory_growth > self.memory_threshold_mb * 3:  # 3x threshold after load test
            self.log_bug('PERFORMANCE', 'HIGH',
                       f'Excessive memory growth under load: {memory_growth:.1f}MB',
                       {'concurrent_requests': self.concurrent_load})
            performance_bugs += 1
        
        return performance_bugs == 0

    # ROOT CAUSE 7: SECURITY BUGS
    def test_security_vulnerabilities(self):
        """Test for security vulnerabilities"""
        print("\n🔒 Testing Security Vulnerabilities...")
        
        security_bugs = 0
        
        # Test path traversal attacks (should be blocked)
        path_traversal_attempts = [
            '/api/signal/../system/health',
            '/api/../monitoring/health',
            '/api/orders/../../../etc/passwd',
            '/api\\..\\system\\health',
            '/api/signal/..%2f..%2fsystem%2fhealth',
        ]
        
        for attack_path in path_traversal_attempts:
            try:
                response = requests.get(f"{self.base_url}{attack_path}", timeout=10)
                if response.status_code == 200:
                    # This should NOT succeed - it's a security vulnerability
                    self.log_bug('SECURITY', 'CRITICAL',
                               f'Path traversal attack succeeded: {attack_path}',
                               {'status_code': response.status_code})
                    security_bugs += 1
                elif response.status_code not in [400, 403, 404]:
                    # Should return proper error codes
                    self.log_bug('SECURITY', 'MEDIUM',
                               f'Unexpected response to path traversal: {response.status_code}',
                               {'path': attack_path})
                    security_bugs += 1
            except Exception as e:
                # Exceptions are OK for security tests
                pass
        
        # Test SQL injection attempts in POST data
        sql_injection_attempts = [
            {'symbol': "'; DROP TABLE orders; --", 'side': 'BUY', 'signal_strength': 0.5, 'urgency': 'normal', 'strategy_id': 'test'},
            {'symbol': "BTCUSD'; UPDATE orders SET quantity=999999; --", 'side': 'BUY', 'signal_strength': 0.5, 'urgency': 'normal', 'strategy_id': 'test'},
        ]
        
        for injection_data in sql_injection_attempts:
            try:
                response = requests.post(f"{self.base_url}/api/signal", 
                                       json=injection_data, timeout=10)
                if response.status_code == 200:
                    # Should be blocked by validation
                    self.log_bug('SECURITY', 'HIGH',
                               'SQL injection attempt not blocked by validation',
                               {'injection_data': injection_data})
                    security_bugs += 1
            except Exception as e:
                # Exceptions are acceptable for malformed requests
                pass
        
        # Test for information disclosure in error messages
        try:
            response = requests.post(f"{self.base_url}/api/signal", 
                                   json={'invalid': 'data'}, timeout=10)
            if response.status_code == 500:
                error_text = response.text.lower()
                sensitive_info = ['traceback', 'stack trace', 'file path', 'database', 'mongodb']
                for info in sensitive_info:
                    if info in error_text:
                        self.log_bug('SECURITY', 'MEDIUM',
                                   f'Information disclosure in error message: {info}',
                                   {'response_snippet': error_text[:200]})
                        security_bugs += 1
                        break
        except Exception as e:
            pass
        
        return security_bugs == 0

    # ROOT CAUSE 8: API COMPLETENESS BUGS
    def test_api_endpoint_completeness(self):
        """Test that all API endpoints work correctly and return proper data"""
        print("\n🔗 Testing API Endpoint Completeness...")
        
        api_bugs = 0
        
        # Test all critical API endpoints
        endpoints_to_test = [
            ('/api/status', 'GET'),
            ('/api/positions', 'GET'),
            ('/api/portfolio/summary', 'GET'),
            ('/api/orders/active', 'GET'),
            ('/api/portfolio', 'GET'),
            ('/api/trades', 'GET'),
            ('/api/system/health', 'GET'),
            ('/api/risk/limits', 'GET'),
        ]
        
        for endpoint, method in endpoints_to_test:
            try:
                if method == 'GET':
                    response = requests.get(f"{self.base_url}{endpoint}", timeout=10)
                else:
                    continue  # Only testing GET endpoints for now
                
                if response.status_code != 200:
                    self.log_bug('API_COMPLETENESS', 'HIGH',
                               f'Endpoint {endpoint} returned {response.status_code}',
                               {'method': method, 'endpoint': endpoint})
                    api_bugs += 1
                    continue
                
                # Test JSON response validity
                try:
                    data = response.json()
                    if not isinstance(data, dict):
                        self.log_bug('API_COMPLETENESS', 'MEDIUM',
                                   f'Endpoint {endpoint} returned non-dict response',
                                   {'response_type': type(data).__name__})
                        api_bugs += 1
                except json.JSONDecodeError:
                    self.log_bug('API_COMPLETENESS', 'HIGH',
                               f'Endpoint {endpoint} returned invalid JSON',
                               {'response_text': response.text[:200]})
                    api_bugs += 1
                
                # Test for ObjectId serialization issues
                response_text = response.text
                if 'ObjectId(' in response_text:
                    self.log_bug('API_COMPLETENESS', 'HIGH',
                               f'Endpoint {endpoint} has ObjectId serialization issue',
                               {'response_snippet': response_text[:200]})
                    api_bugs += 1
                    
            except Exception as e:
                self.log_bug('API_COMPLETENESS', 'HIGH',
                           f'Endpoint {endpoint} failed with exception: {str(e)}')
                api_bugs += 1
        
        return api_bugs == 0

    def run_all_tests(self):
        """Run all bug hunting tests"""
        print("🕵️ STARTING ADVANCED BUG HUNTING SUITE")
        print("=" * 60)
        
        start_time = time.time()
        test_results = {}
        
        # Run all test categories
        tests = [
            ("Input Validation", self.test_signal_validation_edge_cases),
            ("Risk Management", self.test_risk_management_enforcement), 
            ("Order Monitoring", self.test_order_lifecycle_monitoring),
            ("Data Flow", self.test_data_flow_integrity),
            ("Database Integrity", self.test_database_integrity),
            ("Performance", self.test_concurrent_performance),
            ("Security", self.test_security_vulnerabilities),
            ("API Completeness", self.test_api_endpoint_completeness),
        ]
        
        for test_name, test_func in tests:
            print(f"\n{'='*60}")
            print(f"Running: {test_name}")
            print(f"{'='*60}")
            
            try:
                test_start = time.time()
                result = test_func()
                test_duration = time.time() - test_start
                
                test_results[test_name] = {
                    'passed': result,
                    'duration': test_duration,
                    'status': 'PASSED' if result else 'FAILED'
                }
                
                print(f"✅ {test_name}: {test_results[test_name]['status']} ({test_duration:.1f}s)")
                
            except Exception as e:
                test_duration = time.time() - test_start
                test_results[test_name] = {
                    'passed': False,
                    'duration': test_duration,
                    'status': 'ERROR',
                    'error': str(e)
                }
                print(f"❌ {test_name}: ERROR ({test_duration:.1f}s) - {str(e)}")
        
        # Generate comprehensive report
        total_duration = time.time() - start_time
        self.generate_bug_hunting_report(test_results, total_duration)
        
        return len(self.bugs_found) == 0

    def generate_bug_hunting_report(self, test_results: Dict, total_duration: float):
        """Generate comprehensive bug hunting report"""
        print(f"\n{'='*80}")
        print("🕵️ ADVANCED BUG HUNTING REPORT")
        print(f"{'='*80}")
        
        # Summary statistics
        total_tests = len(test_results)
        passed_tests = sum(1 for r in test_results.values() if r['passed'])
        failed_tests = total_tests - passed_tests
        
        print(f"\n📊 TEST SUMMARY:")
        print(f"   Total Tests: {total_tests}")
        print(f"   Passed: {passed_tests}")
        print(f"   Failed: {failed_tests}")
        print(f"   Success Rate: {(passed_tests/total_tests)*100:.1f}%")
        print(f"   Total Duration: {total_duration:.1f}s")
        
        # Bug summary
        critical_bugs = len([b for b in self.bugs_found if b['severity'] == 'CRITICAL'])
        high_bugs = len([b for b in self.bugs_found if b['severity'] == 'HIGH'])
        medium_bugs = len([b for b in self.bugs_found if b['severity'] == 'MEDIUM'])
        
        print(f"\n🐛 BUGS DISCOVERED:")
        print(f"   Critical: {critical_bugs}")
        print(f"   High: {high_bugs}")
        print(f"   Medium: {medium_bugs}")
        print(f"   Total: {len(self.bugs_found)}")
        
        if self.bugs_found:
            print(f"\n🚨 BUG DETAILS:")
            for bug in self.bugs_found:
                print(f"   [{bug['severity']}] {bug['category']}: {bug['description']}")
        
        # Performance issues
        if self.performance_issues:
            print(f"\n⚡ PERFORMANCE ISSUES: {len(self.performance_issues)}")
            for issue in self.performance_issues:
                print(f"   {issue['test']}: {issue['metric']} = {issue['value']} (threshold: {issue['threshold']})")
        
        # Save detailed report
        report = {
            'timestamp': datetime.now().isoformat(),
            'summary': {
                'total_tests': total_tests,
                'passed_tests': passed_tests,
                'failed_tests': failed_tests,
                'success_rate': (passed_tests/total_tests)*100,
                'total_duration': total_duration,
                'bugs_found': len(self.bugs_found),
                'performance_issues': len(self.performance_issues)
            },
            'test_results': test_results,
            'bugs_found': self.bugs_found,
            'performance_issues': self.performance_issues,
            'recommendations': self._generate_recommendations()
        }
        
        report_file = f"advanced_bug_hunting_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        with open(report_file, 'w') as f:
            json.dump(report, f, indent=2, default=str)
        
        print(f"\n📝 Detailed report saved to: {report_file}")
        
        # Final assessment
        if len(self.bugs_found) == 0:
            print(f"\n✅ SYSTEM STATUS: CLEAN - No bugs discovered!")
        elif critical_bugs > 0:
            print(f"\n🚨 SYSTEM STATUS: CRITICAL ISSUES FOUND - Immediate attention required!")
        elif high_bugs > 0:
            print(f"\n⚠️ SYSTEM STATUS: HIGH PRIORITY ISSUES - Should be addressed soon")
        else:
            print(f"\n📝 SYSTEM STATUS: MINOR ISSUES - Consider addressing during next maintenance")

    def _generate_recommendations(self) -> List[str]:
        """Generate recommendations based on discovered issues"""
        recommendations = []
        
        if any(b['category'] == 'INPUT_VALIDATION' for b in self.bugs_found):
            recommendations.append("Strengthen input validation with more comprehensive edge case testing")
        
        if any(b['category'] == 'RISK_MANAGEMENT' for b in self.bugs_found):
            recommendations.append("Review and enhance risk management controls and enforcement")
        
        if any(b['category'] == 'SECURITY' for b in self.bugs_found):
            recommendations.append("Conduct security audit and implement additional protective measures")
        
        if any(b['severity'] == 'CRITICAL' for b in self.bugs_found):
            recommendations.append("Address all critical bugs immediately before production deployment")
        
        if self.performance_issues:
            recommendations.append("Optimize system performance and investigate memory usage patterns")
        
        if not recommendations:
            recommendations.append("System appears stable - continue regular monitoring and testing")
        
        return recommendations


if __name__ == "__main__":
    hunter = AdvancedBugHunter()
    success = hunter.run_all_tests()
    exit(0 if success else 1)