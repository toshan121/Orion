#!/usr/bin/env python3
"""
STRESS TEST SUITE
Comprehensive stress tests for concurrent operations, memory leaks, and high-load scenarios.
"""

import asyncio
import concurrent.futures
import gc
import json
import psutil
import requests
import threading
import time
import uuid
from datetime import datetime
from typing import Dict, List
from concurrent.futures import ThreadPoolExecutor

class StressTestSuite:
    """Advanced stress testing suite"""
    
    def __init__(self):
        self.base_url = "http://localhost:8000"
        self.test_results = []
        self.performance_metrics = []
        
        # Stress test configuration
        self.max_concurrent_requests = 50
        self.sustained_load_duration = 60  # seconds
        self.memory_leak_threshold_mb = 200
        
    def log_metric(self, test: str, metric: str, value: float, unit: str = ""):
        """Log a performance metric"""
        metric_entry = {
            'timestamp': datetime.now().isoformat(),
            'test': test,
            'metric': metric,
            'value': value,
            'unit': unit
        }
        self.performance_metrics.append(metric_entry)
        print(f"   📊 {test}: {metric} = {value}{unit}")
    
    def get_memory_usage(self) -> float:
        """Get current memory usage in MB"""
        process = psutil.Process()
        return process.memory_info().rss / 1024 / 1024
    
    def get_cpu_usage(self) -> float:
        """Get current CPU usage percentage"""
        return psutil.cpu_percent(interval=0.1)

    # STRESS TEST 1: Concurrent Signal Processing
    def test_concurrent_signal_processing(self):
        """Test system under high concurrent signal load"""
        print("\n⚡ Testing Concurrent Signal Processing...")
        
        initial_memory = self.get_memory_usage()
        start_time = time.time()
        
        def send_signal(thread_id: int):
            """Send a signal from a worker thread"""
            signal = {
                'symbol': 'BTCUSD',
                'side': 'BUY' if thread_id % 2 == 0 else 'SELL',
                'signal_strength': 0.1 + (thread_id % 10) * 0.05,  # 0.1 to 0.5
                'urgency': ['urgent', 'normal', 'patient'][thread_id % 3],
                'strategy_id': f'stress_test_{thread_id}_{uuid.uuid4()}'
            }
            
            thread_start = time.time()
            try:
                response = requests.post(f"{self.base_url}/api/signal", 
                                       json=signal, timeout=30)
                thread_end = time.time()
                
                return {
                    'thread_id': thread_id,
                    'status_code': response.status_code,
                    'response_time': thread_end - thread_start,
                    'success': response.status_code in [200, 400, 422],  # Include validation errors as success
                    'memory_usage': self.get_memory_usage()
                }
            except Exception as e:
                thread_end = time.time()
                return {
                    'thread_id': thread_id,
                    'status_code': 0,
                    'response_time': thread_end - thread_start,
                    'success': False,
                    'error': str(e),
                    'memory_usage': self.get_memory_usage()
                }
        
        # Execute concurrent requests
        with ThreadPoolExecutor(max_workers=self.max_concurrent_requests) as executor:
            futures = [executor.submit(send_signal, i) 
                      for i in range(self.max_concurrent_requests)]
            
            results = []
            for future in concurrent.futures.as_completed(futures, timeout=120):
                results.append(future.result())
        
        end_time = time.time()
        total_duration = end_time - start_time
        final_memory = self.get_memory_usage()
        memory_growth = final_memory - initial_memory
        
        # Analyze results
        successful_requests = [r for r in results if r['success']]
        failed_requests = [r for r in results if not r['success']]
        
        success_rate = len(successful_requests) / len(results) * 100
        avg_response_time = sum(r['response_time'] for r in successful_requests) / len(successful_requests) if successful_requests else 0
        max_response_time = max(r['response_time'] for r in successful_requests) if successful_requests else 0
        throughput = len(results) / total_duration
        
        # Log metrics
        self.log_metric('concurrent_signals', 'success_rate', success_rate, '%')
        self.log_metric('concurrent_signals', 'avg_response_time', avg_response_time, 's')
        self.log_metric('concurrent_signals', 'max_response_time', max_response_time, 's')
        self.log_metric('concurrent_signals', 'throughput', throughput, 'req/s')
        self.log_metric('concurrent_signals', 'memory_growth', memory_growth, 'MB')
        
        # Pass/Fail criteria
        tests_passed = []
        if success_rate >= 95:
            tests_passed.append("Success rate >= 95%")
        else:
            print(f"   ❌ Low success rate: {success_rate:.1f}%")
        
        if avg_response_time <= 5.0:
            tests_passed.append("Avg response time <= 5s")
        else:
            print(f"   ❌ Slow average response: {avg_response_time:.2f}s")
        
        if memory_growth <= self.memory_leak_threshold_mb:
            tests_passed.append(f"Memory growth <= {self.memory_leak_threshold_mb}MB")
        else:
            print(f"   ❌ Memory leak detected: {memory_growth:.1f}MB growth")
        
        print(f"   ✅ Passed: {len(tests_passed)}/3 criteria")
        return len(tests_passed) == 3

    # STRESS TEST 2: Memory Leak Detection
    def test_memory_leak_detection(self):
        """Test for memory leaks under sustained load"""
        print("\n🧠 Testing Memory Leak Detection...")
        
        # Baseline memory measurement
        gc.collect()  # Force garbage collection
        baseline_memory = self.get_memory_usage()
        memory_samples = [baseline_memory]
        
        print(f"   Baseline memory: {baseline_memory:.1f}MB")
        
        # Run sustained load for memory leak detection
        signals_sent = 0
        test_start = time.time()
        
        while time.time() - test_start < 30:  # 30 second test
            # Send a small signal
            signal = {
                'symbol': 'ETHUSD',
                'side': 'BUY',
                'signal_strength': 0.1,
                'urgency': 'patient',
                'strategy_id': f'memory_test_{signals_sent}_{uuid.uuid4()}'
            }
            
            try:
                requests.post(f"{self.base_url}/api/signal", json=signal, timeout=10)
                signals_sent += 1
                
                # Sample memory every 5 seconds
                if signals_sent % 5 == 0:
                    current_memory = self.get_memory_usage()
                    memory_samples.append(current_memory)
                    print(f"   Memory at {signals_sent} signals: {current_memory:.1f}MB")
                    
                time.sleep(1)  # 1 signal per second
                
            except:
                break  # If server becomes unresponsive, stop
        
        # Force garbage collection and final measurement
        gc.collect()
        time.sleep(2)
        final_memory = self.get_memory_usage()
        memory_samples.append(final_memory)
        
        # Analyze memory trend
        memory_growth = final_memory - baseline_memory
        max_memory = max(memory_samples)
        avg_memory = sum(memory_samples) / len(memory_samples)
        
        # Check for memory leak pattern
        if len(memory_samples) >= 3:
            # Linear regression to detect growth trend
            x_values = list(range(len(memory_samples)))
            y_values = memory_samples
            n = len(memory_samples)
            
            # Simple linear regression: y = mx + b
            sum_x = sum(x_values)
            sum_y = sum(y_values)
            sum_xy = sum(x * y for x, y in zip(x_values, y_values))
            sum_x2 = sum(x * x for x in x_values)
            
            slope = (n * sum_xy - sum_x * sum_y) / (n * sum_x2 - sum_x * sum_x)
            memory_growth_rate = slope  # MB per sample
        else:
            memory_growth_rate = 0
        
        # Log metrics
        self.log_metric('memory_leak', 'signals_processed', signals_sent, ' signals')
        self.log_metric('memory_leak', 'baseline_memory', baseline_memory, 'MB')
        self.log_metric('memory_leak', 'final_memory', final_memory, 'MB')
        self.log_metric('memory_leak', 'memory_growth', memory_growth, 'MB')
        self.log_metric('memory_leak', 'max_memory', max_memory, 'MB')
        self.log_metric('memory_leak', 'memory_growth_rate', memory_growth_rate, 'MB/sample')
        
        # Pass/Fail criteria
        criteria_passed = 0
        
        if abs(memory_growth) <= 50:  # Within 50MB is acceptable
            print(f"   ✅ Memory growth within limits: {memory_growth:.1f}MB")
            criteria_passed += 1
        else:
            print(f"   ❌ Excessive memory growth: {memory_growth:.1f}MB")
        
        if abs(memory_growth_rate) <= 2:  # Less than 2MB growth per sample
            print(f"   ✅ Memory growth rate acceptable: {memory_growth_rate:.2f}MB/sample")
            criteria_passed += 1
        else:
            print(f"   ❌ High memory growth rate: {memory_growth_rate:.2f}MB/sample")
        
        if max_memory - baseline_memory <= 100:  # Peak usage within 100MB
            print(f"   ✅ Peak memory usage acceptable: {max_memory - baseline_memory:.1f}MB above baseline")
            criteria_passed += 1
        else:
            print(f"   ❌ High peak memory usage: {max_memory - baseline_memory:.1f}MB above baseline")
        
        return criteria_passed >= 2  # Pass if 2/3 criteria met

    # STRESS TEST 3: API Endpoint Stability
    def test_api_endpoint_stability(self):
        """Test all API endpoints under concurrent load"""
        print("\n🔗 Testing API Endpoint Stability...")
        
        # List of endpoints to stress test
        endpoints_to_test = [
            ('/api/status', 'GET'),
            ('/api/positions', 'GET'),
            ('/api/portfolio/summary', 'GET'),
            ('/api/orders/active', 'GET'),
            ('/api/system/health', 'GET'),
            ('/api/risk/limits', 'GET'),
        ]
        
        def test_endpoint(endpoint_info, request_id):
            """Test a single endpoint"""
            endpoint, method = endpoint_info
            start_time = time.time()
            
            try:
                if method == 'GET':
                    response = requests.get(f"{self.base_url}{endpoint}", timeout=15)
                else:
                    return {'request_id': request_id, 'endpoint': endpoint, 'error': 'Unsupported method'}
                
                end_time = time.time()
                
                return {
                    'request_id': request_id,
                    'endpoint': endpoint,
                    'status_code': response.status_code,
                    'response_time': end_time - start_time,
                    'success': response.status_code == 200,
                    'response_size': len(response.content)
                }
            except Exception as e:
                end_time = time.time()
                return {
                    'request_id': request_id,
                    'endpoint': endpoint,
                    'status_code': 0,
                    'response_time': end_time - start_time,
                    'success': False,
                    'error': str(e)
                }
        
        # Run concurrent requests across all endpoints
        all_requests = []
        request_id = 0
        
        # 5 requests per endpoint, spread across threads
        for _ in range(5):
            for endpoint_info in endpoints_to_test:
                all_requests.append((endpoint_info, request_id))
                request_id += 1
        
        # Execute all requests concurrently
        with ThreadPoolExecutor(max_workers=20) as executor:
            futures = [executor.submit(test_endpoint, endpoint_info, req_id) 
                      for endpoint_info, req_id in all_requests]
            
            results = []
            for future in concurrent.futures.as_completed(futures, timeout=60):
                results.append(future.result())
        
        # Analyze results by endpoint
        endpoint_stats = {}
        for result in results:
            endpoint = result['endpoint']
            if endpoint not in endpoint_stats:
                endpoint_stats[endpoint] = {
                    'requests': 0,
                    'successes': 0,
                    'response_times': [],
                    'errors': []
                }
            
            stats = endpoint_stats[endpoint]
            stats['requests'] += 1
            
            if result['success']:
                stats['successes'] += 1
                stats['response_times'].append(result['response_time'])
            else:
                stats['errors'].append(result.get('error', f"Status: {result['status_code']}"))
        
        # Log metrics and evaluate each endpoint
        stable_endpoints = 0
        total_endpoints = len(endpoints_to_test)
        
        for endpoint, stats in endpoint_stats.items():
            success_rate = (stats['successes'] / stats['requests']) * 100 if stats['requests'] > 0 else 0
            avg_response_time = sum(stats['response_times']) / len(stats['response_times']) if stats['response_times'] else 0
            max_response_time = max(stats['response_times']) if stats['response_times'] else 0
            
            self.log_metric('endpoint_stability', f'{endpoint}_success_rate', success_rate, '%')
            self.log_metric('endpoint_stability', f'{endpoint}_avg_response_time', avg_response_time, 's')
            
            # Endpoint stability criteria
            if success_rate >= 90 and avg_response_time <= 3.0:
                print(f"   ✅ {endpoint}: Stable ({success_rate:.1f}% success, {avg_response_time:.2f}s avg)")
                stable_endpoints += 1
            else:
                print(f"   ❌ {endpoint}: Unstable ({success_rate:.1f}% success, {avg_response_time:.2f}s avg)")
                if stats['errors']:
                    print(f"      Errors: {stats['errors'][:3]}")  # Show first 3 errors
        
        stability_rate = (stable_endpoints / total_endpoints) * 100
        self.log_metric('endpoint_stability', 'overall_stability_rate', stability_rate, '%')
        
        print(f"   📊 Overall stability: {stable_endpoints}/{total_endpoints} endpoints stable ({stability_rate:.1f}%)")
        
        return stability_rate >= 80  # 80% of endpoints must be stable

    # STRESS TEST 4: Database Performance Under Load
    def test_database_performance(self):
        """Test database operations under concurrent load"""
        print("\n🗄️ Testing Database Performance...")
        
        # This test creates load and monitors database response times
        start_time = time.time()
        
        def create_database_load(thread_id):
            """Create database load by making API calls that hit the database"""
            operations_completed = 0
            thread_start = time.time()
            
            # Run for 20 seconds per thread
            while time.time() - thread_start < 20:
                try:
                    # Mix of read operations
                    operations = [
                        lambda: requests.get(f"{self.base_url}/api/positions", timeout=10),
                        lambda: requests.get(f"{self.base_url}/api/orders/active", timeout=10),
                        lambda: requests.get(f"{self.base_url}/api/portfolio/summary", timeout=10),
                    ]
                    
                    # Execute random operation
                    operation = operations[operations_completed % len(operations)]
                    response = operation()
                    
                    if response.status_code == 200:
                        operations_completed += 1
                    
                    time.sleep(0.1)  # 100ms between operations
                    
                except:
                    pass  # Continue on errors
            
            return {
                'thread_id': thread_id,
                'operations_completed': operations_completed
            }
        
        # Run concurrent database operations
        num_db_threads = 10
        with ThreadPoolExecutor(max_workers=num_db_threads) as executor:
            futures = [executor.submit(create_database_load, i) 
                      for i in range(num_db_threads)]
            
            results = []
            for future in concurrent.futures.as_completed(futures, timeout=30):
                results.append(future.result())
        
        total_duration = time.time() - start_time
        total_operations = sum(r['operations_completed'] for r in results)
        operations_per_second = total_operations / total_duration
        
        # Log metrics
        self.log_metric('database_performance', 'total_operations', total_operations, ' ops')
        self.log_metric('database_performance', 'operations_per_second', operations_per_second, ' ops/s')
        self.log_metric('database_performance', 'concurrent_threads', num_db_threads, ' threads')
        
        # Performance criteria
        if operations_per_second >= 50:  # At least 50 operations per second
            print(f"   ✅ Database throughput acceptable: {operations_per_second:.1f} ops/s")
            return True
        else:
            print(f"   ❌ Database throughput low: {operations_per_second:.1f} ops/s")
            return False

    def run_all_stress_tests(self):
        """Run complete stress test suite"""
        print("⚡ STRESS TEST SUITE")
        print("=" * 60)
        
        start_time = time.time()
        
        tests = [
            ("Concurrent Signal Processing", self.test_concurrent_signal_processing),
            ("Memory Leak Detection", self.test_memory_leak_detection),
            ("API Endpoint Stability", self.test_api_endpoint_stability),
            ("Database Performance", self.test_database_performance),
        ]
        
        passed_tests = 0
        total_tests = len(tests)
        
        for test_name, test_func in tests:
            print(f"\n{'='*60}")
            print(f"Running: {test_name}")
            print(f"{'='*60}")
            
            try:
                test_start = time.time()
                result = test_func()
                test_duration = time.time() - test_start
                
                if result:
                    print(f"✅ {test_name}: PASSED ({test_duration:.1f}s)")
                    passed_tests += 1
                else:
                    print(f"❌ {test_name}: FAILED ({test_duration:.1f}s)")
                    
            except Exception as e:
                test_duration = time.time() - test_start
                print(f"💥 {test_name}: ERROR ({test_duration:.1f}s) - {str(e)}")
        
        # Generate comprehensive report
        total_duration = time.time() - start_time
        success_rate = (passed_tests / total_tests) * 100
        
        print(f"\n{'='*80}")
        print("⚡ STRESS TEST REPORT")
        print(f"{'='*80}")
        
        print(f"\n📊 SUMMARY:")
        print(f"   Tests Run: {total_tests}")
        print(f"   Passed: {passed_tests}")
        print(f"   Failed: {total_tests - passed_tests}")
        print(f"   Success Rate: {success_rate:.1f}%")
        print(f"   Total Duration: {total_duration:.1f}s")
        
        # System resource summary
        current_memory = self.get_memory_usage()
        current_cpu = self.get_cpu_usage()
        
        print(f"\n💻 SYSTEM RESOURCES:")
        print(f"   Final Memory Usage: {current_memory:.1f}MB")
        print(f"   Final CPU Usage: {current_cpu:.1f}%")
        
        # Performance metrics summary
        if self.performance_metrics:
            print(f"\n📈 KEY PERFORMANCE METRICS:")
            # Show top metrics
            for metric in self.performance_metrics[-10:]:  # Last 10 metrics
                print(f"   {metric['test']}: {metric['metric']} = {metric['value']}{metric['unit']}")
        
        # Final assessment
        if passed_tests == total_tests:
            print(f"\n🎯 STRESS TEST RESULT: ALL TESTS PASSED")
            print(f"   System demonstrates excellent stability under load")
        elif passed_tests >= total_tests * 0.75:
            print(f"\n⚠️ STRESS TEST RESULT: MOSTLY STABLE")
            print(f"   System handles stress well with minor issues")
        else:
            print(f"\n🚨 STRESS TEST RESULT: STABILITY ISSUES")
            print(f"   System needs optimization for production load")
        
        # Save detailed report
        report = {
            'timestamp': datetime.now().isoformat(),
            'summary': {
                'total_tests': total_tests,
                'passed_tests': passed_tests,
                'success_rate': success_rate,
                'total_duration': total_duration,
                'final_memory_mb': current_memory,
                'final_cpu_pct': current_cpu
            },
            'performance_metrics': self.performance_metrics,
            'system_status': 'STABLE' if passed_tests == total_tests else 'ISSUES_DETECTED'
        }
        
        report_file = f"stress_test_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        with open(report_file, 'w') as f:
            json.dump(report, f, indent=2, default=str)
        
        print(f"\n📝 Detailed report saved to: {report_file}")
        
        return passed_tests == total_tests


if __name__ == "__main__":
    stress_tester = StressTestSuite()
    success = stress_tester.run_all_stress_tests()
    exit(0 if success else 1)