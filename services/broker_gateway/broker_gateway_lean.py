#!/usr/bin/env python3
"""
LEAN BROKER GATEWAY
Uses lean IB client for reliable order execution
"""

import sys
import json
import redis
import time
import signal
from datetime import datetime, timezone
from typing import Dict, Optional
from pymongo import MongoClient
from dotenv import load_dotenv
import os

# Load environment variables
load_dotenv()

sys.path.append('/Users/toshan/PycharmProjects/Orion')

from services.broker_gateway.ib_client_lean import LeanIBClient


class LeanBrokerGateway:
    """
    Lean gateway using the simplified IB client
    """
    
    def __init__(self):
        # Redis connection
        redis_host = os.getenv('REDIS_HOST', 'localhost')
        redis_port = int(os.getenv('REDIS_PORT', '6379'))
        
        self.redis_client = redis.Redis(
            host=redis_host,
            port=redis_port,
            decode_responses=True
        )
        
        # MongoDB connection
        mongo_conn = os.getenv('MONGO_CONNECTION_STRING', 'mongodb://localhost:27017/')
        self.mongo_client = MongoClient(mongo_conn)
        self.db = self.mongo_client['orion']
        self.orders_collection = self.db['orders']
        self.trades_collection = self.db['trades']
        
        # IB client
        self.ib_client = None
        self.running = True
        
        # Order mapping
        self.internal_to_ib = {}  # internal_order_id -> ib_order_id
        self.ib_to_internal = {}  # ib_order_id -> internal_order_id
        
        print("🚀 Lean Broker Gateway starting...")
        
    def connect_ib(self) -> bool:
        """Connect to IB Gateway using lean client"""
        try:
            host = os.getenv('IB_BROKER_HOST', '192.168.0.15')
            port = int(os.getenv('IB_BROKER_PORT', '4002'))
            client_id = int(os.getenv('IBKR_CLIENT_ID', '99'))
            
            print(f"🔌 Connecting to IB Gateway at {host}:{port}...")
            
            self.ib_client = LeanIBClient(client_id=client_id)
            
            if self.ib_client.connect_lean(host=host, port=port):
                print("✅ Connected to IB Gateway")
                
                # Request initial positions
                self.ib_client.reqPositions()
                
                # Request account summary
                self.ib_client.reqAccountSummary(
                    1, "All", "NetLiquidation,TotalCashValue,BuyingPower"
                )
                
                return True
            else:
                print("❌ Failed to connect to IB Gateway")
                return False
                
        except Exception as e:
            print(f"❌ IB connection error: {e}")
            return False
    
    def handle_execution_order(self, order_data: Dict):
        """Handle execution order from SOR"""
        try:
            print(f"\n📥 Received execution order: {order_data.get('order_id')}")
            
            if not self.ib_client or not self.ib_client.is_connected():
                print("❌ IB not connected, rejecting order")
                self.publish_broker_event({
                    'event_type': 'ORDER_REJECTED',
                    'order_id': order_data.get('order_id'),
                    'reason': 'Broker not connected',
                    'timestamp': datetime.now(timezone.utc).isoformat()
                })
                return
            
            # Extract order details
            symbol = order_data.get('symbol')
            side = order_data.get('side', 'BUY')
            quantity = order_data.get('quantity', 1)
            order_type = order_data.get('order_type', 'MKT')
            price = order_data.get('price', 0)
            internal_order_id = order_data.get('order_id')
            
            # Create contract
            contract = self.ib_client.create_stock_contract(symbol)
            
            # Create order based on type
            if order_type == 'MKT':
                order = self.ib_client.create_market_order(side, quantity)
            elif order_type == 'LMT':
                order = self.ib_client.create_limit_order(side, quantity, price)
            elif order_type == 'ADAPTIVE':
                priority = order_data.get('algo_params', {}).get('priority', 'Patient')
                order = self.ib_client.create_adaptive_order(side, quantity, priority, price)
            else:
                # Default to market order
                order = self.ib_client.create_market_order(side, quantity)
            
            # Place order
            ib_order_id = self.ib_client.place_order(internal_order_id, contract, order)
            
            if ib_order_id:
                # Track order mapping
                self.internal_to_ib[internal_order_id] = ib_order_id
                self.ib_to_internal[ib_order_id] = internal_order_id
                
                # Save to MongoDB
                self.orders_collection.insert_one({
                    'order_id': internal_order_id,
                    'broker_order_id': ib_order_id,
                    'symbol': symbol,
                    'side': side,
                    'quantity': quantity,
                    'order_type': order_type,
                    'price': price,
                    'status': 'SUBMITTED',
                    'created_at': datetime.now(timezone.utc),
                    'trace_id': order_data.get('trace_id')
                })
                
                # Publish acknowledgment
                self.publish_broker_event({
                    'event_type': 'ORDER_ACKNOWLEDGED',
                    'order_id': internal_order_id,
                    'broker_order_id': ib_order_id,
                    'timestamp': datetime.now(timezone.utc).isoformat()
                })
                
                print(f"✅ Order placed: {internal_order_id} -> IB#{ib_order_id}")
                
                # Start monitoring order status
                self.monitor_order(internal_order_id, ib_order_id)
                
            else:
                print(f"❌ Failed to place order {internal_order_id}")
                self.publish_broker_event({
                    'event_type': 'ORDER_REJECTED',
                    'order_id': internal_order_id,
                    'reason': 'Failed to place with broker',
                    'timestamp': datetime.now(timezone.utc).isoformat()
                })
                
        except Exception as e:
            print(f"❌ Error handling execution order: {e}")
            self.publish_broker_event({
                'event_type': 'ORDER_ERROR',
                'order_id': order_data.get('order_id'),
                'error': str(e),
                'timestamp': datetime.now(timezone.utc).isoformat()
            })
    
    def monitor_order(self, internal_order_id: str, ib_order_id: int):
        """Monitor order status"""
        try:
            # Simple monitoring without blocking
            for i in range(30):  # Check for 30 seconds
                status_data = self.ib_client.get_order_status(ib_order_id)
                
                if status_data:
                    status = status_data.get('status')
                    filled = status_data.get('filled', 0)
                    avg_price = status_data.get('avg_fill_price', 0)
                    
                    # Update MongoDB
                    self.orders_collection.update_one(
                        {'order_id': internal_order_id},
                        {'$set': {
                            'status': status,
                            'filled_quantity': filled,
                            'avg_fill_price': avg_price,
                            'updated_at': datetime.now(timezone.utc)
                        }}
                    )
                    
                    # Publish status update
                    event = {
                        'event_type': 'ORDER_STATUS',
                        'order_id': internal_order_id,
                        'broker_order_id': ib_order_id,
                        'status': status,
                        'filled_quantity': filled,
                        'avg_fill_price': avg_price,
                        'timestamp': datetime.now(timezone.utc).isoformat()
                    }
                    
                    if status == 'Filled':
                        event['event_type'] = 'ORDER_FILLED'
                        self.publish_broker_event(event)
                        
                        # Save trade
                        self.trades_collection.insert_one({
                            'order_id': internal_order_id,
                            'broker_order_id': ib_order_id,
                            'symbol': self.ib_client.active_orders.get(ib_order_id, {}).get('symbol'),
                            'side': self.ib_client.active_orders.get(ib_order_id, {}).get('action'),
                            'quantity': filled,
                            'price': avg_price,
                            'status': 'FILLED',
                            'completed_at': datetime.now(timezone.utc)
                        })
                        
                        print(f"✅ Order filled: {internal_order_id} @ ${avg_price:.2f}")
                        break
                        
                    elif status == 'Cancelled':
                        event['event_type'] = 'ORDER_CANCELLED'
                        self.publish_broker_event(event)
                        print(f"🚫 Order cancelled: {internal_order_id}")
                        break
                        
                    elif filled > 0:
                        event['event_type'] = 'ORDER_PARTIAL_FILL'
                        self.publish_broker_event(event)
                        
                time.sleep(1)
                
        except Exception as e:
            print(f"❌ Error monitoring order: {e}")
    
    def publish_broker_event(self, event: Dict):
        """Publish event to broker_events channel"""
        try:
            self.redis_client.publish('orion:broker_events', json.dumps(event))
            print(f"📤 Published: {event['event_type']} for {event.get('order_id')}")
        except Exception as e:
            print(f"❌ Error publishing event: {e}")
    
    def update_positions(self):
        """Periodically update positions"""
        try:
            # Request fresh positions
            self.ib_client.reqPositions()
            time.sleep(1)
            
            # Get positions
            positions = self.ib_client.get_positions()
            
            if positions:
                # Publish position update
                self.publish_broker_event({
                    'event_type': 'POSITION_UPDATE',
                    'positions': positions,
                    'timestamp': datetime.now(timezone.utc).isoformat()
                })
                
        except Exception as e:
            print(f"❌ Error updating positions: {e}")
    
    def run(self):
        """Main run loop"""
        # Connect to IB
        if not self.connect_ib():
            print("❌ Failed to connect to IB, exiting")
            return
        
        # Subscribe to execution orders
        pubsub = self.redis_client.pubsub()
        pubsub.subscribe('orion:execution_orders')
        
        print("✅ Listening for execution orders...")
        print("="*60)
        
        # Track last position update
        last_position_update = time.time()
        
        try:
            while self.running:
                # Check for Redis messages (non-blocking)
                message = pubsub.get_message(timeout=1.0)
                
                if message and message['type'] == 'message':
                    try:
                        order_data = json.loads(message['data'])
                        self.handle_execution_order(order_data)
                    except json.JSONDecodeError as e:
                        print(f"❌ Invalid JSON: {e}")
                
                # Update positions every 30 seconds
                if time.time() - last_position_update > 30:
                    self.update_positions()
                    last_position_update = time.time()
                
                # Check IB connection
                if not self.ib_client.is_connected():
                    print("⚠️  IB connection lost, attempting reconnect...")
                    self.connect_ib()
                    
        except KeyboardInterrupt:
            print("\n🛑 Shutting down...")
        finally:
            if self.ib_client:
                self.ib_client.disconnect_lean()
            self.mongo_client.close()
            print("✅ Broker Gateway stopped")
    
    def stop(self):
        """Stop the gateway"""
        self.running = False


def main():
    """Main entry point"""
    gateway = LeanBrokerGateway()
    
    # Set up signal handler
    def signal_handler(signum, frame):
        print("\n🛑 Received shutdown signal")
        gateway.stop()
    
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    
    # Run
    gateway.run()


if __name__ == "__main__":
    main()