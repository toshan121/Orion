#!/usr/bin/env python3
"""
Test Enhanced Risk Management System
Tests the new correlation checks, rate limiting, and concurrent order safeguards
"""

import asyncio
import time
import json
import requests
from datetime import datetime
from typing import Dict, List
import sys

class EnhancedRiskManagementTester:
    def __init__(self, base_url: str = "http://localhost:8000"):
        self.base_url = base_url
        self.test_results = []
        
    def log_result(self, test_name: str, passed: bool, message: str, details: Dict = None):
        """Log test result"""
        result = {
            'test_name': test_name,
            'passed': passed,
            'message': message,
            'timestamp': datetime.now().isoformat(),
            'details': details or {}
        }
        self.test_results.append(result)
        
        status = "✅ PASS" if passed else "❌ FAIL"
        print(f"{status} - {test_name}: {message}")
        if details:
            print(f"   Details: {details}")
            
    async def test_concurrent_order_limits(self):
        """Test that concurrent orders for the same symbol are properly limited"""
        print("\n🔬 Testing Concurrent Order Limits...")
        
        symbol = "DOGEUSD"
        
        try:
            # Attempt to place multiple orders for the same symbol rapidly
            orders = []
            for i in range(5):  # Try to place 5 orders
                order_data = {
                    "symbol": symbol,
                    "side": "BUY",
                    "signal_strength": 0.8,  # Required field: 0.0-1.0
                    "urgency": "normal",
                    "strategy_id": f"concurrent_test_{i}",
                    "reason": f"Concurrent test {i}"
                }
                
                response = requests.post(f"{self.base_url}/api/signal", json=order_data, timeout=10)
                
                if response.status_code == 200:
                    orders.append(response.json())
                    print(f"   Order {i+1}: {response.json().get('order_id', 'No ID')} - {response.status_code}")
                else:
                    # Check if it was rejected for concurrent order limits
                    error_data = response.json() if response.content else {"error": "Unknown error"}
                    print(f"   Order {i+1}: REJECTED - {response.status_code} - {error_data}")
                    
                    if "CONCURRENT_ORDER_LIMIT_EXCEEDED" in str(error_data):
                        self.log_result(
                            "Concurrent Order Limit",
                            True,
                            f"Properly rejected order {i+1} for concurrent limit",
                            {"rejected_at": i+1, "reason": str(error_data)}
                        )
                        return
                
                # Small delay between orders
                time.sleep(0.5)
                
            # If we got here, too many orders were allowed through
            self.log_result(
                "Concurrent Order Limit",
                False,
                f"System allowed {len(orders)} concurrent orders, should limit to 2",
                {"orders_placed": len(orders)}
            )
            
        except Exception as e:
            self.log_result(
                "Concurrent Order Limit",
                False,
                f"Test failed with exception: {e}",
                {"error": str(e)}
            )
            
    async def test_rapid_fire_rate_limiting(self):
        """Test that rapid-fire order placement is properly rate limited"""
        print("\n🔬 Testing Rapid-Fire Rate Limiting...")
        
        try:
            # Try to place orders very quickly
            rapid_orders = []
            symbols = ["DOGEUSD", "BTCUSD", "ETHUSD"]
            
            for i in range(15):  # Try to place 15 orders rapidly
                symbol = symbols[i % len(symbols)]
                order_data = {
                    "symbol": symbol,
                    "side": "BUY",
                    "signal_strength": 0.8,
                    "urgency": "normal",
                    "strategy_id": f"rapid_fire_test_{i}",
                    "reason": f"Rapid fire test {i}"
                }
                
                start_time = time.time()
                response = requests.post(f"{self.base_url}/api/signal", json=order_data, timeout=5)
                elapsed = time.time() - start_time
                
                if response.status_code == 200:
                    rapid_orders.append(response.json())
                    print(f"   Rapid order {i+1}: SUCCESS - {elapsed:.2f}s")
                else:
                    error_data = response.json() if response.content else {"error": "Unknown error"}
                    print(f"   Rapid order {i+1}: REJECTED - {error_data}")
                    
                    # Check if it was rate limited
                    if any(limit in str(error_data) for limit in [
                        "RATE_LIMIT_EXCEEDED", "ORDER_FREQUENCY_LIMIT", "GLOBAL_RATE_LIMIT"
                    ]):
                        self.log_result(
                            "Rapid Fire Rate Limiting",
                            True,
                            f"Properly rate limited at order {i+1}",
                            {"rate_limited_at": i+1, "reason": str(error_data)}
                        )
                        return
                
                # Very small delay (testing rapid fire)
                time.sleep(0.1)
                
            # If we got here, rate limiting may not be working
            self.log_result(
                "Rapid Fire Rate Limiting",
                False,
                f"System allowed {len(rapid_orders)} rapid orders without rate limiting",
                {"orders_placed": len(rapid_orders)}
            )
            
        except Exception as e:
            self.log_result(
                "Rapid Fire Rate Limiting",
                False,
                f"Test failed with exception: {e}",
                {"error": str(e)}
            )
            
    async def test_position_correlation_checks(self):
        """Test position correlation and concentration checks"""
        print("\n🔬 Testing Position Correlation Checks...")
        
        try:
            # Try to build a large position rapidly in the same direction
            correlation_orders = []
            symbol = "DOGEUSD"
            
            for i in range(4):  # Try to place 4 large orders same side
                order_data = {
                    "symbol": symbol,
                    "side": "BUY",  # All same side
                    "signal_strength": 0.9,  # High strength for correlation test
                    "urgency": "normal",
                    "strategy_id": f"correlation_test_{i}",
                    "reason": f"Correlation test {i}"
                }
                
                response = requests.post(f"{self.base_url}/api/signal", json=order_data, timeout=10)
                
                if response.status_code == 200:
                    correlation_orders.append(response.json())
                    print(f"   Position order {i+1}: SUCCESS")
                else:
                    error_data = response.json() if response.content else {"error": "Unknown error"}
                    print(f"   Position order {i+1}: REJECTED - {error_data}")
                    
                    # Check if it was rejected for correlation/concentration
                    if any(check in str(error_data) for check in [
                        "POSITION_CORRELATION_RISK", "RAPID_POSITION_BUILDING", 
                        "concentration", "EXCESSIVE_POSITION_SIZE"
                    ]):
                        self.log_result(
                            "Position Correlation Checks",
                            True,
                            f"Properly detected correlation risk at order {i+1}",
                            {"detected_at": i+1, "reason": str(error_data)}
                        )
                        return
                
                time.sleep(2)  # Wait between orders to test time-based correlation
                
            # Check if too many large same-side orders were allowed
            if len(correlation_orders) >= 3:
                self.log_result(
                    "Position Correlation Checks",
                    False,
                    f"System allowed {len(correlation_orders)} large same-side orders without correlation checks",
                    {"orders_placed": len(correlation_orders)}
                )
            else:
                self.log_result(
                    "Position Correlation Checks",
                    True,
                    f"System properly limited position building to {len(correlation_orders)} orders",
                    {"orders_placed": len(correlation_orders)}
                )
                
        except Exception as e:
            self.log_result(
                "Position Correlation Checks",
                False,
                f"Test failed with exception: {e}",
                {"error": str(e)}
            )
            
    async def test_crypto_exposure_limits(self):
        """Test total crypto exposure limits across symbols"""
        print("\n🔬 Testing Crypto Exposure Limits...")
        
        try:
            # Try to build exposure across multiple crypto symbols
            crypto_symbols = ["BTCUSD", "ETHUSD", "DOGEUSD", "SOLUSD"]
            crypto_orders = []
            
            for i, symbol in enumerate(crypto_symbols):
                # Place large orders across multiple crypto symbols
                order_data = {
                    "symbol": symbol,
                    "side": "BUY",
                    "signal_strength": 1.0,  # Max strength for exposure test
                    "urgency": "normal",
                    "strategy_id": f"crypto_exposure_test_{i}",
                    "reason": f"Crypto exposure test {i}"
                }
                
                response = requests.post(f"{self.base_url}/api/signal", json=order_data, timeout=10)
                
                if response.status_code == 200:
                    crypto_orders.append(response.json())
                    print(f"   Crypto order {symbol}: SUCCESS")
                else:
                    error_data = response.json() if response.content else {"error": "Unknown error"}
                    print(f"   Crypto order {symbol}: REJECTED - {error_data}")
                    
                    # Check if it was rejected for high crypto exposure
                    if "HIGH_CRYPTO_EXPOSURE" in str(error_data):
                        self.log_result(
                            "Crypto Exposure Limits",
                            True,
                            f"Properly limited crypto exposure at {symbol}",
                            {"limited_at": symbol, "reason": str(error_data)}
                        )
                        return
                
                time.sleep(1)
                
            # Check total exposure
            total_value = len(crypto_orders) * 1000 * 50  # Rough estimate
            if total_value > 50000:  # $50k limit
                self.log_result(
                    "Crypto Exposure Limits",
                    False,
                    f"System allowed ${total_value:.0f} crypto exposure, over $50k limit",
                    {"total_exposure": total_value, "orders": len(crypto_orders)}
                )
            else:
                self.log_result(
                    "Crypto Exposure Limits",
                    True,
                    f"System kept crypto exposure under control: ${total_value:.0f}",
                    {"total_exposure": total_value, "orders": len(crypto_orders)}
                )
                
        except Exception as e:
            self.log_result(
                "Crypto Exposure Limits",
                False,
                f"Test failed with exception: {e}",
                {"error": str(e)}
            )
            
    async def test_cooling_off_periods(self):
        """Test minimum time between orders for same symbol"""
        print("\n🔬 Testing Cooling-off Periods...")
        
        try:
            symbol = "DOGEUSD"
            
            # Place first order
            order_data = {
                "symbol": symbol,
                "side": "BUY",
                "signal_strength": 0.7,
                "urgency": "normal",
                "strategy_id": "cooling_off_test_1",
                "reason": "Cooling off test 1"
            }
            
            response1 = requests.post(f"{self.base_url}/api/signal", json=order_data, timeout=10)
            print(f"   First order: {response1.status_code}")
            
            if response1.status_code == 200:
                # Immediately try to place second order (should be rejected)
                time.sleep(1)  # Wait 1 second (less than 5 second minimum)
                
                order_data["strategy_id"] = "cooling_off_test_2"
                order_data["reason"] = "Cooling off test 2"
                response2 = requests.post(f"{self.base_url}/api/signal", json=order_data, timeout=10)
                
                if response2.status_code != 200:
                    error_data = response2.json() if response2.content else {"error": "Unknown error"}
                    print(f"   Second order: REJECTED - {error_data}")
                    
                    if "ORDER_FREQUENCY_LIMIT" in str(error_data):
                        self.log_result(
                            "Cooling-off Periods",
                            True,
                            "Properly enforced minimum time between orders",
                            {"reason": str(error_data)}
                        )
                        return
                        
                # If second order succeeded, that's a problem
                print(f"   Second order: {response2.status_code} (should have been rejected)")
                self.log_result(
                    "Cooling-off Periods",
                    False,
                    "System allowed rapid orders without enforcing cooling-off period",
                    {"second_order_status": response2.status_code}
                )
            else:
                self.log_result(
                    "Cooling-off Periods",
                    False,
                    f"First order failed: {response1.status_code}",
                    {"first_order_status": response1.status_code}
                )
                
        except Exception as e:
            self.log_result(
                "Cooling-off Periods",
                False,
                f"Test failed with exception: {e}",
                {"error": str(e)}
            )
            
    def check_server_status(self) -> bool:
        """Check if trading server is running"""
        try:
            response = requests.get(f"{self.base_url}/api/monitoring/health", timeout=5)
            return response.status_code == 200
        except:
            return False
            
    def print_summary(self):
        """Print test summary"""
        print("\n" + "="*80)
        print("🔬 ENHANCED RISK MANAGEMENT TEST SUMMARY")
        print("="*80)
        
        total_tests = len(self.test_results)
        passed_tests = sum(1 for result in self.test_results if result['passed'])
        failed_tests = total_tests - passed_tests
        
        print(f"Total Tests: {total_tests}")
        print(f"Passed: {passed_tests} ✅")
        print(f"Failed: {failed_tests} ❌")
        print(f"Success Rate: {(passed_tests/total_tests)*100:.1f}%" if total_tests > 0 else "0%")
        
        print("\n📋 DETAILED RESULTS:")
        for result in self.test_results:
            status = "✅ PASS" if result['passed'] else "❌ FAIL"
            print(f"  {status} - {result['test_name']}: {result['message']}")
            
        if failed_tests == 0:
            print("\n🎉 ALL TESTS PASSED - Enhanced risk management is working correctly!")
        else:
            print(f"\n⚠️  {failed_tests} TESTS FAILED - Risk management needs attention!")
            
        print("="*80)

async def main():
    """Main test runner"""
    tester = EnhancedRiskManagementTester()
    
    print("🔬 ENHANCED RISK MANAGEMENT TESTING SUITE")
    print("="*80)
    
    # Check if server is running
    if not tester.check_server_status():
        print("❌ ERROR: Trading server is not running at http://localhost:8000")
        print("Please start the server with: python3 complete_trading_server.py")
        sys.exit(1)
        
    print("✅ Trading server is running")
    print("⏰ Starting enhanced risk management tests...\n")
    
    # Run all tests
    try:
        await tester.test_concurrent_order_limits()
        await tester.test_rapid_fire_rate_limiting() 
        await tester.test_position_correlation_checks()
        await tester.test_crypto_exposure_limits()
        await tester.test_cooling_off_periods()
        
    except KeyboardInterrupt:
        print("\n\n⚠️ Tests interrupted by user")
    except Exception as e:
        print(f"\n\n❌ Test suite failed with error: {e}")
        
    # Print summary
    tester.print_summary()
    
    return tester.test_results

if __name__ == "__main__":
    results = asyncio.run(main())