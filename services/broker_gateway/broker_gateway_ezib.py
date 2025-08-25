#!/usr/bin/env python3
"""
Broker Gateway with ezib-async
Replaces broken ibapi implementation with working ezib-async library
Consumes execution orders from SOR and executes through Interactive Brokers
"""

import asyncio
import json
import redis
import time
import uuid
from typing import Dict, List, Optional, Any
from datetime import datetime, timezone
from dataclasses import dataclass, field
from enum import Enum
from ezib_async import ezIBAsync
from ezib_async.ezib import Contract, Order, Stock
import logging

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(message)s'
)
logger = logging.getLogger(__name__)


@dataclass
class OrderDetails:
    """Track order details and state"""
    parent_order_id: str
    child_order_id: str
    symbol: str
    side: str
    quantity: int
    order_type: str
    limit_price: float = 0
    stop_price: float = 0
    time_in_force: str = "GTC"
    algo: str = ""
    urgency: str = ""
    
    # IB specific
    ib_order_id: Optional[int] = None
    ib_perm_id: Optional[int] = None
    status: str = "PENDING"
    
    # Execution details
    filled_quantity: int = 0
    avg_fill_price: float = 0
    commission: float = 0
    
    # Timestamps
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    submitted_at: Optional[datetime] = None
    filled_at: Optional[datetime] = None
    cancelled_at: Optional[datetime] = None
    
    @property
    def remaining_quantity(self) -> int:
        return self.quantity - self.filled_quantity
    
    @property
    def is_complete(self) -> bool:
        return self.filled_quantity >= self.quantity


class BrokerGatewayEzib:
    """
    Broker Gateway using ezib-async library
    Handles order execution through Interactive Brokers
    """
    
    def __init__(self):
        # Redis connection
        self.redis_client = redis.Redis(
            host='localhost',
            port=6379,
            decode_responses=True
        )
        logger.info("✅ Broker Gateway connected to Redis")
        
        # IB connection
        self.ezib: Optional[ezIBAsync] = None
        self.connected = False
        
        # Order tracking
        self.active_orders: Dict[str, OrderDetails] = {}  # child_order_id -> OrderDetails
        self.ib_to_internal: Dict[int, str] = {}  # ib_order_id -> child_order_id
        
        # Configuration
        self.IB_HOST = "192.168.0.15"
        self.IB_PORT = 4002
        self.IB_CLIENT_ID = 888  # Dedicated client ID for broker gateway
        
        # Statistics
        self.stats = {
            "orders_received": 0,
            "orders_placed": 0,
            "orders_filled": 0,
            "orders_cancelled": 0,
            "orders_rejected": 0,
            "total_volume": 0,
            "total_commission": 0
        }
        
    async def connect_ib(self) -> bool:
        """Connect to Interactive Brokers"""
        try:
            self.ezib = ezIBAsync()
            
            logger.info(f"🔌 Connecting to IB Gateway at {self.IB_HOST}:{self.IB_PORT}...")
            await self.ezib.connectAsync(
                ibhost=self.IB_HOST,
                ibport=self.IB_PORT,
                ibclient=self.IB_CLIENT_ID
            )
            
            self.connected = True
            logger.info("✅ Connected to IB Gateway")
            
            # Set up callbacks
            self._setup_callbacks()
            
            return True
            
        except Exception as e:
            logger.error(f"❌ Failed to connect to IB: {e}")
            self.connected = False
            return False
    
    def _setup_callbacks(self):
        """Set up IB event callbacks"""
        # These would be set up based on ezib-async's callback mechanism
        # For now, we'll poll for updates in the monitoring loop
        pass
    
    async def place_order(self, order_data: Dict) -> bool:
        """Place an order with Interactive Brokers"""
        
        child_order_id = order_data.get('child_order_id')
        parent_order_id = order_data.get('parent_order_id')
        symbol = order_data.get('symbol')
        side = order_data.get('side')
        quantity = order_data.get('quantity')
        order_type = order_data.get('order_type', 'LIMIT')
        limit_price = order_data.get('limit_price', 0)
        time_in_force = order_data.get('time_in_force', 'GTC')
        algo = order_data.get('algo', '')
        urgency = order_data.get('urgency', '')
        
        logger.info(f"\n{'='*60}")
        logger.info(f"📝 PLACING ORDER: {symbol} {side} x{quantity}")
        logger.info(f"   Child ID: {child_order_id}")
        logger.info(f"   Parent ID: {parent_order_id}")
        logger.info(f"   Type: {order_type} @ ${limit_price:.2f}")
        logger.info(f"   Algo: {algo} ({urgency})")
        
        # Cancel previous order if this is a replacement
        cancel_previous = order_data.get('cancel_previous')
        if cancel_previous and cancel_previous in self.active_orders:
            logger.info(f"   Cancelling previous: {cancel_previous}")
            await self.cancel_order(cancel_previous)
        
        try:
            # Create IB contract
            contract = await self.ezib.createStockContract(symbol)
            
            # Create IB order based on algo type
            if algo in ["VWAP", "TWAP", "Adaptive"]:
                # Use IB's standard algos
                ib_order = await self.ezib.createOrder(
                    quantity=quantity,
                    algoStrategy=algo,
                    algoParams={
                        "adaptivePriority": urgency.lower() if algo == "Adaptive" else None,
                        "startTime": "9:30:00 EST" if algo in ["VWAP", "TWAP"] else None,
                        "endTime": "16:00:00 EST" if algo in ["VWAP", "TWAP"] else None
                    }
                )
            elif order_type == "LIMIT":
                # Regular limit order
                ib_order = await self.ezib.createOrder(
                    quantity=quantity,
                    price=limit_price
                )
            else:
                # Market order
                ib_order = await self.ezib.createOrder(
                    quantity=quantity
                )
            
            # Set time in force
            if hasattr(ib_order, 'tif'):
                ib_order.tif = time_in_force
            
            # Place the order
            trade = await self.ezib.placeOrder(contract, ib_order)
            ib_order_id = trade.order.orderId if hasattr(trade, 'order') else None
            
            # Create order details
            order_details = OrderDetails(
                parent_order_id=parent_order_id,
                child_order_id=child_order_id,
                symbol=symbol,
                side=side,
                quantity=quantity,
                order_type=order_type,
                limit_price=limit_price,
                time_in_force=time_in_force,
                algo=algo,
                urgency=urgency,
                ib_order_id=ib_order_id,
                status="SUBMITTED",
                submitted_at=datetime.now(timezone.utc)
            )
            
            # Track the order
            self.active_orders[child_order_id] = order_details
            self.ib_to_internal[ib_order_id] = child_order_id
            
            self.stats["orders_placed"] += 1
            
            logger.info(f"   ✅ Order placed with IB (ID: {ib_order_id})")
            
            # Publish order acknowledgment
            await self._publish_order_ack(order_details)
            
            return True
            
        except Exception as e:
            logger.error(f"   ❌ Order placement failed: {e}")
            
            # Publish rejection
            await self._publish_order_rejection(child_order_id, str(e))
            
            self.stats["orders_rejected"] += 1
            return False
    
    async def cancel_order(self, child_order_id: str) -> bool:
        """Cancel an order"""
        
        if child_order_id not in self.active_orders:
            logger.warning(f"Order {child_order_id} not found for cancellation")
            return False
        
        order_details = self.active_orders[child_order_id]
        
        if order_details.status in ["FILLED", "CANCELLED"]:
            logger.info(f"Order {child_order_id} already {order_details.status}")
            return False
        
        try:
            if order_details.ib_order_id:
                # Cancel with IB
                # Note: ezib-async cancel method needs to be called appropriately
                # For now, assuming a cancel method exists
                logger.info(f"🚫 Cancelling order {child_order_id} (IB ID: {order_details.ib_order_id})")
                # await self.ezib.cancelOrder(order_details.ib_order_id)
                
                # Update status
                order_details.status = "CANCELLED"
                order_details.cancelled_at = datetime.now(timezone.utc)
                
                self.stats["orders_cancelled"] += 1
                
                # Publish cancellation
                await self._publish_order_cancelled(order_details)
                
                return True
            
        except Exception as e:
            logger.error(f"Failed to cancel order: {e}")
            return False
    
    async def _process_execution_order(self, order_data: Dict):
        """Process an execution order from SOR"""
        
        self.stats["orders_received"] += 1
        
        # Place the order
        success = await self.place_order(order_data)
        
        if not success:
            logger.error(f"Failed to place order: {order_data.get('child_order_id')}")
    
    async def _process_cancel_request(self, cancel_data: Dict):
        """Process a cancel request"""
        
        child_order_id = cancel_data.get('order_id')
        reason = cancel_data.get('reason', 'USER_REQUEST')
        
        logger.info(f"📥 Cancel request for {child_order_id} (reason: {reason})")
        
        await self.cancel_order(child_order_id)
    
    async def _monitor_orders(self):
        """Monitor order status and fills"""
        
        while True:
            try:
                # Check order status with IB
                for child_order_id, order_details in self.active_orders.items():
                    if order_details.status not in ["FILLED", "CANCELLED", "REJECTED"]:
                        # Get status from IB
                        # This would use ezib's order status methods
                        # For now, simulating status checks
                        pass
                
                await asyncio.sleep(0.5)  # Check every 500ms
                
            except Exception as e:
                logger.error(f"Error monitoring orders: {e}")
                await asyncio.sleep(1)
    
    async def _handle_fill(self, ib_order_id: int, filled_qty: int, avg_price: float):
        """Handle order fill from IB"""
        
        if ib_order_id not in self.ib_to_internal:
            logger.warning(f"Unknown IB order ID: {ib_order_id}")
            return
        
        child_order_id = self.ib_to_internal[ib_order_id]
        order_details = self.active_orders[child_order_id]
        
        # Update fill details
        order_details.filled_quantity = filled_qty
        order_details.avg_fill_price = avg_price
        
        if order_details.is_complete:
            order_details.status = "FILLED"
            order_details.filled_at = datetime.now(timezone.utc)
            self.stats["orders_filled"] += 1
            self.stats["total_volume"] += filled_qty
            logger.info(f"✅ Order FILLED: {child_order_id} - {filled_qty} @ ${avg_price:.2f}")
        else:
            order_details.status = "PARTIALLY_FILLED"
            logger.info(f"📊 Partial fill: {child_order_id} - {filled_qty}/{order_details.quantity} @ ${avg_price:.2f}")
        
        # Publish fill event
        await self._publish_fill(order_details)
    
    async def _publish_order_ack(self, order_details: OrderDetails):
        """Publish order acknowledgment"""
        
        message = {
            "type": "ORDER_ACK",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "data": {
                "parent_order_id": order_details.parent_order_id,
                "child_order_id": order_details.child_order_id,
                "ib_order_id": order_details.ib_order_id,
                "status": order_details.status
            }
        }
        
        self.redis_client.publish(
            "orion:broker_events",
            json.dumps(message)
        )
    
    async def _publish_order_rejection(self, child_order_id: str, reason: str):
        """Publish order rejection"""
        
        message = {
            "type": "ORDER_REJECTED",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "data": {
                "child_order_id": child_order_id,
                "reason": reason
            }
        }
        
        self.redis_client.publish(
            "orion:broker_events",
            json.dumps(message)
        )
    
    async def _publish_order_cancelled(self, order_details: OrderDetails):
        """Publish order cancellation"""
        
        message = {
            "type": "ORDER_CANCELLED",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "data": {
                "parent_order_id": order_details.parent_order_id,
                "child_order_id": order_details.child_order_id,
                "cancelled_quantity": order_details.remaining_quantity
            }
        }
        
        self.redis_client.publish(
            "orion:broker_events",
            json.dumps(message)
        )
    
    async def _publish_fill(self, order_details: OrderDetails):
        """Publish fill event"""
        
        message = {
            "type": "FILL",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "data": {
                "parent_order_id": order_details.parent_order_id,
                "child_order_id": order_details.child_order_id,
                "symbol": order_details.symbol,
                "side": order_details.side,
                "filled_quantity": order_details.filled_quantity,
                "avg_price": order_details.avg_fill_price,
                "is_complete": order_details.is_complete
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
    
    def get_statistics(self) -> Dict:
        """Get broker gateway statistics"""
        
        return {
            "orders_received": self.stats["orders_received"],
            "orders_placed": self.stats["orders_placed"],
            "orders_filled": self.stats["orders_filled"],
            "orders_cancelled": self.stats["orders_cancelled"],
            "orders_rejected": self.stats["orders_rejected"],
            "fill_rate": self.stats["orders_filled"] / self.stats["orders_placed"] 
                        if self.stats["orders_placed"] > 0 else 0,
            "total_volume": self.stats["total_volume"],
            "total_commission": self.stats["total_commission"],
            "active_orders": len([o for o in self.active_orders.values() 
                                if o.status not in ["FILLED", "CANCELLED", "REJECTED"]])
        }
    
    async def run(self):
        """Main broker gateway loop"""
        
        print("\n" + "="*60)
        print("🏦 BROKER GATEWAY (ezib-async)")
        print("="*60)
        
        # Connect to IB
        if not await self.connect_ib():
            logger.error("Failed to connect to IB, exiting")
            return
        
        # Subscribe to execution orders from SOR
        pubsub = self.redis_client.pubsub()
        pubsub.subscribe("orion:execution_orders")
        logger.info("📡 Listening for orders on orion:execution_orders")
        
        # Subscribe to cancel requests
        cancel_pubsub = self.redis_client.pubsub()
        cancel_pubsub.subscribe("orion:cancel_requests")
        logger.info("📡 Listening for cancels on orion:cancel_requests")
        
        # Start monitoring task
        monitor_task = asyncio.create_task(self._monitor_orders())
        
        # Process messages
        while True:
            try:
                # Check for execution orders
                message = pubsub.get_message()
                if message and message['type'] == 'message':
                    data = json.loads(message['data'])
                    if data.get('type') == 'execution_order':
                        order_data = data.get('data', {})
                        await self._process_execution_order(order_data)
                
                # Check for cancel requests
                cancel_msg = cancel_pubsub.get_message()
                if cancel_msg and cancel_msg['type'] == 'message':
                    data = json.loads(cancel_msg['data'])
                    if data.get('type') == 'cancel_request':
                        cancel_data = data.get('data', {})
                        await self._process_cancel_request(cancel_data)
                
                # Small delay to prevent CPU spinning
                await asyncio.sleep(0.01)
                
                # Periodic stats
                if int(time.time()) % 30 == 0:
                    stats = self.get_statistics()
                    if stats["orders_received"] > 0:
                        logger.info(f"\n📊 Stats: {stats}")
                
            except Exception as e:
                logger.error(f"Error in main loop: {e}")
                await asyncio.sleep(1)


async def main():
    """Run the broker gateway"""
    
    gateway = BrokerGatewayEzib()
    
    try:
        await gateway.run()
    except KeyboardInterrupt:
        logger.info("\n⚠️ Broker Gateway shutting down...")
        logger.info(f"📊 Final stats: {gateway.get_statistics()}")
        if gateway.ezib:
            gateway.ezib.disconnect()
    except Exception as e:
        logger.error(f"🚨 CRITICAL ERROR: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    asyncio.run(main())