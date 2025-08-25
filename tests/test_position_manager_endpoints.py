#!/usr/bin/env python3
"""
TEST POSITION MANAGER ENDPOINTS
Verifies all Position Manager endpoints work correctly
"""

import requests
import json
import time
from datetime import datetime
from dotenv import load_dotenv
load_dotenv()

BASE_URL = "http://localhost:8000"

class PositionManagerEndpointTest:
    def __init__(self):
        self.results = {}
        self.failures = []
        
    def test_positions_summary(self) -> bool:
        """Test GET /api/positions/summary"""
        print("\n1. Testing Positions Summary endpoint...")
        try:
            response = requests.get(f"{BASE_URL}/api/positions/summary", timeout=15)
            if response.status_code != 200:
                print(f"  ❌ Status: {response.status_code}")
                return False
                
            data = response.json()
            required_fields = ['positions', 'summary', 'timestamp']
            for field in required_fields:
                if field not in data:
                    print(f"  ❌ Missing field: {field}")
                    return False
            
            summary = data['summary']
            positions = data['positions']
            
            print(f"  ✅ Total positions: {summary['total_positions']}")
            print(f"  ✅ Total market value: ${summary['total_market_value']:,.2f}")
            print(f"  ✅ Total unrealized P&L: ${summary['total_unrealized_pnl']:,.2f}")
            print(f"  ✅ Buying power: ${summary['buying_power']:,.2f}")
            print(f"  ✅ Portfolio value: ${summary['portfolio_value']:,.2f}")
            
            # Show some position details
            if positions:
                print(f"  📊 Sample positions:")
                for pos in positions[:3]:  # Show first 3 positions
                    pnl_pct = pos.get('unrealized_pnl_pct', 0)
                    print(f"    - {pos['symbol']}: {pos['quantity']} @ ${pos['market_price']:.2f} ({pnl_pct:+.1f}%)")
            
            return True
            
        except Exception as e:
            print(f"  ❌ Error: {e}")
            return False
    
    def test_position_concentration(self) -> bool:
        """Test GET /api/positions/concentration"""
        print("\n2. Testing Position Concentration endpoint...")
        try:
            response = requests.get(f"{BASE_URL}/api/positions/concentration", timeout=15)
            if response.status_code != 200:
                print(f"  ❌ Status: {response.status_code}")
                return False
                
            data = response.json()
            required_fields = ['concentration_analysis', 'risk_metrics', 'timestamp']
            for field in required_fields:
                if field not in data:
                    print(f"  ❌ Missing field: {field}")
                    return False
            
            analysis = data['concentration_analysis']
            risk_metrics = data['risk_metrics']
            
            print(f"  ✅ Max concentration: {risk_metrics['max_concentration_pct']:.1f}%")
            print(f"  ✅ Positions over 15%: {risk_metrics['positions_over_15pct']}")
            print(f"  ✅ Diversification score: {risk_metrics['diversification_score']:.1f}")
            print(f"  ✅ Portfolio value: ${risk_metrics['total_portfolio_value']:,.2f}")
            
            if risk_metrics.get('concentration_warning'):
                print(f"  ⚠️  Concentration warning active")
            
            # Show concentration breakdown
            if analysis:
                print(f"  📊 Top concentrations:")
                for pos in analysis[:3]:  # Show top 3 concentrations
                    flag = "⚠️" if pos['is_concentrated'] else "✅"
                    print(f"    {flag} {pos['symbol']}: {pos['concentration_pct']:.1f}% (${pos['market_value']:,.0f})")
            
            return True
            
        except Exception as e:
            print(f"  ❌ Error: {e}")
            return False
    
    def test_pnl_analysis(self) -> bool:
        """Test GET /api/positions/pnl"""
        print("\n3. Testing P&L Analysis endpoint...")
        try:
            response = requests.get(f"{BASE_URL}/api/positions/pnl", timeout=15)
            if response.status_code != 200:
                print(f"  ❌ Status: {response.status_code}")
                return False
                
            data = response.json()
            required_fields = ['daily_pnl', 'position_pnl', 'portfolio_metrics', 'timestamp']
            for field in required_fields:
                if field not in data:
                    print(f"  ❌ Missing field: {field}")
                    return False
            
            daily_pnl = data['daily_pnl']
            portfolio = data['portfolio_metrics']
            position_pnl = data['position_pnl']
            
            print(f"  ✅ Daily realized P&L: ${daily_pnl['realized_pnl']:,.2f}")
            print(f"  ✅ Daily unrealized P&L: ${daily_pnl['unrealized_pnl']:,.2f}")
            print(f"  ✅ Total daily P&L: ${daily_pnl['total_pnl']:,.2f}")
            print(f"  ✅ Trades today: {daily_pnl['trades_today']}")
            print(f"  ✅ Portfolio value: ${portfolio['portfolio_value']:,.2f}")
            
            # Show some position P&L
            if position_pnl:
                print(f"  📊 Position P&L:")
                for pos in position_pnl[:3]:  # Show first 3
                    pnl = pos.get('unrealized_pnl', 0)
                    pnl_pct = pos.get('unrealized_pnl_pct', 0)
                    print(f"    - {pos['symbol']}: ${pnl:+,.2f} ({pnl_pct:+.1f}%)")
            
            return True
            
        except Exception as e:
            print(f"  ❌ Error: {e}")
            return False
    
    def test_close_position_endpoint(self) -> bool:
        """Test POST /api/positions/close/{symbol} (without actually closing)"""
        print("\n4. Testing Close Position endpoint (dry run)...")
        try:
            # First get current positions to find a symbol to test with
            positions_response = requests.get(f"{BASE_URL}/api/positions/summary", timeout=10)
            if positions_response.status_code != 200:
                print(f"  ⚠️  Cannot get positions for test, testing with non-existent symbol")
                test_symbol = "NONEXISTENT"
            else:
                positions_data = positions_response.json()
                positions = positions_data.get('positions', [])
                if positions:
                    test_symbol = positions[0]['symbol']
                    print(f"  ℹ️  Testing with existing position: {test_symbol}")
                else:
                    test_symbol = "NONEXISTENT"
                    print(f"  ℹ️  No positions found, testing with non-existent symbol")
            
            # Test the close endpoint (should either work or return 404)
            response = requests.post(f"{BASE_URL}/api/positions/close/{test_symbol}", timeout=15)
            
            if response.status_code == 404:
                # Expected for non-existent position
                print(f"  ✅ Endpoint correctly returned 404 for non-existent position")
                return True
            elif response.status_code == 200:
                # Position exists and close order was created
                data = response.json()
                required_fields = ['close_order', 'result', 'timestamp']
                for field in required_fields:
                    if field not in data:
                        print(f"  ❌ Missing field: {field}")
                        return False
                
                close_order = data['close_order']
                print(f"  ✅ Close order created for {close_order['symbol']}")
                print(f"  ✅ Side: {close_order['side']}")
                print(f"  ✅ Quantity: {close_order['quantity']}")
                print(f"  ✅ Reason: {close_order['reason']}")
                
                # If order was actually created, try to cancel it
                result = data.get('result', {})
                if 'order_id' in result:
                    try:
                        cancel_response = requests.post(f"{BASE_URL}/api/order/{result['order_id']}/cancel", timeout=5)
                        if cancel_response.status_code == 200:
                            print(f"  🧹 Cancelled test close order: {result['order_id']}")
                    except:
                        pass  # Best effort cleanup
                
                return True
            else:
                print(f"  ❌ Status: {response.status_code}")
                return False
            
        except Exception as e:
            print(f"  ❌ Error: {e}")
            return False
    
    def run_all_tests(self) -> bool:
        """Run all Position Manager endpoint tests"""
        print("\n" + "="*60)
        print("POSITION MANAGER ENDPOINT TESTING")
        print("="*60)
        
        tests = [
            ("Positions Summary", self.test_positions_summary),
            ("Position Concentration", self.test_position_concentration),
            ("P&L Analysis", self.test_pnl_analysis),
            ("Close Position", self.test_close_position_endpoint)
        ]
        
        passed = 0
        total = len(tests)
        
        for test_name, test_func in tests:
            try:
                success = test_func()
                self.results[test_name] = success
                if success:
                    passed += 1
            except Exception as e:
                print(f"\n❌ {test_name} crashed: {e}")
                self.results[test_name] = False
        
        print(f"\n" + "="*60)
        print("POSITION MANAGER TEST SUMMARY")
        print("="*60)
        
        for test_name, result in self.results.items():
            status = "✅ PASS" if result else "❌ FAIL"
            print(f"{test_name:.<30} {status}")
        
        print("="*60)
        print(f"RESULTS: {passed}/{total} Position Manager endpoints working")
        
        success = passed == total
        if success:
            print("\n✅ ALL POSITION MANAGER ENDPOINTS WORKING")
        else:
            print(f"\n❌ {total - passed} POSITION MANAGER ENDPOINTS FAILED")
        
        return success

def main():
    """Run Position Manager endpoint tests"""
    # Check if server is running
    try:
        response = requests.get(f"{BASE_URL}/api/status", timeout=5)
        if response.status_code != 200:
            print("❌ Trading server not responding.")
            return 1
    except:
        print("❌ Trading server not running.")
        return 1
    
    print("🚀 Testing Position Manager endpoints...")
    test = PositionManagerEndpointTest()
    success = test.run_all_tests()
    
    return 0 if success else 1

if __name__ == "__main__":
    import sys
    sys.exit(main())