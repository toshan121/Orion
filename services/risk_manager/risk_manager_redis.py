#!/usr/bin/env python3
"""
RISK MANAGER WITH REDIS
Subscribes to order_intents, validates risk, publishes to risk_checked channel
"""

import sys
import json
import redis
import threading
from datetime import datetime
from typing import Dict, List, Optional

sys.path.append('/Users/toshan/PycharmProjects/Orion')

from services.risk_manager.risk_service import RiskManager
import pymongo
from shared.config import config


class RedisRiskManager:
    """
    Risk Manager that communicates via Redis pub/sub
    """
    
    def __init__(self):
        # Initialize core risk manager
        self.risk_manager = RiskManager()
        
        # MongoDB connection for risk checks
        self.mongo_client = pymongo.MongoClient(
            config.mongo.connection_string,
            authSource='admin'
        )
        self.db = self.mongo_client[config.mongo.database]
        
        # Redis connection
        self.redis_client = redis.Redis(
            host='localhost',
            port=6379,
            decode_responses=True
        )
        
        # Test connection
        self.redis_client.ping()
        print("✅ Risk Manager connected to Redis")
        
        # Subscriber
        self.subscriber = self.redis_client.pubsub()
        self.running = True
        
        # Statistics
        self.orders_processed = 0
        self.orders_approved = 0
        self.orders_rejected = 0
        
    def start(self):
        """Start listening for order intents"""
        print("🛡️ Risk Manager starting...")
        
        # Subscribe to order_intents channel
        self.subscriber.subscribe('orion:order_intents')
        print("📡 Subscribed to: orion:order_intents")
        
        # Process messages
        for message in self.subscriber.listen():
            if not self.running:
                break
                
            if message['type'] == 'message':
                try:
                    self.process_order_intent(message['data'])
                except Exception as e:
                    print(f"❌ Error processing order: {e}")
    
    def process_order_intent(self, message: str):
        """Process an order intent from OMS"""
        
        # Parse message
        data = json.loads(message)
        order_intent = data.get('data', {})
        
        trace_id = order_intent.get('trace_id')  # CRITICAL!
        
        print(f"\n{'='*60}")
        print(f"🔴 [RISK] RECEIVED FROM OMS: {order_intent.get('parent_order_id')[:12]}...")
        print(f"   Trace ID: {trace_id}")
        print(f"   Symbol: {order_intent.get('symbol')}, Side: {order_intent.get('side')}, Qty: {order_intent.get('total_quantity')}")
        
        self.orders_processed += 1
        
        # Check kill switch first
        if self.check_kill_switch():
            print("   ❌ REJECTED: Kill switch active")
            self.save_risk_check(order_intent, False, "KILL_SWITCH_ACTIVE")
            self.publish_rejection(order_intent, "KILL_SWITCH_ACTIVE")
            return
        
        # Run risk checks
        risk_result = self.validate_order(order_intent)
        
        if risk_result['approved']:
            print(f"   ✅ RISK CHECK PASSED - Forwarding to SOR")
            self.orders_approved += 1
            self.save_risk_check(order_intent, True, None, risk_result.get('checks_passed'))
            self.publish_approval(order_intent, risk_result)
            print(f"   ➡️  FORWARDING TO SOR via orion:risk_checked_orders")
            print(f"{'='*60}\n")
        else:
            print(f"   ❌ RISK CHECK FAILED: {risk_result['reason']}")
            print(f"{'='*60}\n")
            self.orders_rejected += 1
            self.save_risk_check(order_intent, False, risk_result['reason'])
            self.publish_rejection(order_intent, risk_result['reason'])
    
    def validate_order(self, order: Dict) -> Dict:
        """Run risk validation checks"""
        
        checks_passed = []
        
        # Check 1: Position size
        quantity = order.get('total_quantity', 0)
        if quantity > 1000:
            return {'approved': False, 'reason': 'POSITION_TOO_LARGE'}
        checks_passed.append('position_size')
        
        # Check 2: Blocked symbols
        blocked_symbols = ['UVXY', 'TVIX', 'VXX', 'SQQQ', 'SPXS']
        if order.get('symbol') in blocked_symbols:
            return {'approved': False, 'reason': 'BLOCKED_SYMBOL'}
        checks_passed.append('symbol_allowed')
        
        # Check 3: Daily loss limit
        daily_pnl = self.get_daily_pnl()
        if daily_pnl < -5000:
            return {'approved': False, 'reason': 'DAILY_LOSS_EXCEEDED'}
        checks_passed.append('daily_loss')
        
        # Check 4: Open orders limit
        open_orders = self.get_open_orders_count()
        if open_orders > 50:
            return {'approved': False, 'reason': 'TOO_MANY_OPEN_ORDERS'}
        checks_passed.append('order_count')
        
        # Check 5: Market hours (optional - can trade extended)
        # We allow extended hours trading now
        checks_passed.append('market_hours')
        
        return {
            'approved': True,
            'checks_passed': checks_passed,
            'risk_score': 0.85  # Simple risk score
        }
    
    def save_risk_check(self, order: Dict, approved: bool, reason: Optional[str] = None, 
                        checks_passed: Optional[List[str]] = None):
        """Save risk check result to MongoDB"""
        
        risk_check_doc = {
            'order_id': order.get('parent_order_id'),
            'trace_id': order.get('trace_id'),  # ESSENTIAL!
            'symbol': order.get('symbol'),
            'side': order.get('side'),
            'quantity': order.get('total_quantity'),
            'approved': approved,
            'reason': reason,
            'checks_passed': checks_passed or [],
            'timestamp': datetime.utcnow(),
            '_collection': 'risk_checks'  # For lifecycle tracking
        }
        
        try:
            self.db['risk_checks'].insert_one(risk_check_doc)
            print(f"   💾 Risk check saved to MongoDB")
        except Exception as e:
            print(f"   ❌ Failed to save risk check: {e}")
    
    def check_kill_switch(self) -> bool:
        """Check if kill switch is active"""
        return self.redis_client.get("orion:kill_switch") == "1"
    
    def get_daily_pnl(self) -> float:
        """Get today's P&L from Redis"""
        date_key = f"orion:risk:daily_pnl:{datetime.now().strftime('%Y%m%d')}"
        pnl = self.redis_client.get(date_key)
        return float(pnl) if pnl else 0.0
    
    def get_open_orders_count(self) -> int:
        """Get count of open orders"""
        active_orders = self.redis_client.smembers("orion:orders:active")
        return len(active_orders) if active_orders else 0
    
    def publish_approval(self, order: Dict, risk_result: Dict):
        """Publish approved order to risk_checked channel"""
        
        approved_order = {
            **order,
            'risk_check_status': 'APPROVED',
            'risk_score': risk_result.get('risk_score', 0),
            'checks_passed': risk_result.get('checks_passed', [])
        }
        
        self.redis_client.publish('orion:risk_checked_orders', json.dumps({
            'timestamp': datetime.utcnow().isoformat(),
            'data': approved_order
        }))
        
        # Update order status in Redis
        order_id = order.get('parent_order_id')
        if order_id:
            self.redis_client.setex(
                f"orion:orders:status:{order_id}",
                3600,
                json.dumps({
                    'status': 'RISK_APPROVED',
                    'updated_at': datetime.utcnow().isoformat()
                })
            )
    
    def publish_rejection(self, order: Dict, reason: str):
        """Publish rejected order"""
        
        rejected_order = {
            **order,
            'risk_check_status': 'REJECTED',
            'rejection_reason': reason
        }
        
        # Still publish to risk_checked but with rejection status
        self.redis_client.publish('orion:risk_checked', json.dumps({
            'timestamp': datetime.utcnow().isoformat(),
            'data': rejected_order
        }))
        
        # Update order status
        order_id = order.get('parent_order_id')
        if order_id:
            self.redis_client.setex(
                f"orion:orders:status:{order_id}",
                3600,
                json.dumps({
                    'status': 'RISK_REJECTED',
                    'reason': reason,
                    'updated_at': datetime.utcnow().isoformat()
                })
            )
    
    def get_statistics(self) -> Dict:
        """Get risk manager statistics"""
        return {
            'orders_processed': self.orders_processed,
            'orders_approved': self.orders_approved,
            'orders_rejected': self.orders_rejected,
            'approval_rate': (self.orders_approved / self.orders_processed * 100) 
                           if self.orders_processed > 0 else 0
        }
    
    def stop(self):
        """Stop the risk manager"""
        self.running = False
        self.subscriber.unsubscribe()
        print("🛑 Risk Manager stopped")


def main():
    """Run the Risk Manager service"""
    
    print("\n" + "="*60)
    print("🛡️ ORION RISK MANAGER (Redis Edition)")
    print("="*60)
    
    risk_manager = RedisRiskManager()
    
    try:
        risk_manager.start()
    except KeyboardInterrupt:
        print("\n⚠️ Shutting down...")
        risk_manager.stop()
        
        # Print statistics
        stats = risk_manager.get_statistics()
        print(f"\n📊 Final Statistics:")
        print(f"   Processed: {stats['orders_processed']}")
        print(f"   Approved: {stats['orders_approved']}")
        print(f"   Rejected: {stats['orders_rejected']}")
        print(f"   Approval Rate: {stats['approval_rate']:.1f}%")


if __name__ == "__main__":
    main()