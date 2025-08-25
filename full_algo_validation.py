#!/usr/bin/env python3
"""
COMPREHENSIVE ALGORITHM VALIDATION
Test ALL algorithms and check for suspicious patterns
"""

import os
import time
import requests
import statistics
from datetime import datetime, timezone, timedelta
from typing import Dict, List
from dotenv import load_dotenv
from pymongo import MongoClient
from alpaca.trading.client import TradingClient
from alpaca.trading.requests import GetOrdersRequest
from alpaca.trading.enums import QueryOrderStatus
import json

load_dotenv()

# Setup
alpaca = TradingClient(
    os.getenv('ALPACA_API_KEY'),
    os.getenv('ALPACA_SECRET_KEY'),
    paper=True
)

mongo_uri = os.getenv('MONGO_CONNECTION_STRING', 'mongodb://admin:gapmining123@localhost:27017/')
mongo_client = MongoClient(mongo_uri)
db = mongo_client['orion']  # Using the CORRECT database!

class AlgoValidator:
    def __init__(self):
        self.results = {
            'urgent': {'orders': [], 'adjustments': [], 'fills': []},
            'normal': {'orders': [], 'adjustments': [], 'fills': []},
            'patient': {'orders': [], 'adjustments': [], 'fills': []},
        }
        self.suspicious_patterns = []
        self.test_start = datetime.now(timezone.utc)
        
    def test_urgent_algorithm(self):
        """Test URGENT algorithm behavior"""
        print("\n" + "="*60)
        print("TESTING URGENT ALGORITHM")
        print("="*60)
        
        # Test multiple orders to get statistical validity
        for i in range(3):
            print(f"\nURGENT Test {i+1}/3:")
            
            signal = {
                "symbol": "DOGEUSD",
                "side": "BUY" if i % 2 == 0 else "SELL",
                "signal_strength": 0.95,
                "urgency": "urgent",
                "strategy_id": f"urgent_validation_{int(time.time())}_{i}"
            }
            
            response = requests.post("http://localhost:8000/api/signal", json=signal, timeout=30)
            
            if response.status_code == 200:
                result = response.json()
                order_id = result.get('order_id')
                alpaca_id = result.get('alpaca_id')
                
                print(f"  Order: {order_id}")
                
                # Wait and check behavior
                time.sleep(2)
                
                try:
                    alpaca_order = alpaca.get_order_by_id(alpaca_id)
                    
                    order_data = {
                        'order_id': order_id,
                        'type': alpaca_order.order_type,
                        'status': alpaca_order.status,
                        'limit_price': float(alpaca_order.limit_price) if alpaca_order.limit_price else None,
                        'filled_price': float(alpaca_order.filled_avg_price) if alpaca_order.filled_avg_price else None,
                        'side': signal['side']
                    }
                    
                    self.results['urgent']['orders'].append(order_data)
                    
                    print(f"  Type: {alpaca_order.order_type}")
                    print(f"  Status: {alpaca_order.status}")
                    
                    # For limit orders, monitor for quick adjustments
                    if alpaca_order.order_type == 'limit':
                        print("  Monitoring for 20 seconds (urgent should adjust every 5-10s)...")
                        
                        for j in range(4):
                            time.sleep(5)
                            
                            # Check for adjustments
                            adjustments = list(db.order_adjustments.find({
                                'order_id': order_id
                            }))
                            
                            if adjustments:
                                print(f"    [{(j+1)*5}s] Found {len(adjustments)} adjustments")
                                for adj in adjustments:
                                    if adj not in self.results['urgent']['adjustments']:
                                        self.results['urgent']['adjustments'].append({
                                            'order_id': order_id,
                                            'reason': adj.get('reason'),
                                            'time_to_adjust': (adj['timestamp'] - self.test_start).total_seconds()
                                        })
                        
                        # Check final status
                        final_order = alpaca.get_order_by_id(alpaca_id)
                        if final_order.status == 'filled':
                            print(f"  ✅ Filled at ${final_order.filled_avg_price}")
                            
                    # Cleanup
                    if alpaca_order.status not in ['filled', 'canceled']:
                        alpaca.cancel_order_by_id(alpaca_id)
                        
                except Exception as e:
                    print(f"  Error: {e}")
                    
            time.sleep(2)  # Brief pause between tests
    
    def test_normal_algorithm(self):
        """Test NORMAL algorithm behavior"""
        print("\n" + "="*60)
        print("TESTING NORMAL ALGORITHM")
        print("="*60)
        
        for i in range(3):
            print(f"\nNORMAL Test {i+1}/3:")
            
            signal = {
                "symbol": "SHIBUSD",
                "side": "BUY" if i % 2 == 0 else "SELL",
                "signal_strength": 0.7,
                "urgency": "normal",
                "strategy_id": f"normal_validation_{int(time.time())}_{i}"
            }
            
            response = requests.post("http://localhost:8000/api/signal", json=signal, timeout=30)
            
            if response.status_code == 200:
                result = response.json()
                order_id = result.get('order_id')
                alpaca_id = result.get('alpaca_id')
                
                print(f"  Order: {order_id}")
                
                # Get initial state
                time.sleep(2)
                alpaca_order = alpaca.get_order_by_id(alpaca_id)
                
                # Get market price for comparison
                market_response = requests.get(f"http://localhost:8000/api/market/SHIBUSD")
                if market_response.status_code == 200:
                    market = market_response.json()
                    
                    if alpaca_order.limit_price:
                        limit = float(alpaca_order.limit_price)
                        mid = market['mid']
                        
                        # Check if at midpoint
                        diff = abs(limit - mid) / mid
                        print(f"  Limit: ${limit:.8f}")
                        print(f"  Midpoint: ${mid:.8f}")
                        print(f"  Difference: {diff:.2%}")
                        
                        if diff > 0.01:  # More than 1% from midpoint
                            self.suspicious_patterns.append({
                                'type': 'NORMAL_NOT_AT_MIDPOINT',
                                'order_id': order_id,
                                'limit': limit,
                                'midpoint': mid,
                                'diff_pct': diff * 100
                            })
                
                # Store order data
                order_data = {
                    'order_id': order_id,
                    'type': alpaca_order.order_type,
                    'limit_price': float(alpaca_order.limit_price) if alpaca_order.limit_price else None,
                    'side': signal['side']
                }
                self.results['normal']['orders'].append(order_data)
                
                # Monitor for 40 seconds (normal should adjust after 30s if not filling)
                print("  Monitoring for 40 seconds...")
                
                adjustment_count = 0
                for j in range(8):
                    time.sleep(5)
                    
                    adjustments = list(db.order_adjustments.find({'order_id': order_id}))
                    
                    if len(adjustments) > adjustment_count:
                        print(f"    [{(j+1)*5}s] Adjustment detected")
                        adjustment_count = len(adjustments)
                
                # Cleanup
                try:
                    alpaca.cancel_order_by_id(alpaca_id)
                except:
                    pass
                    
            time.sleep(2)
    
    def test_patient_algorithm(self):
        """Test PATIENT algorithm behavior"""
        print("\n" + "="*60)
        print("TESTING PATIENT ALGORITHM")
        print("="*60)
        
        for i in range(3):
            print(f"\nPATIENT Test {i+1}/3:")
            
            signal = {
                "symbol": "DOGEUSD",
                "side": "BUY" if i % 2 == 0 else "SELL",
                "signal_strength": 0.4,
                "urgency": "patient",
                "strategy_id": f"patient_validation_{int(time.time())}_{i}"
            }
            
            response = requests.post("http://localhost:8000/api/signal", json=signal, timeout=30)
            
            if response.status_code == 200:
                result = response.json()
                order_id = result.get('order_id')
                alpaca_id = result.get('alpaca_id')
                
                print(f"  Order: {order_id}")
                
                # Get initial state
                time.sleep(2)
                alpaca_order = alpaca.get_order_by_id(alpaca_id)
                
                # Get market for comparison
                market_response = requests.get(f"http://localhost:8000/api/market/DOGEUSD")
                if market_response.status_code == 200:
                    market = market_response.json()
                    
                    if alpaca_order.limit_price:
                        limit = float(alpaca_order.limit_price)
                        
                        # Patient BUY should be at/near bid
                        # Patient SELL should be at/near ask
                        if signal['side'] == 'BUY':
                            expected = market['bid']
                            label = "bid"
                        else:
                            expected = market['ask']
                            label = "ask"
                        
                        diff = abs(limit - expected) / expected
                        print(f"  Limit: ${limit:.6f}")
                        print(f"  Expected ({label}): ${expected:.6f}")
                        print(f"  Difference: {diff:.2%}")
                        
                        if diff > 0.01:  # More than 1% from expected
                            self.suspicious_patterns.append({
                                'type': f'PATIENT_NOT_ON_{label.upper()}',
                                'order_id': order_id,
                                'limit': limit,
                                'expected': expected,
                                'diff_pct': diff * 100
                            })
                
                # Store order data
                order_data = {
                    'order_id': order_id,
                    'type': alpaca_order.order_type,
                    'limit_price': float(alpaca_order.limit_price) if alpaca_order.limit_price else None,
                    'side': signal['side']
                }
                self.results['patient']['orders'].append(order_data)
                
                # Patient should rarely adjust
                print("  Monitoring for 60 seconds (patient should rarely adjust)...")
                
                adjustment_count = 0
                for j in range(12):
                    time.sleep(5)
                    
                    adjustments = list(db.order_adjustments.find({'order_id': order_id}))
                    
                    if len(adjustments) > adjustment_count:
                        print(f"    [{(j+1)*5}s] Adjustment detected (unusual for patient)")
                        adjustment_count = len(adjustments)
                        
                        if adjustment_count > 2:
                            self.suspicious_patterns.append({
                                'type': 'PATIENT_TOO_MANY_ADJUSTMENTS',
                                'order_id': order_id,
                                'adjustments': adjustment_count
                            })
                
                # Cleanup
                try:
                    alpaca.cancel_order_by_id(alpaca_id)
                except:
                    pass
                    
            time.sleep(2)
    
    def analyze_database_records(self):
        """Analyze all database records for suspicious patterns"""
        print("\n" + "="*60)
        print("ANALYZING DATABASE RECORDS")
        print("="*60)
        
        # Get all recent orders
        recent_orders = list(db.orders.find({
            'timestamp': {'$gte': self.test_start}
        }))
        
        print(f"\nOrders created: {len(recent_orders)}")
        
        # Check fills
        recent_fills = list(db.order_fills.find({
            'timestamp': {'$gte': self.test_start}
        }))
        
        print(f"Fills logged: {len(recent_fills)}")
        
        # Analyze fill times by urgency
        if recent_fills:
            urgent_fills = [f for f in recent_fills if f.get('urgency') == 'urgent']
            normal_fills = [f for f in recent_fills if f.get('urgency') == 'normal']
            patient_fills = [f for f in recent_fills if f.get('urgency') == 'patient']
            
            if urgent_fills:
                urgent_times = [f.get('time_to_fill', 0) for f in urgent_fills]
                avg_urgent = statistics.mean(urgent_times) if urgent_times else 0
                print(f"\nUrgent fills: {len(urgent_fills)}, Avg time: {avg_urgent:.1f}s")
                
                if avg_urgent > 60:  # Urgent taking too long
                    self.suspicious_patterns.append({
                        'type': 'URGENT_SLOW_FILL',
                        'avg_time': avg_urgent
                    })
            
            if normal_fills:
                normal_times = [f.get('time_to_fill', 0) for f in normal_fills]
                avg_normal = statistics.mean(normal_times) if normal_times else 0
                print(f"Normal fills: {len(normal_fills)}, Avg time: {avg_normal:.1f}s")
            
            if patient_fills:
                patient_times = [f.get('time_to_fill', 0) for f in patient_fills]
                avg_patient = statistics.mean(patient_times) if patient_times else 0
                print(f"Patient fills: {len(patient_fills)}, Avg time: {avg_patient:.1f}s")
        
        # Check adjustments
        recent_adjustments = list(db.order_adjustments.find({
            'timestamp': {'$gte': self.test_start}
        }))
        
        print(f"\nTotal adjustments: {len(recent_adjustments)}")
        
        # Group by reason
        reason_counts = {}
        for adj in recent_adjustments:
            reason = adj.get('reason', 'unknown')
            reason_counts[reason] = reason_counts.get(reason, 0) + 1
        
        print("Adjustment reasons:")
        for reason, count in reason_counts.items():
            print(f"  {reason}: {count}")
        
        # Check for orders with no adjustments (might indicate monitor not working)
        orders_with_adjustments = set(adj['order_id'] for adj in recent_adjustments)
        orders_without_adjustments = []
        
        for order in recent_orders:
            order_id = order.get('_id') or order.get('order_id')
            if order_id and order_id not in orders_with_adjustments:
                # Check if it filled quickly (which would explain no adjustments)
                fill = next((f for f in recent_fills if f['order_id'] == order_id), None)
                if not fill or (fill and fill.get('time_to_fill', 0) > 30):
                    orders_without_adjustments.append(order_id)
        
        if orders_without_adjustments:
            print(f"\n⚠️ Orders without adjustments: {len(orders_without_adjustments)}")
            for order_id in orders_without_adjustments[:5]:  # Show first 5
                print(f"  - {order_id}")
    
    def print_validation_report(self):
        """Print comprehensive validation report"""
        print("\n" + "="*80)
        print("ALGORITHM VALIDATION REPORT")
        print("="*80)
        
        # Analyze each algorithm
        for urgency in ['urgent', 'normal', 'patient']:
            data = self.results[urgency]
            print(f"\n{urgency.upper()} ALGORITHM:")
            
            if data['orders']:
                # Check order types
                order_types = [o['type'] for o in data['orders']]
                type_counts = {t: order_types.count(t) for t in set(order_types)}
                print(f"  Order types: {type_counts}")
                
                # For limit orders, check prices
                limit_orders = [o for o in data['orders'] if o['limit_price']]
                if limit_orders:
                    prices = [o['limit_price'] for o in limit_orders]
                    print(f"  Limit prices: min=${min(prices):.8f}, max=${max(prices):.8f}")
                
                # Check adjustments
                if data['adjustments']:
                    adj_times = [a['time_to_adjust'] for a in data['adjustments']]
                    print(f"  Adjustments: {len(data['adjustments'])}")
                    if adj_times:
                        print(f"  Avg time to first adjustment: {statistics.mean(adj_times):.1f}s")
                else:
                    print(f"  Adjustments: 0")
        
        # Report suspicious patterns
        if self.suspicious_patterns:
            print(f"\n⚠️ SUSPICIOUS PATTERNS DETECTED: {len(self.suspicious_patterns)}")
            
            pattern_types = {}
            for pattern in self.suspicious_patterns:
                ptype = pattern['type']
                pattern_types[ptype] = pattern_types.get(ptype, 0) + 1
            
            for ptype, count in pattern_types.items():
                print(f"  {ptype}: {count} occurrences")
                
                # Show examples
                examples = [p for p in self.suspicious_patterns if p['type'] == ptype][:2]
                for ex in examples:
                    if 'diff_pct' in ex:
                        print(f"    Example: Order {ex.get('order_id', 'N/A')}, diff: {ex['diff_pct']:.2f}%")
        else:
            print("\n✅ NO SUSPICIOUS PATTERNS DETECTED")
        
        # Final verdict
        print("\n" + "="*80)
        
        critical_issues = []
        
        # Check for critical issues
        if not self.results['urgent']['orders']:
            critical_issues.append("No urgent orders tested")
        
        if not self.results['normal']['orders']:
            critical_issues.append("No normal orders tested")
            
        if not self.results['patient']['orders']:
            critical_issues.append("No patient orders tested")
        
        # Check for pattern issues
        critical_patterns = ['URGENT_SLOW_FILL', 'NORMAL_NOT_AT_MIDPOINT', 'PATIENT_TOO_MANY_ADJUSTMENTS']
        for pattern in self.suspicious_patterns:
            if pattern['type'] in critical_patterns:
                critical_issues.append(f"Critical pattern: {pattern['type']}")
        
        if critical_issues:
            print("❌ VALIDATION FAILED - CRITICAL ISSUES:")
            for issue in critical_issues:
                print(f"  - {issue}")
        else:
            print("✅ ALL ALGORITHMS VALIDATED SUCCESSFULLY")
        
        print("="*80)
        
        # Save report
        report = {
            'timestamp': datetime.now(timezone.utc).isoformat(),
            'results': self.results,
            'suspicious_patterns': self.suspicious_patterns,
            'critical_issues': critical_issues,
            'verdict': 'FAILED' if critical_issues else 'PASSED'
        }
        
        with open('algo_validation_report.json', 'w') as f:
            json.dump(report, f, indent=2, default=str)
        
        print("\nReport saved to algo_validation_report.json")

def main():
    print("\n" + "="*80)
    print("COMPREHENSIVE ALGORITHM VALIDATION")
    print("="*80)
    print("Testing all algorithms and checking for suspicious patterns...")
    
    validator = AlgoValidator()
    
    # Run all tests
    validator.test_urgent_algorithm()
    validator.test_normal_algorithm()
    validator.test_patient_algorithm()
    
    # Analyze database
    validator.analyze_database_records()
    
    # Print report
    validator.print_validation_report()

if __name__ == "__main__":
    main()