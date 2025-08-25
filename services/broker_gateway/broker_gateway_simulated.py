#!/usr/bin/env python3
"""
Simulated Broker Gateway for Testing
Simulates order execution without actual IB connection
Demonstrates complete pipeline functionality
"""

import asyncio
import json
import redis
import time
import uuid
import random
from typing import Dict
from datetime import datetime, timezone
import logging

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(message)s'
)
logger = logging.getLogger(__name__)


class SimulatedBrokerGateway:
    """
    Simulated Broker Gateway that mimics IB execution
    """
    
    def __init__(self):
        # Redis connection
        self.redis_client = redis.Redis(
            host='localhost',
            port=6379,
            decode_responses=True
        )
        logger.info("✅ Simulated Broker Gateway connected to Redis")
        
        # Simulated market prices
        self.market_prices = {
            "AAPL": {"bid": 175.50, "ask": 175.60},
            "MSFT": {"bid": 420.00, "ask": 420.10},
            "NVDA": {"bid": 880.00, "ask": 880.20},
            "QQQ": {"bid": 480.00, "ask": 480.10},
            "SPY": {"bid": 560.00, "ask": 560.10}
        }
        
        # Order tracking
        self.active_orders = {}
        self.stats = {
            "orders_received": 0,
            "orders_executed": 0,
            "total_volume": 0
        }
        
    async def simulate_order_execution(self, order_data: Dict):
        """Simulate order execution with realistic fills"""
        
        child_order_id = order_data.get('child_order_id')
        parent_order_id = order_data.get('parent_order_id')
        symbol = order_data.get('symbol')
        side = order_data.get('side')
        quantity = order_data.get('quantity')
        
        logger.info(f"\n{'='*60}")
        logger.info(f"📝 SIMULATED ORDER: {symbol} {side} x{quantity}")
        logger.info(f"   Child ID: {child_order_id}")
        logger.info(f"   Parent ID: {parent_order_id}")
        
        # Simulate order acknowledgment
        await self._publish_order_ack(parent_order_id, child_order_id)
        
        # Simulate execution delay (100-500ms)
        await asyncio.sleep(random.uniform(0.1, 0.5))
        
        # Get simulated fill price
        if symbol in self.market_prices:
            market = self.market_prices[symbol]
            if side == "BUY":
                fill_price = market["ask"] + random.uniform(0, 0.02)
                expected_price = market["ask"]
            else:
                fill_price = market["bid"] - random.uniform(0, 0.02)
                expected_price = market["bid"]
        else:
            # Default market for unknown symbols
            fill_price = 100.00 + random.uniform(-0.05, 0.05)
            expected_price = 100.00
        
        # Simulate fill
        await self._publish_fill(
            parent_order_id,
            child_order_id,
            symbol,
            side,
            quantity,
            fill_price
        )
        
        self.stats["orders_executed"] += 1
        self.stats["total_volume"] += quantity
        
        logger.info(f"   ✅ FILLED: {quantity} @ ${fill_price:.2f}")
        logger.info(f"   Slippage: ${abs(fill_price - expected_price):.4f}")
        
    async def _publish_order_ack(self, parent_order_id: str, child_order_id: str):
        """Publish order acknowledgment"""
        
        message = {
            "type": "ORDER_ACK",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "data": {
                "parent_order_id": parent_order_id,
                "child_order_id": child_order_id,
                "status": "SUBMITTED"
            }
        }
        
        self.redis_client.publish(
            "orion:broker_events",
            json.dumps(message)
        )
        
    async def _publish_fill(self, parent_order_id: str, child_order_id: str,
                           symbol: str, side: str, quantity: int, price: float):
        """Publish fill event"""
        
        message = {
            "type": "FILL",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "data": {
                "parent_order_id": parent_order_id,
                "child_order_id": child_order_id,
                "symbol": symbol,
                "side": side,
                "filled_quantity": quantity,
                "avg_price": price,
                "is_complete": True
            }
        }
        
        self.redis_client.publish(
            "orion:broker_events",
            json.dumps(message)
        )
        
        # Also publish to SOR for dynamic algo tracking
        self.redis_client.publish(
            "orion:fill_notifications",
            json.dumps(message["data"])
        )
        
    async def run(self):
        """Main broker gateway loop"""
        
        print("\n" + "="*60)
        print("🏦 SIMULATED BROKER GATEWAY")
        print("="*60)
        print("📊 Simulating order execution without IB connection")
        print("📊 Demonstrating complete pipeline functionality")
        print("="*60)
        
        # Subscribe to execution orders from SOR
        pubsub = self.redis_client.pubsub()
        pubsub.subscribe("orion:execution_orders")
        logger.info("📡 Listening for orders on orion:execution_orders")
        
        # Process messages
        while True:
            try:
                # Check for execution orders
                message = pubsub.get_message()
                if message and message['type'] == 'message':
                    data = json.loads(message['data'])
                    if data.get('type') == 'execution_order':
                        order_data = data.get('data', {})
                        self.stats["orders_received"] += 1
                        
                        # Simulate order execution
                        await self.simulate_order_execution(order_data)
                
                # Small delay to prevent CPU spinning
                await asyncio.sleep(0.01)
                
                # Periodic stats
                if int(time.time()) % 30 == 0:
                    stats = self.stats
                    if stats["orders_received"] > 0:
                        logger.info(f"\n📊 Simulated Stats: Received={stats['orders_received']}, Executed={stats['orders_executed']}, Volume={stats['total_volume']}")
                
            except Exception as e:
                logger.error(f"Error in main loop: {e}")
                await asyncio.sleep(1)


async def main():
    """Run the simulated broker gateway"""
    
    gateway = SimulatedBrokerGateway()
    
    try:
        await gateway.run()
    except KeyboardInterrupt:
        logger.info("\n⚠️ Simulated Broker Gateway shutting down...")
        logger.info(f"📊 Final stats: {gateway.stats}")
    except Exception as e:
        logger.error(f"🚨 CRITICAL ERROR: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    asyncio.run(main())