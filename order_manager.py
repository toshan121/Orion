#!/usr/bin/env python3
"""
ORDER MANAGER
CRITICAL: Properly save and track ALL orders with LOUD failures
No silent failures - MUST save every order or FAIL LOUD
"""

import os
import sys
from datetime import datetime
from typing import Dict, Optional, Any
from pymongo import MongoClient
import traceback

sys.path.append('/Users/toshan/PycharmProjects/Orion')

class OrderManager:
    """
    CRITICAL ORDER TRACKING
    - Save EVERY order or FAIL LOUD
    - Track slippage, expected vs actual
    - Complete audit trail
    """
    
    def __init__(self):
        # MongoDB with auth - MUST WORK
        mongo_uri = os.environ.get('MONGO_CONNECTION_STRING', 'mongodb://admin:gapmining123@localhost:27017/')
        try:
            self.mongo_client = MongoClient(mongo_uri)
            self.db = self.mongo_client['orion']
            self.orders_collection = self.db['orders']
            
            # Test connection - MUST WORK
            self.db.command('ping')
            print("✅ OrderManager: MongoDB connected with auth")
            
            # Clean up any null order_id documents that might exist
            cleanup_result = self.orders_collection.delete_many({'order_id': None})
            if cleanup_result.deleted_count > 0:
                print(f"   Cleaned up {cleanup_result.deleted_count} orders with null order_id")
            
            # Create indexes for fast lookup
            try:
                self.orders_collection.create_index('order_id', unique=True)
                self.orders_collection.create_index('plan_id')
                self.orders_collection.create_index('symbol')
                self.orders_collection.create_index('timestamp')
            except Exception as idx_error:
                # Index might already exist, that's OK
                if "already exists" not in str(idx_error) and "duplicate key" not in str(idx_error):
                    raise
            
        except Exception as e:
            print(f"❌ CRITICAL: OrderManager MongoDB connection FAILED: {e}")
            raise Exception(f"CANNOT START WITHOUT DATABASE: {e}")
    
    def save_order(self, order_data: Dict) -> None:
        """
        SAVE ORDER TO MONGODB - MUST SUCCEED OR FAIL LOUD
        """
        
        # REQUIRED fields - FAIL LOUD if missing
        required = ['order_id', 'plan_id', 'symbol', 'side', 'quantity']
        for field in required:
            if field not in order_data:
                error_msg = f"❌ CRITICAL: Missing required field '{field}' in order data"
                print(error_msg)
                print(f"   Order data: {order_data}")
                raise ValueError(error_msg)
        
        # Add comprehensive tracking data
        order_doc = {
            'order_id': order_data['order_id'],
            'plan_id': order_data['plan_id'],
            'symbol': order_data['symbol'],
            'side': order_data['side'],
            'quantity': order_data['quantity'],
            
            # Prices - track everything
            'limit_price': order_data.get('limit_price', 0),
            'expected_price': order_data.get('expected_price', 0),
            'market_bid': order_data.get('market_bid', 0),
            'market_ask': order_data.get('market_ask', 0),
            'market_spread': order_data.get('market_spread', 0),
            
            # Status
            'status': 'PLACED',
            'filled_quantity': 0,
            'avg_fill_price': 0,
            'slippage': 0,
            
            # Timing
            'placed_at': datetime.now(),
            'filled_at': None,
            'fill_time_seconds': None,
            
            # Metadata
            'order_type': order_data.get('order_type', 'UNKNOWN'),
            'strategy': order_data.get('strategy', 'UNKNOWN'),
            'broker': 'TWS',
            
            # Tracking
            'events': [],
            'errors': []
        }
        
        try:
            # Insert or update - MUST SUCCEED
            result = self.orders_collection.replace_one(
                {'order_id': order_data['order_id']},
                order_doc,
                upsert=True
            )
            
            if result.acknowledged:
                print(f"   ✅ Order {order_data['order_id']} SAVED to MongoDB")
            else:
                raise Exception("MongoDB did not acknowledge order save")
                
        except Exception as e:
            error_msg = f"❌ CRITICAL: Failed to save order {order_data.get('order_id', 'UNKNOWN')}: {e}"
            print(error_msg)
            print(f"   Full error: {traceback.format_exc()}")
            raise Exception(error_msg)
    
    def update_order_fill(self, order_id: str, fill_data: Dict) -> None:
        """
        UPDATE ORDER WITH FILL DATA - CALCULATE SLIPPAGE
        """
        
        try:
            # Get existing order - MUST EXIST
            order = self.orders_collection.find_one({'order_id': order_id})
            if not order:
                error_msg = f"❌ CRITICAL: Order {order_id} NOT FOUND for fill update"
                print(error_msg)
                raise ValueError(error_msg)
            
            # Calculate slippage
            fill_price = fill_data.get('fill_price', 0)
            expected_price = order.get('expected_price', 0)
            limit_price = order.get('limit_price', 0)
            
            slippage_from_expected = 0
            slippage_from_limit = 0
            
            if expected_price > 0:
                if order['side'] == 'BUY':
                    slippage_from_expected = fill_price - expected_price  # Positive = paid more
                else:
                    slippage_from_expected = expected_price - fill_price  # Positive = sold for less
            
            if limit_price > 0:
                if order['side'] == 'BUY':
                    slippage_from_limit = fill_price - limit_price
                else:
                    slippage_from_limit = limit_price - fill_price
            
            # Calculate fill time
            fill_time_seconds = None
            if order.get('placed_at'):
                fill_time_seconds = (datetime.now() - order['placed_at']).total_seconds()
            
            # Update order
            update_data = {
                '$set': {
                    'status': 'FILLED',
                    'filled_quantity': fill_data.get('quantity', 0),
                    'avg_fill_price': fill_price,
                    'slippage_from_expected': slippage_from_expected,
                    'slippage_from_limit': slippage_from_limit,
                    'filled_at': datetime.now(),
                    'fill_time_seconds': fill_time_seconds
                },
                '$push': {
                    'events': {
                        'type': 'FILL',
                        'timestamp': datetime.now(),
                        'data': fill_data
                    }
                }
            }
            
            result = self.orders_collection.update_one(
                {'order_id': order_id},
                update_data
            )
            
            if result.modified_count > 0:
                print(f"   ✅ Order {order_id} UPDATED with fill @ ${fill_price:.2f}")
                if slippage_from_expected != 0:
                    print(f"      Slippage from expected: ${slippage_from_expected:.2f}")
                if fill_time_seconds:
                    print(f"      Fill time: {fill_time_seconds:.1f}s")
            else:
                raise Exception(f"Failed to update order {order_id} with fill")
                
        except Exception as e:
            error_msg = f"❌ CRITICAL: Failed to update order fill {order_id}: {e}"
            print(error_msg)
            raise Exception(error_msg)
    
    def get_order(self, order_id: str) -> Optional[Dict]:
        """Get order by ID - LOUD if not found"""
        try:
            order = self.orders_collection.find_one({'order_id': order_id})
            if not order:
                print(f"   ⚠️ Order {order_id} not found in MongoDB")
            return order
        except Exception as e:
            print(f"❌ Error getting order {order_id}: {e}")
            raise
    
    def get_plan_orders(self, plan_id: str) -> list:
        """Get all orders for a plan"""
        try:
            orders = list(self.orders_collection.find({'plan_id': plan_id}))
            print(f"   Found {len(orders)} orders for plan {plan_id[:8]}...")
            return orders
        except Exception as e:
            print(f"❌ Error getting orders for plan {plan_id}: {e}")
            raise
    
    def calculate_plan_slippage(self, plan_id: str) -> Dict:
        """Calculate total slippage for a plan"""
        orders = self.get_plan_orders(plan_id)
        
        total_slippage = 0
        total_filled = 0
        
        for order in orders:
            if order.get('status') == 'FILLED':
                slippage = order.get('slippage_from_expected', 0)
                quantity = order.get('filled_quantity', 0)
                total_slippage += slippage * quantity
                total_filled += quantity
        
        avg_slippage = total_slippage / total_filled if total_filled > 0 else 0
        
        return {
            'total_slippage': total_slippage,
            'avg_slippage_per_share': avg_slippage,
            'total_shares': total_filled,
            'order_count': len(orders)
        }


def test_order_manager():
    """Test the order manager"""
    
    print("\n" + "="*60)
    print("🧪 TESTING ORDER MANAGER")
    print("="*60)
    
    manager = OrderManager()
    
    # Test saving an order
    test_order = {
        'order_id': 'TEST_001',
        'plan_id': 'PLAN_001',
        'symbol': 'SPY',
        'side': 'BUY',
        'quantity': 100,
        'limit_price': 632.50,
        'expected_price': 632.48,
        'market_bid': 632.47,
        'market_ask': 632.49,
        'market_spread': 0.02,
        'order_type': 'LIMIT',
        'strategy': 'MARKETABLE_LIMIT'
    }
    
    print("\n1️⃣ Testing order save...")
    manager.save_order(test_order)
    
    # Test updating with fill
    print("\n2️⃣ Testing fill update...")
    fill_data = {
        'fill_price': 632.51,
        'quantity': 100,
        'exchange': 'NASDAQ'
    }
    manager.update_order_fill('TEST_001', fill_data)
    
    # Test retrieval
    print("\n3️⃣ Testing order retrieval...")
    order = manager.get_order('TEST_001')
    if order:
        print(f"   Retrieved order: {order['order_id']}")
        print(f"   Status: {order['status']}")
        print(f"   Slippage: ${order.get('slippage_from_expected', 0):.2f}")
    
    # Test plan slippage
    print("\n4️⃣ Testing plan slippage calculation...")
    slippage = manager.calculate_plan_slippage('PLAN_001')
    print(f"   Plan slippage: {slippage}")
    
    print("\n✅ OrderManager tests complete")


if __name__ == "__main__":
    test_order_manager()