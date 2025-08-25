#!/usr/bin/env python3
"""
SMART ORDER ROUTER (SOR) WITH REDIS
Subscribes to risk_checked orders, routes them to appropriate execution venue
"""

import sys
import json
import redis
import threading
from datetime import datetime
from typing import Dict, Optional
from enum import Enum

sys.path.append('/Users/toshan/PycharmProjects/Orion')

# from services.sor.execution_strategies import MarketSession, SessionAwareRouter
# Using inline routing for now


class ExecutionVenue(Enum):
    """Available execution venues"""
    IB_SMART = "IB_SMART"          # Smart routing
    IB_PREMARKET = "IB_PREMARKET"  # Extended hours
    IB_ADAPTIVE = "IB_ADAPTIVE"    # Adaptive algo
    IB_PEGGED = "IB_PEGGED"        # Pegged orders


class SmartOrderRouter:
    """
    Routes orders to appropriate execution venues based on:
    - Market session
    - Order characteristics
    - Liquidity conditions
    """
    
    def __init__(self):
        # Redis connection
        self.redis_client = redis.Redis(
            host='localhost',
            port=6379,
            decode_responses=True
        )
        
        # Test connection
        self.redis_client.ping()
        print("✅ SOR connected to Redis")
        
        # Session router
        # self.session_router = SessionAwareRouter()  # Disabled for now
        
        # Subscriber
        self.subscriber = self.redis_client.pubsub()
        self.running = True
        
        # Statistics
        self.orders_routed = 0
        self.routing_stats = {
            'IB_SMART': 0,
            'IB_PREMARKET': 0,
            'IB_ADAPTIVE': 0,
            'IB_PEGGED': 0
        }
    
    def start(self):
        """Start listening for risk-checked orders"""
        print("🧭 Smart Order Router starting...")
        
        # Subscribe to risk_checked channel
        self.subscriber.subscribe('orion:risk_checked_orders')
        print("📡 Subscribed to: orion:risk_checked")
        
        # Process messages
        for message in self.subscriber.listen():
            if not self.running:
                break
                
            if message['type'] == 'message':
                try:
                    self.process_risk_checked_order(message['data'])
                except Exception as e:
                    print(f"❌ Error routing order: {e}")
    
    def process_risk_checked_order(self, message: str):
        """Process a risk-checked order from Risk Manager"""
        
        # Parse message
        data = json.loads(message)
        order = data.get('data', {})
        
        # Check if approved
        if order.get('risk_check_status') != 'APPROVED':
            print(f"⚠️ Skipping rejected order: {order.get('parent_order_id')}")
            return
        
        print(f"\n📨 Routing order: {order.get('parent_order_id')}")
        print(f"   Symbol: {order.get('symbol')}")
        print(f"   Side: {order.get('side')}")
        print(f"   Quantity: {order.get('total_quantity')}")
        
        self.orders_routed += 1
        
        # Determine routing strategy
        routing_decision = self.determine_routing(order)
        
        print(f"   🎯 Venue: {routing_decision['venue']}")
        print(f"   📋 Strategy: {routing_decision['strategy']}")
        
        # Create execution order
        execution_order = self.create_execution_order(order, routing_decision)
        
        # Publish to execution channel
        self.publish_execution_order(execution_order)
        
        # Update statistics
        self.routing_stats[routing_decision['venue']] += 1
    
    def determine_routing(self, order: Dict) -> Dict:
        """Determine best execution venue and strategy"""
        
        # Get current market session
        session = self.session_router.get_current_session()
        
        # Default routing decision
        routing = {
            'venue': ExecutionVenue.IB_SMART.value,
            'strategy': 'LIMIT',
            'urgency': 'NORMAL'
        }
        
        # Check for explicit order_type_hint FIRST
        order_type_hint = order.get('order_type_hint', '')
        
        if order_type_hint == 'PEGGED_TO_MIDPOINT':
            # Always use midpoint pegging
            routing['venue'] = ExecutionVenue.IB_PEGGED.value
            routing['strategy'] = 'MIDPOINT'
            routing['urgency'] = 'PASSIVE'
            return routing
            
        elif order_type_hint == 'PEGGED_TO_BENCHMARK':
            # Peg to primary exchange
            routing['venue'] = ExecutionVenue.IB_PEGGED.value
            routing['strategy'] = 'PRIMARY'
            routing['urgency'] = 'PASSIVE'
            return routing
            
        elif order_type_hint == 'IB_PEGGED':
            # Smart executor with pegging
            routing['venue'] = ExecutionVenue.IB_PEGGED.value
            routing['strategy'] = 'SMART_PEG'
            routing['urgency'] = order.get('urgency', 'NORMAL')
            return routing
        
        # Session-based routing
        if session == MarketSession.CLOSED:
            # Can't trade when closed
            routing['venue'] = ExecutionVenue.IB_PREMARKET.value
            routing['strategy'] = 'QUEUE_FOR_OPEN'
            
        elif session in [MarketSession.PREMARKET, MarketSession.AFTERHOURS]:
            # Extended hours - use appropriate strategy
            quantity = order.get('total_quantity', 0)
            
            if quantity > 100:
                # Large order - use splitting
                routing['venue'] = ExecutionVenue.IB_PREMARKET.value
                routing['strategy'] = 'SPLIT'
                routing['num_splits'] = min(5, quantity // 20)
            else:
                # Small order - use pegged
                routing['venue'] = ExecutionVenue.IB_PEGGED.value
                routing['strategy'] = 'MIDPOINT'
                
        else:
            # Regular hours - more options
            signal_strength = order.get('signal_strength', 0.5)
            
            if signal_strength > 0.8:
                # High conviction - aggressive
                routing['venue'] = ExecutionVenue.IB_ADAPTIVE.value
                routing['strategy'] = 'ADAPTIVE_URGENT'
                routing['urgency'] = 'AGGRESSIVE'
                
            elif signal_strength > 0.6:
                # Medium conviction - balanced
                routing['venue'] = ExecutionVenue.IB_SMART.value
                routing['strategy'] = 'SMART_ROUTE'
                routing['urgency'] = 'NORMAL'
                
            else:
                # Low conviction - patient
                routing['venue'] = ExecutionVenue.IB_PEGGED.value
                routing['strategy'] = 'MIDPOINT'
                routing['urgency'] = 'PASSIVE'
        
        # Override for specific symbols
        if order.get('symbol') in ['SPY', 'QQQ', 'AAPL']:
            # Highly liquid - can be more aggressive
            if routing['urgency'] == 'PASSIVE':
                routing['urgency'] = 'NORMAL'
        
        return routing
    
    def create_execution_order(self, order: Dict, routing: Dict) -> Dict:
        """Create execution order with routing instructions"""
        
        execution_order = {
            'parent_order_id': order.get('parent_order_id'),
            'trace_id': order.get('trace_id'),  # CRITICAL: Pass trace_id forward!
            'child_order_id': f"child-{datetime.now().timestamp()}",
            'symbol': order.get('symbol'),
            'side': order.get('side'),
            'quantity': order.get('total_quantity'),
            'venue': routing['venue'],
            'order_params': {
                'type': routing['strategy'],
                'urgency': routing.get('urgency', 'NORMAL'),
                'time_in_force': 'DAY'
            }
        }
        
        # Add venue-specific parameters
        if routing['venue'] == ExecutionVenue.IB_PREMARKET.value:
            execution_order['order_params']['allow_premarket'] = True
            execution_order['order_params']['allow_afterhours'] = True
            
            if routing['strategy'] == 'SPLIT':
                execution_order['order_params']['split_strategy'] = 'DYNAMIC'
                execution_order['order_params']['num_splits'] = routing.get('num_splits', 3)
                
        elif routing['venue'] == ExecutionVenue.IB_ADAPTIVE.value:
            execution_order['order_params']['adaptive_priority'] = routing['urgency']
            
        elif routing['venue'] == ExecutionVenue.IB_PEGGED.value:
            if routing['strategy'] == 'MIDPOINT':
                execution_order['order_params']['peg_type'] = 'MIDPOINT'
            else:
                execution_order['order_params']['peg_type'] = 'PRIMARY'
        
        return execution_order
    
    def publish_execution_order(self, execution_order: Dict):
        """Publish execution order to broker gateway"""
        
        self.redis_client.publish('orion:execution_orders', json.dumps({
            'timestamp': datetime.utcnow().isoformat(),
            'data': execution_order
        }))
        
        # Track order
        order_id = execution_order.get('parent_order_id')
        if order_id:
            self.redis_client.setex(
                f"orion:orders:status:{order_id}",
                3600,
                json.dumps({
                    'status': 'ROUTED_TO_BROKER',
                    'venue': execution_order['venue'],
                    'child_order_id': execution_order['child_order_id'],
                    'updated_at': datetime.utcnow().isoformat()
                })
            )
        
        print(f"   ➡️ Published to: orion:execution_orders")
    
    def get_statistics(self) -> Dict:
        """Get SOR statistics"""
        return {
            'orders_routed': self.orders_routed,
            'routing_distribution': self.routing_stats,
            'current_session': self.session_router.get_current_session().value
        }
    
    def stop(self):
        """Stop the SOR"""
        self.running = False
        self.subscriber.unsubscribe()
        print("🛑 SOR stopped")


def main():
    """Run the Smart Order Router service"""
    
    print("\n" + "="*60)
    print("🧭 ORION SMART ORDER ROUTER (Redis Edition)")
    print("="*60)
    
    sor = SmartOrderRouter()
    
    try:
        sor.start()
    except KeyboardInterrupt:
        print("\n⚠️ Shutting down...")
        sor.stop()
        
        # Print statistics
        stats = sor.get_statistics()
        print(f"\n📊 Final Statistics:")
        print(f"   Orders Routed: {stats['orders_routed']}")
        print(f"   Current Session: {stats['current_session']}")
        print(f"\n   Routing Distribution:")
        for venue, count in stats['routing_distribution'].items():
            print(f"      {venue}: {count}")


if __name__ == "__main__":
    main()