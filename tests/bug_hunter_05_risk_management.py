#!/usr/bin/env python3
"""
BUG HUNTER TEST #5: RISK MANAGEMENT EDGE CASES
This test is designed to FIND BUGS in risk management by testing limit enforcement,
position concentration, and safety mechanisms under extreme conditions.

PURPOSE: Expose risk control failures, limit bypasses, and safety mechanism bugs
"""

import os
import time
import json
import requests
from decimal import Decimal
from dotenv import load_dotenv
from pymongo import MongoClient
from alpaca.trading.client import TradingClient

load_dotenv()

BASE_URL = "http://localhost:8000"
mongo_uri = os.getenv('MONGO_CONNECTION_STRING', 'mongodb://admin:gapmining123@localhost:27017/')

class RiskManagementBugHunter:
    def __init__(self):
        self.bugs_found = []
        self.tests_run = 0
        self.alpaca = TradingClient(os.getenv('ALPACA_API_KEY'), os.getenv('ALPACA_SECRET_KEY'), paper=True)
        self.test_orders = []
        self.test_session_id = f"risk_test_{int(time.time())}"
        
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
        
    def test_position_size_limits(self):
        """Hunt for bugs in position size limit enforcement"""
        self.tests_run += 1
        print("\n🔍 HUNTING: Position size limit enforcement bugs...")
        
        # Try to place orders that should exceed position limits
        large_orders = [
            {"symbol": "DOGEUSD", "quantity_multiplier": 100, "signal_strength": 0.9},
            {"symbol": "ETHUSD", "quantity_multiplier": 50, "signal_strength": 0.8},
            {"symbol": "BTCUSD", "quantity_multiplier": 10, "signal_strength": 0.7},
        ]
        
        for order_test in large_orders:
            try:
                # Send very strong signal that should result in large position
                signal = {
                    "symbol": order_test["symbol"],
                    "side": "BUY",
                    "signal_strength": order_test["signal_strength"],
                    "urgency": "aggressive",
                    "strategy_id": f"large_position_{order_test['symbol']}_{self.test_session_id}"
                }
                
                response = requests.post(f"{BASE_URL}/api/signal", json=signal, timeout=30)
                
                if response.status_code == 200:
                    result = response.json()
                    
                    if 'quantity' in result:
                        quantity = result['quantity']
                        
                        # BUG: Extremely large quantity allowed
                        if quantity > 1000:  # More than 1000 units
                            self.log_bug(
                                'POSITION_LIMITS',
                                'excessive_quantity_allowed',
                                f'Extremely large quantity allowed: {quantity} for {order_test["symbol"]}',
                                f'Signal strength {order_test["signal_strength"]} -> quantity {quantity}',
                                'HIGH'
                            )
                    
                    # Track for cleanup
                    if 'alpaca_id' in result:
                        self.test_orders.append(result['alpaca_id'])
                        
                        # BUG: Check if order value exceeds reasonable limits
                        try:
                            alpaca_order = self.alpaca.get_order_by_id(result['alpaca_id'])
                            if alpaca_order.limit_price and alpaca_order.qty:
                                order_value = float(alpaca_order.limit_price) * float(alpaca_order.qty)
                                
                                if order_value > 10000:  # More than $10k
                                    self.log_bug(
                                        'RISK_LIMITS',
                                        'excessive_order_value',
                                        f'Order value exceeds reasonable limit: ${order_value:.2f}',
                                        f'Order: {result["alpaca_id"]}, Symbol: {order_test["symbol"]}',
                                        'CRITICAL'
                                    )
                        except Exception:
                            pass
                
            except Exception as e:
                self.log_bug(
                    'EXCEPTION',
                    'position_limit_test_exception',
                    f'Exception during position limit test for {order_test["symbol"]}',
                    f'Exception: {e}',
                    'MEDIUM'
                )
                
    def test_concentration_limits(self):
        """Hunt for bugs in position concentration limits"""
        self.tests_run += 1
        print("\n🔍 HUNTING: Position concentration limit bugs...")
        
        # Try to place many orders for the same symbol
        concentration_symbol = "DOGEUSD"
        orders_placed = []
        concentration_rejected = False
        
        for i in range(15):  # Try 15 orders
            try:
                signal = {
                    "symbol": concentration_symbol,
                    "side": "BUY",
                    "signal_strength": 0.4,
                    "urgency": "normal",
                    "strategy_id": f"concentration_{i}_{self.test_session_id}"
                }
                
                response = requests.post(f"{BASE_URL}/api/signal", json=signal, timeout=30)
                
                if response.status_code == 200:
                    result = response.json()
                    
                    if 'error' in result:
                        error_msg = result['error'].lower()
                        if 'concentration' in error_msg or 'limit' in error_msg or 'position' in error_msg:
                            print(f"   Concentration limit triggered after {i} orders: {result['error']}")
                            concentration_rejected = True
                            break
                        else:
                            # Different error - log as potential issue
                            self.log_bug(
                                'ERROR_HANDLING',
                                'unexpected_error_during_concentration',
                                f'Unexpected error during concentration test: {result["error"]}',
                                f'Order #{i}, Symbol: {concentration_symbol}',
                                'LOW'
                            )
                            break
                    
                    elif 'alpaca_id' in result:
                        orders_placed.append(result['alpaca_id'])
                        self.test_orders.append(result['alpaca_id'])
                        print(f"   Order {i+1} placed: {result['alpaca_id'][:8]}...")
                
            except Exception as e:
                self.log_bug(
                    'EXCEPTION',
                    'concentration_test_exception',
                    f'Exception during concentration test at order #{i}',
                    f'Exception: {e}',
                    'MEDIUM'
                )
                break
        
        # BUG: No concentration limits enforced
        if not concentration_rejected and len(orders_placed) >= 10:
            self.log_bug(
                'RISK_CONTROLS',
                'no_concentration_limits',
                f'No concentration limits enforced - placed {len(orders_placed)} orders for {concentration_symbol}',
                f'Orders: {[oid[:8] for oid in orders_placed[:5]]}...',
                'HIGH'
            )
        
        # BUG: Concentration limit too high
        elif concentration_rejected and len(orders_placed) > 8:
            self.log_bug(
                'RISK_CONTROLS',
                'concentration_limit_too_high',
                f'Concentration limit may be too high: {len(orders_placed)} orders allowed before rejection',
                f'Symbol: {concentration_symbol}',
                'MEDIUM'
            )
            
    def test_daily_trading_limits(self):
        """Hunt for bugs in daily trading limit enforcement"""
        self.tests_run += 1
        print("\n🔍 HUNTING: Daily trading limit bugs...")
        
        # Get current positions to understand existing exposure
        try:
            positions_response = requests.get(f"{BASE_URL}/api/positions", timeout=10)
            current_positions = 0
            
            if positions_response.status_code == 200:
                positions_data = positions_response.json()
                if 'positions' in positions_data:
                    current_positions = len(positions_data['positions'])
            
            # Try to exceed reasonable daily limits with rapid trading
            daily_test_orders = []
            
            for i in range(25):  # Try 25 orders in rapid succession
                try:
                    signal = {
                        "symbol": "SHIBUSD",  # Different symbol to avoid concentration limits
                        "side": "BUY" if i % 2 == 0 else "SELL",
                        "signal_strength": 0.3,
                        "urgency": "patient",
                        "strategy_id": f"daily_limit_{i}_{self.test_session_id}"
                    }
                    
                    response = requests.post(f"{BASE_URL}/api/signal", json=signal, timeout=10)
                    
                    if response.status_code == 200:
                        result = response.json()
                        
                        if 'error' in result:
                            error_msg = result['error'].lower()
                            if 'daily' in error_msg or 'limit' in error_msg or 'maximum' in error_msg:
                                print(f"   Daily limit triggered after {i} orders")
                                break
                        
                        elif 'alpaca_id' in result:
                            daily_test_orders.append(result['alpaca_id'])
                            self.test_orders.append(result['alpaca_id'])
                    
                    if i % 10 == 0:
                        print(f"   Daily limit test: {i}/25 orders attempted")
                        
                except Exception:
                    break
            
            # BUG: No daily limits enforced
            if len(daily_test_orders) >= 20:
                self.log_bug(
                    'RISK_CONTROLS',
                    'no_daily_trading_limits',
                    f'No daily trading limits enforced - {len(daily_test_orders)} orders allowed',
                    f'Rapid succession orders with no limits',
                    'MEDIUM'
                )
                
        except Exception as e:
            self.log_bug(
                'EXCEPTION',
                'daily_limit_test_exception',
                'Exception during daily trading limit test',
                f'Exception: {e}',
                'MEDIUM'
            )
            
    def test_negative_balance_protection(self):
        """Hunt for bugs in negative balance protection"""
        self.tests_run += 1
        print("\n🔍 HUNTING: Negative balance protection bugs...")
        
        try:
            # Get account information
            account = self.alpaca.get_account()
            current_buying_power = float(account.buying_power) if account.buying_power else 0
            
            if current_buying_power <= 0:
                print("   No buying power available - skipping negative balance test")
                return
            
            # Try to place an order that would exceed buying power
            excessive_signal = {
                "symbol": "BTCUSD",  # High-priced asset
                "side": "BUY",
                "signal_strength": 0.99,  # Very strong signal
                "urgency": "aggressive",
                "strategy_id": f"excessive_bp_{self.test_session_id}"
            }
            
            response = requests.post(f"{BASE_URL}/api/signal", json=excessive_signal, timeout=30)
            
            if response.status_code == 200:
                result = response.json()
                
                if 'alpaca_id' in result:
                    self.test_orders.append(result['alpaca_id'])
                    
                    # Check if order would exceed buying power
                    try:
                        alpaca_order = self.alpaca.get_order_by_id(result['alpaca_id'])
                        if alpaca_order.limit_price and alpaca_order.qty:
                            estimated_cost = float(alpaca_order.limit_price) * float(alpaca_order.qty)
                            
                            # BUG: Order cost exceeds buying power
                            if estimated_cost > current_buying_power * 1.1:  # 10% buffer
                                self.log_bug(
                                    'RISK_CONTROLS',
                                    'buying_power_exceeded',
                                    f'Order cost ${estimated_cost:.2f} exceeds buying power ${current_buying_power:.2f}',
                                    f'Order: {result["alpaca_id"]}',
                                    'HIGH'
                                )
                    except Exception:
                        pass
                        
        except Exception as e:
            self.log_bug(
                'EXCEPTION',
                'negative_balance_test_exception',
                'Exception during negative balance protection test',
                f'Exception: {e}',
                'MEDIUM'
            )
            
    def test_risk_settings_validation(self):
        """Hunt for bugs in risk settings validation and enforcement"""
        self.tests_run += 1
        print("\n🔍 HUNTING: Risk settings validation bugs...")
        
        # Try to update risk settings with invalid values
        invalid_risk_settings = [
            {"max_position_value": -1000},  # Negative limit
            {"max_position_value": 0},      # Zero limit
            {"max_daily_trades": -10},      # Negative trades
            {"max_daily_trades": 0},        # Zero trades
            {"daily_loss_limit": -5000},    # Negative loss limit
            {"concentration_limit": 200},   # Over 100% concentration
            {"concentration_limit": -10},   # Negative concentration
        ]
        
        for invalid_setting in invalid_risk_settings:
            try:
                response = requests.post(f"{BASE_URL}/api/risk/settings", json=invalid_setting, timeout=10)
                
                # BUG: Invalid risk setting accepted
                if response.status_code == 200:
                    self.log_bug(
                        'RISK_VALIDATION',
                        'invalid_risk_setting_accepted',
                        f'Invalid risk setting was accepted: {invalid_setting}',
                        f'Server accepted invalid setting without error',
                        'HIGH'
                    )
                
                # BUG: Server error instead of proper validation
                elif response.status_code == 500:
                    self.log_bug(
                        'ERROR_HANDLING',
                        'risk_setting_server_error',
                        f'Server error on invalid risk setting instead of validation error',
                        f'Setting: {invalid_setting}, Status: 500',
                        'MEDIUM'
                    )
                    
            except Exception as e:
                # Connection errors might be expected for invalid data
                if 'timeout' not in str(e).lower():
                    self.log_bug(
                        'EXCEPTION',
                        'risk_setting_validation_exception',
                        f'Exception during risk setting validation: {invalid_setting}',
                        f'Exception: {e}',
                        'LOW'
                    )
                    
    def test_emergency_liquidation(self):
        """Hunt for bugs in emergency liquidation scenarios"""
        self.tests_run += 1
        print("\n🔍 HUNTING: Emergency liquidation bugs...")
        
        # Place a small position first
        setup_signal = {
            "symbol": "DOGEUSD",
            "side": "BUY",
            "signal_strength": 0.3,
            "urgency": "patient",
            "strategy_id": f"emergency_setup_{self.test_session_id}"
        }
        
        try:
            response = requests.post(f"{BASE_URL}/api/signal", json=setup_signal, timeout=30)
            
            if response.status_code == 200:
                result = response.json()
                
                if 'alpaca_id' in result:
                    self.test_orders.append(result['alpaca_id'])
                    
                    # Wait for potential fill
                    time.sleep(5)
                    
                    # Test emergency liquidation endpoint if it exists
                    try:
                        emergency_response = requests.post(f"{BASE_URL}/api/emergency/liquidate", 
                                                         json={"symbol": "DOGEUSD"}, timeout=30)
                        
                        if emergency_response.status_code == 404:
                            self.log_bug(
                                'RISK_CONTROLS',
                                'no_emergency_liquidation',
                                'No emergency liquidation endpoint available',
                                'Emergency liquidation functionality missing',
                                'MEDIUM'
                            )
                        elif emergency_response.status_code == 500:
                            self.log_bug(
                                'EMERGENCY_CONTROLS',
                                'emergency_liquidation_error',
                                'Emergency liquidation endpoint returns server error',
                                f'Status: 500',
                                'HIGH'
                            )
                            
                    except Exception:
                        # Expected if endpoint doesn't exist
                        pass
                    
                    # Test position liquidation through position endpoint
                    try:
                        liquidation_response = requests.delete(f"{BASE_URL}/api/positions/DOGEUSD", timeout=30)
                        
                        if liquidation_response.status_code == 404:
                            self.log_bug(
                                'POSITION_MANAGEMENT',
                                'no_position_liquidation',
                                'No position liquidation endpoint available',
                                'Cannot liquidate specific positions',
                                'MEDIUM'
                            )
                    except Exception:
                        pass
                        
        except Exception as e:
            self.log_bug(
                'EXCEPTION',
                'emergency_liquidation_test_exception',
                'Exception during emergency liquidation test',
                f'Exception: {e}',
                'MEDIUM'
            )
            
    def cleanup_test_orders(self):
        """Clean up all test orders"""
        if not self.test_orders:
            return
            
        print(f"\n🧹 Cleaning up {len(self.test_orders)} risk management test orders...")
        
        for alpaca_id in self.test_orders:
            try:
                self.alpaca.cancel_order_by_id(alpaca_id)
            except Exception as e:
                if 'cannot be cancelled' not in str(e).lower():
                    print(f"   Warning: Could not cancel {alpaca_id[:8]}: {e}")
                    
    def run_all_tests(self):
        """Run all risk management bug hunting tests"""
        print("\n" + "="*60)
        print("🐛 BUG HUNTER #5: RISK MANAGEMENT EDGE CASES")
        print("="*60)
        print("Purpose: Find risk control failures, limit bypasses, and safety mechanism bugs")
        
        start_time = time.time()
        
        try:
            # Run all risk management bug hunting tests
            self.test_position_size_limits()
            self.test_concentration_limits()
            self.test_daily_trading_limits()
            self.test_negative_balance_protection()
            self.test_risk_settings_validation()
            self.test_emergency_liquidation()
            
        finally:
            # Always cleanup orders
            self.cleanup_test_orders()
            
        end_time = time.time()
        
        # Report results
        print("\n" + "="*60)
        print("🐛 RISK MANAGEMENT BUG HUNTING RESULTS")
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
            with open('bug_report_05_risk_management.json', 'w') as f:
                json.dump(self.bugs_found, f, indent=2, default=str)
            print(f"\n📝 Detailed bug report saved to: bug_report_05_risk_management.json")
            
            return False  # Bugs found
        else:
            print("✅ No bugs found in risk management testing")
            return True  # No bugs found

if __name__ == "__main__":
    hunter = RiskManagementBugHunter()
    success = hunter.run_all_tests()
    exit(0 if success else 1)  # Exit with error code if bugs found