#!/usr/bin/env python3
"""
ORDER TIMEOUT MANAGER
Auto-cancels orders that exceed timeout limits
Essential for preventing hanging orders
"""

import sys
import time
import json
import threading
from datetime import datetime, timedelta
from typing import Dict, Optional
import redis
import pymongo

sys.path.append('/Users/toshan/PycharmProjects/Orion')
from shared.config import config


class OrderTimeoutManager:
    """Manages order timeouts and auto-cancellation"""
    
    def __init__(self):
        # Redis connection
        self.redis_client = redis.Redis(
            host=config.redis.host,
            port=config.redis.port,
            decode_responses=True
        )
        
        # MongoDB connection
        self.mongo_client = pymongo.MongoClient(config.mongo.connection_string)
        self.db = self.mongo_client[config.mongo.database]
        
        # Active orders with timeout tracking
        self.active_orders = {}  # order_id -> {start_time, timeout_seconds, strategy}
        
        # Monitoring thread
        self.running = False
        self.monitor_thread = None
        
        # Default timeouts by strategy (in seconds)
        self.strategy_timeouts = {
            'MARKETABLE_LIMIT': 60,      # 1 minute - should fill fast
            'ADAPTIVE_URGENT': 120,       # 2 minutes
            'ADAPTIVE_NORMAL': 300,       # 5 minutes
            'ADAPTIVE_PATIENT': 600,      # 10 minutes
            'VWAP': 900,                  # 15 minutes - slower execution
            'TWAP': 900,                  # 15 minutes
            'PEGGED_TO_MIDPOINT': 600,    # 10 minutes
            'PEGGED_TO_BENCHMARK': 600,   # 10 minutes
            'DEFAULT': 300                # 5 minutes default
        }
    
    def start(self):
        """Start timeout monitoring"""
        if self.running:
            return
        
        self.running = True
        self.monitor_thread = threading.Thread(target=self._monitor_loop, daemon=True)
        self.monitor_thread.start()
        
        # Subscribe to order events
        self.pubsub = self.redis_client.pubsub()
        self.pubsub.subscribe([
            'orion:execution_orders',  # New orders to track
            'orion:broker_events'       # Order status updates
        ])
        
        # Event handler thread
        self.event_thread = threading.Thread(target=self._handle_events, daemon=True)
        self.event_thread.start()
        
        print("✅ Order Timeout Manager started")
    
    def stop(self):
        """Stop monitoring"""
        self.running = False
        if self.monitor_thread:
            self.monitor_thread.join(timeout=5)
        if self.event_thread:
            self.event_thread.join(timeout=5)
    
    def _handle_events(self):
        """Handle Redis events for order tracking"""
        for message in self.pubsub.listen():
            if message['type'] != 'message':
                continue
            
            try:
                data = json.loads(message['data'])
                channel = message['channel']
                
                if channel == 'orion:execution_orders':
                    # New order to track
                    self._add_order(data.get('data', {}))
                
                elif channel == 'orion:broker_events':
                    # Order status update
                    self._update_order_status(data.get('data', {}))
                    
            except Exception as e:
                print(f"❌ Error handling event: {e}")
    
    def _add_order(self, order_data: Dict):
        """Add order to timeout tracking"""
        order_id = order_data.get('parent_order_id')
        if not order_id:
            return
        
        # Get strategy to determine timeout
        strategy = order_data.get('order_type_hint', 'DEFAULT')
        timeout_seconds = self.strategy_timeouts.get(
            strategy, 
            self.strategy_timeouts['DEFAULT']
        )
        
        # Add to tracking
        self.active_orders[order_id] = {
            'start_time': datetime.now(),
            'timeout_seconds': timeout_seconds,
            'strategy': strategy,
            'symbol': order_data.get('symbol'),
            'side': order_data.get('side'),
            'quantity': order_data.get('quantity'),
            'trace_id': order_data.get('trace_id')
        }
        
        print(f"⏱️ Tracking timeout for {order_id}: {timeout_seconds}s ({strategy})")
    
    def _update_order_status(self, event_data: Dict):
        """Update order status and remove if complete"""
        order_id = event_data.get('order_id')
        status = event_data.get('status')
        
        if not order_id or not status:
            return
        
        # Remove from tracking if order is done
        if status in ['FILLED', 'CANCELLED', 'REJECTED', 'EXPIRED']:
            if order_id in self.active_orders:
                del self.active_orders[order_id]
                print(f"✅ Order {order_id} completed ({status}), removed from timeout tracking")
    
    def _monitor_loop(self):
        """Main monitoring loop"""
        while self.running:
            try:
                current_time = datetime.now()
                orders_to_cancel = []
                
                # Check each active order
                for order_id, order_info in list(self.active_orders.items()):
                    elapsed = (current_time - order_info['start_time']).total_seconds()
                    
                    if elapsed > order_info['timeout_seconds']:
                        orders_to_cancel.append((order_id, order_info))
                
                # Cancel timed-out orders
                for order_id, order_info in orders_to_cancel:
                    self._cancel_order(order_id, order_info)
                
                time.sleep(10)  # Check every 10 seconds
                
            except Exception as e:
                print(f"❌ Monitor loop error: {e}")
                time.sleep(5)
    
    def _cancel_order(self, order_id: str, order_info: Dict):
        """Cancel a timed-out order"""
        print(f"\n⏰ TIMEOUT: Order {order_id} exceeded {order_info['timeout_seconds']}s limit")
        print(f"   Symbol: {order_info.get('symbol')}")
        print(f"   Strategy: {order_info.get('strategy')}")
        
        # Publish cancel request
        cancel_request = {
            'action': 'CANCEL',
            'order_id': order_id,
            'reason': 'TIMEOUT',
            'trace_id': order_info.get('trace_id'),
            'timeout_seconds': order_info['timeout_seconds'],
            'strategy': order_info.get('strategy')
        }
        
        # Publish to broker gateway
        self.redis_client.publish(
            'orion:cancel_requests',
            json.dumps({
                'timestamp': datetime.now().isoformat(),
                'data': cancel_request
            })
        )
        
        # Log to MongoDB
        self.db['timeout_cancellations'].insert_one({
            'order_id': order_id,
            'trace_id': order_info.get('trace_id'),
            'symbol': order_info.get('symbol'),
            'strategy': order_info.get('strategy'),
            'timeout_seconds': order_info['timeout_seconds'],
            'cancelled_at': datetime.now(),
            'reason': 'TIMEOUT'
        })
        
        # Remove from tracking
        del self.active_orders[order_id]
        print(f"   📤 Cancel request sent for {order_id}")
    
    def get_active_timeouts(self) -> Dict:
        """Get current active orders with timeout info"""
        result = {}
        current_time = datetime.now()
        
        for order_id, order_info in self.active_orders.items():
            elapsed = (current_time - order_info['start_time']).total_seconds()
            remaining = order_info['timeout_seconds'] - elapsed
            
            result[order_id] = {
                'symbol': order_info.get('symbol'),
                'strategy': order_info.get('strategy'),
                'elapsed_seconds': round(elapsed, 1),
                'remaining_seconds': round(max(0, remaining), 1),
                'timeout_seconds': order_info['timeout_seconds']
            }
        
        return result


if __name__ == "__main__":
    # Run standalone timeout manager
    manager = OrderTimeoutManager()
    
    try:
        manager.start()
        print("\n📊 Order Timeout Manager Running")
        print("=" * 60)
        
        while True:
            # Print status every 30 seconds
            time.sleep(30)
            
            active = manager.get_active_timeouts()
            if active:
                print(f"\n⏱️ Active Orders with Timeouts:")
                for order_id, info in active.items():
                    print(f"   {order_id}: {info['symbol']} - {info['remaining_seconds']}s remaining")
            else:
                print("\n✅ No active orders")
                
    except KeyboardInterrupt:
        print("\n🛑 Shutting down...")
        manager.stop()