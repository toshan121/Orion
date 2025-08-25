#!/usr/bin/env python3
"""
Redis-Based Active Monitoring
Uses Redis for real-time order tracking, event streaming, and decision making.
Much simpler and faster than Kafka for this use case.
"""

import sys
import time
import json
import threading
from datetime import datetime
from typing import Dict, List, Optional, Set
from enum import Enum

sys.path.append('/Users/toshan/PycharmProjects/Orion')

import redis
from shared.config import config
import structlog

logger = structlog.get_logger("RedisMonitor")


class RedisKeys:
    """Redis key patterns"""
    # Order tracking
    ORDER = "order:{uuid}"  # Hash - order details
    ORDER_EVENTS = "events:{uuid}"  # List - event timeline
    ORDER_FILLS = "fills:{uuid}"  # List - fill history
    
    # Active monitoring
    ACTIVE_ORDERS = "active_orders"  # Set - UUIDs being monitored
    STUCK_ORDERS = "stuck_orders"  # Set - UUIDs that are stuck
    COMPLETED_ORDERS = "completed_orders"  # List - recently completed
    
    # Positions
    POSITION = "position:{symbol}"  # Hash - position details
    POSITION_LIMITS = "position_limits"  # Hash - symbol -> limit
    
    # Alerts
    ACTIVE_ALERTS = "alerts:active"  # List - active alerts
    ALERT_HISTORY = "alerts:history"  # List - all alerts
    
    # Metrics
    METRICS = "metrics"  # Hash - system metrics
    LATENCIES = "latencies:{uuid}"  # List - latency measurements
    
    # Pub/Sub channels
    ORDER_UPDATES = "channel:orders"  # Order update events
    FILL_UPDATES = "channel:fills"  # Fill events
    ALERT_CHANNEL = "channel:alerts"  # Alert notifications
    CANCEL_CHANNEL = "channel:cancels"  # Cancel requests


class RedisMonitor:
    """
    Simplified monitoring using Redis.
    All state in Redis = multiple services can monitor/act.
    """
    
    def __init__(self):
        # Redis connections
        self.redis_client = redis.Redis(
            host=config.redis.host,
            port=config.redis.port,
            decode_responses=True,
            connection_pool=redis.ConnectionPool(
                host=config.redis.host,
                port=config.redis.port,
                decode_responses=True,
                max_connections=50
            )
        )
        
        # Pub/Sub
        self.pubsub = self.redis_client.pubsub()
        self.pubsub_thread = None
        
        # Monitoring state
        self.monitoring_active = False
        self.monitor_thread = None
        
        # Pipelines for efficiency
        self.pipe = self.redis_client.pipeline()
    
    def add_order(self, uuid: str, symbol: str, side: str, quantity: int,
                  order_type: str = "LIMIT", ib_order_id: Optional[int] = None):
        """Add order to Redis for monitoring"""
        timestamp_ns = time.time_ns()
        
        # Store order details in hash
        order_data = {
            "uuid": uuid,
            "symbol": symbol,
            "side": side,
            "quantity": quantity,
            "order_type": order_type,
            "ib_order_id": ib_order_id or "",
            "state": "PENDING",
            "filled": 0,
            "remaining": quantity,
            "avg_price": 0,
            "created_at": timestamp_ns,
            "last_update": timestamp_ns,
            "stuck_count": 0,
            "fill_rate": 0
        }
        
        # Use pipeline for atomic operations
        pipe = self.redis_client.pipeline()
        pipe.hset(RedisKeys.ORDER.format(uuid=uuid), mapping=order_data)
        pipe.sadd(RedisKeys.ACTIVE_ORDERS, uuid)
        pipe.expire(RedisKeys.ORDER.format(uuid=uuid), 86400)  # 24 hour TTL
        
        # Add initial event
        event = {
            "type": "ORDER_CREATED",
            "timestamp_ns": timestamp_ns,
            "details": {"symbol": symbol, "side": side, "quantity": quantity}
        }
        pipe.lpush(RedisKeys.ORDER_EVENTS.format(uuid=uuid), json.dumps(event))
        pipe.expire(RedisKeys.ORDER_EVENTS.format(uuid=uuid), 86400)
        
        # Publish order creation
        pipe.publish(RedisKeys.ORDER_UPDATES, json.dumps({
            "uuid": uuid,
            "event": "ORDER_CREATED",
            "data": order_data
        }))
        
        pipe.execute()
        
        logger.info(f"Order {uuid} added to Redis", symbol=symbol, side=side, quantity=quantity)
    
    def update_fill(self, uuid: str, filled: int, price: float, 
                   remaining: Optional[int] = None):
        """Update fill information in Redis"""
        timestamp_ns = time.time_ns()
        
        # Get current order
        order_key = RedisKeys.ORDER.format(uuid=uuid)
        order = self.redis_client.hgetall(order_key)
        
        if not order:
            logger.warning(f"Order {uuid} not found")
            return
        
        # Calculate remaining if not provided
        if remaining is None:
            remaining = int(order["quantity"]) - filled
        
        # Determine state
        if filled == int(order["quantity"]):
            state = "FILLED"
        elif filled > 0:
            state = "PARTIALLY_FILLED"
        else:
            state = order["state"]
        
        # Calculate fill rate
        time_elapsed_ms = (timestamp_ns - int(order["created_at"])) / 1_000_000
        fill_rate = (filled / time_elapsed_ms * 1000) if time_elapsed_ms > 0 else 0
        
        # Update order
        pipe = self.redis_client.pipeline()
        pipe.hset(order_key, mapping={
            "filled": filled,
            "remaining": remaining,
            "avg_price": price,
            "state": state,
            "last_update": timestamp_ns,
            "fill_rate": fill_rate,
            "stuck_count": 0  # Reset stuck count on fill
        })
        
        # Add fill event
        fill_event = {
            "type": "FILL",
            "timestamp_ns": timestamp_ns,
            "filled": filled,
            "remaining": remaining,
            "price": price
        }
        pipe.lpush(RedisKeys.ORDER_FILLS.format(uuid=uuid), json.dumps(fill_event))
        pipe.lpush(RedisKeys.ORDER_EVENTS.format(uuid=uuid), json.dumps({
            "type": "FILL_UPDATE",
            "timestamp_ns": timestamp_ns,
            "details": fill_event
        }))
        
        # Publish fill update
        pipe.publish(RedisKeys.FILL_UPDATES, json.dumps({
            "uuid": uuid,
            "filled": filled,
            "remaining": remaining,
            "price": price,
            "state": state
        }))
        
        # If filled, move to completed
        if state == "FILLED":
            pipe.srem(RedisKeys.ACTIVE_ORDERS, uuid)
            pipe.lpush(RedisKeys.COMPLETED_ORDERS, uuid)
            pipe.ltrim(RedisKeys.COMPLETED_ORDERS, 0, 999)  # Keep last 1000
        
        pipe.execute()
        
        logger.info(f"Fill update for {uuid}", filled=filled, remaining=remaining, price=price)
    
    def check_stuck_orders(self):
        """Check for stuck orders using Redis"""
        current_time_ns = time.time_ns()
        stuck_threshold_ms = 30000  # 30 seconds
        
        # Get all active orders
        active_uuids = self.redis_client.smembers(RedisKeys.ACTIVE_ORDERS)
        
        pipe = self.redis_client.pipeline()
        
        for uuid in active_uuids:
            order_key = RedisKeys.ORDER.format(uuid=uuid)
            order = self.redis_client.hgetall(order_key)
            
            if not order:
                continue
            
            # Check if stuck
            time_since_update_ms = (current_time_ns - int(order["last_update"])) / 1_000_000
            
            is_stuck = False
            if order["state"] == "PENDING" and time_since_update_ms > stuck_threshold_ms:
                is_stuck = True
            elif order["state"] == "PARTIALLY_FILLED" and time_since_update_ms > 60000:  # 1 min
                is_stuck = True
            elif float(order.get("fill_rate", 0)) < 0.1 and int(order["filled"]) > 0:  # Very slow
                is_stuck = True
            
            if is_stuck:
                stuck_count = int(order.get("stuck_count", 0)) + 1
                pipe.hset(order_key, "stuck_count", stuck_count)
                pipe.sadd(RedisKeys.STUCK_ORDERS, uuid)
                
                # Raise alert
                if stuck_count == 1:
                    self.raise_alert("WARNING", f"Order {uuid} appears stuck", {
                        "uuid": uuid,
                        "symbol": order["symbol"],
                        "filled": order["filled"],
                        "remaining": order["remaining"],
                        "time_since_update_ms": time_since_update_ms
                    })
                
                # Cancel if stuck too long
                if stuck_count > 5:
                    self.request_cancel(uuid, "Stuck for too long")
            else:
                # Not stuck anymore
                pipe.srem(RedisKeys.STUCK_ORDERS, uuid)
        
        pipe.execute()
    
    def check_position_limits(self):
        """Check positions against limits using Redis"""
        limits = self.redis_client.hgetall(RedisKeys.POSITION_LIMITS)
        
        for symbol, limit in limits.items():
            position_key = RedisKeys.POSITION.format(symbol=symbol)
            position = self.redis_client.hgetall(position_key)
            
            if position:
                current_qty = int(position.get("quantity", 0))
                limit_qty = int(limit)
                
                if abs(current_qty) > limit_qty:
                    self.raise_alert("CRITICAL", f"Position limit exceeded for {symbol}", {
                        "symbol": symbol,
                        "current": current_qty,
                        "limit": limit_qty,
                        "excess": abs(current_qty) - limit_qty
                    })
    
    def request_cancel(self, uuid: str, reason: str):
        """Request order cancellation via Redis pub/sub"""
        cancel_request = {
            "uuid": uuid,
            "reason": reason,
            "timestamp_ns": time.time_ns()
        }
        
        # Add cancel event
        self.redis_client.lpush(
            RedisKeys.ORDER_EVENTS.format(uuid=uuid),
            json.dumps({
                "type": "CANCEL_REQUESTED",
                "timestamp_ns": time.time_ns(),
                "details": {"reason": reason}
            })
        )
        
        # Publish cancel request - SOR will handle
        self.redis_client.publish(RedisKeys.CANCEL_CHANNEL, json.dumps(cancel_request))
        
        logger.warning(f"Cancel requested for {uuid}", reason=reason)
    
    def raise_alert(self, level: str, message: str, details: Dict = None):
        """Raise alert via Redis"""
        alert = {
            "level": level,
            "message": message,
            "details": details or {},
            "timestamp_ns": time.time_ns(),
            "timestamp": datetime.utcnow().isoformat()
        }
        
        pipe = self.redis_client.pipeline()
        
        # Add to active alerts
        pipe.lpush(RedisKeys.ACTIVE_ALERTS, json.dumps(alert))
        pipe.ltrim(RedisKeys.ACTIVE_ALERTS, 0, 99)  # Keep last 100
        
        # Add to history
        pipe.lpush(RedisKeys.ALERT_HISTORY, json.dumps(alert))
        pipe.ltrim(RedisKeys.ALERT_HISTORY, 0, 999)  # Keep last 1000
        
        # Publish alert
        pipe.publish(RedisKeys.ALERT_CHANNEL, json.dumps(alert))
        
        # Update metrics
        pipe.hincrby(RedisKeys.METRICS, f"alerts_{level}", 1)
        
        pipe.execute()
        
        logger.info(f"Alert raised: {level} - {message}")
    
    def get_order_timeline(self, uuid: str) -> List[Dict]:
        """Get complete event timeline for order from Redis"""
        events = self.redis_client.lrange(RedisKeys.ORDER_EVENTS.format(uuid=uuid), 0, -1)
        return [json.loads(event) for event in reversed(events)]  # Oldest first
    
    def get_order_details(self, uuid: str) -> Dict:
        """Get order details from Redis"""
        order = self.redis_client.hgetall(RedisKeys.ORDER.format(uuid=uuid))
        if order:
            # Add events and fills
            order["events"] = self.get_order_timeline(uuid)
            fills = self.redis_client.lrange(RedisKeys.ORDER_FILLS.format(uuid=uuid), 0, -1)
            order["fills"] = [json.loads(fill) for fill in reversed(fills)]
        return order
    
    def get_monitoring_status(self) -> Dict:
        """Get current monitoring status from Redis"""
        pipe = self.redis_client.pipeline()
        pipe.scard(RedisKeys.ACTIVE_ORDERS)
        pipe.scard(RedisKeys.STUCK_ORDERS)
        pipe.llen(RedisKeys.COMPLETED_ORDERS)
        pipe.llen(RedisKeys.ACTIVE_ALERTS)
        pipe.hgetall(RedisKeys.METRICS)
        
        results = pipe.execute()
        
        return {
            "active_orders": results[0],
            "stuck_orders": results[1],
            "completed_orders": results[2],
            "active_alerts": results[3],
            "metrics": results[4]
        }
    
    def monitor_phased_strategy(self, uuid: str):
        """Special monitoring for PhasedEndOfDay strategy"""
        order = self.redis_client.hgetall(RedisKeys.ORDER.format(uuid=uuid))
        
        if not order or order.get("order_type") != "EOD_ACCELERATION":
            return
        
        # Calculate time to close
        now = datetime.now()
        close_time = datetime.strptime(f"{now.date()} 16:00:00", "%Y-%m-%d %H:%M:%S")
        minutes_to_close = (close_time - now).total_seconds() / 60
        
        # Determine expected phase
        if minutes_to_close > 5:
            expected_phase = "PATIENT"
        elif minutes_to_close > 1:
            expected_phase = "NORMAL"
        else:
            expected_phase = "URGENT"
        
        # Check fill rate against expected
        fill_rate = float(order.get("fill_rate", 0))
        filled = int(order.get("filled", 0))
        remaining = int(order.get("remaining", 0))
        
        # Alert if behind schedule
        if expected_phase == "URGENT" and remaining > 0:
            if fill_rate < 10:  # Less than 10 shares/sec in urgent phase
                self.raise_alert("CRITICAL", 
                               f"EOD order {uuid} at risk of not completing", {
                    "uuid": uuid,
                    "filled": filled,
                    "remaining": remaining,
                    "minutes_to_close": minutes_to_close,
                    "fill_rate": fill_rate
                })
                
                # Could trigger phase transition here
                self.redis_client.publish("channel:phase_transition", json.dumps({
                    "uuid": uuid,
                    "current_phase": "NORMAL",
                    "new_phase": "URGENT",
                    "reason": "Behind schedule"
                }))
    
    def start_monitoring(self):
        """Start monitoring loop"""
        self.monitoring_active = True
        
        # Subscribe to channels
        self.pubsub.subscribe(
            RedisKeys.ORDER_UPDATES,
            RedisKeys.FILL_UPDATES,
            RedisKeys.CANCEL_CHANNEL
        )
        
        # Start pub/sub thread
        self.pubsub_thread = self.pubsub.run_in_thread(sleep_time=0.001)
        
        # Start monitoring thread
        self.monitor_thread = threading.Thread(target=self._monitor_loop)
        self.monitor_thread.daemon = True
        self.monitor_thread.start()
        
        logger.info("Redis monitoring started")
    
    def stop_monitoring(self):
        """Stop monitoring"""
        self.monitoring_active = False
        
        if self.pubsub_thread:
            self.pubsub_thread.stop()
        
        if self.monitor_thread:
            self.monitor_thread.join(timeout=5)
        
        logger.info("Redis monitoring stopped")
    
    def _monitor_loop(self):
        """Main monitoring loop"""
        while self.monitoring_active:
            try:
                # Check stuck orders
                self.check_stuck_orders()
                
                # Check position limits
                self.check_position_limits()
                
                # Check phased strategies
                active_orders = self.redis_client.smembers(RedisKeys.ACTIVE_ORDERS)
                for uuid in active_orders:
                    order = self.redis_client.hgetall(RedisKeys.ORDER.format(uuid=uuid))
                    if order and order.get("order_type") == "EOD_ACCELERATION":
                        self.monitor_phased_strategy(uuid)
                
                # Update metrics
                self.redis_client.hincrby(RedisKeys.METRICS, "monitor_cycles", 1)
                
                time.sleep(1)  # Check every second
                
            except Exception as e:
                logger.error(f"Monitor loop error: {e}")
                time.sleep(5)


# Helper functions for other services to use
def track_order_event(redis_client: redis.Redis, uuid: str, event_type: str, details: Dict = None):
    """Helper to track order events in Redis"""
    event = {
        "type": event_type,
        "timestamp_ns": time.time_ns(),
        "timestamp": datetime.utcnow().isoformat(),
        "details": details or {}
    }
    
    redis_client.lpush(RedisKeys.ORDER_EVENTS.format(uuid=uuid), json.dumps(event))
    
    # Also update last_update
    redis_client.hset(RedisKeys.ORDER.format(uuid=uuid), "last_update", time.time_ns())


def get_order_by_uuid(redis_client: redis.Redis, uuid: str) -> Dict:
    """Helper to get complete order info by UUID"""
    order = redis_client.hgetall(RedisKeys.ORDER.format(uuid=uuid))
    
    if order:
        # Get events
        events = redis_client.lrange(RedisKeys.ORDER_EVENTS.format(uuid=uuid), 0, -1)
        order["events"] = [json.loads(e) for e in reversed(events)]
        
        # Get fills
        fills = redis_client.lrange(RedisKeys.ORDER_FILLS.format(uuid=uuid), 0, -1)
        order["fills"] = [json.loads(f) for f in reversed(fills)]
        
        # Calculate latencies
        if len(order["events"]) > 1:
            latencies = []
            for i in range(1, len(order["events"])):
                prev = order["events"][i-1]
                curr = order["events"][i]
                latency_ms = (curr["timestamp_ns"] - prev["timestamp_ns"]) / 1_000_000
                latencies.append({
                    "from": prev["type"],
                    "to": curr["type"],
                    "latency_ms": latency_ms
                })
            order["latencies"] = latencies
    
    return order


def main():
    """Standalone test of Redis monitoring"""
    print("="*60)
    print("REDIS MONITORING TEST")
    print("="*60)
    
    monitor = RedisMonitor()
    
    # Add test order
    test_uuid = f"test-{int(time.time())}"
    monitor.add_order(test_uuid, "SPY", "BUY", 100, "ADAPTIVE_NORMAL", 12345)
    
    print(f"\n✅ Added order {test_uuid}")
    
    # Simulate fills
    time.sleep(1)
    monitor.update_fill(test_uuid, 25, 420.50)
    print(f"   Fill: 25/100 @ $420.50")
    
    time.sleep(1)
    monitor.update_fill(test_uuid, 50, 420.52)
    print(f"   Fill: 50/100 @ $420.52")
    
    time.sleep(1)
    monitor.update_fill(test_uuid, 100, 420.51)
    print(f"   Fill: 100/100 @ $420.51 COMPLETE")
    
    # Get order details
    order = monitor.get_order_details(test_uuid)
    
    print(f"\n📋 Order Timeline:")
    for event in order.get("events", []):
        print(f"   {event['type']}: {event.get('details', {})}")
    
    # Get monitoring status
    status = monitor.get_monitoring_status()
    print(f"\n📊 Monitoring Status:")
    for key, value in status.items():
        print(f"   {key}: {value}")
    
    print("\n✅ Redis monitoring working!")


if __name__ == "__main__":
    main()