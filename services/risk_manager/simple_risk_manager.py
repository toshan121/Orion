#!/usr/bin/env python3
"""
SIMPLE RISK MANAGER - NO MOCKS, REAL VALIDATION
Approves orders under configured limits
"""

import os
import sys
import json
import redis
import time
from datetime import datetime
from pymongo import MongoClient
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

class SimpleRiskManager:
    """Simple risk manager that actually works"""
    
    def __init__(self):
        # Redis connection
        self.redis_client = redis.Redis(
            host='localhost',
            port=6379,
            decode_responses=True
        )
        
        # MongoDB connection
        mongo_conn = os.getenv('MONGO_CONNECTION_STRING', 'mongodb://admin:gapmining123@localhost:27017/')
        self.mongo = MongoClient(mongo_conn)
        self.db = self.mongo['orion']
        
        # Risk limits
        self.MAX_ORDER_SIZE = {
            'SPY': 100,
            'QQQ': 100,
            'AAPL': 50,
            'default': 100
        }
        
        self.MAX_POSITION_SIZE = {
            'SPY': 1000,
            'QQQ': 500,
            'default': 200
        }
        
        self.DAILY_LOSS_LIMIT = 5000
        self.daily_pnl = 0
        
        print("✅ Simple Risk Manager initialized")
        print(f"   Max order sizes: {self.MAX_ORDER_SIZE}")
        print(f"   Daily loss limit: ${self.DAILY_LOSS_LIMIT}")
    
    def check_kill_switch(self):
        """Check if kill switch is activated"""
        # Check file
        if os.path.exists('/tmp/orion_kill_switch'):
            return True, "Kill switch file detected"
        
        # Check Redis
        if self.redis_client.get('orion:kill_switch') == '1':
            return True, "Kill switch activated in Redis"
        
        return False, None
    
    def validate_order(self, order_data):
        """Validate order against risk rules"""
        
        symbol = order_data.get('symbol')
        quantity = order_data.get('total_quantity', order_data.get('quantity', 0))
        side = order_data.get('side')
        order_id = order_data.get('parent_order_id', order_data.get('order_id'))
        
        print(f"\n🔍 Validating order {order_id}")
        print(f"   {symbol} {side} x{quantity}")
        
        # Check kill switch
        kill_active, reason = self.check_kill_switch()
        if kill_active:
            return False, f"KILL SWITCH: {reason}"
        
        # Check order size
        max_size = self.MAX_ORDER_SIZE.get(symbol, self.MAX_ORDER_SIZE['default'])
        if quantity > max_size:
            return False, f"Order size {quantity} exceeds max {max_size}"
        
        # Check daily loss limit
        if self.daily_pnl < -self.DAILY_LOSS_LIMIT:
            return False, f"Daily loss limit exceeded: ${abs(self.daily_pnl):.2f}"
        
        # Check position limits
        current_position = self.get_current_position(symbol)
        new_position = current_position + (quantity if side == 'BUY' else -quantity)
        max_position = self.MAX_POSITION_SIZE.get(symbol, self.MAX_POSITION_SIZE['default'])
        
        if abs(new_position) > max_position:
            return False, f"Position would exceed limit: {abs(new_position)} > {max_position}"
        
        # All checks passed
        return True, "All risk checks passed"
    
    def get_current_position(self, symbol):
        """Get current position for symbol"""
        # Check MongoDB for position
        position_doc = self.db.positions.find_one({'symbol': symbol})
        if position_doc:
            return position_doc.get('quantity', 0)
        return 0
    
    def process_order(self, order_data):
        """Process and validate an order"""
        
        order_id = order_data.get('parent_order_id', order_data.get('order_id'))
        
        # Validate order
        approved, reason = self.validate_order(order_data)
        
        # Create risk check record
        risk_check = {
            'order_id': order_id,
            'approved': approved,
            'rejection_reason': None if approved else reason,
            'checked_at': datetime.utcnow(),
            'limits_applied': {
                'max_order_size': self.MAX_ORDER_SIZE,
                'daily_loss_limit': self.DAILY_LOSS_LIMIT
            }
        }
        
        # Store in MongoDB
        self.db.risk_checks.insert_one(risk_check)
        
        if approved:
            print(f"   ✅ APPROVED: {reason}")
            
            # Publish to risk-checked channel
            message = {
                'type': 'risk_approved_order',
                'timestamp': datetime.utcnow().isoformat(),
                'data': {
                    **order_data,
                    'risk_approved': True,
                    'risk_check_id': str(risk_check['_id'])
                }
            }
            
            self.redis_client.publish('orion:risk_checked_orders', json.dumps(message))
            print(f"   📤 Published to orion:risk_checked_orders")
            
        else:
            print(f"   ❌ REJECTED: {reason}")
            
            # Publish rejection
            message = {
                'type': 'risk_rejected_order',
                'timestamp': datetime.utcnow().isoformat(),
                'data': {
                    'order_id': order_id,
                    'rejection_reason': reason
                }
            }
            
            self.redis_client.publish('orion:risk_rejections', json.dumps(message))
        
        return approved
    
    def run(self):
        """Main loop - subscribe and process orders"""
        print("\n" + "="*60)
        print("🛡️ SIMPLE RISK MANAGER RUNNING")
        print("="*60)
        
        # Subscribe to order intents
        pubsub = self.redis_client.pubsub()
        pubsub.subscribe('orion:order_intents')
        print("📡 Subscribed to: orion:order_intents")
        
        # Process messages
        for message in pubsub.listen():
            if message['type'] == 'message':
                try:
                    # Parse message
                    data = json.loads(message['data'])
                    order_data = data.get('data', data)
                    
                    # Process order
                    self.process_order(order_data)
                    
                except Exception as e:
                    print(f"❌ Error processing message: {e}")
                    import traceback
                    traceback.print_exc()


def main():
    """Run the simple risk manager"""
    
    try:
        manager = SimpleRiskManager()
        manager.run()
    except KeyboardInterrupt:
        print("\n⚠️ Risk Manager shutting down...")
    except Exception as e:
        print(f"🚨 CRITICAL ERROR: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()