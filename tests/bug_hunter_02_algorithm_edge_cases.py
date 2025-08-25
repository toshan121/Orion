#!/usr/bin/env python3
"""
BUG HUNTER TEST #2: ALGORITHM EXECUTION EDGE CASES
This test is designed to FIND BUGS in algorithm execution by testing edge cases,
invalid parameters, and boundary conditions that could cause silent failures.

PURPOSE: Expose algorithm logic bugs, execution strategy failures, and order routing issues
"""

import os
import time
import json
import requests
import random
from dotenv import load_dotenv
from pymongo import MongoClient
from alpaca.trading.client import TradingClient

load_dotenv()

BASE_URL = "http://localhost:8000"
mongo_uri = os.getenv('MONGO_CONNECTION_STRING', 'mongodb://admin:gapmining123@localhost:27017/')

class AlgorithmBugHunter:
    def __init__(self):
        self.bugs_found = []
        self.tests_run = 0
        self.alpaca = TradingClient(os.getenv('ALPACA_API_KEY'), os.getenv('ALPACA_SECRET_KEY'), paper=True)
        self.orders_to_cleanup = []
        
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
        
    def cleanup_order(self, alpaca_id):
        """Add order to cleanup list"""
        if alpaca_id:
            self.orders_to_cleanup.append(alpaca_id)
        
    def test_extreme_signal_strengths(self):
        """Hunt for bugs with extreme signal strength values"""
        self.tests_run += 1
        print("\n🔍 HUNTING: Extreme signal strength handling bugs...")
        
        extreme_values = [
            0.0,      # Zero signal strength
            0.001,    # Extremely low
            0.999,    # Extremely high
            1.0,      # Maximum valid
            1.001,    # Slightly over max
            -0.001,   # Slightly negative
            2.0,      # Way over max
            -1.0,     # Negative signal
            float('nan'),  # NaN
        ]
        
        for strength in extreme_values:
            try:
                signal = {
                    "symbol": "ETHUSD",
                    "side": "BUY",
                    "signal_strength": strength,
                    "urgency": "normal",
                    "strategy_id": f"extreme_strength_{strength}_{time.time()}"
                }
                
                response = requests.post(f"{BASE_URL}/api/signal", json=signal, timeout=10)
                
                if response.status_code == 200:
                    result = response.json()
                    
                    # BUG: Invalid signal strength accepted
                    if strength <= 0 or strength > 1 or str(strength) == 'nan':
                        if 'error' not in result:
                            self.cleanup_order(result.get('alpaca_id'))
                            self.log_bug(
                                'VALIDATION',
                                'invalid_signal_strength_accepted',
                                f'Invalid signal strength {strength} was accepted',
                                f'Order created: {result.get("alpaca_id", "N/A")}',
                                'HIGH'
                            )
                    
                    # Check if position sizing is correct for extreme values
                    if 'quantity' in result:
                        quantity = result['quantity']
                        if quantity <= 0:
                            self.log_bug(
                                'POSITION_SIZING',
                                'zero_or_negative_quantity',
                                f'Signal strength {strength} resulted in invalid quantity',
                                f'Quantity: {quantity}',
                                'HIGH'
                            )
                        elif quantity > 10000:  # Unreasonably large
                            self.log_bug(
                                'POSITION_SIZING',
                                'extreme_quantity_calculated',
                                f'Signal strength {strength} resulted in extreme quantity',
                                f'Quantity: {quantity}',
                                'MEDIUM'
                            )
                            
            except Exception as e:
                self.log_bug(
                    'EXCEPTION',
                    'extreme_signal_strength_exception',
                    f'Exception processing signal strength {strength}',
                    f'Exception: {e}',
                    'HIGH'
                )
                
    def test_invalid_symbols(self):
        """Hunt for bugs with invalid trading symbols"""
        self.tests_run += 1
        print("\n🔍 HUNTING: Invalid symbol handling bugs...")
        
        invalid_symbols = [
            "FAKECOIN",     # Non-existent crypto
            "STOCKUSD",     # Invalid format
            "BTC",          # Missing USD suffix
            "BTCEUR",       # Non-USD crypto pair
            "123USD",       # Numeric start
            "BTC/USD",      # Wrong separator
            "btcusd",       # Lowercase
            "",             # Empty symbol
            " BTCUSD ",     # Whitespace
            "BTCUSD.",      # Invalid character
            "AAPL",         # Stock symbol instead of crypto
        ]
        
        for symbol in invalid_symbols:
            try:
                signal = {
                    "symbol": symbol,
                    "side": "BUY", 
                    "signal_strength": 0.5,
                    "urgency": "normal",
                    "strategy_id": f"invalid_symbol_{symbol}_{time.time()}"
                }
                
                response = requests.post(f"{BASE_URL}/api/signal", json=signal, timeout=10)
                
                if response.status_code == 200:
                    result = response.json()
                    
                    # BUG: Invalid symbol was processed successfully
                    if 'error' not in result and 'alpaca_id' in result:
                        self.cleanup_order(result['alpaca_id'])
                        self.log_bug(
                            'SYMBOL_VALIDATION',
                            'invalid_symbol_accepted',
                            f'Invalid symbol "{symbol}" was accepted and order placed',
                            f'Order ID: {result["alpaca_id"]}',
                            'HIGH'
                        )
                    
                    # Check if error message is descriptive
                    elif 'error' in result:
                        error_msg = result['error'].lower()
                        if 'symbol' not in error_msg and 'invalid' not in error_msg:
                            self.log_bug(
                                'ERROR_MESSAGING',
                                'unclear_symbol_error',
                                f'Unclear error message for invalid symbol "{symbol}"',
                                f'Error: {result["error"]}',
                                'LOW'
                            )
                            
            except Exception as e:
                self.log_bug(
                    'EXCEPTION',
                    'invalid_symbol_exception',
                    f'Exception processing invalid symbol "{symbol}"',
                    f'Exception: {e}',
                    'MEDIUM'
                )
                
    def test_algorithm_urgency_consistency(self):
        """Hunt for bugs in algorithm urgency handling"""
        self.tests_run += 1
        print("\n🔍 HUNTING: Algorithm urgency consistency bugs...")
        
        urgency_levels = ["urgent", "normal", "patient", "URGENT", "NORMAL", "PATIENT", "aggressive", "invalid"]
        
        for urgency in urgency_levels:
            try:
                signal = {
                    "symbol": "DOGEUSD",
                    "side": "BUY",
                    "signal_strength": 0.6,
                    "urgency": urgency,
                    "strategy_id": f"urgency_test_{urgency}_{time.time()}"
                }
                
                response = requests.post(f"{BASE_URL}/api/signal", json=signal, timeout=10)
                
                if response.status_code == 200:
                    result = response.json()
                    
                    if 'alpaca_id' in result:
                        self.cleanup_order(result['alpaca_id'])
                        
                        # Get the actual order from Alpaca to check execution strategy
                        try:
                            alpaca_order = self.alpaca.get_order_by_id(result['alpaca_id'])
                            order_type = alpaca_order.order_type.value if hasattr(alpaca_order.order_type, 'value') else str(alpaca_order.order_type)
                            
                            # BUG: Check if urgency maps to expected order type
                            if urgency.lower() == "urgent":
                                # Urgent should use marketable limit or market orders
                                if order_type not in ['market', 'limit']:
                                    self.log_bug(
                                        'ALGORITHM_LOGIC',
                                        'urgent_wrong_order_type',
                                        f'URGENT urgency used inappropriate order type',
                                        f'Expected market/limit, got {order_type}',
                                        'MEDIUM'
                                    )
                            elif urgency.lower() == "patient":
                                # Patient should use limit orders away from market
                                if order_type != 'limit':
                                    self.log_bug(
                                        'ALGORITHM_LOGIC', 
                                        'patient_wrong_order_type',
                                        f'PATIENT urgency should use limit orders',
                                        f'Got order type: {order_type}',
                                        'MEDIUM'
                                    )
                            
                            # BUG: Invalid urgency accepted
                            if urgency == "invalid":
                                self.log_bug(
                                    'VALIDATION',
                                    'invalid_urgency_accepted',
                                    'Invalid urgency level "invalid" was accepted',
                                    f'Order created with type: {order_type}',
                                    'HIGH'
                                )
                                
                        except Exception as alpaca_error:
                            # BUG: Order created but not found in Alpaca
                            self.log_bug(
                                'INTEGRATION',
                                'order_not_in_alpaca',
                                f'Order ID {result["alpaca_id"]} not found in Alpaca',
                                f'Alpaca error: {alpaca_error}',
                                'HIGH'
                            )
                            
            except Exception as e:
                self.log_bug(
                    'EXCEPTION',
                    'urgency_processing_exception',
                    f'Exception processing urgency "{urgency}"',
                    f'Exception: {e}',
                    'MEDIUM'
                )
                
    def test_position_sizing_edge_cases(self):
        """Hunt for bugs in position sizing calculations"""
        self.tests_run += 1
        print("\n🔍 HUNTING: Position sizing calculation bugs...")
        
        # Test with different account states
        test_cases = [
            {"signal_strength": 0.1, "expected_small": True},   # Very weak signal
            {"signal_strength": 0.9, "expected_large": True},   # Very strong signal
            {"signal_strength": 0.5, "expected_medium": True},  # Medium signal
        ]
        
        previous_quantities = []
        
        for case in test_cases:
            try:
                signal = {
                    "symbol": "ETHUSD",
                    "side": "BUY",
                    "signal_strength": case["signal_strength"],
                    "urgency": "normal",
                    "strategy_id": f"sizing_test_{case['signal_strength']}_{time.time()}"
                }
                
                response = requests.post(f"{BASE_URL}/api/signal", json=signal, timeout=10)
                
                if response.status_code == 200:
                    result = response.json()
                    
                    if 'quantity' in result:
                        quantity = result['quantity']
                        previous_quantities.append((case["signal_strength"], quantity))
                        
                        self.cleanup_order(result.get('alpaca_id'))
                        
                        # BUG: Zero or negative quantity
                        if quantity <= 0:
                            self.log_bug(
                                'POSITION_SIZING',
                                'invalid_quantity_calculated',
                                f'Position sizing returned invalid quantity: {quantity}',
                                f'Signal strength: {case["signal_strength"]}',
                                'HIGH'
                            )
                        
                        # BUG: Extremely large quantity
                        elif quantity > 1000:
                            self.log_bug(
                                'POSITION_SIZING',
                                'excessive_quantity_calculated', 
                                f'Position sizing returned excessive quantity: {quantity}',
                                f'Signal strength: {case["signal_strength"]}',
                                'HIGH'
                            )
                            
            except Exception as e:
                self.log_bug(
                    'EXCEPTION',
                    'position_sizing_exception',
                    f'Exception in position sizing for signal strength {case["signal_strength"]}',
                    f'Exception: {e}',
                    'HIGH'
                )
        
        # Check for monotonic relationship between signal strength and position size
        if len(previous_quantities) >= 3:
            sorted_by_signal = sorted(previous_quantities, key=lambda x: x[0])
            quantities = [q[1] for q in sorted_by_signal]
            
            # BUG: Position size doesn't increase with signal strength
            if not all(quantities[i] <= quantities[i+1] for i in range(len(quantities)-1)):
                self.log_bug(
                    'POSITION_SIZING',
                    'non_monotonic_sizing',
                    'Position size does not increase with signal strength',
                    f'Signal->Quantity pairs: {previous_quantities}',
                    'MEDIUM'
                )
                
    def test_order_timeout_handling(self):
        """Hunt for bugs in order timeout and adjustment logic"""
        self.tests_run += 1
        print("\n🔍 HUNTING: Order timeout handling bugs...")
        
        # Place a patient order that should trigger adjustments
        signal = {
            "symbol": "DOGEUSD",
            "side": "BUY",
            "signal_strength": 0.4,
            "urgency": "patient",
            "strategy_id": f"timeout_test_{time.time()}"
        }
        
        try:
            response = requests.post(f"{BASE_URL}/api/signal", json=signal, timeout=30)
            
            if response.status_code == 200:
                result = response.json()
                
                if 'alpaca_id' in result:
                    order_id = result['order_id']
                    alpaca_id = result['alpaca_id']
                    self.cleanup_order(alpaca_id)
                    
                    print(f"   Placed patient order {alpaca_id[:8]}..., waiting 45s for adjustments...")
                    
                    # Wait for potential adjustments
                    time.sleep(45)
                    
                    # Check database for adjustments
                    client = MongoClient(mongo_uri)
                    db = client['orion']
                    adjustments = list(db.order_adjustments.find({'order_id': order_id}))
                    
                    # Check order status
                    try:
                        current_order = self.alpaca.get_order_by_id(alpaca_id)
                        
                        # BUG: Patient order filled immediately (shouldn't happen)
                        if current_order.status == 'filled':
                            filled_time = current_order.filled_at
                            if filled_time:
                                # If filled within 10 seconds, it's too fast for patient
                                self.log_bug(
                                    'ALGORITHM_LOGIC',
                                    'patient_order_filled_too_fast',
                                    'PATIENT order filled too quickly',
                                    f'Filled at: {filled_time}, should be patient',
                                    'MEDIUM'
                                )
                        
                        # BUG: No adjustments made to unfilled patient order
                        elif current_order.status in ['new', 'accepted', 'pending_new']:
                            if not adjustments:
                                self.log_bug(
                                    'ORDER_MONITORING',
                                    'no_adjustments_after_timeout',
                                    'Patient order had no adjustments after 45s timeout',
                                    f'Order status: {current_order.status}, adjustments: {len(adjustments)}',
                                    'HIGH'
                                )
                        
                        # BUG: Check adjustment logic
                        if adjustments:
                            for adj in adjustments:
                                if 'new_price' not in adj or 'reason' not in adj:
                                    self.log_bug(
                                        'DATA_QUALITY',
                                        'incomplete_adjustment_record',
                                        'Adjustment record missing required fields',
                                        f'Adjustment: {adj}',
                                        'MEDIUM'
                                    )
                                    
                    except Exception as alpaca_error:
                        self.log_bug(
                            'INTEGRATION',
                            'timeout_test_alpaca_error',
                            'Error checking order status during timeout test',
                            f'Alpaca error: {alpaca_error}',
                            'MEDIUM'
                        )
                        
        except Exception as e:
            self.log_bug(
                'EXCEPTION',
                'timeout_test_exception',
                'Exception during order timeout testing',
                f'Exception: {e}',
                'HIGH'
            )
            
    def cleanup_orders(self):
        """Clean up any orders created during testing"""
        print(f"\n🧹 Cleaning up {len(self.orders_to_cleanup)} test orders...")
        
        for alpaca_id in self.orders_to_cleanup:
            try:
                self.alpaca.cancel_order_by_id(alpaca_id)
            except Exception as e:
                # This is expected for filled orders
                if 'cannot be cancelled' not in str(e).lower():
                    print(f"   Warning: Could not cancel {alpaca_id[:8]}: {e}")
                    
    def run_all_tests(self):
        """Run all algorithm bug hunting tests"""
        print("\n" + "="*60)
        print("🐛 BUG HUNTER #2: ALGORITHM EXECUTION EDGE CASES")
        print("="*60)
        print("Purpose: Find algorithm logic bugs, execution failures, and edge case handling")
        
        start_time = time.time()
        
        try:
            # Run all bug hunting tests
            self.test_extreme_signal_strengths()
            self.test_invalid_symbols()
            self.test_algorithm_urgency_consistency()  
            self.test_position_sizing_edge_cases()
            self.test_order_timeout_handling()
            
        finally:
            # Always cleanup orders
            self.cleanup_orders()
            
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
            with open('bug_report_02_algorithms.json', 'w') as f:
                json.dump(self.bugs_found, f, indent=2, default=str)
            print(f"\n📝 Detailed bug report saved to: bug_report_02_algorithms.json")
            
            return False  # Bugs found
        else:
            print("✅ No bugs found in algorithm execution testing")
            return True  # No bugs found

if __name__ == "__main__":
    hunter = AlgorithmBugHunter()
    success = hunter.run_all_tests()
    exit(0 if success else 1)  # Exit with error code if bugs found