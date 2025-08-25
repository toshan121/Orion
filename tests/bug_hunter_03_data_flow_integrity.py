#!/usr/bin/env python3
"""
BUG HUNTER TEST #3: DATA FLOW INTEGRITY
This test is designed to FIND BUGS in data flow between components by testing
integration points, data persistence, and cross-component communication.

PURPOSE: Expose data corruption, missing records, integration failures, and audit trail gaps
"""

import os
import time
import json
import requests
from datetime import datetime, timedelta
from dotenv import load_dotenv
from pymongo import MongoClient
from alpaca.trading.client import TradingClient

load_dotenv()

BASE_URL = "http://localhost:8000"
mongo_uri = os.getenv('MONGO_CONNECTION_STRING', 'mongodb://admin:gapmining123@localhost:27017/')

class DataFlowBugHunter:
    def __init__(self):
        self.bugs_found = []
        self.tests_run = 0
        self.alpaca = TradingClient(os.getenv('ALPACA_API_KEY'), os.getenv('ALPACA_SECRET_KEY'), paper=True)
        self.test_orders = []
        
    def log_bug(self, category, test_name, description, evidence, severity='MEDIUM'):
        """Log a discovered bug with full context"""
        bug = {
            'category': category,
            'test': test_name,
            'description': description,
            'evidence': evidence,
            'timestamp': time.time(),
            'severity': severity
        }
        self.bugs_found.append(bug)
        print(f"🐛 BUG FOUND: {category} - {test_name}")
        print(f"   Description: {description}")
        print(f"   Evidence: {evidence}")
        
    def get_db_collections(self):
        """Get database collections for testing"""
        client = MongoClient(mongo_uri)
        db = client['orion']
        return db
        
    def test_signal_to_order_flow(self):
        """Hunt for bugs in signal->order data flow"""
        self.tests_run += 1
        print("\n🔍 HUNTING: Signal to order data flow bugs...")
        
        db = self.get_db_collections()
        
        # Clear old test data first
        test_strategy = f"data_flow_test_{int(time.time())}"
        
        # Send a signal and track it through the entire pipeline
        signal = {
            "symbol": "ETHUSD",
            "side": "BUY",
            "signal_strength": 0.7,
            "urgency": "normal", 
            "strategy_id": test_strategy
        }
        
        try:
            # Record time before signal
            before_time = datetime.utcnow()
            
            response = requests.post(f"{BASE_URL}/api/signal", json=signal, timeout=30)
            
            if response.status_code == 200:
                result = response.json()
                
                # Wait for processing
                time.sleep(2)
                
                # BUG: Check if signal was recorded in database
                signal_record = db.signals.find_one({'strategy_id': test_strategy})
                if not signal_record:
                    self.log_bug(
                        'DATA_PERSISTENCE',
                        'signal_not_recorded',
                        'Signal was processed but not recorded in database',
                        f'Strategy ID: {test_strategy}',
                        'HIGH'
                    )
                else:
                    # BUG: Check signal data integrity
                    for key, value in signal.items():
                        if key not in signal_record or signal_record[key] != value:
                            self.log_bug(
                                'DATA_INTEGRITY',
                                'signal_data_corrupted',
                                f'Signal field {key} was corrupted in database',
                                f'Expected: {value}, Got: {signal_record.get(key)}',
                                'HIGH'
                            )
                
                # BUG: Check if order was created
                if 'order_id' in result:
                    order_record = db.orders.find_one({'_id': result['order_id']})
                    if not order_record:
                        self.log_bug(
                            'DATA_PERSISTENCE',
                            'order_not_recorded',
                            'Order was created but not recorded in database',
                            f'Order ID: {result["order_id"]}',
                            'HIGH'
                        )
                    else:
                        # BUG: Check order-signal linkage
                        if 'signal_id' not in order_record:
                            self.log_bug(
                                'DATA_LINKAGE',
                                'order_signal_link_missing',
                                'Order record missing signal_id linkage',
                                f'Order: {result["order_id"]}',
                                'HIGH'
                            )
                        elif signal_record and order_record['signal_id'] != signal_record['_id']:
                            self.log_bug(
                                'DATA_LINKAGE',
                                'order_signal_link_incorrect',
                                'Order linked to wrong signal',
                                f'Order signal_id: {order_record["signal_id"]}, Signal _id: {signal_record["_id"]}',
                                'HIGH'
                            )
                
                # Track for cleanup
                if 'alpaca_id' in result:
                    self.test_orders.append(result['alpaca_id'])
                    
        except Exception as e:
            self.log_bug(
                'EXCEPTION',
                'signal_order_flow_exception',
                'Exception during signal to order flow test',
                f'Exception: {e}',
                'HIGH'
            )
            
    def test_order_fill_data_flow(self):
        """Hunt for bugs in order fill data flow"""
        self.tests_run += 1
        print("\n🔍 HUNTING: Order fill data flow bugs...")
        
        db = self.get_db_collections()
        
        # Place a small market order that should fill quickly
        signal = {
            "symbol": "DOGEUSD",
            "side": "BUY",
            "signal_strength": 0.8,
            "urgency": "urgent",  # Should use market order
            "strategy_id": f"fill_flow_test_{int(time.time())}"
        }
        
        try:
            response = requests.post(f"{BASE_URL}/api/signal", json=signal, timeout=30)
            
            if response.status_code == 200:
                result = response.json()
                
                if 'alpaca_id' in result:
                    alpaca_id = result['alpaca_id']
                    order_id = result.get('order_id')
                    self.test_orders.append(alpaca_id)
                    
                    print(f"   Placed urgent order {alpaca_id[:8]}..., checking for fill...")
                    
                    # Wait for potential fill
                    time.sleep(10)
                    
                    # Check Alpaca order status
                    try:
                        alpaca_order = self.alpaca.get_order_by_id(alpaca_id)
                        
                        if alpaca_order.status == 'filled':
                            # BUG: Check if fill was recorded in database
                            fill_records = list(db.order_fills.find({'alpaca_order_id': alpaca_id}))
                            
                            if not fill_records:
                                self.log_bug(
                                    'DATA_PERSISTENCE',
                                    'fill_not_recorded',
                                    'Order fill not recorded in database',
                                    f'Alpaca order {alpaca_id} is filled but no fill record found',
                                    'HIGH'
                                )
                            else:
                                fill_record = fill_records[0]
                                
                                # BUG: Check fill data accuracy
                                expected_qty = float(alpaca_order.filled_qty) if alpaca_order.filled_qty else 0
                                recorded_qty = fill_record.get('filled_quantity', 0)
                                
                                if abs(expected_qty - recorded_qty) > 0.001:
                                    self.log_bug(
                                        'DATA_ACCURACY',
                                        'fill_quantity_mismatch',
                                        'Fill quantity mismatch between Alpaca and database',
                                        f'Alpaca: {expected_qty}, Database: {recorded_qty}',
                                        'HIGH'
                                    )
                                
                                # BUG: Check fill price accuracy
                                expected_price = float(alpaca_order.filled_avg_price) if alpaca_order.filled_avg_price else 0
                                recorded_price = fill_record.get('fill_price', 0)
                                
                                if expected_price > 0 and abs(expected_price - recorded_price) > 0.01:
                                    self.log_bug(
                                        'DATA_ACCURACY',
                                        'fill_price_mismatch',
                                        'Fill price mismatch between Alpaca and database',
                                        f'Alpaca: {expected_price}, Database: {recorded_price}',
                                        'HIGH'
                                    )
                        
                        # BUG: Check for position update
                        if alpaca_order.status == 'filled' and order_id:
                            # Wait a bit for position update
                            time.sleep(2)
                            
                            position_updates = list(db.position_updates.find({'order_id': order_id}))
                            if not position_updates:
                                self.log_bug(
                                    'DATA_FLOW',
                                    'position_not_updated',
                                    'Order fill did not trigger position update',
                                    f'Filled order {alpaca_id} has no position update record',
                                    'HIGH'
                                )
                                
                    except Exception as alpaca_error:
                        self.log_bug(
                            'INTEGRATION',
                            'alpaca_order_check_error',
                            'Error checking order status in Alpaca during fill test',
                            f'Alpaca error: {alpaca_error}',
                            'MEDIUM'
                        )
                        
        except Exception as e:
            self.log_bug(
                'EXCEPTION',
                'order_fill_flow_exception',
                'Exception during order fill flow test',
                f'Exception: {e}',
                'HIGH'
            )
            
    def test_audit_trail_completeness(self):
        """Hunt for bugs in audit trail completeness"""
        self.tests_run += 1
        print("\n🔍 HUNTING: Audit trail completeness bugs...")
        
        db = self.get_db_collections()
        
        # Get recent orders and check their audit trails
        recent_orders = list(db.orders.find().sort('timestamp_utc', -1).limit(5))
        
        for order in recent_orders:
            order_id = order.get('_id')
            alpaca_id = order.get('alpaca_order_id')
            
            if not order_id:
                continue
                
            # BUG: Check for required audit fields
            required_fields = ['timestamp_utc', 'symbol', 'side', 'strategy_id']
            missing_fields = [field for field in required_fields if field not in order]
            
            if missing_fields:
                self.log_bug(
                    'AUDIT_TRAIL',
                    'missing_audit_fields',
                    f'Order missing required audit fields: {missing_fields}',
                    f'Order ID: {order_id}',
                    'MEDIUM'
                )
            
            # BUG: Check timestamp validity
            if 'timestamp_utc' in order:
                try:
                    if isinstance(order['timestamp_utc'], str):
                        timestamp = datetime.fromisoformat(order['timestamp_utc'].replace('Z', '+00:00'))
                    else:
                        timestamp = order['timestamp_utc']
                    
                    # Check if timestamp is reasonable (not in future, not too old)
                    now = datetime.utcnow()
                    if timestamp > now:
                        self.log_bug(
                            'DATA_INTEGRITY',
                            'future_timestamp',
                            'Order has future timestamp',
                            f'Order {order_id}: {timestamp} > {now}',
                            'MEDIUM'
                        )
                    elif timestamp < now - timedelta(days=30):
                        # This might be normal for old orders, so just log as info
                        pass
                        
                except Exception:
                    self.log_bug(
                        'DATA_INTEGRITY',
                        'invalid_timestamp_format',
                        'Order has invalid timestamp format',
                        f'Order {order_id}: {order["timestamp_utc"]}',
                        'MEDIUM'
                    )
            
            # BUG: Check for orphaned records
            if 'signal_id' in order:
                signal_exists = db.signals.find_one({'_id': order['signal_id']})
                if not signal_exists:
                    self.log_bug(
                        'DATA_INTEGRITY',
                        'orphaned_order_record',
                        'Order references non-existent signal',
                        f'Order {order_id} references signal {order["signal_id"]}',
                        'HIGH'
                    )
                    
    def test_component_integration_consistency(self):
        """Hunt for bugs in cross-component data consistency"""
        self.tests_run += 1
        print("\n🔍 HUNTING: Component integration consistency bugs...")
        
        # Test multiple endpoint responses for consistency
        try:
            # Get system health
            health_response = requests.get(f"{BASE_URL}/api/system/health", timeout=10)
            
            # Get positions from multiple endpoints
            positions_response = requests.get(f"{BASE_URL}/api/positions", timeout=10)
            portfolio_response = requests.get(f"{BASE_URL}/api/portfolio/summary", timeout=10)
            
            if health_response.status_code == 200 and positions_response.status_code == 200:
                # BUG: Check response format consistency
                try:
                    health_data = health_response.json()
                    positions_data = positions_response.json()
                    
                    # All responses should have consistent timestamp formats
                    for data, endpoint in [(health_data, 'health'), (positions_data, 'positions')]:
                        if 'timestamp' in data:
                            timestamp = data['timestamp']
                            if not isinstance(timestamp, str) or 'T' not in timestamp:
                                self.log_bug(
                                    'API_CONSISTENCY',
                                    'inconsistent_timestamp_format',
                                    f'{endpoint} endpoint has inconsistent timestamp format',
                                    f'Timestamp: {timestamp}',
                                    'LOW'
                                )
                    
                    # BUG: Check if position counts match between endpoints
                    if portfolio_response.status_code == 200:
                        portfolio_data = portfolio_response.json()
                        
                        if 'positions' in positions_data and 'position_count' in portfolio_data:
                            actual_count = len(positions_data['positions'])
                            reported_count = portfolio_data['position_count']
                            
                            if actual_count != reported_count:
                                self.log_bug(
                                    'DATA_CONSISTENCY',
                                    'position_count_mismatch',
                                    'Position count mismatch between endpoints',
                                    f'Positions endpoint: {actual_count}, Portfolio endpoint: {reported_count}',
                                    'MEDIUM'
                                )
                                
                except json.JSONDecodeError:
                    self.log_bug(
                        'API_FORMAT',
                        'invalid_json_response',
                        'Endpoint returned invalid JSON',
                        'One or more endpoints returned malformed JSON',
                        'HIGH'
                    )
                    
        except Exception as e:
            self.log_bug(
                'EXCEPTION',
                'integration_consistency_exception',
                'Exception during component integration testing',
                f'Exception: {e}',
                'MEDIUM'
            )
            
    def test_database_referential_integrity(self):
        """Hunt for bugs in database referential integrity"""
        self.tests_run += 1
        print("\n🔍 HUNTING: Database referential integrity bugs...")
        
        db = self.get_db_collections()
        
        try:
            # Check for referential integrity violations
            
            # BUG: Orders referencing non-existent signals
            orders_with_signals = db.orders.find({'signal_id': {'$exists': True}})
            for order in orders_with_signals:
                signal_id = order['signal_id']
                signal_exists = db.signals.find_one({'_id': signal_id})
                if not signal_exists:
                    self.log_bug(
                        'REFERENTIAL_INTEGRITY',
                        'order_references_missing_signal',
                        'Order references non-existent signal',
                        f'Order {order["_id"]} -> Signal {signal_id}',
                        'HIGH'
                    )
            
            # BUG: Order fills referencing non-existent orders
            fills_with_orders = db.order_fills.find({'order_id': {'$exists': True}})
            for fill in fills_with_orders:
                order_id = fill['order_id']
                order_exists = db.orders.find_one({'_id': order_id})
                if not order_exists:
                    self.log_bug(
                        'REFERENTIAL_INTEGRITY',
                        'fill_references_missing_order',
                        'Fill references non-existent order',
                        f'Fill {fill.get("_id")} -> Order {order_id}',
                        'HIGH'
                    )
            
            # BUG: Position updates referencing non-existent orders
            position_updates = db.position_updates.find({'order_id': {'$exists': True}})
            for update in position_updates:
                order_id = update['order_id']
                order_exists = db.orders.find_one({'_id': order_id})
                if not order_exists:
                    self.log_bug(
                        'REFERENTIAL_INTEGRITY',
                        'position_update_references_missing_order',
                        'Position update references non-existent order',
                        f'Update {update.get("_id")} -> Order {order_id}',
                        'HIGH'
                    )
            
            # BUG: Duplicate strategy IDs within time windows
            pipeline = [
                {
                    '$group': {
                        '_id': '$strategy_id',
                        'count': {'$sum': 1},
                        'timestamps': {'$push': '$timestamp_utc'}
                    }
                },
                {
                    '$match': {'count': {'$gt': 1}}
                }
            ]
            
            duplicates = list(db.signals.aggregate(pipeline))
            for dup in duplicates:
                strategy_id = dup['_id']
                count = dup['count']
                
                # Check if duplicates are close in time (potential race condition)
                timestamps = dup['timestamps']
                if len(timestamps) >= 2:
                    try:
                        parsed_times = []
                        for ts in timestamps:
                            if isinstance(ts, str):
                                parsed_times.append(datetime.fromisoformat(ts.replace('Z', '+00:00')))
                            else:
                                parsed_times.append(ts)
                        
                        parsed_times.sort()
                        if len(parsed_times) >= 2:
                            time_diff = (parsed_times[1] - parsed_times[0]).total_seconds()
                            if time_diff < 60:  # Less than 1 minute apart
                                self.log_bug(
                                    'RACE_CONDITION',
                                    'duplicate_strategy_ids_race',
                                    f'Duplicate strategy IDs within 60s: {strategy_id}',
                                    f'Count: {count}, Time diff: {time_diff}s',
                                    'HIGH'
                                )
                    except Exception:
                        pass  # Skip if timestamp parsing fails
                        
        except Exception as e:
            self.log_bug(
                'EXCEPTION',
                'referential_integrity_exception',
                'Exception during referential integrity testing',
                f'Exception: {e}',
                'MEDIUM'
            )
            
    def cleanup_test_orders(self):
        """Clean up test orders"""
        print(f"\n🧹 Cleaning up {len(self.test_orders)} test orders...")
        
        for alpaca_id in self.test_orders:
            try:
                self.alpaca.cancel_order_by_id(alpaca_id)
            except Exception:
                # Expected for filled orders
                pass
                
    def run_all_tests(self):
        """Run all data flow bug hunting tests"""
        print("\n" + "="*60)
        print("🐛 BUG HUNTER #3: DATA FLOW INTEGRITY")
        print("="*60)
        print("Purpose: Find data corruption, integration failures, and audit trail gaps")
        
        start_time = time.time()
        
        try:
            # Run all bug hunting tests
            self.test_signal_to_order_flow()
            self.test_order_fill_data_flow()
            self.test_audit_trail_completeness()
            self.test_component_integration_consistency()
            self.test_database_referential_integrity()
            
        finally:
            # Always cleanup orders
            self.cleanup_test_orders()
            
        end_time = time.time()
        
        # Report results
        print("\n" + "="*60)
        print("🐛 BUG HUNTING RESULTS")
        print("="*60)
        print(f"Tests run: {self.tests_run}")
        print(f"Bugs found: {len(self.bugs_found)}")
        print(f"Time taken: {end_time - start_time:.1f}s")
        
        if self.bugs_found:
            print(f"\n🚨 BUGS DISCOVERED:")
            severity_count = {'HIGH': 0, 'MEDIUM': 0, 'LOW': 0}
            
            for bug in self.bugs_found:
                severity_count[bug['severity']] += 1
                print(f"  [{bug['severity']}] {bug['category']}: {bug['test']}")
                print(f"      {bug['description']}")
                
            print(f"\n📊 Bug Severity Breakdown:")
            for severity, count in severity_count.items():
                print(f"  {severity}: {count}")
                
            # Save bugs to file for follow-up
            with open('bug_report_03_data_flow.json', 'w') as f:
                json.dump(self.bugs_found, f, indent=2, default=str)
            print(f"\n📝 Detailed bug report saved to: bug_report_03_data_flow.json")
            
            return False  # Bugs found
        else:
            print("✅ No bugs found in data flow integrity testing")
            return True  # No bugs found

if __name__ == "__main__":
    hunter = DataFlowBugHunter()
    success = hunter.run_all_tests()
    exit(0 if success else 1)  # Exit with error code if bugs found