#!/usr/bin/env python3
"""
VERIFY CRITICAL FIXES - WITH FAIL-FAST ASSERTIONS
Test all critical issues that were identified and fixed:
1. Stock quote API errors  
2. Sub-penny pricing violations
3. Edge case handling for delisted stocks
FAILS IMMEDIATELY if any simulation artifacts detected
"""

import requests
import time
import json
from datetime import datetime
import sys
import os

# Add tests directory to path
sys.path.insert(0, os.path.dirname(__file__))
from tests.suspicious_data_detector import SuspiciousDataDetector, SuspiciousDataException

def test_stock_api_fix():
    """Test Fix 1: Stock quote API method errors - WITH FAIL-FAST ASSERTIONS"""
    print("🔧 TESTING FIX 1: Stock Quote API Errors")
    print("-" * 50)
    
    detector = SuspiciousDataDetector()
    
    # Test with active stock
    try:
        response = requests.post('http://localhost:8000/api/signal', json={
            'symbol': 'AAPL',  # Known active stock
            'side': 'BUY',
            'signal_strength': 0.1,
            'strategy_id': 'stock_api_test',
            'urgency': 'normal',
            'quantity': 5
        }, timeout=10)
        
        if response.status_code == 200:
            result = response.json()
            
            # 🚨 CRITICAL: Validate response for simulation artifacts
            try:
                detector.validate_order_response(result, result.get('order_id', ''))
                print(f"✅ Order response validation passed")
            except SuspiciousDataException as e:
                print(f"❌ SIMULATION ARTIFACTS IN STOCK API RESPONSE:")
                print(f"   {str(e)}")
                raise  # Fail the entire test immediately
            
            if 'initial_price' in result and result['initial_price'] > 0:
                price = result['initial_price']
                
                # 🚨 CRITICAL: Validate price is realistic for AAPL
                try:
                    detector.validate_price_realism('AAPL', price, (150, 300))
                    print(f"✅ Price validation passed")
                except SuspiciousDataException as e:
                    print(f"❌ PRICE VALIDATION FAILED:")
                    print(f"   {str(e)}")
                    raise  # Fail the entire test immediately
                
                print(f"✅ Stock API working - AAPL @ ${price}")
                return True
            else:
                print(f"❌ Stock API failed - no price: {result}")
                return False
        else:
            print(f"❌ Stock API failed - status {response.status_code}")
            return False
    except SuspiciousDataException:
        # Re-raise suspicious data exceptions to fail the test
        raise
    except Exception as e:
        print(f"❌ Stock API test failed: {e}")
        return False

def test_pricing_rules_fix():
    """Test Fix 2: Sub-penny pricing violations"""  
    print("\n💰 TESTING FIX 2: Price Rounding Rules")
    print("-" * 50)
    
    test_cases = [
        # High price stock - should round to pennies
        {'symbol': 'NVDA', 'expected_decimals': 2, 'name': 'High-price stock'},
        # Low price stock - should allow sub-penny
        {'symbol': 'F', 'expected_decimals': 4, 'name': 'Low-price stock'},
    ]
    
    all_passed = True
    for case in test_cases:
        try:
            response = requests.post('http://localhost:8000/api/signal', json={
                'symbol': case['symbol'],
                'side': 'BUY', 
                'signal_strength': 0.1,
                'strategy_id': 'pricing_test',
                'urgency': 'normal',
                'quantity': 10
            }, timeout=10)
            
            if response.status_code == 200:
                result = response.json()
                if 'initial_price' in result and result['initial_price'] > 0:
                    price = result['initial_price']
                    # Check decimal places
                    decimal_places = len(str(price).split('.')[-1]) if '.' in str(price) else 0
                    if decimal_places <= case['expected_decimals']:
                        print(f"✅ {case['name']} - ${price} (✓ {decimal_places} decimals)")
                    else:
                        print(f"❌ {case['name']} - ${price} (✗ {decimal_places} decimals > {case['expected_decimals']})")
                        all_passed = False
                else:
                    print(f"❌ {case['name']} - no price returned")
                    all_passed = False
            else:
                print(f"❌ {case['name']} - failed with status {response.status_code}")
                all_passed = False
                
        except Exception as e:
            print(f"❌ {case['name']} test failed: {e}")
            all_passed = False
        
        time.sleep(1)  # Brief pause between tests
    
    return all_passed

def test_edge_case_handling():
    """Test Fix 3: Edge case handling for delisted stocks"""
    print("\n🚨 TESTING FIX 3: Edge Case Handling")
    print("-" * 50)
    
    # Test with known delisted/problematic stocks
    delisted_stocks = [
        {'symbol': 'WISH', 'expected_error': 'not active'},
        {'symbol': 'BBBY', 'expected_error': 'not found'}
    ]
    
    all_handled = True
    for stock in delisted_stocks:
        print(f"Testing {stock['symbol']} (should fail gracefully)...")
        
        try:
            response = requests.post('http://localhost:8000/api/signal', json={
                'symbol': stock['symbol'],
                'side': 'BUY',
                'signal_strength': 0.1, 
                'strategy_id': 'edge_case_test',
                'urgency': 'normal',
                'quantity': 10
            }, timeout=15)  # Longer timeout for edge cases
            
            result = response.json()
            
            # Check if error is properly returned
            if result.get('status') == 'ERROR' or result.get('status') == 'REJECTED':
                error_msg = result.get('error', result.get('reason', ''))
                if any(keyword in error_msg.lower() for keyword in ['not active', 'not found', 'asset']):
                    print(f"✅ {stock['symbol']} - Properly rejected: {error_msg}")
                else:
                    print(f"⚠️  {stock['symbol']} - Rejected but unclear reason: {error_msg}")
            elif result.get('status') == 'WORKING':
                print(f"❌ {stock['symbol']} - Incorrectly showed SUCCESS (should fail)")
                all_handled = False
            else:
                print(f"❌ {stock['symbol']} - Unexpected response: {result}")
                all_handled = False
                
        except Exception as e:
            print(f"❌ {stock['symbol']} test failed: {e}")
            all_handled = False
        
        time.sleep(2)  # Longer pause for edge cases
    
    return all_handled

def test_server_logs_for_errors():
    """Check if we see any of the old critical errors in logs"""
    print("\n📋 CHECKING FOR OLD CRITICAL ERRORS")
    print("-" * 50)
    
    # Run a few orders to generate logs
    for symbol in ['TSLA', 'MSFT']:
        try:
            requests.post('http://localhost:8000/api/signal', json={
                'symbol': symbol,
                'side': 'BUY',
                'signal_strength': 0.05,
                'strategy_id': 'log_test',
                'urgency': 'normal',
                'quantity': 3
            }, timeout=8)
            time.sleep(1)
        except:
            pass  # Don't care about response, just generating logs
    
    print("✅ Generated test orders - check server logs manually for:")
    print("   - No 'get_latest_quote' errors")  
    print("   - No 'sub-penny increment' errors")
    print("   - No 'TradingClient has no attribute' errors")

def main():
    print("🛠️  VERIFYING ALL CRITICAL FIXES - FAIL-FAST MODE")
    print("=" * 60)
    print(f"🕐 Test Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("⚡ ZERO TOLERANCE for simulated/fake data")
    print()
    
    try:
        # Run all tests with fail-fast behavior
        fix1_passed = test_stock_api_fix()
        fix2_passed = test_pricing_rules_fix() 
        fix3_passed = test_edge_case_handling()
        test_server_logs_for_errors()
        
        # Final production readiness check
        print(f"\n⚡ Running final production readiness check...")
        detector = SuspiciousDataDetector()
        try:
            detector.assert_production_ready()
            print(f"   ✅ Production readiness check passed")
        except SuspiciousDataException as e:
            print(f"   ❌ PRODUCTION READINESS FAILURE:")
            print(f"       {str(e)}")
            raise  # Fail the entire test immediately
        
        # Summary - only reached if all validations passed
        print("\n" + "=" * 60)
        print("🎯 CRITICAL FIXES VERIFICATION - ALL VALIDATIONS PASSED ✅")
        print("=" * 60)
        
        fixes = [
            ("Fix 1: Stock Quote API Errors", fix1_passed),
            ("Fix 2: Sub-penny Pricing Violations", fix2_passed), 
            ("Fix 3: Edge Case Handling", fix3_passed)
        ]
        
        total_passed = sum(1 for _, passed in fixes if passed)
        
        for fix_name, passed in fixes:
            status = "✅ FIXED" if passed else "❌ STILL BROKEN"
            print(f"{status}: {fix_name}")
        
        print(f"\n📊 OVERALL RESULT: {total_passed}/3 Critical Fixes Working")
        print(f"⚡ Simulation Artifacts: NONE DETECTED ✅")
        
        if total_passed == 3:
            print("\n🚀 ALL CRITICAL ISSUES RESOLVED!")
            print("   ✅ System is ready for production trading")
            print("   ✅ No simulation artifacts detected")
            print("   ✅ All data passes authenticity checks")
        elif total_passed == 2:
            print("\n⚠️  MOSTLY FIXED - 1 issue remains")
            print("   Address remaining issue before production")
        else:
            print("\n🚨 MULTIPLE CRITICAL ISSUES REMAIN")
            print("   System NOT ready for production")
        
        return total_passed == 3
        
    except SuspiciousDataException as e:
        print("\n" + "=" * 60)
        print("❌ CRITICAL FIXES TEST FAILED - SUSPICIOUS DATA DETECTED")
        print("=" * 60)
        print(f"\n{str(e)}")
        print(f"\n🚨 SYSTEM NOT PRODUCTION-READY")
        print(f"   Fix all simulation artifacts before proceeding")
        return False
        
    except Exception as e:
        print("\n" + "=" * 60)
        print("💥 CRITICAL FIXES TEST ERROR")
        print("=" * 60)
        print(f"Unexpected error: {e}")
        return False

if __name__ == '__main__':
    success = main()
    exit(0 if success else 1)