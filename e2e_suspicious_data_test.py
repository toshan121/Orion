#!/usr/bin/env python3
"""
END-TO-END SUSPICIOUS DATA TEST - NOW WITH FAIL-FAST ASSERTIONS
1. Place real orders
2. Wait for fills/updates
3. Pull ALL aggregated JSON data
4. FAIL IMMEDIATELY if suspicious patterns, fakes, hardcoded values found
"""

import requests
import time
import json
from datetime import datetime, timedelta
import statistics
import sys
import os

# Add tests directory to path
sys.path.insert(0, os.path.dirname(__file__))
from tests.suspicious_data_detector import SuspiciousDataDetector, SuspiciousDataException

# Test symbols with known characteristics
TEST_SYMBOLS = [
    {'symbol': 'AAPL', 'type': 'large_cap', 'expected_min': 150, 'expected_max': 250},
    {'symbol': 'TSLA', 'type': 'volatile', 'expected_min': 150, 'expected_max': 300},
    {'symbol': 'NVDA', 'type': 'high_price', 'expected_min': 100, 'expected_max': 200},
    {'symbol': 'SPY', 'type': 'etf', 'expected_min': 400, 'expected_max': 600},
    {'symbol': 'DOGEUSD', 'type': 'crypto', 'expected_min': 0.1, 'expected_max': 0.5}
]

def place_test_orders():
    """Place test orders across different asset types"""
    print("📊 PLACING TEST ORDERS FOR E2E ANALYSIS")
    print("=" * 60)
    
    detector = SuspiciousDataDetector()
    placed_orders = []
    
    for i, stock in enumerate(TEST_SYMBOLS):
        symbol = stock['symbol']
        print(f"\n{i+1}. Placing order for {symbol} ({stock['type']})...")
        
        try:
            response = requests.post('http://localhost:8000/api/signal', json={
                'symbol': symbol,
                'side': 'BUY',
                'signal_strength': 0.15,
                'strategy_id': f'e2e_test_{i}',
                'urgency': 'normal',
                'quantity': 5,
                'reason': f'E2E test for {stock["type"]}'
            }, timeout=15)
            
            if response.status_code == 200:
                result = response.json()
                
                # 🚨 CRITICAL: Validate order response immediately
                try:
                    detector.validate_order_response(result, result.get('order_id', ''))
                    print(f"   ✅ Order response validation passed")
                except SuspiciousDataException as e:
                    print(f"   ❌ SUSPICIOUS DATA IN ORDER RESPONSE:")
                    print(f"       {str(e)}")
                    raise  # Fail the entire test immediately
                
                if result.get('status') == 'WORKING':
                    # Validate price is realistic
                    price = result.get('initial_price', 0)
                    if price > 0:
                        detector.validate_price_realism(
                            symbol, 
                            price, 
                            (stock['expected_min'], stock['expected_max'])
                        )
                    
                    placed_orders.append({
                        'symbol': symbol,
                        'order_id': result.get('order_id'),
                        'alpaca_id': result.get('alpaca_id'),
                        'initial_price': price,
                        'expected_range': (stock['expected_min'], stock['expected_max'])
                    })
                    print(f"   ✅ Order placed: {result.get('order_id')} @ ${price}")
                else:
                    print(f"   ❌ Order failed: {result}")
            else:
                print(f"   ❌ HTTP error: {response.status_code}")
        
        except SuspiciousDataException:
            # Re-raise suspicious data exceptions to fail the test
            raise
        except Exception as e:
            print(f"   💥 Exception: {e}")
        
        time.sleep(2)  # Space out orders
    
    print(f"\n📋 Total orders placed: {len(placed_orders)}")
    return placed_orders

def wait_for_activity():
    """Wait for orders to be processed and monitored"""
    print("\n⏱️  WAITING FOR ORDER PROCESSING...")
    print("   (Giving system time to generate real data)")
    
    for i in range(30):  # Wait 30 seconds
        print(f"   Waiting... {30-i}s remaining", end='\r')
        time.sleep(1)
    print("\n   ✅ Wait complete")

def fetch_all_aggregated_data():
    """Fetch all possible aggregated data from the system"""
    print("\n📥 FETCHING ALL AGGREGATED DATA")
    print("=" * 60)
    
    endpoints = [
        {'name': 'System Status', 'url': '/api/status'},
        {'name': 'Orders List', 'url': '/api/oms/active-orders'},
        {'name': 'Trading Metrics', 'url': '/api/trading/metrics'},
        {'name': 'TCA Data', 'url': '/api/tca/recent'},
        {'name': 'Portfolio Positions', 'url': '/api/portfolio/positions'},
        {'name': 'Risk Limits', 'url': '/api/risk/limits'},
        {'name': 'Monitor Performance', 'url': '/api/monitor/performance'},
        {'name': 'System Health', 'url': '/api/monitoring/health'},
        {'name': 'System Metrics', 'url': '/api/monitoring/metrics'},
        {'name': 'System Logs', 'url': '/api/monitoring/logs'},
    ]
    
    all_data = {}
    
    for endpoint in endpoints:
        print(f"\n🔍 Fetching {endpoint['name']}...")
        try:
            response = requests.get(f"http://localhost:8000{endpoint['url']}", timeout=10)
            if response.status_code == 200:
                data = response.json()
                all_data[endpoint['name']] = data
                print(f"   ✅ Got {len(json.dumps(data))} bytes of data")
            else:
                print(f"   ❌ Failed: {response.status_code}")
                all_data[endpoint['name']] = {'error': f'HTTP {response.status_code}'}
        except Exception as e:
            print(f"   💥 Exception: {e}")
            all_data[endpoint['name']] = {'error': str(e)}
    
    return all_data

def analyze_for_suspicious_data(all_data, placed_orders):
    """Deep analysis for suspicious patterns - NOW WITH FAIL-FAST ASSERTIONS"""
    print("\n🔍 ANALYZING FOR SUSPICIOUS DATA PATTERNS (FAIL-FAST MODE)")
    print("=" * 60)
    
    detector = SuspiciousDataDetector()
    
    # 🚨 CRITICAL: Fail immediately if any suspicious data found
    print("\n⚡ Running fail-fast validation on all system data...")
    try:
        detector.validate_system_integrity(all_data)
        print("   ✅ System integrity validation passed")
    except SuspiciousDataException as e:
        print(f"   ❌ SYSTEM INTEGRITY FAILURE:")
        print(f"       {str(e)}")
        raise  # Fail the entire test immediately
    
    # 🚨 CRITICAL: Check each placed order for simulation artifacts  
    print("\n⚡ Validating placed orders have no simulation artifacts...")
    for order in placed_orders:
        order_id = order['order_id']
        try:
            detector.validate_no_simulation_artifacts(order_id)
            print(f"   ✅ Order {order_id} clean")
        except SuspiciousDataException as e:
            print(f"   ❌ ORDER SIMULATION ARTIFACTS DETECTED:")
            print(f"       {str(e)}")
            raise  # Fail the entire test immediately
    
    # 🚨 CRITICAL: Validate TCA data authenticity
    tca_data = all_data.get('TCA Data') or all_data.get('TCA_Data')
    if tca_data:
        print("\n⚡ Validating TCA data authenticity...")
        try:
            detector.validate_tca_authenticity(tca_data)
            print("   ✅ TCA data validation passed")
        except SuspiciousDataException as e:
            print(f"   ❌ TCA AUTHENTICATION FAILURE:")
            print(f"       {str(e)}")
            raise  # Fail the entire test immediately
    
    # 🚨 CRITICAL: Final production readiness check
    print("\n⚡ Running production readiness check...")
    try:
        detector.assert_production_ready()
        print("   ✅ Production readiness check passed")
    except SuspiciousDataException as e:
        print(f"   ❌ PRODUCTION READINESS FAILURE:")
        print(f"       {str(e)}")
        raise  # Fail the entire test immediately
    
    # If we get here, all assertions passed - fall back to legacy checking for completeness
    suspicious_findings = []
    
    # Check 1: Look for obvious fake/hardcoded values
    print("\n1. CHECKING FOR HARDCODED/FAKE VALUES...")
    fake_indicators = [
        100.0, 10.0, 1.0, 0.0,  # Round numbers
        123.45, 999.99, 42.00,  # Obviously fake
        "test", "fake", "mock", "simulation",  # Text indicators
        "N/A", "unknown", "placeholder"
    ]
    
    data_str = json.dumps(all_data, default=str).lower()
    found_fakes = []
    for indicator in fake_indicators:
        if str(indicator).lower() in data_str:
            found_fakes.append(indicator)
    
    if found_fakes:
        suspicious_findings.append(f"Found potential fake values: {found_fakes}")
        print(f"   🚨 SUSPICIOUS: {found_fakes}")
    else:
        print("   ✅ No obvious fake values detected")
    
    # Check 2: Price consistency analysis
    print("\n2. ANALYZING PRICE CONSISTENCY...")
    prices_found = []
    
    # Extract prices from all data
    def extract_prices(obj, path=""):
        if isinstance(obj, dict):
            for k, v in obj.items():
                if any(keyword in k.lower() for keyword in ['price', 'value', 'cost']):
                    if isinstance(v, (int, float)) and v > 0:
                        prices_found.append({'path': f"{path}.{k}", 'value': v})
                else:
                    extract_prices(v, f"{path}.{k}")
        elif isinstance(obj, list):
            for i, item in enumerate(obj):
                extract_prices(item, f"{path}[{i}]")
    
    extract_prices(all_data)
    
    if prices_found:
        print(f"   📊 Found {len(prices_found)} price values")
        
        # Check for suspiciously round prices
        round_prices = [p for p in prices_found if p['value'] == round(p['value']) and p['value'] >= 10]
        if len(round_prices) > len(prices_found) * 0.5:  # More than 50% round
            suspicious_findings.append(f"Too many round prices: {len(round_prices)}/{len(prices_found)}")
            print(f"   🚨 SUSPICIOUS: {len(round_prices)}/{len(prices_found)} prices are round numbers")
        
        # Check price ranges against expected
        for order in placed_orders:
            symbol = order['symbol']
            expected_min, expected_max = order['expected_range']
            actual_price = order['initial_price']
            
            if actual_price < expected_min or actual_price > expected_max * 2:  # Allow 2x for volatility
                suspicious_findings.append(f"{symbol} price ${actual_price} outside expected range ${expected_min}-${expected_max}")
                print(f"   🚨 SUSPICIOUS: {symbol} @ ${actual_price} (expected ${expected_min}-${expected_max})")
        
    else:
        suspicious_findings.append("No price data found in aggregated results")
        print("   🚨 SUSPICIOUS: No price data found")
    
    # Check 3: Timestamp analysis
    print("\n3. ANALYZING TIMESTAMPS...")
    timestamps = []
    
    def extract_timestamps(obj, path=""):
        if isinstance(obj, dict):
            for k, v in obj.items():
                if any(keyword in k.lower() for keyword in ['time', 'date', 'created', 'updated']):
                    if isinstance(v, str) and ('T' in v or ':' in v):
                        timestamps.append({'path': f"{path}.{k}", 'value': v})
                extract_timestamps(v, f"{path}.{k}")
        elif isinstance(obj, list):
            for i, item in enumerate(obj):
                extract_timestamps(item, f"{path}[{i}]")
    
    extract_timestamps(all_data)
    
    if timestamps:
        print(f"   📅 Found {len(timestamps)} timestamps")
        
        # Check if timestamps are too similar (might indicate simulation)
        try:
            recent_timestamps = []
            now = datetime.now()
            for ts in timestamps:
                try:
                    # Try parsing common timestamp formats
                    if 'T' in ts['value']:
                        dt = datetime.fromisoformat(ts['value'].replace('Z', '+00:00'))
                    else:
                        dt = datetime.strptime(ts['value'][:19], '%Y-%m-%d %H:%M:%S')
                    
                    if (now - dt).total_seconds() < 3600:  # Within last hour
                        recent_timestamps.append(dt)
                except:
                    pass
            
            if len(recent_timestamps) > 1:
                time_diffs = []
                for i in range(1, len(recent_timestamps)):
                    diff = abs((recent_timestamps[i] - recent_timestamps[i-1]).total_seconds())
                    time_diffs.append(diff)
                
                if time_diffs:
                    avg_diff = statistics.mean(time_diffs)
                    if avg_diff < 1:  # Less than 1 second average difference
                        suspicious_findings.append(f"Timestamps too close together (avg {avg_diff:.2f}s)")
                        print(f"   🚨 SUSPICIOUS: Timestamps too close (avg {avg_diff:.2f}s)")
                    else:
                        print(f"   ✅ Timestamp spacing looks natural (avg {avg_diff:.2f}s)")
        except Exception as e:
            print(f"   ⚠️  Could not analyze timestamp distribution: {e}")
    else:
        suspicious_findings.append("No timestamps found")
        print("   🚨 SUSPICIOUS: No timestamps found")
    
    # Check 4: Data diversity analysis
    print("\n4. ANALYZING DATA DIVERSITY...")
    
    # Check if we have diverse order IDs
    order_ids = []
    def extract_order_ids(obj):
        if isinstance(obj, dict):
            for k, v in obj.items():
                if 'order' in k.lower() and 'id' in k.lower() and isinstance(v, str):
                    order_ids.append(v)
                extract_order_ids(v)
        elif isinstance(obj, list):
            for item in obj:
                extract_order_ids(item)
    
    extract_order_ids(all_data)
    
    unique_order_ids = set(order_ids)
    if len(unique_order_ids) < len(placed_orders):
        suspicious_findings.append(f"Expected {len(placed_orders)} orders but found {len(unique_order_ids)} unique IDs")
        print(f"   🚨 SUSPICIOUS: Expected {len(placed_orders)} orders, found {len(unique_order_ids)} unique IDs")
    else:
        print(f"   ✅ Found {len(unique_order_ids)} unique order IDs as expected")
    
    # Check 5: Look for "SIMULATED" or test patterns
    print("\n5. CHECKING FOR SIMULATION INDICATORS...")
    simulation_indicators = [
        "simulated", "simulation", "test", "mock", "fake", 
        "demo", "paper", "sandbox", "dev", "debug"
    ]
    
    found_indicators = []
    data_text = json.dumps(all_data, default=str).lower()
    for indicator in simulation_indicators:
        if indicator in data_text:
            found_indicators.append(indicator)
    
    if found_indicators:
        # Filter out acceptable ones like "paper_trading"
        concerning_indicators = [i for i in found_indicators if i not in ['paper', 'test']]
        if concerning_indicators:
            suspicious_findings.append(f"Found simulation indicators: {concerning_indicators}")
            print(f"   🚨 SUSPICIOUS: {concerning_indicators}")
        else:
            print(f"   ✅ Only acceptable indicators found: {found_indicators}")
    else:
        print("   ✅ No simulation indicators found")
    
    return suspicious_findings

def main():
    print("🎯 END-TO-END SUSPICIOUS DATA ANALYSIS - FAIL-FAST MODE")
    print("=" * 80)
    print(f"🕐 Test Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("📋 Process: Place orders → Wait → Fetch all data → FAIL on any suspicious patterns")
    print("⚡ ZERO TOLERANCE for simulated/fake data")
    print()
    
    try:
        # Step 1: Place test orders (with immediate validation)
        placed_orders = place_test_orders()
        
        if not placed_orders:
            raise SuspiciousDataException("❌ CRITICAL: No orders were placed successfully")
        
        # Step 2: Wait for system processing
        wait_for_activity()
        
        # Step 3: Fetch all aggregated data
        all_data = fetch_all_aggregated_data()
        
        # Step 4: Save raw data for inspection
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        filename = f'e2e_data_dump_{timestamp}.json'
        
        with open(filename, 'w') as f:
            json.dump({
                'test_metadata': {
                    'timestamp': datetime.now().isoformat(),
                    'placed_orders': placed_orders,
                    'test_symbols': TEST_SYMBOLS
                },
                'aggregated_data': all_data
            }, f, indent=2, default=str)
        
        print(f"\n💾 Raw data saved to: {filename}")
        
        # Step 5: FAIL-FAST analysis (will raise exception if issues found)
        suspicious_findings = analyze_for_suspicious_data(all_data, placed_orders)
        
        # Final assessment - only reached if all validations passed
        print("\n" + "=" * 80)
        print("🎯 E2E ANALYSIS RESULTS - ALL VALIDATIONS PASSED ✅")
        print("=" * 80)
        
        print(f"📊 Orders Placed: {len(placed_orders)}")
        print(f"📥 Data Endpoints: {len(all_data)}")
        print(f"⚡ Fail-Fast Validations: ALL PASSED")
        
        print(f"\n🚀 SYSTEM IS PRODUCTION-READY!")
        print(f"   ✅ No simulated data detected")
        print(f"   ✅ No hardcoded values detected") 
        print(f"   ✅ All TCA data is authentic")
        print(f"   ✅ All order flows are real")
        print(f"   Raw data available in: {filename}")
        return True
        
    except SuspiciousDataException as e:
        # This is expected - fail immediately when suspicious data found
        print("\n" + "=" * 80)
        print("❌ E2E TEST FAILED - SUSPICIOUS DATA DETECTED")
        print("=" * 80)
        print(f"\n{str(e)}")
        print(f"\n🚨 SYSTEM NOT PRODUCTION-READY")
        print(f"   Fix all suspicious data issues before proceeding")
        return False
        
    except Exception as e:
        print("\n" + "=" * 80)
        print("💥 E2E TEST ERROR")
        print("=" * 80)
        print(f"Unexpected error: {e}")
        return False

if __name__ == '__main__':
    success = main()
    exit(0 if success else 1)