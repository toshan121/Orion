#!/usr/bin/env python3
"""
Active Monitoring Service
Continuously monitors positions, fills, and order states.
Makes real-time decisions about cancellations, alerts, and interventions.
"""

import sys
import time
import threading
import json
from datetime import datetime, timedelta
from typing import Dict, List, Set, Optional, Tuple
from dataclasses import dataclass, field
from enum import Enum
import requests
from collections import defaultdict, deque

sys.path.append('/Users/toshan/PycharmProjects/Orion')

from shared.config import config
import pymongo
import redis
import structlog

logger = structlog.get_logger("ActiveMonitor")


class AlertLevel(Enum):
    """Alert severity levels"""
    INFO = "info"
    WARNING = "warning"
    CRITICAL = "critical"
    EMERGENCY = "emergency"


class OrderState(Enum):
    """Order states for monitoring"""
    PENDING = "pending"
    SUBMITTED = "submitted"
    PARTIALLY_FILLED = "partially_filled"
    FILLED = "filled"
    CANCELLED = "cancelled"
    REJECTED = "rejected"
    STUCK = "stuck"  # Not progressing as expected
    AT_RISK = "at_risk"  # Needs intervention


@dataclass
class MonitoredOrder:
    """Order being actively monitored"""
    uuid: str
    symbol: str
    side: str
    quantity: int
    filled_quantity: int = 0
    remaining_quantity: int = 0
    avg_fill_price: float = 0.0
    
    # Timing
    created_at: int = field(default_factory=lambda: time.time_ns())
    last_update: int = field(default_factory=lambda: time.time_ns())
    expected_fill_time_ms: float = 5000  # Expected time to fill
    
    # State
    state: OrderState = OrderState.PENDING
    ib_order_id: Optional[int] = None
    parent_order_id: Optional[str] = None
    
    # Monitoring metrics
    fill_rate: float = 0.0  # Shares per second
    time_since_last_fill_ms: float = 0.0
    stuck_counter: int = 0  # How many checks without progress
    
    # Alerts
    alerts: List[Dict] = field(default_factory=list)
    needs_intervention: bool = False
    cancel_requested: bool = False
    
    def update_fill(self, filled: int, price: float):
        """Update fill information"""
        self.filled_quantity = filled
        self.remaining_quantity = self.quantity - filled
        self.avg_fill_price = price
        self.last_update = time.time_ns()
        
        if filled == self.quantity:
            self.state = OrderState.FILLED
        elif filled > 0:
            self.state = OrderState.PARTIALLY_FILLED
    
    def calculate_fill_rate(self) -> float:
        """Calculate current fill rate"""
        if self.filled_quantity == 0:
            return 0.0
        
        elapsed_ms = (time.time_ns() - self.created_at) / 1_000_000
        if elapsed_ms > 0:
            return (self.filled_quantity / elapsed_ms) * 1000  # Shares per second
        return 0.0
    
    def is_stuck(self) -> bool:
        """Check if order appears stuck"""
        # No fills for too long
        time_since_last_ms = (time.time_ns() - self.last_update) / 1_000_000
        
        if self.state == OrderState.SUBMITTED and time_since_last_ms > 30000:  # 30 seconds
            return True
        
        if self.state == OrderState.PARTIALLY_FILLED and time_since_last_ms > 60000:  # 1 minute
            return True
        
        # Very slow fill rate
        if self.fill_rate > 0 and self.fill_rate < 0.1:  # Less than 0.1 shares/second
            return True
        
        return False
    
    def should_cancel(self) -> bool:
        """Determine if order should be cancelled"""
        # Already cancelled or filled
        if self.state in [OrderState.CANCELLED, OrderState.FILLED, OrderState.REJECTED]:
            return False
        
        # Stuck for too long
        if self.stuck_counter > 5:  # Stuck for 5 check cycles
            return True
        
        # Taking way too long
        elapsed_ms = (time.time_ns() - self.created_at) / 1_000_000
        if elapsed_ms > self.expected_fill_time_ms * 3:  # 3x expected time
            return True
        
        # Manual intervention requested
        if self.needs_intervention and self.cancel_requested:
            return True
        
        return False


class ActiveMonitor:
    """Active monitoring system for orders and positions"""
    
    def __init__(self):
        # Order tracking
        self.monitored_orders: Dict[str, MonitoredOrder] = {}
        self.completed_orders: deque = deque(maxlen=1000)  # Keep last 1000
        
        # Position tracking
        self.positions: Dict[str, Dict] = {}  # symbol -> position info
        self.position_limits: Dict[str, int] = {}  # symbol -> max position
        
        # Performance metrics
        self.metrics = {
            "orders_monitored": 0,
            "orders_completed": 0,
            "orders_cancelled": 0,
            "orders_stuck": 0,
            "interventions": 0,
            "alerts_raised": defaultdict(int)
        }
        
        # Alert management
        self.active_alerts: List[Dict] = []
        self.alert_history: deque = deque(maxlen=1000)
        
        # Service connections
        self.services = {
            "oms": "http://localhost:8000",
            "sor": "http://localhost:8001",
            "position": "http://localhost:8002",
            "tca": "http://localhost:8003"
        }
        
        # Redis for real-time state
        self.redis_client = redis.Redis(
            host=config.redis.host,
            port=config.redis.port,
            decode_responses=True
        )
        
        # MongoDB for persistence
        self.mongo_client = pymongo.MongoClient(config.mongo.connection_string)
        self.db = self.mongo_client[config.mongo.database]
        self.monitoring_collection = self.db["monitoring"]
        self.alerts_collection = self.db["alerts"]
        
        # Monitoring threads
        self.monitoring_active = False
        self.monitor_thread = None
        self.position_thread = None
        self.alert_thread = None
        
        # Check intervals
        self.order_check_interval = 1.0  # Check orders every second
        self.position_check_interval = 2.0  # Check positions every 2 seconds
        self.alert_check_interval = 5.0  # Process alerts every 5 seconds
    
    def start_monitoring(self):
        """Start all monitoring threads"""
        self.monitoring_active = True
        
        # Start order monitoring
        self.monitor_thread = threading.Thread(target=self._monitor_orders_loop)
        self.monitor_thread.daemon = True
        self.monitor_thread.start()
        
        # Start position monitoring
        self.position_thread = threading.Thread(target=self._monitor_positions_loop)
        self.position_thread.daemon = True
        self.position_thread.start()
        
        # Start alert processing
        self.alert_thread = threading.Thread(target=self._process_alerts_loop)
        self.alert_thread.daemon = True
        self.alert_thread.start()
        
        logger.info("Active monitoring started")
    
    def stop_monitoring(self):
        """Stop all monitoring threads"""
        self.monitoring_active = False
        if self.monitor_thread:
            self.monitor_thread.join(timeout=5)
        if self.position_thread:
            self.position_thread.join(timeout=5)
        if self.alert_thread:
            self.alert_thread.join(timeout=5)
        logger.info("Active monitoring stopped")
    
    def add_order(self, uuid: str, symbol: str, side: str, quantity: int,
                  ib_order_id: Optional[int] = None):
        """Add order for monitoring"""
        if uuid not in self.monitored_orders:
            order = MonitoredOrder(
                uuid=uuid,
                symbol=symbol,
                side=side,
                quantity=quantity,
                ib_order_id=ib_order_id,
                remaining_quantity=quantity
            )
            
            self.monitored_orders[uuid] = order
            self.metrics["orders_monitored"] += 1
            
            # Store in Redis for real-time access
            self.redis_client.hset(
                f"order:{uuid}",
                mapping={
                    "symbol": symbol,
                    "side": side,
                    "quantity": quantity,
                    "state": OrderState.PENDING.value,
                    "created_at": time.time_ns()
                }
            )
            
            logger.info(f"Added order {uuid} for monitoring", 
                       symbol=symbol, side=side, quantity=quantity)
    
    def _monitor_orders_loop(self):
        """Main loop for monitoring orders"""
        while self.monitoring_active:
            try:
                self._check_all_orders()
                time.sleep(self.order_check_interval)
            except Exception as e:
                logger.error(f"Error in order monitoring: {e}")
                time.sleep(5)
    
    def _check_all_orders(self):
        """Check status of all monitored orders"""
        orders_to_remove = []
        
        for uuid, order in self.monitored_orders.items():
            try:
                # Get current status from SOR
                if order.ib_order_id:
                    status = self._get_order_status(order.ib_order_id)
                    
                    if status:
                        # Update fill information
                        filled = status.get("filled", 0)
                        if filled != order.filled_quantity:
                            order.update_fill(
                                filled,
                                status.get("avg_fill_price", 0)
                            )
                            logger.info(f"Order {uuid} fill update", 
                                      filled=filled, remaining=order.remaining_quantity)
                        
                        # Check order state
                        ib_status = status.get("status", "").upper()
                        if ib_status == "FILLED":
                            order.state = OrderState.FILLED
                            orders_to_remove.append(uuid)
                            self._handle_order_completed(order)
                        elif ib_status == "CANCELLED":
                            order.state = OrderState.CANCELLED
                            orders_to_remove.append(uuid)
                            self._handle_order_cancelled(order)
                        elif ib_status in ["REJECTED", "ERROR"]:
                            order.state = OrderState.REJECTED
                            orders_to_remove.append(uuid)
                            self._handle_order_rejected(order)
                
                # Check if order is stuck
                if order.is_stuck():
                    order.stuck_counter += 1
                    order.state = OrderState.STUCK
                    
                    if order.stuck_counter == 1:  # First time stuck
                        self._raise_alert(
                            AlertLevel.WARNING,
                            f"Order {uuid} appears stuck",
                            {
                                "uuid": uuid,
                                "symbol": order.symbol,
                                "filled": order.filled_quantity,
                                "remaining": order.remaining_quantity,
                                "time_since_update_ms": (time.time_ns() - order.last_update) / 1_000_000
                            }
                        )
                    
                    # Check if should cancel
                    if order.should_cancel():
                        self._cancel_order(order)
                        self.metrics["interventions"] += 1
                else:
                    order.stuck_counter = 0  # Reset if not stuck
                
                # Calculate fill rate
                order.fill_rate = order.calculate_fill_rate()
                
                # Check for slow fills
                if order.fill_rate > 0 and order.fill_rate < 1.0:  # Less than 1 share/second
                    if order.state == OrderState.PARTIALLY_FILLED:
                        self._raise_alert(
                            AlertLevel.INFO,
                            f"Slow fill rate for {uuid}",
                            {
                                "uuid": uuid,
                                "symbol": order.symbol,
                                "fill_rate": order.fill_rate,
                                "filled": order.filled_quantity,
                                "remaining": order.remaining_quantity
                            }
                        )
                
            except Exception as e:
                logger.error(f"Error checking order {uuid}: {e}")
        
        # Remove completed orders
        for uuid in orders_to_remove:
            completed = self.monitored_orders.pop(uuid)
            self.completed_orders.append(completed)
            self.metrics["orders_completed"] += 1
            
            # Clean up Redis
            self.redis_client.delete(f"order:{uuid}")
    
    def _monitor_positions_loop(self):
        """Monitor positions for risk"""
        while self.monitoring_active:
            try:
                self._check_all_positions()
                time.sleep(self.position_check_interval)
            except Exception as e:
                logger.error(f"Error in position monitoring: {e}")
                time.sleep(5)
    
    def _check_all_positions(self):
        """Check all positions for risk"""
        try:
            # Get positions from Position Manager
            response = requests.get(
                f"{self.services['position']}/api/v1/positions",
                timeout=2
            )
            
            if response.status_code == 200:
                positions = response.json()
                
                for symbol, position in positions.items():
                    self.positions[symbol] = position
                    
                    # Check position limits
                    if symbol in self.position_limits:
                        limit = self.position_limits[symbol]
                        current = position.get("quantity", 0)
                        
                        if abs(current) > limit:
                            self._raise_alert(
                                AlertLevel.CRITICAL,
                                f"Position limit exceeded for {symbol}",
                                {
                                    "symbol": symbol,
                                    "current_position": current,
                                    "limit": limit,
                                    "excess": abs(current) - limit
                                }
                            )
                    
                    # Check P&L
                    unrealized_pnl = position.get("unrealized_pnl", 0)
                    if unrealized_pnl < -1000:  # Loss > $1000
                        self._raise_alert(
                            AlertLevel.WARNING,
                            f"Large unrealized loss for {symbol}",
                            {
                                "symbol": symbol,
                                "position": position.get("quantity", 0),
                                "unrealized_pnl": unrealized_pnl,
                                "avg_cost": position.get("avg_cost", 0)
                            }
                        )
                    
                    # Check concentration
                    total_value = position.get("quantity", 0) * position.get("current_price", 0)
                    if total_value > 100000:  # Position > $100k
                        self._raise_alert(
                            AlertLevel.INFO,
                            f"Large position concentration in {symbol}",
                            {
                                "symbol": symbol,
                                "position": position.get("quantity", 0),
                                "total_value": total_value
                            }
                        )
        
        except Exception as e:
            logger.error(f"Error checking positions: {e}")
    
    def _process_alerts_loop(self):
        """Process and escalate alerts"""
        while self.monitoring_active:
            try:
                self._process_active_alerts()
                time.sleep(self.alert_check_interval)
            except Exception as e:
                logger.error(f"Error processing alerts: {e}")
                time.sleep(5)
    
    def _process_active_alerts(self):
        """Process active alerts and take action"""
        current_time = time.time_ns()
        
        alerts_to_escalate = []
        for alert in self.active_alerts:
            # Check alert age
            age_ms = (current_time - alert["timestamp_ns"]) / 1_000_000
            
            # Escalate if not resolved
            if alert["level"] == AlertLevel.WARNING.value and age_ms > 60000:  # 1 minute
                alerts_to_escalate.append(alert)
            elif alert["level"] == AlertLevel.CRITICAL.value and age_ms > 30000:  # 30 seconds
                self._trigger_emergency_action(alert)
        
        # Handle escalations
        for alert in alerts_to_escalate:
            logger.warning(f"Escalating alert: {alert['message']}")
            # Could send notifications, emails, etc.
    
    def _get_order_status(self, ib_order_id: int) -> Optional[Dict]:
        """Get order status from SOR"""
        try:
            response = requests.get(
                f"{self.services['sor']}/api/v1/order/{ib_order_id}/status",
                timeout=2
            )
            if response.status_code == 200:
                return response.json()
        except Exception as e:
            logger.error(f"Error getting order status: {e}")
        return None
    
    def _cancel_order(self, order: MonitoredOrder):
        """Cancel a stuck or problematic order"""
        logger.warning(f"Cancelling order {order.uuid}", 
                      symbol=order.symbol, 
                      filled=order.filled_quantity,
                      remaining=order.remaining_quantity)
        
        try:
            # Send cancel request to SOR
            response = requests.post(
                f"{self.services['sor']}/api/v1/order/{order.ib_order_id}/cancel",
                timeout=5
            )
            
            if response.status_code == 200:
                order.cancel_requested = True
                self.metrics["orders_cancelled"] += 1
                
                # Log cancellation
                self._log_event("order_cancelled", {
                    "uuid": order.uuid,
                    "symbol": order.symbol,
                    "reason": "stuck_or_slow",
                    "filled": order.filled_quantity,
                    "remaining": order.remaining_quantity
                })
        except Exception as e:
            logger.error(f"Error cancelling order: {e}")
    
    def _handle_order_completed(self, order: MonitoredOrder):
        """Handle completed order"""
        logger.info(f"Order {order.uuid} completed", 
                   symbol=order.symbol,
                   quantity=order.quantity,
                   avg_price=order.avg_fill_price)
        
        # Calculate final metrics
        total_time_ms = (time.time_ns() - order.created_at) / 1_000_000
        
        # Log completion
        self._log_event("order_completed", {
            "uuid": order.uuid,
            "symbol": order.symbol,
            "side": order.side,
            "quantity": order.quantity,
            "avg_fill_price": order.avg_fill_price,
            "total_time_ms": total_time_ms,
            "fill_rate": order.fill_rate
        })
    
    def _handle_order_cancelled(self, order: MonitoredOrder):
        """Handle cancelled order"""
        logger.info(f"Order {order.uuid} cancelled",
                   symbol=order.symbol,
                   filled=order.filled_quantity,
                   cancelled=order.remaining_quantity)
        
        self._log_event("order_cancelled_confirmed", {
            "uuid": order.uuid,
            "symbol": order.symbol,
            "filled": order.filled_quantity,
            "cancelled": order.remaining_quantity
        })
    
    def _handle_order_rejected(self, order: MonitoredOrder):
        """Handle rejected order"""
        logger.error(f"Order {order.uuid} rejected", symbol=order.symbol)
        
        self._raise_alert(
            AlertLevel.CRITICAL,
            f"Order {order.uuid} rejected",
            {
                "uuid": order.uuid,
                "symbol": order.symbol,
                "side": order.side,
                "quantity": order.quantity
            }
        )
    
    def _raise_alert(self, level: AlertLevel, message: str, details: Dict = None):
        """Raise an alert"""
        alert = {
            "timestamp_ns": time.time_ns(),
            "timestamp": datetime.utcnow().isoformat(),
            "level": level.value,
            "message": message,
            "details": details or {}
        }
        
        self.active_alerts.append(alert)
        self.alert_history.append(alert)
        self.metrics["alerts_raised"][level.value] += 1
        
        # Store in MongoDB
        try:
            self.alerts_collection.insert_one(alert)
        except:
            pass
        
        # Log based on severity
        if level == AlertLevel.EMERGENCY:
            logger.error(f"EMERGENCY: {message}", **details)
        elif level == AlertLevel.CRITICAL:
            logger.error(f"CRITICAL: {message}", **details)
        elif level == AlertLevel.WARNING:
            logger.warning(f"WARNING: {message}", **details)
        else:
            logger.info(f"INFO: {message}", **details)
    
    def _trigger_emergency_action(self, alert: Dict):
        """Take emergency action for critical alerts"""
        logger.error(f"EMERGENCY ACTION TRIGGERED: {alert['message']}")
        
        # Could implement:
        # - Kill switch activation
        # - Cancel all orders
        # - Flatten all positions
        # - Send notifications
        
        self.metrics["interventions"] += 1
    
    def _log_event(self, event_type: str, details: Dict):
        """Log event to MongoDB"""
        try:
            self.monitoring_collection.insert_one({
                "timestamp_ns": time.time_ns(),
                "timestamp": datetime.utcnow().isoformat(),
                "event_type": event_type,
                "details": details
            })
        except Exception as e:
            logger.error(f"Error logging event: {e}")
    
    def get_monitoring_status(self) -> Dict:
        """Get current monitoring status"""
        return {
            "active": self.monitoring_active,
            "monitored_orders": len(self.monitored_orders),
            "completed_orders": len(self.completed_orders),
            "active_alerts": len(self.active_alerts),
            "positions": len(self.positions),
            "metrics": dict(self.metrics),
            "orders": {
                uuid: {
                    "symbol": order.symbol,
                    "side": order.side,
                    "quantity": order.quantity,
                    "filled": order.filled_quantity,
                    "remaining": order.remaining_quantity,
                    "state": order.state.value,
                    "fill_rate": order.fill_rate,
                    "stuck_counter": order.stuck_counter,
                    "alerts": len(order.alerts)
                }
                for uuid, order in self.monitored_orders.items()
            }
        }
    
    def get_order_details(self, uuid: str) -> Optional[Dict]:
        """Get detailed information about an order"""
        if uuid in self.monitored_orders:
            order = self.monitored_orders[uuid]
            return {
                "uuid": order.uuid,
                "symbol": order.symbol,
                "side": order.side,
                "quantity": order.quantity,
                "filled_quantity": order.filled_quantity,
                "remaining_quantity": order.remaining_quantity,
                "avg_fill_price": order.avg_fill_price,
                "state": order.state.value,
                "ib_order_id": order.ib_order_id,
                "fill_rate": order.fill_rate,
                "time_since_last_fill_ms": (time.time_ns() - order.last_update) / 1_000_000,
                "stuck_counter": order.stuck_counter,
                "needs_intervention": order.needs_intervention,
                "cancel_requested": order.cancel_requested,
                "alerts": order.alerts,
                "created_at": datetime.fromtimestamp(order.created_at / 1e9).isoformat(),
                "last_update": datetime.fromtimestamp(order.last_update / 1e9).isoformat()
            }
        
        # Check completed orders
        for order in self.completed_orders:
            if order.uuid == uuid:
                return {
                    "uuid": order.uuid,
                    "status": "COMPLETED",
                    "final_state": order.state.value,
                    "filled_quantity": order.filled_quantity,
                    "avg_fill_price": order.avg_fill_price
                }
        
        return None


# FastAPI endpoints
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

app = FastAPI(title="Active Monitoring Service", version="1.0.0")
monitor = ActiveMonitor()


class AddOrderRequest(BaseModel):
    uuid: str
    symbol: str
    side: str
    quantity: int
    ib_order_id: Optional[int] = None


@app.on_event("startup")
async def startup():
    """Start monitoring on service startup"""
    monitor.start_monitoring()
    logger.info("Active Monitoring Service started")


@app.on_event("shutdown")
async def shutdown():
    """Stop monitoring on service shutdown"""
    monitor.stop_monitoring()
    logger.info("Active Monitoring Service stopped")


@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {
        "service": "Active Monitoring",
        "status": "healthy",
        "monitoring_active": monitor.monitoring_active,
        "timestamp": datetime.utcnow().isoformat()
    }


@app.post("/api/v1/monitor/order")
async def add_order_for_monitoring(request: AddOrderRequest):
    """Add order for active monitoring"""
    monitor.add_order(
        uuid=request.uuid,
        symbol=request.symbol,
        side=request.side,
        quantity=request.quantity,
        ib_order_id=request.ib_order_id
    )
    
    return {
        "success": True,
        "message": f"Order {request.uuid} added for monitoring"
    }


@app.get("/api/v1/monitor/status")
async def get_monitoring_status():
    """Get current monitoring status"""
    return monitor.get_monitoring_status()


@app.get("/api/v1/monitor/order/{uuid}")
async def get_order_monitoring_details(uuid: str):
    """Get monitoring details for specific order"""
    details = monitor.get_order_details(uuid)
    if details:
        return details
    raise HTTPException(status_code=404, detail=f"Order {uuid} not found")


@app.get("/api/v1/monitor/alerts")
async def get_active_alerts():
    """Get all active alerts"""
    return {
        "active_alerts": monitor.active_alerts,
        "alert_counts": dict(monitor.metrics["alerts_raised"])
    }


@app.get("/api/v1/monitor/positions")
async def get_monitored_positions():
    """Get all monitored positions"""
    return monitor.positions


@app.post("/api/v1/monitor/position_limit")
async def set_position_limit(symbol: str, limit: int):
    """Set position limit for a symbol"""
    monitor.position_limits[symbol] = limit
    return {
        "success": True,
        "message": f"Position limit for {symbol} set to {limit}"
    }


def run_standalone():
    """Run as standalone service"""
    import uvicorn
    print("="*60)
    print("Starting Active Monitoring Service")
    print("HTTP API: http://localhost:8004")
    print("="*60)
    
    uvicorn.run(
        app,
        host="0.0.0.0",
        port=8004,
        log_level="info"
    )


if __name__ == "__main__":
    run_standalone()