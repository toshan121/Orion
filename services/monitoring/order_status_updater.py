#!/usr/bin/env python3
"""
ORDER STATUS UPDATER SERVICE
CRITICAL: Updates MongoDB order status based on broker events
WITHOUT THIS, LIFECYCLE TRACKING FAILS!
"""

import sys
import json
import threading
from datetime import datetime
from typing import Dict

sys.path.append('/Users/toshan/PycharmProjects/Orion')

import redis
import pymongo
from shared.config import config


class OrderStatusUpdater:
    """
    Subscribes to broker_events and updates order status in MongoDB
    ESSENTIAL for lifecycle tracking to work!
    """
    
    def __init__(self):
        # MongoDB connection
        self.mongo_client = pymongo.MongoClient(
            config.mongo.connection_string,
            authSource='admin'
        )
        self.db = self.mongo_client[config.mongo.database]
        
        # Redis connection
        self.redis_client = redis.Redis(
            host=config.redis.host,
            port=config.redis.port,
            decode_responses=True
        )
        
        # Test connections
        self.mongo_client.admin.command('ping')
        self.redis_client.ping()
        
        print("✅ Order Status Updater initialized")
        print("   MongoDB: Connected")
        print("   Redis: Connected")
        
        # Statistics
        self.updates_processed = 0
        self.errors = 0
    
    def start(self):
        """Start listening for broker events"""
        
        # Subscribe to broker events
        pubsub = self.redis_client.pubsub()
        pubsub.subscribe('orion:broker_events')
        
        print("📡 Listening for broker events...")
        print("="*60)
        
        for message in pubsub.listen():
            if message['type'] != 'message':
                continue
            
            try:
                self.process_broker_event(message['data'])
            except Exception as e:
                self.errors += 1
                print(f"❌ ERROR processing event: {e}")
                print(f"   Raw message: {message['data'][:200]}")
    
    def process_broker_event(self, message: str):
        """Process a broker event and update order status"""
        
        try:
            data = json.loads(message)
            event = data.get('data', {})
            
            order_id = event.get('order_id')
            if not order_id:
                return
            
            trace_id = event.get('trace_id')
            action = event.get('action')
            status = event.get('status')
            
            print(f"\n📨 Broker Event: {order_id}")
            print(f"   Action: {action}")
            print(f"   Status: {status}")
            print(f"   Trace ID: {trace_id}")
            
            # Store broker event
            event_doc = {
                'order_id': order_id,
                'trace_id': trace_id,
                'action': action,
                'status': status,
                'timestamp': datetime.utcnow(),
                'raw_event': event
            }
            self.db['broker_events'].insert_one(event_doc)
            
            # Update order status
            if status:
                update_doc = {
                    'status': status,
                    'last_updated': datetime.utcnow()
                }
                
                # Add fill information if available
                if 'filled_quantity' in event:
                    update_doc['filled_quantity'] = event['filled_quantity']
                if 'avg_price' in event:
                    update_doc['avg_fill_price'] = event['avg_price']
                
                # Update by order_id
                result = self.db['orders'].update_one(
                    {'_id': order_id},
                    {'$set': update_doc}
                )
                
                if result.modified_count > 0:
                    print(f"   ✅ Updated order status to: {status}")
                else:
                    print(f"   ⚠️ Order not found: {order_id}")
                
                # Also update trade_lifecycles if exists
                self.db['trade_lifecycles'].update_one(
                    {'order_id': order_id},
                    {'$set': {
                        'final_status': status,
                        'updated_at': datetime.utcnow()
                    }},
                    upsert=True
                )
            
            # Handle CANCEL events
            if action == 'CANCEL':
                success = event.get('success', False)
                reason = event.get('reason', 'UNKNOWN')
                
                if success:
                    self.db['orders'].update_one(
                        {'_id': order_id},
                        {'$set': {
                            'status': 'CANCELLED',
                            'cancel_reason': reason,
                            'cancelled_at': datetime.utcnow()
                        }}
                    )
                    print(f"   ✅ Order cancelled: {reason}")
            
            self.updates_processed += 1
            
            # Print statistics every 10 updates
            if self.updates_processed % 10 == 0:
                print(f"\n📊 Statistics:")
                print(f"   Updates processed: {self.updates_processed}")
                print(f"   Errors: {self.errors}")
                print(f"   Success rate: {(1 - self.errors/max(1, self.updates_processed))*100:.1f}%")
                
        except json.JSONDecodeError as e:
            print(f"❌ Invalid JSON: {e}")
            print(f"   Message: {message[:200]}")
        except Exception as e:
            print(f"❌ Unexpected error: {e}")
            import traceback
            traceback.print_exc()


def main():
    """Run the status updater service"""
    
    print("="*60)
    print("ORDER STATUS UPDATER SERVICE")
    print("CRITICAL FOR LIFECYCLE TRACKING!")
    print("="*60)
    
    updater = OrderStatusUpdater()
    
    try:
        updater.start()
    except KeyboardInterrupt:
        print("\n🛑 Shutting down...")
        print(f"Final stats: {updater.updates_processed} updates, {updater.errors} errors")
    except Exception as e:
        print(f"💀 FATAL ERROR: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()