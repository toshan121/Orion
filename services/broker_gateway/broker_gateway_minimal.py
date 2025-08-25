#!/usr/bin/env python3
"""
MINIMAL BROKER GATEWAY
Uses minimal IB client for order execution only
Subscribes to Redis execution_orders, publishes broker_events
"""

import sys
import json
import redis
import time
import signal
from datetime import datetime, timezone
from typing import Dict, Optional

sys.path.append('/Users/toshan/PycharmProjects/Orion')

from services.broker_gateway.ib_client_minimal import MinimalIBClient


class MinimalBrokerGateway:
    """
    Minimal gateway between SOR and Interactive Brokers
    Focuses only on order execution and position tracking
    """
    
    def __init__(self):
        # Redis connection
        self.redis_client = redis.Redis(
            host='localhost',
            port=6379,
            decode_responses=True
        )
        
        # IB client
        self.ib_client = None
        self.running = True
        
        # Order mapping
        self.internal_to_ib = {}  # internal_order_id -> ib_order_id
        self.ib_to_internal = {}  # ib_order_id -> internal_order_id
        
        print("🚀 Minimal Broker Gateway starting...")
        
    def connect_ib(self) -> bool:
        """Connect to IB Gateway"""
        try:
            # Use environment variable or default
            import os
            host = os.getenv('IB_BROKER_HOST', '192.168.0.15')
            port = int(os.getenv('IB_BROKER_PORT', '4002'))
            client_id = int(os.getenv('IBKR_CLIENT_ID', '99'))
            
            print(f"🔌 Connecting to IB Gateway at {host}:{port}...")
            
            self.ib_client = MinimalIBClient(client_id=client_id)
            
            if self.ib_client.connect_simple(host=host, port=port):
                print("✅ Connected to IB Gateway")
                
                # Set up periodic position updates
                self.last_position_update = time.time()
                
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
            
            # Place order with IB
            ib_order_id = self.ib_client.place_order(
                symbol=symbol,
                action=side,
                quantity=quantity,
                order_type=order_type,
                limit_price=price if order_type == 'LMT' else 0
            )
            
            if ib_order_id:
                # Track order mapping
                self.internal_to_ib[internal_order_id] = ib_order_id
                self.ib_to_internal[ib_order_id] = internal_order_id
                
                # Publish acknowledgment
                self.publish_broker_event({
                    'event_type': 'ORDER_ACKNOWLEDGED',
                    'order_id': internal_order_id,
                    'broker_order_id': ib_order_id,
                    'timestamp': datetime.now(timezone.utc).isoformat()
                })
                
                print(f"✅ Order placed: {internal_order_id} -> IB#{ib_order_id}")
                
                # Monitor order status
                self.monitor_order_status(internal_order_id, ib_order_id)
                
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
            
    def monitor_order_status(self, internal_order_id: str, ib_order_id: int):
        """Monitor and report order status"""
        try:
            # Check order status periodically
            max_checks = 30  # Check for up to 30 seconds
            for i in range(max_checks):
                if ib_order_id in self.ib_client.order_statuses:
                    status_data = self.ib_client.order_statuses[ib_order_id]
                    status = status_data['status']
                    filled = status_data['filled']
                    remaining = status_data['remaining']
                    avg_price = status_data['avg_fill_price']
                    
                    # Publish status update
                    event = {
                        'event_type': 'ORDER_STATUS',
                        'order_id': internal_order_id,
                        'broker_order_id': ib_order_id,
                        'status': status,
                        'filled_quantity': filled,
                        'remaining_quantity': remaining,
                        'avg_fill_price': avg_price,
                        'timestamp': datetime.now(timezone.utc).isoformat()
                    }
                    
                    # Check for fills
                    if status == 'Filled':
                        event['event_type'] = 'ORDER_FILLED'
                        self.publish_broker_event(event)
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
                        print(f"📊 Partial fill: {internal_order_id} - {filled}/{filled+remaining}")
                        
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
        """Periodically update and publish positions"""
        try:
            # Request fresh positions every 30 seconds
            current_time = time.time()
            if current_time - self.last_position_update > 30:
                self.ib_client.reqPositions()
                self.last_position_update = current_time
                
                # Publish position update
                positions = self.ib_client.get_positions()
                if positions:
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
        
        # Main loop
        try:
            while self.running:
                # Check for Redis messages
                message = pubsub.get_message(timeout=1.0)
                
                if message and message['type'] == 'message':
                    try:
                        order_data = json.loads(message['data'])
                        self.handle_execution_order(order_data)
                    except json.JSONDecodeError as e:
                        print(f"❌ Invalid JSON: {e}")
                        
                # Update positions periodically
                self.update_positions()
                
                # Check IB connection
                if not self.ib_client.is_connected():
                    print("⚠️  IB connection lost, attempting reconnect...")
                    self.connect_ib()
                    
        except KeyboardInterrupt:
            print("\n🛑 Shutting down...")
        finally:
            if self.ib_client:
                self.ib_client.disconnect()
            print("✅ Broker Gateway stopped")
            
    def stop(self):
        """Stop the gateway"""
        self.running = False


def main():
    """Main entry point"""
    gateway = MinimalBrokerGateway()
    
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