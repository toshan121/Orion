#!/usr/bin/env python3
"""
SILENT FAILURE HUNTER
Designed to find exceptions that occur without proper logging, error messages, or debug context.
These are the most dangerous bugs - they fail silently and are hard to debug.
"""

import requests
import time
import json
import pymongo
import threading
import random
import string
import uuid
from datetime import datetime, timezone
from concurrent.futures import ThreadPoolExecutor
import subprocess
import re
import os

class SilentFailureHunter:
    """Hunt for silent failures - exceptions without proper error logging"""
    
    def __init__(self):
        self.base_url = "http://localhost:8000"
        self.webapp_url = "http://localhost:8080"
        self.silent_failures = []
        self.bare_exceptions = []
        self.missing_context_errors = []
        self.log_capture = []
        
        # MongoDB connection for checking data corruption
        try:
            self.mongo_client = pymongo.MongoClient('mongodb://admin:gapmining123@localhost:27017/')
            self.db = self.mongo_client['orion']
        except:
            self.mongo_client = None
            self.db = None
    
    def log_silent_failure(self, test_name: str, description: str, details: dict = None):
        """Log a discovered silent failure"""
        failure = {
            'timestamp': datetime.now().isoformat(),
            'test': test_name,
            'description': description,
            'details': details or {}
        }
        self.silent_failures.append(failure)
        print(f"🤫 SILENT FAILURE DETECTED [{test_name}]: {description}")
        if details:
            print(f"   Details: {json.dumps(details, indent=2, default=str)}")

    def hunt_for_silent_api_failures(self):
        """Hunt for API endpoints that fail silently without proper error responses"""
        print("\n🔍 Hunting for Silent API Failures...")
        
        # Test cases that should cause specific errors with clear messages
        test_cases = [
            {
                'name': 'Invalid Signal Data',
                'endpoint': f'{self.base_url}/api/signal',
                'method': 'POST',
                'data': {'invalid': 'data'},
                'expected_error_patterns': ['validation', 'invalid', 'required', 'schema']
            },
            {
                'name': 'Missing Required Fields',
                'endpoint': f'{self.base_url}/api/signal', 
                'method': 'POST',
                'data': {'symbol': 'BTCUSD'},  # Missing side, signal_strength, etc
                'expected_error_patterns': ['missing', 'required', 'field']
            },
            {
                'name': 'Invalid Symbol Format',
                'endpoint': f'{self.base_url}/api/signal',
                'method': 'POST', 
                'data': {
                    'symbol': 'INVALID_SYMBOL_FORMAT_123456789',
                    'side': 'BUY',
                    'signal_strength': 0.5,
                    'urgency': 'normal',
                    'strategy_id': 'test'
                },
                'expected_error_patterns': ['symbol', 'invalid', 'format']
            },
            {
                'name': 'Out of Range Signal Strength',
                'endpoint': f'{self.base_url}/api/signal',
                'method': 'POST',
                'data': {
                    'symbol': 'BTCUSD',
                    'side': 'BUY', 
                    'signal_strength': 5.0,  # Way out of range
                    'urgency': 'normal',
                    'strategy_id': 'test'
                },
                'expected_error_patterns': ['range', 'strength', 'invalid', '0', '1']
            },
            {
                'name': 'Non-existent Order Cancel',
                'endpoint': f'{self.base_url}/api/cancel/nonexistent_order_id_123456',
                'method': 'POST',
                'data': None,
                'expected_error_patterns': ['not found', 'order', 'exist', 'invalid']
            }
        ]
        
        for test_case in test_cases:
            try:
                if test_case['method'] == 'POST':
                    response = requests.post(test_case['endpoint'], 
                                           json=test_case['data'], timeout=10)
                else:
                    response = requests.get(test_case['endpoint'], timeout=10)
                
                # Check for silent failures
                if response.status_code == 200:
                    # Success when there should be an error - potential silent failure
                    result = response.json()
                    if 'error' not in result and 'status' not in result:
                        self.log_silent_failure(
                            'Silent API Success',
                            f"{test_case['name']} succeeded when it should have failed",
                            {'endpoint': test_case['endpoint'], 'response': result}
                        )
                    elif result.get('status') == 'ACCEPTED':
                        # Invalid data was accepted - silent validation failure
                        self.log_silent_failure(
                            'Silent Validation Bypass', 
                            f"{test_case['name']} was accepted with invalid data",
                            {'endpoint': test_case['endpoint'], 'data': test_case['data']}
                        )
                
                elif response.status_code in [400, 422]:
                    # Error response - check if it has proper error messages
                    try:
                        error_response = response.json()
                        error_text = json.dumps(error_response).lower()
                        
                        # Check if response has meaningful error information
                        has_meaningful_error = any(pattern in error_text 
                                                 for pattern in test_case['expected_error_patterns'])
                        
                        if not has_meaningful_error:
                            self.log_silent_failure(
                                'Vague Error Response',
                                f"{test_case['name']} returned error without specific context",
                                {
                                    'endpoint': test_case['endpoint'],
                                    'status_code': response.status_code,
                                    'error_response': error_response,
                                    'expected_patterns': test_case['expected_error_patterns']
                                }
                            )
                            
                    except json.JSONDecodeError:
                        self.log_silent_failure(
                            'Non-JSON Error Response',
                            f"{test_case['name']} returned non-JSON error response",
                            {
                                'endpoint': test_case['endpoint'],
                                'status_code': response.status_code,
                                'response_text': response.text[:500]
                            }
                        )
                
                elif response.status_code == 500:
                    # Server error - check for information disclosure vs helpful error
                    try:
                        error_response = response.json()
                        error_text = json.dumps(error_response).lower()
                        
                        # Check for bare exceptions without context
                        if 'traceback' in error_text or 'exception' in error_text:
                            if not any(word in error_text for word in ['context', 'debug', 'details']):
                                self.log_silent_failure(
                                    'Bare Exception Response',
                                    f"{test_case['name']} returned raw exception without debug context", 
                                    {
                                        'endpoint': test_case['endpoint'],
                                        'error_response': error_response
                                    }
                                )
                    except:
                        pass
                        
            except Exception as e:
                # Network errors are less concerning for this test
                pass

    def hunt_for_silent_data_corruption(self):
        """Hunt for data corruption that happens silently without logging"""
        print("\n🗄️ Hunting for Silent Data Corruption...")
        
        if self.db is None:
            print("   ⚠️ MongoDB not available, skipping data corruption hunt")
            return
        
        # Send signals with known test data and check for silent corruption
        test_signals = [
            {
                'test_id': 'unicode_corruption',
                'signal': {
                    'symbol': 'TEST🚀USD',
                    'side': 'BUY',
                    'signal_strength': 0.5,
                    'urgency': 'normal', 
                    'strategy_id': 'unicode_test_💀',
                    'reason': 'Testing Unicode data integrity'
                },
                'corruption_checks': [
                    lambda doc: doc.get('symbol') == 'TEST🚀USD',
                    lambda doc: doc.get('strategy_id') == 'unicode_test_💀'
                ]
            },
            {
                'test_id': 'precision_corruption', 
                'signal': {
                    'symbol': 'PRECISIONUSD',
                    'side': 'BUY',
                    'signal_strength': 0.123456789,  # High precision
                    'urgency': 'normal',
                    'strategy_id': 'precision_test',
                    'reason': 'Testing numeric precision'
                },
                'corruption_checks': [
                    lambda doc: abs(doc.get('signal_strength', 0) - 0.123456789) < 1e-8
                ]
            },
            {
                'test_id': 'metadata_corruption',
                'signal': {
                    'symbol': 'METAUSD',
                    'side': 'BUY', 
                    'signal_strength': 0.7,
                    'urgency': 'normal',
                    'strategy_id': 'metadata_test',
                    'reason': 'Testing metadata integrity',
                    'metadata': {
                        'nested': {'deep': {'value': 'test_123'}},
                        'array': [1, 2, 3, 4, 5],
                        'special_chars': 'test\n\t\r special'
                    }
                },
                'corruption_checks': [
                    lambda doc: doc.get('metadata', {}).get('nested', {}).get('deep', {}).get('value') == 'test_123',
                    lambda doc: doc.get('metadata', {}).get('array') == [1, 2, 3, 4, 5]
                ]
            }
        ]
        
        for test in test_signals:
            try:
                # Send signal
                response = requests.post(f'{self.base_url}/api/signal', 
                                       json=test['signal'], timeout=10)
                
                if response.status_code == 200:
                    result = response.json()
                    signal_id = result.get('signal_id')
                    
                    if signal_id:
                        # Wait for processing
                        time.sleep(2)
                        
                        # Check database for corruption
                        signal_doc = self.db.signals.find_one({'signal_id': signal_id})
                        
                        if signal_doc:
                            # Run corruption checks
                            for i, check in enumerate(test['corruption_checks']):
                                try:
                                    if not check(signal_doc):
                                        self.log_silent_failure(
                                            'Silent Data Corruption',
                                            f"Data corruption in {test['test_id']} check {i+1}",
                                            {
                                                'original_signal': test['signal'],
                                                'stored_document': signal_doc,
                                                'check_index': i
                                            }
                                        )
                                except Exception as e:
                                    self.log_silent_failure(
                                        'Silent Data Corruption Check Error',
                                        f"Error checking {test['test_id']}: {str(e)}",
                                        {'test_id': test['test_id'], 'check_index': i}
                                    )
                        else:
                            self.log_silent_failure(
                                'Silent Data Loss',
                                f"Signal {test['test_id']} disappeared from database",
                                {'signal_id': signal_id, 'test_id': test['test_id']}
                            )
                            
            except Exception as e:
                # Even the test failing could indicate a silent failure in error handling
                self.log_silent_failure(
                    'Silent Test Failure',
                    f"Data corruption test {test['test_id']} failed unexpectedly: {str(e)}",
                    {'test_id': test['test_id']}
                )

    def hunt_for_silent_concurrency_failures(self):
        """Hunt for race conditions and concurrency issues that fail silently"""
        print("\n🏃 Hunting for Silent Concurrency Failures...")
        
        # Test concurrent operations that might fail silently
        def concurrent_signal_sender(thread_id):
            results = []
            for i in range(10):
                signal = {
                    'symbol': 'CONCURRENTUSD',
                    'side': 'BUY',
                    'signal_strength': 0.5,
                    'urgency': 'normal',
                    'strategy_id': f'concurrent_test_{thread_id}_{i}',
                    'reason': f'Concurrent test thread {thread_id} signal {i}'
                }
                
                try:
                    response = requests.post(f'{self.base_url}/api/signal', 
                                           json=signal, timeout=5)
                    
                    if response.status_code == 200:
                        result = response.json()
                        results.append({
                            'thread_id': thread_id,
                            'signal_index': i,
                            'signal_id': result.get('signal_id'),
                            'order_id': result.get('order_id'),
                            'status': result.get('status', 'UNKNOWN')
                        })
                    else:
                        results.append({
                            'thread_id': thread_id,
                            'signal_index': i,
                            'error': f'HTTP {response.status_code}'
                        })
                        
                except Exception as e:
                    results.append({
                        'thread_id': thread_id, 
                        'signal_index': i,
                        'exception': str(e)
                    })
            
            return results
        
        # Launch concurrent threads
        with ThreadPoolExecutor(max_workers=20) as executor:
            futures = [executor.submit(concurrent_signal_sender, i) for i in range(20)]
            all_results = []
            
            for future in futures:
                try:
                    thread_results = future.result(timeout=60)
                    all_results.extend(thread_results)
                except Exception as e:
                    self.log_silent_failure(
                        'Silent Concurrency Thread Failure',
                        f"Concurrent thread failed silently: {str(e)}",
                        {'error': str(e)}
                    )
        
        # Analyze results for silent failures
        successful_results = [r for r in all_results if 'signal_id' in r]
        failed_results = [r for r in all_results if 'error' in r or 'exception' in r]
        
        # Check for duplicate IDs (race condition)
        signal_ids = [r['signal_id'] for r in successful_results if r['signal_id']]
        order_ids = [r['order_id'] for r in successful_results if r.get('order_id')]
        
        # Silent duplicate ID generation
        if len(signal_ids) != len(set(signal_ids)):
            duplicates = [sid for sid in signal_ids if signal_ids.count(sid) > 1]
            self.log_silent_failure(
                'Silent Race Condition - Duplicate Signal IDs',
                f"Concurrent operations generated duplicate signal IDs",
                {'duplicate_signal_ids': duplicates}
            )
        
        if len(order_ids) != len(set(order_ids)):
            duplicates = [oid for oid in order_ids if order_ids.count(oid) > 1]
            self.log_silent_failure(
                'Silent Race Condition - Duplicate Order IDs',
                f"Concurrent operations generated duplicate order IDs", 
                {'duplicate_order_ids': duplicates}
            )
        
        # Check database consistency for silent data corruption
        if self.db is not None:
            time.sleep(3)  # Allow processing to complete
            
            # Count database records vs successful API responses
            db_signals = self.db.signals.count_documents({
                'strategy_id': {'$regex': '^concurrent_test_'}
            })
            
            expected_signals = len(successful_results)
            
            if db_signals != expected_signals:
                self.log_silent_failure(
                    'Silent Database Inconsistency',
                    f"Database contains {db_signals} signals but API reported {expected_signals} successes",
                    {
                        'database_count': db_signals,
                        'api_success_count': expected_signals,
                        'difference': abs(db_signals - expected_signals)
                    }
                )

    def hunt_for_silent_resource_exhaustion(self):
        """Hunt for resource exhaustion that happens without proper error handling"""
        print("\n💾 Hunting for Silent Resource Exhaustion...")
        
        # Test memory exhaustion through large requests
        large_signal = {
            'symbol': 'MEMORYUSD',
            'side': 'BUY',
            'signal_strength': 0.5,
            'urgency': 'normal',
            'strategy_id': 'memory_exhaustion_test',
            'reason': 'A' * (1024 * 1024),  # 1MB reason field
            'metadata': {
                'large_data': 'B' * (5 * 1024 * 1024),  # 5MB metadata
                'array_bomb': list(range(100000))  # Large array
            }
        }
        
        try:
            response = requests.post(f'{self.base_url}/api/signal', 
                                   json=large_signal, timeout=30)
            
            if response.status_code == 200:
                result = response.json()
                # Large payload was accepted - check if it was processed correctly
                if result.get('status') == 'ACCEPTED':
                    self.log_silent_failure(
                        'Silent Memory Exhaustion Accept',
                        "System accepted extremely large payload without rejection",
                        {'payload_size_estimate': '6MB+', 'response': result}
                    )
                    
            elif response.status_code == 500:
                # Server error - check if it's a silent memory issue
                try:
                    error_data = response.json()
                    error_text = json.dumps(error_data).lower()
                    
                    if 'memory' in error_text or 'out of' in error_text:
                        if 'debug' not in error_text and 'context' not in error_text:
                            self.log_silent_failure(
                                'Silent Memory Error Without Context',
                                "Memory exhaustion error lacks debugging context",
                                {'error_response': error_data}
                            )
                except:
                    self.log_silent_failure(
                        'Silent Memory Error - Non-JSON Response',
                        "Memory exhaustion caused non-JSON error response",
                        {'response_text': response.text[:500]}
                    )
                    
        except Exception as e:
            if 'memory' in str(e).lower() or 'timeout' in str(e).lower():
                self.log_silent_failure(
                    'Silent Resource Exception',
                    f"Resource exhaustion test caused silent exception: {str(e)}",
                    {'exception_type': type(e).__name__}
                )

    def hunt_for_missing_error_context(self):
        """Hunt for errors that occur without sufficient debugging context"""
        print("\n🔍 Hunting for Missing Error Context...")
        
        # Trigger various error conditions and check if they provide sufficient context
        error_triggers = [
            {
                'name': 'Invalid JSON',
                'method': 'POST',
                'endpoint': f'{self.base_url}/api/signal',
                'data': 'invalid json string',
                'headers': {'Content-Type': 'application/json'}
            },
            {
                'name': 'Wrong Content Type', 
                'method': 'POST',
                'endpoint': f'{self.base_url}/api/signal',
                'data': {'symbol': 'BTCUSD'},
                'headers': {'Content-Type': 'text/plain'}
            },
            {
                'name': 'Very Long URL',
                'method': 'GET', 
                'endpoint': f'{self.base_url}/api/orders/' + 'A' * 10000,
                'data': None
            }
        ]
        
        for trigger in error_triggers:
            try:
                if trigger['data'] and isinstance(trigger['data'], str):
                    # Raw string data
                    response = requests.post(trigger['endpoint'],
                                           data=trigger['data'],
                                           headers=trigger.get('headers', {}),
                                           timeout=10)
                elif trigger['method'] == 'POST':
                    response = requests.post(trigger['endpoint'],
                                           json=trigger['data'],
                                           headers=trigger.get('headers', {}),
                                           timeout=10)
                else:
                    response = requests.get(trigger['endpoint'], timeout=10)
                
                # Check error response quality
                if response.status_code >= 400:
                    try:
                        error_data = response.json()
                        error_text = json.dumps(error_data).lower()
                        
                        # Check for context indicators
                        context_indicators = [
                            'request_id', 'timestamp', 'component', 'details',
                            'validation', 'field', 'value', 'expected'
                        ]
                        
                        has_context = any(indicator in error_text 
                                        for indicator in context_indicators)
                        
                        if not has_context:
                            self.log_silent_failure(
                                'Missing Error Context',
                                f"{trigger['name']} error lacks debugging context",
                                {
                                    'trigger': trigger['name'],
                                    'status_code': response.status_code,
                                    'error_response': error_data,
                                    'missing_indicators': context_indicators
                                }
                            )
                            
                    except json.JSONDecodeError:
                        self.log_silent_failure(
                            'Non-Structured Error Response',
                            f"{trigger['name']} returned non-JSON error",
                            {
                                'trigger': trigger['name'],
                                'status_code': response.status_code,
                                'response_text': response.text[:500]
                            }
                        )
                        
            except Exception as e:
                # Exception in error testing - might indicate silent failure
                self.log_silent_failure(
                    'Silent Exception in Error Testing',
                    f"Error trigger {trigger['name']} caused silent exception: {str(e)}",
                    {'trigger': trigger['name'], 'exception': str(e)}
                )

    def run_silent_failure_hunt(self):
        """Run all silent failure hunting tests"""
        print("🤫 STARTING SILENT FAILURE HUNT")
        print("Looking for exceptions without proper logging, error messages, or debug context")
        print("=" * 80)
        
        start_time = time.time()
        
        # Run all hunting methods
        hunting_methods = [
            ("Silent API Failures", self.hunt_for_silent_api_failures),
            ("Silent Data Corruption", self.hunt_for_silent_data_corruption), 
            ("Silent Concurrency Failures", self.hunt_for_silent_concurrency_failures),
            ("Silent Resource Exhaustion", self.hunt_for_silent_resource_exhaustion),
            ("Missing Error Context", self.hunt_for_missing_error_context)
        ]
        
        for hunt_name, hunt_method in hunting_methods:
            print(f"\n{'='*60}")
            print(f"🔍 {hunt_name}")
            print(f"{'='*60}")
            
            try:
                hunt_method()
                print(f"✅ {hunt_name}: Completed")
            except Exception as e:
                print(f"❌ {hunt_name}: Failed with exception: {str(e)}")
                self.log_silent_failure(
                    'Silent Test Framework Failure',
                    f"Hunting method {hunt_name} failed silently: {str(e)}",
                    {'method': hunt_name, 'exception': str(e)}
                )
        
        # Generate report
        total_duration = time.time() - start_time
        self.generate_silent_failure_report(total_duration)
        
        return len(self.silent_failures) == 0

    def generate_silent_failure_report(self, duration: float):
        """Generate comprehensive silent failure report"""
        print(f"\n{'='*80}")
        print("🤫 SILENT FAILURE HUNT REPORT")
        print(f"{'='*80}")
        
        total_failures = len(self.silent_failures)
        
        print(f"\n📊 HUNT SUMMARY:")
        print(f"   Hunt Duration: {duration:.1f}s")
        print(f"   Silent Failures Found: {total_failures}")
        
        if total_failures > 0:
            print(f"\n🚨 SILENT FAILURES DETECTED:")
            
            # Group by category
            categories = {}
            for failure in self.silent_failures:
                category = failure['description'].split(' - ')[0]
                if category not in categories:
                    categories[category] = []
                categories[category].append(failure)
            
            for category, failures in categories.items():
                print(f"\n   📂 {category}: {len(failures)} failures")
                for failure in failures[:3]:  # Show first 3 of each category
                    print(f"      • {failure['description']}")
                if len(failures) > 3:
                    print(f"      ... and {len(failures) - 3} more")
        
        # Save detailed report
        report = {
            'timestamp': datetime.now().isoformat(),
            'hunt_type': 'SILENT_FAILURE_HUNT',
            'duration': duration,
            'summary': {
                'total_failures': total_failures,
                'categories': len(set(f['description'].split(' - ')[0] 
                                    for f in self.silent_failures))
            },
            'silent_failures': self.silent_failures,
            'recommendations': self._generate_silent_failure_recommendations()
        }
        
        report_file = f"silent_failure_hunt_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        with open(report_file, 'w') as f:
            json.dump(report, f, indent=2, default=str)
        
        print(f"\n📝 Detailed report saved to: {report_file}")
        
        # Final verdict
        if total_failures == 0:
            print(f"\n✅ VERDICT: NO SILENT FAILURES FOUND - System has good error handling!")
        elif total_failures <= 5:
            print(f"\n⚠️ VERDICT: MINOR SILENT FAILURES - Address for better debugging")
        else:
            print(f"\n🚨 VERDICT: SIGNIFICANT SILENT FAILURES - Debug experience needs improvement!")

    def _generate_silent_failure_recommendations(self):
        """Generate recommendations for fixing silent failures"""
        recommendations = []
        
        if self.silent_failures:
            recommendations.append("Add comprehensive logging with context to all exception handlers")
            recommendations.append("Implement structured error responses with debug information")
            recommendations.append("Add request IDs and timestamps to all error responses")
            recommendations.append("Review all bare except: blocks and add specific error handling")
            recommendations.append("Implement health checks that detect silent data corruption")
            recommendations.append("Add monitoring for race conditions and concurrency issues")
        else:
            recommendations.append("System appears to have good error handling and logging")
            
        return recommendations


if __name__ == "__main__":
    print("🤫 SILENT FAILURE HUNTER - Finding exceptions without proper error logging")
    print("   This hunt looks for bugs that fail silently without debug context")
    
    hunter = SilentFailureHunter()
    success = hunter.run_silent_failure_hunt()
    exit(0 if success else 1)