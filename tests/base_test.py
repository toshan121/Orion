#!/usr/bin/env python3
"""
Base Test Class
Provides common functionality for all test modules
"""

import os
import sys
import time
import redis
import pymongo
import requests
from datetime import datetime, timezone
from alpaca.trading.client import TradingClient
from dotenv import load_dotenv
from typing import Dict, List, Optional, Tuple

# Add parent directory to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

load_dotenv()


class BaseTest:
    """Base class for all test modules"""
    
    def __init__(self, test_name: str):
        self.test_name = test_name
        self.start_time = time.time()
        
        # Initialize connections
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
        
        self.control_redis = redis.Redis(
            host='localhost',
            port=6380,
            decode_responses=True
        )
        
        # Test tracking
        self.test_results = {
            'passed': 0,
            'failed': 0,
            'warnings': 0,
            'details': [],
            'test_name': test_name
        }
        
        self.placed_orders = []
        self.server_url = "http://localhost:8000"
    
    def verify(self, condition: bool, test_description: str, details: str = "") -> bool:
        """Verify a test condition and track result"""
        if condition:
            print(f"  ✅ {test_description}")
            self.test_results['passed'] += 1
            self.test_results['details'].append({
                'status': 'PASS',
                'test': test_description,
                'details': details
            })
        else:
            print(f"  ❌ {test_description} - {details}")
            self.test_results['failed'] += 1
            self.test_results['details'].append({
                'status': 'FAIL',
                'test': test_description,
                'details': details
            })
        return condition
    
    def warning(self, condition: bool, test_description: str, details: str = "") -> bool:
        """Log a warning for non-critical issues"""
        if not condition:
            print(f"  ⚠️  {test_description} - {details}")
            self.test_results['warnings'] += 1
            self.test_results['details'].append({
                'status': 'WARN',
                'test': test_description,
                'details': details
            })
        return condition
    
    def get_market_data(self, symbol: str) -> Optional[Dict]:
        """Get market data from Redis"""
        stream_key = f'alpaca_quotes_{symbol}'
        messages = self.market_redis.xrevrange(stream_key, count=1)
        
        if messages:
            msg_id, data = messages[0]
            return {
                'bid': float(data.get('bid_price', 0)),
                'ask': float(data.get('ask_price', 0)),
                'bid_size': int(data.get('bid_size', 0)),
                'ask_size': int(data.get('ask_size', 0)),
                'timestamp': data.get('timestamp_exchange', '')
            }
        return None
    
    def place_test_order(self, symbol: str, side: str, urgency: str, 
                        strategy_id: str = "test") -> Optional[Dict]:
        """Place a test order through the API"""
        signal = {
            'symbol': symbol,
            'side': side,
            'signal_strength': 0.7,
            'urgency': urgency,
            'strategy_id': strategy_id,
            'reason': f'Test order from {self.test_name}'
        }
        
        try:
            response = requests.post(f'{self.server_url}/api/signal', json=signal)
            if response.status_code == 200:
                result = response.json()
                if result.get('status') == 'WORKING':
                    self.placed_orders.append((
                        result.get('order_id'),
                        result.get('alpaca_id')
                    ))
                return result
            return None
        except Exception as e:
            print(f"    Error placing order: {e}")
            return None
    
    def cleanup_orders(self):
        """Cancel all test orders"""
        cancelled = 0
        for order_id, alpaca_id in self.placed_orders:
            try:
                self.alpaca.cancel_order_by_id(alpaca_id)
                cancelled += 1
            except:
                pass  # Already filled or cancelled
        
        if cancelled > 0:
            print(f"\n  🧹 Cleaned up {cancelled} test orders")
        
        return cancelled
    
    def print_summary(self):
        """Print test summary"""
        elapsed = time.time() - self.start_time
        total = self.test_results['passed'] + self.test_results['failed']
        
        print("\n" + "="*60)
        print(f"{self.test_name} - SUMMARY")
        print("="*60)
        print(f"Total Tests: {total}")
        print(f"Passed: {self.test_results['passed']} ✅")
        print(f"Failed: {self.test_results['failed']} ❌")
        print(f"Warnings: {self.test_results['warnings']} ⚠️")
        
        if total > 0:
            pass_rate = self.test_results['passed'] / total * 100
            print(f"Pass Rate: {pass_rate:.1f}%")
        
        print(f"Time: {elapsed:.1f} seconds")
        
        if self.test_results['failed'] == 0:
            print(f"\n✅ {self.test_name} PASSED")
        else:
            print(f"\n❌ {self.test_name} FAILED")
    
    def run(self):
        """Override this method in subclasses"""
        raise NotImplementedError("Subclasses must implement run()")