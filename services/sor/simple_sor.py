#!/usr/bin/env python3
"""
SIMPLE SMART ORDER ROUTER
Routes risk-approved orders to broker gateway
NO MOCKS, REAL ROUTING ONLY
"""

import os
import sys
import json
import redis
from datetime import datetime
from dotenv import load_dotenv

load_dotenv()

class SimpleSOR:
    """Simple SOR that actually works"""
    
    def __init__(self):
        # Redis connection
        self.redis_client = redis.Redis(
            host='localhost',
            port=6379,
            decode_responses=True
        )
        
        print("✅ Simple SOR connected to Redis")
        
        self.orders_routed = 0
    
    def route_order(self, order_data):
        """Route order to broker gateway"""
        
        order_id = order_data.get('order_id', order_data.get('parent_order_id'))
        symbol = order_data.get('symbol')
        side = order_data.get('side')
        quantity = order_data.get('total_quantity', order_data.get('quantity'))
        
        print(f"\n{'='*60}")
        print(f"🟠 [SOR] RECEIVED FROM RISK: {order_id[:12]}...")
        print(f"   Symbol: {symbol}, Side: {side}, Qty: {quantity}")
        
        # Determine execution strategy
        algo_hint = order_data.get('algorithm_hint', 'IB_MARKETABLE_LIMIT')
        urgency = order_data.get('urgency', 'normal')
        
        # Map to venue
        if 'PEGGED' in algo_hint:
            venue = 'IB_PEGGED'
        elif 'ADAPTIVE' in algo_hint:
            venue = 'IB_ADAPTIVE'
        elif 'VWAP' in algo_hint:
            venue = 'IB_VWAP'
        elif 'TWAP' in algo_hint:
            venue = 'IB_TWAP'
        else:
            venue = 'IB_SMART'  # Default smart routing
        
        print(f"   Strategy: {venue}")
        
        # Create execution order
        execution_order = {
            'parent_order_id': order_id,
            'child_order_id': f"child-{self.orders_routed}",
            'trace_id': order_data.get('trace_id'),
            'symbol': symbol,
            'side': side,
            'quantity': quantity,
            'venue': venue,
            'urgency': urgency,
            'order_params': {
                'algo': algo_hint,
                'urgency': urgency
            },
            'metadata': order_data.get('metadata', {})
        }
        
        # Publish to broker gateway
        message = {
            'type': 'execution_order',
            'timestamp': datetime.utcnow().isoformat(),
            'data': execution_order
        }
        
        self.redis_client.publish('orion:execution_orders', json.dumps(message))
        print(f"   ➡️  FORWARDING TO BROKER via orion:execution_orders")
        print(f"   Strategy: {venue}, Urgency: {urgency}")
        print(f"{'='*60}\n")
        
        self.orders_routed += 1
        
        return True
    
    def run(self):
        """Main loop"""
        print("\n" + "="*60)
        print("🧭 SIMPLE SMART ORDER ROUTER")
        print("="*60)
        
        # Subscribe to risk-approved orders
        pubsub = self.redis_client.pubsub()
        pubsub.subscribe('orion:risk_checked_orders')
        print("📡 Subscribed to: orion:risk_checked_orders")
        
        # Process messages
        for message in pubsub.listen():
            if message['type'] == 'message':
                try:
                    # Parse message
                    data = json.loads(message['data'])
                    order_data = data.get('data', data)
                    
                    # Route order
                    self.route_order(order_data)
                    
                except Exception as e:
                    print(f"❌ Error routing order: {e}")
                    import traceback
                    traceback.print_exc()


def main():
    """Run the simple SOR"""
    
    try:
        sor = SimpleSOR()
        sor.run()
    except KeyboardInterrupt:
        print("\n⚠️ SOR shutting down...")
    except Exception as e:
        print(f"🚨 CRITICAL ERROR: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()