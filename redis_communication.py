#!/usr/bin/env python3
"""
REDIS COMMUNICATION HUB
Central communication layer for all Orion components
Simple, robust, no over-engineering
"""

import redis
import json
import time
from datetime import datetime
from typing import Dict, Optional, List
from enum import Enum


class RedisChannels(Enum):
    """Redis pub/sub channels"""
    SIGNALS = "orion:signals"           # Alpha -> OMS
    ORDER_INTENTS = "orion:order_intents"  # OMS -> Risk
    RISK_CHECKED = "orion:risk_checked"    # Risk -> SOR
    EXECUTION_ORDERS = "orion:execution_orders"  # SOR -> Broker
    BROKER_EVENTS = "orion:broker_events"   # Broker -> Everyone
    KILL_SWITCH = "orion:kill_switch"      # Emergency stop


class RedisKeys(Enum):
    """Redis key patterns"""
    # State tracking
    ACTIVE_ORDERS = "orion:orders:active:{order_id}"
    ORDER_STATUS = "orion:orders:status:{order_id}"
    
    # Risk limits
    DAILY_LOSS = "orion:risk:daily_loss"
    POSITION_LIMITS = "orion:risk:position_limits"
    
    # Market data cache
    MARKET_SNAPSHOT = "orion:market:{symbol}"
    
    # System state
    KILL_SWITCH_STATE = "orion:kill_switch"
    SYSTEM_STATUS = "orion:system:status"


class RedisCommunicator:
    """
    Simple Redis wrapper for Orion components
    Handles both pub/sub and key-value operations
    """
    
    def __init__(self, host: str = 'localhost', port: int = 6379, db: int = 0):
        """Initialize Redis connection"""
        self.redis_client = redis.Redis(
            host=host,
            port=port,
            db=db,
            decode_responses=True
        )
        
        # Test connection
        try:
            self.redis_client.ping()
            print(f"✅ Connected to Redis at {host}:{port}")
        except redis.ConnectionError:
            print(f"❌ Failed to connect to Redis at {host}:{port}")
            raise
        
        # Pub/sub connection
        self.pubsub = self.redis_client.pubsub()
    
    # ============= ORDER TRACKING =============
    
    def track_order(self, order_id: str, order_data: Dict):
        """Track a new order in Redis"""
        key = f"orion:orders:active:{order_id}"
        
        # Add timestamp
        order_data['tracked_at'] = datetime.utcnow().isoformat()
        
        # Store as JSON
        self.redis_client.setex(
            key, 
            3600,  # Expire after 1 hour
            json.dumps(order_data)
        )
        
        # Also add to active orders set
        self.redis_client.sadd("orion:orders:active", order_id)
        
        print(f"   📝 Tracking order {order_id}")
    
    def update_order_status(self, order_id: str, status: str, details: Dict = None):
        """Update order status"""
        key = f"orion:orders:status:{order_id}"
        
        status_data = {
            'order_id': order_id,
            'status': status,
            'updated_at': datetime.utcnow().isoformat()
        }
        
        if details:
            status_data.update(details)
        
        # Store status
        self.redis_client.setex(key, 3600, json.dumps(status_data))
        
        # Publish status update
        self.publish_event(RedisChannels.BROKER_EVENTS, status_data)
    
    def get_active_orders(self) -> List[str]:
        """Get all active order IDs"""
        return list(self.redis_client.smembers("orion:orders:active"))
    
    def remove_active_order(self, order_id: str):
        """Remove order from active set"""
        self.redis_client.srem("orion:orders:active", order_id)
        
        # Delete order data
        self.redis_client.delete(f"orion:orders:active:{order_id}")
    
    # ============= MARKET DATA CACHE =============
    
    def cache_market_snapshot(self, symbol: str, snapshot: Dict, ttl: int = 5):
        """Cache market snapshot with TTL"""
        key = f"orion:market:{symbol}"
        
        # Add timestamp
        snapshot['cached_at'] = time.time()
        
        self.redis_client.setex(key, ttl, json.dumps(snapshot))
    
    def get_market_snapshot(self, symbol: str) -> Optional[Dict]:
        """Get cached market snapshot"""
        key = f"orion:market:{symbol}"
        
        data = self.redis_client.get(key)
        if data:
            return json.loads(data)
        return None
    
    # ============= RISK MANAGEMENT =============
    
    def check_kill_switch(self) -> bool:
        """Check if kill switch is active"""
        return self.redis_client.get("orion:kill_switch") == "1"
    
    def activate_kill_switch(self, reason: str, activated_by: str = "SYSTEM"):
        """Activate the kill switch"""
        self.redis_client.set("orion:kill_switch", "1")
        self.redis_client.set("orion:kill_switch:reason", reason)
        self.redis_client.set("orion:kill_switch:activated_by", activated_by)
        self.redis_client.set("orion:kill_switch:activated_at", datetime.utcnow().isoformat())
        
        # Publish kill switch event
        self.publish_event(RedisChannels.KILL_SWITCH, {
            'action': 'ACTIVATED',
            'reason': reason,
            'activated_by': activated_by
        })
        
        print(f"🚨 KILL SWITCH ACTIVATED: {reason}")
    
    def deactivate_kill_switch(self):
        """Deactivate the kill switch"""
        self.redis_client.delete("orion:kill_switch")
        self.redis_client.delete("orion:kill_switch:reason")
        self.redis_client.delete("orion:kill_switch:activated_by")
        self.redis_client.delete("orion:kill_switch:activated_at")
        
        # Publish kill switch event
        self.publish_event(RedisChannels.KILL_SWITCH, {
            'action': 'DEACTIVATED'
        })
        
        print("✅ Kill switch deactivated")
    
    def update_daily_pnl(self, pnl: float):
        """Update daily P&L for risk checks"""
        key = "orion:risk:daily_pnl"
        
        # Store with date key
        date_key = f"{key}:{datetime.utcnow().strftime('%Y%m%d')}"
        self.redis_client.set(date_key, pnl)
        
        # Expire at end of day
        self.redis_client.expire(date_key, 86400)
    
    def get_daily_pnl(self) -> float:
        """Get today's P&L"""
        date_key = f"orion:risk:daily_pnl:{datetime.utcnow().strftime('%Y%m%d')}"
        pnl = self.redis_client.get(date_key)
        return float(pnl) if pnl else 0.0
    
    # ============= PUB/SUB MESSAGING =============
    
    def publish_event(self, channel: RedisChannels, data: Dict):
        """Publish event to channel"""
        message = json.dumps({
            'timestamp': datetime.utcnow().isoformat(),
            'data': data
        })
        
        self.redis_client.publish(channel.value, message)
    
    def subscribe(self, channels: List[RedisChannels]):
        """Subscribe to channels"""
        channel_names = [ch.value for ch in channels]
        self.pubsub.subscribe(*channel_names)
        print(f"   📡 Subscribed to: {channel_names}")
    
    def get_message(self, timeout: float = 1.0) -> Optional[Dict]:
        """Get next message from subscribed channels"""
        message = self.pubsub.get_message(timeout=timeout)
        
        if message and message['type'] == 'message':
            try:
                data = json.loads(message['data'])
                return {
                    'channel': message['channel'],
                    'data': data
                }
            except json.JSONDecodeError:
                pass
        
        return None
    
    # ============= SYSTEM STATUS =============
    
    def update_component_status(self, component: str, status: str, details: Dict = None):
        """Update component status for monitoring"""
        key = f"orion:system:component:{component}"
        
        status_data = {
            'component': component,
            'status': status,
            'updated_at': datetime.utcnow().isoformat()
        }
        
        if details:
            status_data.update(details)
        
        self.redis_client.setex(key, 60, json.dumps(status_data))
    
    def get_system_status(self) -> Dict:
        """Get overall system status"""
        pattern = "orion:system:component:*"
        keys = self.redis_client.keys(pattern)
        
        components = {}
        for key in keys:
            data = self.redis_client.get(key)
            if data:
                component_data = json.loads(data)
                component_name = component_data['component']
                components[component_name] = component_data
        
        return {
            'timestamp': datetime.utcnow().isoformat(),
            'components': components,
            'kill_switch': self.check_kill_switch()
        }
    
    def cleanup_old_data(self):
        """Clean up old Redis data"""
        # Remove completed orders older than 1 hour
        active_orders = self.get_active_orders()
        
        for order_id in active_orders:
            status_key = f"orion:orders:status:{order_id}"
            status_data = self.redis_client.get(status_key)
            
            if status_data:
                status = json.loads(status_data)
                if status.get('status') in ['FILLED', 'CANCELLED', 'REJECTED']:
                    # Remove from active set
                    self.remove_active_order(order_id)
                    print(f"   🧹 Cleaned up completed order {order_id}")


def test_redis_communication():
    """Test Redis communication"""
    
    print("\n" + "="*60)
    print("🧪 TESTING REDIS COMMUNICATION")
    print("="*60)
    
    # Initialize communicator
    comm = RedisCommunicator()
    
    # Test 1: Order tracking
    print("\n📋 Test 1: Order Tracking")
    
    test_order = {
        'symbol': 'SPY',
        'side': 'BUY',
        'quantity': 100,
        'price': 632.89
    }
    
    comm.track_order('test-001', test_order)
    
    active = comm.get_active_orders()
    print(f"   Active orders: {active}")
    
    # Test 2: Status update
    print("\n📋 Test 2: Status Update")
    
    comm.update_order_status('test-001', 'FILLED', {
        'filled_quantity': 100,
        'avg_price': 632.89
    })
    
    # Test 3: Market data cache
    print("\n📋 Test 3: Market Data Cache")
    
    snapshot = {
        'bid': 632.84,
        'ask': 632.89,
        'last': 632.87
    }
    
    comm.cache_market_snapshot('SPY', snapshot)
    cached = comm.get_market_snapshot('SPY')
    print(f"   Cached snapshot: {cached}")
    
    # Test 4: Kill switch
    print("\n📋 Test 4: Kill Switch")
    
    print(f"   Kill switch active: {comm.check_kill_switch()}")
    
    comm.activate_kill_switch("TEST_ACTIVATION", "TEST_USER")
    print(f"   Kill switch active: {comm.check_kill_switch()}")
    
    comm.deactivate_kill_switch()
    print(f"   Kill switch active: {comm.check_kill_switch()}")
    
    # Test 5: System status
    print("\n📋 Test 5: System Status")
    
    comm.update_component_status('BROKER_GATEWAY', 'CONNECTED', {
        'orders_placed': 10,
        'orders_filled': 8
    })
    
    comm.update_component_status('RISK_MANAGER', 'ACTIVE', {
        'checks_performed': 150,
        'rejections': 2
    })
    
    status = comm.get_system_status()
    print(f"   System status: {json.dumps(status, indent=2)}")
    
    # Cleanup
    print("\n🧹 Cleaning up...")
    comm.cleanup_old_data()
    
    print("\n✅ Redis communication test complete!")


if __name__ == "__main__":
    test_redis_communication()