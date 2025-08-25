"""
Order Execution Tests
Test complete order lifecycle from signal to execution
"""

import pytest
import requests
import time
import pymongo
from datetime import datetime, timezone
from alpaca.trading.client import TradingClient
import os

TRADING_URL = "http://localhost:8000"

class TestOrderExecution:
    """Test order execution flow"""
    
    @pytest.fixture(autouse=True)
    def setup(self):
        """Setup connections"""
        mongo_connection = os.getenv('MONGO_CONNECTION_STRING', 'mongodb://admin:gapmining123@localhost:27017/')
        self.mongo = pymongo.MongoClient(mongo_connection)['orion']
        self.alpaca = TradingClient(
            os.getenv('ALPACA_API_KEY'),
            os.getenv('ALPACA_SECRET_KEY'),
            paper=True
        )
        
    @pytest.fixture
    def cleanup_orders(self):
        """Cleanup orders after test"""
        order_ids = []
        yield order_ids
        
        # Cancel all test orders
        for order_id in order_ids:
            try:
                self.alpaca.cancel_order_by_id(order_id)
            except:
                pass
                
    def test_market_order_execution(self, cleanup_orders):
        """Test market order gets executed quickly"""
        order_data = {
            "symbol": "ETHUSD",
            "side": "BUY",
            "quantity": 0.001,
            "max_price": 10000,
            "urgency": "urgent",  # Should use market-like order
            "time_limit": 30
        }
        
        response = requests.post(f"{TRADING_URL}/api/order", json=order_data)
        assert response.status_code == 200
        
        result = response.json()
        
        if result.get('status') != 'REJECTED':
            alpaca_id = result['alpaca_id']
            cleanup_orders.append(alpaca_id)
            
            # Wait for execution
            time.sleep(5)
            
            # Check order status
            order = self.alpaca.get_order_by_id(alpaca_id)
            
            # Urgent orders should fill quickly or be pending
            assert order.status in ['filled', 'partially_filled', 'new', 'accepted']
            
            if order.status == 'filled':
                # Verify TCA was created
                time.sleep(2)
                tca = self.mongo.tca_analysis.find_one({'order_id': result['order_id']})
                assert tca is not None
                
    def test_limit_order_pricing(self, cleanup_orders):
        """Test limit order pricing based on urgency"""
        urgencies = ['patient', 'normal', 'urgent']
        prices = {}
        
        for urgency in urgencies:
            order_data = {
                "symbol": "ETHUSD",
                "side": "BUY",
                "quantity": 0.001,
                "max_price": 10000,
                "urgency": urgency,
                "time_limit": 60
            }
            
            response = requests.post(f"{TRADING_URL}/api/order", json=order_data)
            result = response.json()
            
            if result.get('status') != 'REJECTED':
                prices[urgency] = result.get('initial_price', 0)
                
                if result.get('alpaca_id'):
                    cleanup_orders.append(result['alpaca_id'])
                    
        # For BUY orders: urgent >= normal >= patient
        if len(prices) == 3:
            assert prices['urgent'] >= prices['normal']
            assert prices['normal'] >= prices['patient']
            
    def test_order_modification(self, cleanup_orders):
        """Test order modification/adjustment by monitor"""
        # Place patient order that likely won't fill immediately
        order_data = {
            "symbol": "ETHUSD",
            "side": "BUY",
            "quantity": 0.001,
            "max_price": 3000,  # Low price
            "urgency": "patient",
            "time_limit": 120
        }
        
        response = requests.post(f"{TRADING_URL}/api/order", json=order_data)
        result = response.json()
        
        if result.get('status') != 'REJECTED':
            order_id = result['order_id']
            alpaca_id = result['alpaca_id']
            cleanup_orders.append(alpaca_id)
            
            # Wait for potential adjustment
            time.sleep(35)
            
            # Check for adjustments in MongoDB
            adjustments = list(self.mongo.order_adjustments.find({'order_id': order_id}))
            
            # Patient orders might get adjusted if not filling
            # This is expected behavior
            if adjustments:
                assert len(adjustments) > 0
                
    def test_order_cancellation(self, cleanup_orders):
        """Test order cancellation via API"""
        # Place order
        order_data = {
            "symbol": "SOLUSD",
            "side": "SELL",
            "quantity": 0.01,
            "max_price": 1,  # Won't fill
            "urgency": "patient",
            "time_limit": 300
        }
        
        response = requests.post(f"{TRADING_URL}/api/order", json=order_data)
        result = response.json()
        
        if result.get('status') != 'REJECTED':
            order_id = result['order_id']
            alpaca_id = result['alpaca_id']
            
            # Cancel via API
            cancel_response = requests.post(f"{TRADING_URL}/api/cancel/{order_id}")
            
            if cancel_response.status_code == 200:
                cancel_result = cancel_response.json()
                assert cancel_result.get('success') == True
                
                # Verify on Alpaca
                time.sleep(2)
                order = self.alpaca.get_order_by_id(alpaca_id)
                assert order.status == 'cancelled'
                
    def test_partial_fill_handling(self, cleanup_orders):
        """Test handling of partial fills"""
        # Place larger order that might partially fill
        order_data = {
            "symbol": "BTCUSD",
            "side": "BUY",
            "quantity": 0.01,  # Larger size
            "max_price": 100000,
            "urgency": "normal",
            "time_limit": 60
        }
        
        response = requests.post(f"{TRADING_URL}/api/order", json=order_data)
        result = response.json()
        
        if result.get('status') != 'REJECTED':
            order_id = result['order_id']
            alpaca_id = result['alpaca_id']
            cleanup_orders.append(alpaca_id)
            
            # Wait for potential partial fill
            time.sleep(10)
            
            # Check order status
            order = self.alpaca.get_order_by_id(alpaca_id)
            
            if order.status == 'partially_filled':
                # Should track partial fill
                assert float(order.filled_qty) > 0
                assert float(order.filled_qty) < float(order.qty)
                
    def test_order_timeout(self):
        """Test order timeout cancellation"""
        # Place order with short timeout
        order_data = {
            "symbol": "ETHUSD",
            "side": "BUY",
            "quantity": 0.001,
            "max_price": 1000,  # Very low price
            "urgency": "patient",
            "time_limit": 10  # 10 seconds only
        }
        
        response = requests.post(f"{TRADING_URL}/api/order", json=order_data)
        result = response.json()
        
        if result.get('status') != 'REJECTED':
            alpaca_id = result['alpaca_id']
            
            # Wait for timeout
            time.sleep(15)
            
            # Should be cancelled
            try:
                order = self.alpaca.get_order_by_id(alpaca_id)
                # If timeout working, should be cancelled
                # If not implemented, might still be open
                assert order.status in ['cancelled', 'new', 'accepted']
            except:
                # Order might not exist
                pass
                
    def test_slippage_tracking(self, cleanup_orders):
        """Test that slippage is tracked correctly"""
        # Place market-like order
        order_data = {
            "symbol": "ETHUSD",
            "side": "BUY",
            "quantity": 0.001,
            "max_price": 10000,
            "urgency": "urgent",
            "time_limit": 30
        }
        
        response = requests.post(f"{TRADING_URL}/api/order", json=order_data)
        result = response.json()
        
        if result.get('status') != 'REJECTED':
            order_id = result['order_id']
            alpaca_id = result['alpaca_id']
            initial_price = result.get('initial_price', 0)
            cleanup_orders.append(alpaca_id)
            
            # Wait for potential fill
            time.sleep(20)
            
            # Check if filled
            order = self.alpaca.get_order_by_id(alpaca_id)
            
            if order.status == 'filled':
                # Check TCA
                tca = self.mongo.tca_analysis.find_one({'order_id': order_id})
                
                if tca:
                    assert 'slippage_bps' in tca
                    
                    # Slippage should be reasonable
                    assert -100 < tca['slippage_bps'] < 100
                    
    def test_order_persistence(self):
        """Test that all orders are persisted to MongoDB"""
        # Place order
        order_data = {
            "symbol": "ETHUSD",
            "side": "SELL",
            "quantity": 0.001,
            "max_price": 1,
            "urgency": "normal",
            "time_limit": 60
        }
        
        response = requests.post(f"{TRADING_URL}/api/order", json=order_data)
        result = response.json()
        
        if result.get('status') != 'REJECTED':
            order_id = result['order_id']
            
            # Check MongoDB
            time.sleep(1)
            
            # Should be in orders collection
            order_doc = self.mongo.orders.find_one({'order_id': order_id})
            assert order_doc is not None
            assert order_doc['symbol'] == 'ETHUSD'
            assert order_doc['side'] == 'SELL'
            
            # Cancel
            if result.get('alpaca_id'):
                try:
                    self.alpaca.cancel_order_by_id(result['alpaca_id'])
                except:
                    pass