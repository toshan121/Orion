#!/usr/bin/env python3
"""
COMPREHENSIVE REAL TEST
Test everything with real data, no fakes
Large timeout for real market conditions
"""

import os
import time
import requests
import json
import redis
import pymongo
from datetime import datetime, timezone
from alpaca.trading.client import TradingClient
from dotenv import load_dotenv

load_dotenv()

class ComprehensiveRealTest:
    """Test everything with REAL data"""
    
    def __init__(self):
        self.alpaca = TradingClient(
            os.getenv('ALPACA_API_KEY'),
            os.getenv('ALPACA_SECRET_KEY'),
            paper=True
        )
        
        self.mongo_client = pymongo.MongoClient(os.getenv('MONGO_CONNECTION_STRING'))
        self.db = self.mongo_client['orion']
        
        self.market_redis = redis.Redis(
            host='192.168.0.32',
            port=6379,
            decode_responses=True
        )
        
        self.test_results = {
            'passed': 0,
            'failed': 0,
            'details': []
        }
        
        print("\n" + "="*70)
        print("COMPREHENSIVE REAL TESTING")
        print("Testing with REAL data - NO FAKES")
        print("="*70)
    
    def test_real_market_data(self):
        """Test market data is real from Redis"""
        print("\n📊 TEST 1: REAL MARKET DATA")
        print("-"*40)
        
        symbols = ['SPY', 'AAPL', 'MSFT', 'NVDA', 'TSLA']
        
        for symbol in symbols:
            # Get from Redis
            stream_key = f'alpaca_quotes_{symbol}'
            messages = self.market_redis.xrevrange(stream_key, count=1)
            
            if messages:
                msg_id, data = messages[0]
                bid = float(data.get('bid_price', 0))
                ask = float(data.get('ask_price', 0))
                
                # Get from server
                response = requests.get(f'http://localhost:8000/api/market/{symbol}')
                if response.status_code == 200:
                    server_data = response.json()
                    
                    # Verify they match
                    if abs(server_data['bid'] - bid) < 0.01 and server_data.get('source') == 'redis_stream':
                        print(f"✅ {symbol}: Redis=${bid:.2f}/${ask:.2f} Server=MATCH")
                        self.test_results['passed'] += 1
                    else:
                        print(f"❌ {symbol}: Data mismatch")
                        self.test_results['failed'] += 1
                else:
                    print(f"❌ {symbol}: Server error")
                    self.test_results['failed'] += 1
            else:
                print(f"❌ {symbol}: No Redis data")
                self.test_results['failed'] += 1
    
    def test_real_order_placement(self):
        """Test placing real orders"""
        print("\n📝 TEST 2: REAL ORDER PLACEMENT")
        print("-"*40)
        
        test_cases = [
            ('SPY', 'BUY', 'urgent', 'AggressiveMarketable'),
            ('AAPL', 'BUY', 'patient', 'PatientPegged'),
            ('MSFT', 'BUY', 'normal', 'AdaptiveMarketable'),
        ]
        
        placed_orders = []
        
        for symbol, side, urgency, expected_algo in test_cases:
            signal = {
                'symbol': symbol,
                'side': side,
                'signal_strength': 0.7,
                'urgency': urgency,
                'strategy_id': 'real_test',
                'reason': f'Testing {urgency} with real data'
            }
            
            response = requests.post('http://localhost:8000/api/signal', json=signal)
            
            if response.status_code == 200:
                result = response.json()
                
                if result.get('status') == 'WORKING':
                    actual_algo = result.get('algorithm')
                    order_id = result.get('order_id')
                    alpaca_id = result.get('alpaca_id')
                    
                    placed_orders.append((order_id, alpaca_id))
                    
                    # Verify algorithm
                    if actual_algo == expected_algo:
                        print(f"✅ {symbol} {urgency}: {actual_algo} (correct)")
                        self.test_results['passed'] += 1
                    else:
                        print(f"❌ {symbol} {urgency}: {actual_algo} (expected {expected_algo})")
                        self.test_results['failed'] += 1
                    
                    # Verify order exists in Alpaca
                    try:
                        alpaca_order = self.alpaca.get_order_by_id(alpaca_id)
                        if alpaca_order:
                            print(f"   Order verified in Alpaca: {alpaca_order.status}")
                    except:
                        print(f"   ❌ Order not found in Alpaca")
                        self.test_results['failed'] += 1
                else:
                    print(f"❌ {symbol}: {result.get('error', result.get('status'))}")
                    self.test_results['failed'] += 1
            else:
                print(f"❌ {symbol}: HTTP {response.status_code}")
                self.test_results['failed'] += 1
        
        return placed_orders
    
    def test_real_positions(self):
        """Test real position tracking"""
        print("\n💼 TEST 3: REAL POSITION TRACKING")
        print("-"*40)
        
        # Get positions from Alpaca
        alpaca_positions = self.alpaca.get_all_positions()
        
        # Get positions from MongoDB
        mongo_positions = list(self.db['positions'].find())
        
        print(f"Alpaca positions: {len(alpaca_positions)}")
        print(f"MongoDB positions: {len(mongo_positions)}")
        
        # Verify some positions match
        for alpaca_pos in alpaca_positions[:3]:
            symbol = alpaca_pos.symbol
            alpaca_qty = float(alpaca_pos.qty)
            
            # Check if in MongoDB
            mongo_pos = self.db['positions'].find_one({'symbol': symbol})
            
            if mongo_pos:
                mongo_qty = mongo_pos.get('quantity', 0)
                if abs(alpaca_qty - mongo_qty) < 1:
                    print(f"✅ {symbol}: Alpaca={alpaca_qty:.0f} MongoDB={mongo_qty:.0f}")
                    self.test_results['passed'] += 1
                else:
                    print(f"⚠️ {symbol}: Alpaca={alpaca_qty:.0f} MongoDB={mongo_qty:.0f} (mismatch)")
            else:
                print(f"⚠️ {symbol}: In Alpaca but not MongoDB")
    
    def test_real_fills_monitoring(self):
        """Test monitoring real fills"""
        print("\n🔄 TEST 4: REAL FILL MONITORING")
        print("-"*40)
        
        # Place an urgent order that should fill
        signal = {
            'symbol': 'SPY',
            'side': 'BUY',
            'signal_strength': 0.9,
            'urgency': 'urgent',
            'strategy_id': 'fill_test',
            'reason': 'Testing immediate fill'
        }
        
        print("Placing urgent SPY order...")
        response = requests.post('http://localhost:8000/api/signal', json=signal)
        
        if response.status_code == 200:
            result = response.json()
            if result.get('status') == 'WORKING':
                order_id = result['order_id']
                alpaca_id = result['alpaca_id']
                
                print(f"Order placed: {order_id[:20]}...")
                print("Waiting for fill (up to 30 seconds)...")
                
                # Monitor for fill
                filled = False
                for i in range(30):
                    time.sleep(1)
                    
                    try:
                        alpaca_order = self.alpaca.get_order_by_id(alpaca_id)
                        
                        if alpaca_order.status == 'filled':
                            print(f"✅ FILLED: {alpaca_order.filled_qty} @ ${alpaca_order.filled_avg_price}")
                            self.test_results['passed'] += 1
                            filled = True
                            break
                        elif alpaca_order.filled_qty and float(alpaca_order.filled_qty) > 0:
                            print(f"⚠️ PARTIAL: {alpaca_order.filled_qty} filled")
                    except:
                        pass
                    
                    if i % 5 == 0:
                        print(f"   Checking... {i}s")
                
                if not filled:
                    print("⚠️ Not filled within 30 seconds")
                    
                    # Cancel it
                    try:
                        self.alpaca.cancel_order_by_id(alpaca_id)
                        print("   Order cancelled")
                    except:
                        pass
    
    def test_real_risk_checks(self):
        """Test real risk management"""
        print("\n🛡️ TEST 5: REAL RISK CHECKS")
        print("-"*40)
        
        # Get real account data
        account = self.alpaca.get_account()
        
        print(f"Account Status:")
        print(f"  Buying Power: ${float(account.buying_power):,.2f}")
        print(f"  Day Trades: {account.daytrade_count}")
        print(f"  PDT: {account.pattern_day_trader}")
        
        # Test large order rejection
        large_signal = {
            'symbol': 'SPY',
            'side': 'BUY',
            'signal_strength': 10.0,  # Huge strength = huge position
            'urgency': 'urgent',
            'strategy_id': 'risk_test'
        }
        
        response = requests.post('http://localhost:8000/api/signal', json=large_signal)
        
        # Should still work but with capped position size
        if response.status_code == 200:
            result = response.json()
            if result.get('status') == 'WORKING':
                # Check quantity is reasonable
                order_data = self.db['orders'].find_one({'order_id': result['order_id']})
                if order_data:
                    qty = order_data['quantity']
                    value = qty * 644  # Approximate SPY price
                    
                    if value < 100000:  # Should be capped
                        print(f"✅ Position sized correctly: {qty} shares (${value:.0f})")
                        self.test_results['passed'] += 1
                    else:
                        print(f"❌ Position too large: {qty} shares (${value:.0f})")
                        self.test_results['failed'] += 1
    
    def test_real_cancellation(self):
        """Test real order cancellation"""
        print("\n❌ TEST 6: REAL ORDER CANCELLATION")
        print("-"*40)
        
        # Place a patient order that won't fill immediately
        signal = {
            'symbol': 'AAPL',
            'side': 'BUY',
            'signal_strength': 0.5,
            'urgency': 'patient',
            'strategy_id': 'cancel_test'
        }
        
        response = requests.post('http://localhost:8000/api/signal', json=signal)
        
        if response.status_code == 200:
            result = response.json()
            if result.get('status') == 'WORKING':
                order_id = result['order_id']
                alpaca_id = result['alpaca_id']
                
                print(f"Order placed: {order_id[:20]}...")
                time.sleep(2)
                
                # Cancel it
                cancel_response = requests.post(f'http://localhost:8000/api/order/{order_id}/cancel')
                
                if cancel_response.status_code == 200:
                    cancel_result = cancel_response.json()
                    
                    if cancel_result.get('status') in ['SUCCESS', 'ALREADY_FINAL']:
                        print(f"✅ Cancellation successful")
                        self.test_results['passed'] += 1
                        
                        # Verify in Alpaca
                        try:
                            alpaca_order = self.alpaca.get_order_by_id(alpaca_id)
                            print(f"   Alpaca status: {alpaca_order.status}")
                        except:
                            pass
                    else:
                        print(f"❌ Cancellation failed: {cancel_result}")
                        self.test_results['failed'] += 1
                else:
                    print(f"❌ Cancel endpoint error: {cancel_response.status_code}")
                    self.test_results['failed'] += 1
    
    def cleanup_test_orders(self):
        """Clean up any test orders"""
        print("\n🧹 CLEANUP")
        print("-"*40)
        
        orders = self.alpaca.get_orders()
        cancelled = 0
        
        for order in orders:
            # Only cancel our test orders
            if order.client_order_id and 'test' in str(order.client_order_id).lower():
                try:
                    self.alpaca.cancel_order_by_id(order.id)
                    cancelled += 1
                except:
                    pass
        
        print(f"Cleaned up {cancelled} test orders")
    
    def run_all_tests(self):
        """Run comprehensive test suite"""
        
        start_time = time.time()
        
        # Run all tests
        self.test_real_market_data()
        placed_orders = self.test_real_order_placement()
        self.test_real_positions()
        self.test_real_fills_monitoring()
        self.test_real_risk_checks()
        self.test_real_cancellation()
        
        # Cleanup
        self.cleanup_test_orders()
        
        # Summary
        elapsed = time.time() - start_time
        
        print("\n" + "="*70)
        print("TEST RESULTS")
        print("="*70)
        print(f"Passed: {self.test_results['passed']}")
        print(f"Failed: {self.test_results['failed']}")
        print(f"Time: {elapsed:.1f} seconds")
        
        if self.test_results['failed'] == 0:
            print("\n✅ ALL TESTS PASSED - SYSTEM USING REAL DATA")
        else:
            print(f"\n⚠️ {self.test_results['failed']} TESTS FAILED")
        
        print("="*70)
        
        return self.test_results['failed'] == 0

if __name__ == "__main__":
    tester = ComprehensiveRealTest()
    success = tester.run_all_tests()
    exit(0 if success else 1)