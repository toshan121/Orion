#!/usr/bin/env python3
"""
EXECUTION PLAN PERSISTENCE SERVICE
Saves complete execution lifecycle to MongoDB
Tracks: Signal -> OMS -> Risk -> SOR -> Broker -> Fills -> Slippage
"""

import os
from datetime import datetime
from typing import Dict, Any, Optional, List
from pymongo import MongoClient
from pymongo.errors import ConnectionFailure
import structlog
from dataclasses import asdict
import json

from shared.kafka_base import KafkaService
from shared.config import config
from shared.models import (
    TradeSignal, OrderIntent, RiskCheckedOrder, 
    ExecutionOrder, BrokerEvent, EventType
)


class ExecutionPersistence(KafkaService):
    """
    Persists complete execution lifecycle to MongoDB.
    Subscribes to all relevant Kafka topics and stores execution plans.
    """
    
    def __init__(self):
        super().__init__(
            service_name="ExecutionPersistence",
            consumer_topics=[
                "trade-signals",
                "oms-order-intents", 
                "risk-checked-orders",
                "execution-orders",
                "broker-events",
                "portfolio-updates",
                "monitoring-logs"
            ]
        )
        
        self.logger = structlog.get_logger("ExecutionPersistence")
        
        # MongoDB connection
        self.mongo_client = None
        self.db = None
        self.execution_plans = None  # Collection
        self.trades = None  # Collection
        self.slippage_metrics = None  # Collection
        
        # Track execution plans in memory
        self.active_plans = {}  # parent_order_id -> execution_plan
        
        # Connect to MongoDB
        self._connect_mongodb()
    
    def _connect_mongodb(self):
        """Connect to MongoDB"""
        try:
            # Get MongoDB URI from config or environment
            mongo_uri = os.environ.get('MONGODB_URI', 'mongodb://localhost:27017/')
            
            self.mongo_client = MongoClient(mongo_uri)
            # Test connection
            self.mongo_client.admin.command('ping')
            
            # Get database
            self.db = self.mongo_client.orion_trading
            
            # Get collections
            self.execution_plans = self.db.execution_plans
            self.trades = self.db.trades
            self.slippage_metrics = self.db.slippage_metrics
            
            # Create indexes for performance
            self.execution_plans.create_index("parent_order_id", unique=True)
            self.execution_plans.create_index("created_at")
            self.execution_plans.create_index("status")
            
            self.trades.create_index("parent_order_id")
            self.trades.create_index("execution_time")
            
            self.logger.info(f"Connected to MongoDB at {mongo_uri}")
            
        except ConnectionFailure as e:
            self.logger.error(f"Failed to connect to MongoDB: {e}")
            raise
    
    def handle_message(self, topic: str, message: Dict[str, Any]):
        """Handle messages from Kafka topics"""
        try:
            if topic == "trade-signals":
                self._handle_trade_signal(message)
            elif topic == "oms-order-intents":
                self._handle_order_intent(message)
            elif topic == "risk-checked-orders":
                self._handle_risk_checked(message)
            elif topic == "execution-orders":
                self._handle_execution_order(message)
            elif topic == "broker-events":
                self._handle_broker_event(message)
            elif topic == "portfolio-updates":
                self._handle_portfolio_update(message)
                
        except Exception as e:
            self.logger.error(f"Failed to handle {topic} message: {e}")
    
    def _handle_trade_signal(self, message: Dict):
        """Handle new trade signal - start of execution plan"""
        signal = TradeSignal(**message)
        
        # Create new execution plan
        execution_plan = {
            "parent_order_id": None,  # Will be set by OMS
            "signal_id": signal.signal_id,
            "created_at": datetime.utcnow(),
            "status": "SIGNAL_RECEIVED",
            "symbol": signal.symbol,
            "side": signal.side,
            "signal_strength": signal.signal_strength,
            "strategy_id": signal.strategy_id,
            
            # Lifecycle stages
            "signal": message,
            "order_intent": None,
            "risk_check": None,
            "execution_order": None,
            "broker_events": [],
            "fills": [],
            
            # Metrics
            "total_quantity": 0,
            "filled_quantity": 0,
            "average_fill_price": 0,
            "arrival_price": None,  # Price when signal generated
            "slippage_bps": None,
            "total_commission": 0,
            "execution_time_ms": None,
            
            # Timestamps
            "signal_time": signal.timestamp_utc,
            "oms_time": None,
            "risk_time": None,
            "sor_time": None,
            "first_fill_time": None,
            "last_fill_time": None
        }
        
        # Store in MongoDB
        self.execution_plans.insert_one(execution_plan)
        self.logger.info(f"Created execution plan for signal {signal.signal_id}")
    
    def _handle_order_intent(self, message: Dict):
        """Handle order intent from OMS"""
        intent = OrderIntent(**message)
        
        # Update execution plan
        update = {
            "$set": {
                "parent_order_id": intent.parent_order_id,
                "order_intent": message,
                "total_quantity": intent.total_quantity,
                "status": "OMS_PROCESSED",
                "oms_time": intent.timestamp_utc
            }
        }
        
        # Find by parent_order_id or create if needed
        result = self.execution_plans.update_one(
            {"parent_order_id": intent.parent_order_id},
            update,
            upsert=True
        )
        
        # Track in memory
        self.active_plans[intent.parent_order_id] = intent.parent_order_id
        
        self.logger.info(f"Updated execution plan with OMS intent: {intent.parent_order_id}")
    
    def _handle_risk_checked(self, message: Dict):
        """Handle risk check result"""
        risk_order = RiskCheckedOrder(**message)
        
        # Update execution plan
        update = {
            "$set": {
                "risk_check": message,
                "status": risk_order.risk_check_status,
                "risk_time": risk_order.timestamp_utc
            }
        }
        
        if risk_order.risk_check_status == "REJECTED":
            update["$set"]["rejection_reason"] = risk_order.rejection_reason
            update["$set"]["status"] = "RISK_REJECTED"
        
        self.execution_plans.update_one(
            {"parent_order_id": risk_order.parent_order_id},
            update
        )
        
        self.logger.info(f"Risk check {risk_order.risk_check_status} for {risk_order.parent_order_id}")
    
    def _handle_execution_order(self, message: Dict):
        """Handle execution order sent to broker"""
        exec_order = ExecutionOrder(**message)
        
        # Update execution plan
        update = {
            "$set": {
                "execution_order": message,
                "status": "SENT_TO_BROKER",
                "sor_time": exec_order.timestamp_utc,
                "child_order_id": exec_order.child_order_id
            }
        }
        
        self.execution_plans.update_one(
            {"parent_order_id": exec_order.parent_order_id},
            update
        )
        
        self.logger.info(f"Execution order sent for {exec_order.parent_order_id}")
    
    def _handle_broker_event(self, message: Dict):
        """Handle broker events (fills, status updates, errors)"""
        event = BrokerEvent(**message)
        
        # Add to broker events list
        update = {
            "$push": {"broker_events": message}
        }
        
        # Handle specific event types
        if event.event_type == EventType.FILL:
            # Extract fill data
            fill_data = event.data
            fill = {
                "timestamp": datetime.utcnow(),
                "symbol": fill_data.get("symbol"),
                "side": fill_data.get("side"),
                "quantity": fill_data.get("fill_quantity", 0),
                "price": fill_data.get("fill_price", 0),
                "commission": fill_data.get("commission", 0)
            }
            
            update["$push"]["fills"] = fill
            update["$inc"] = {
                "filled_quantity": fill["quantity"],
                "total_commission": fill["commission"]
            }
            
            # Update average fill price
            # This needs special handling to calculate weighted average
            self._update_average_fill_price(event.parent_order_id, fill)
            
            # Set first/last fill times
            update["$setOnInsert"] = {"first_fill_time": datetime.utcnow()}
            update["$set"] = {"last_fill_time": datetime.utcnow()}
            
            # Also save to trades collection
            trade = {
                "parent_order_id": event.parent_order_id,
                "child_order_id": event.child_order_id,
                "execution_time": datetime.utcnow(),
                **fill
            }
            self.trades.insert_one(trade)
            
        elif event.event_type == EventType.ORDER_STATUS:
            status = event.data.get("status", "")
            if status == "Filled":
                update["$set"]["status"] = "FILLED"
                self._calculate_slippage(event.parent_order_id)
            elif status == "Cancelled":
                update["$set"]["status"] = "CANCELLED"
            
        elif event.event_type == EventType.ERROR:
            update["$set"]["status"] = "ERROR"
            update["$set"]["error"] = event.data
        
        self.execution_plans.update_one(
            {"parent_order_id": event.parent_order_id},
            update
        )
    
    def _update_average_fill_price(self, parent_order_id: str, fill: Dict):
        """Update weighted average fill price"""
        # Get current execution plan
        plan = self.execution_plans.find_one({"parent_order_id": parent_order_id})
        if not plan:
            return
        
        current_filled = plan.get("filled_quantity", 0)
        current_avg = plan.get("average_fill_price", 0)
        
        new_qty = fill["quantity"]
        new_price = fill["price"]
        
        # Calculate weighted average
        total_value = (current_filled * current_avg) + (new_qty * new_price)
        total_qty = current_filled + new_qty
        
        if total_qty > 0:
            new_avg = total_value / total_qty
            
            self.execution_plans.update_one(
                {"parent_order_id": parent_order_id},
                {"$set": {"average_fill_price": new_avg}}
            )
    
    def _calculate_slippage(self, parent_order_id: str):
        """Calculate slippage metrics when order completes"""
        plan = self.execution_plans.find_one({"parent_order_id": parent_order_id})
        if not plan:
            return
        
        # Get arrival price (price when signal was generated)
        signal = plan.get("signal", {})
        arrival_price = signal.get("market_context", {}).get("last_price")
        
        if not arrival_price:
            return
        
        avg_fill = plan.get("average_fill_price", 0)
        if avg_fill == 0:
            return
        
        # Calculate slippage in basis points
        side = plan.get("side", "BUY")
        if side == "BUY":
            slippage_bps = ((avg_fill / arrival_price) - 1) * 10000
        else:
            slippage_bps = (1 - (avg_fill / arrival_price)) * 10000
        
        # Calculate execution time
        signal_time = plan.get("signal_time")
        last_fill_time = plan.get("last_fill_time")
        
        if signal_time and last_fill_time:
            exec_time_ms = (last_fill_time - signal_time).total_seconds() * 1000
        else:
            exec_time_ms = None
        
        # Update execution plan
        self.execution_plans.update_one(
            {"parent_order_id": parent_order_id},
            {
                "$set": {
                    "slippage_bps": slippage_bps,
                    "execution_time_ms": exec_time_ms,
                    "arrival_price": arrival_price
                }
            }
        )
        
        # Save to slippage metrics collection
        self.slippage_metrics.insert_one({
            "parent_order_id": parent_order_id,
            "timestamp": datetime.utcnow(),
            "symbol": plan.get("symbol"),
            "side": side,
            "quantity": plan.get("filled_quantity"),
            "arrival_price": arrival_price,
            "average_fill_price": avg_fill,
            "slippage_bps": slippage_bps,
            "execution_time_ms": exec_time_ms,
            "strategy_id": plan.get("strategy_id")
        })
        
        self.logger.info(f"Slippage for {parent_order_id}: {slippage_bps:.2f} bps")
    
    def get_execution_plan(self, parent_order_id: str) -> Optional[Dict]:
        """Get complete execution plan by parent order ID"""
        return self.execution_plans.find_one({"parent_order_id": parent_order_id})
    
    def get_recent_executions(self, limit: int = 100) -> List[Dict]:
        """Get recent execution plans"""
        cursor = self.execution_plans.find().sort("created_at", -1).limit(limit)
        return list(cursor)
    
    def get_slippage_stats(self, symbol: Optional[str] = None) -> Dict:
        """Get slippage statistics"""
        query = {}
        if symbol:
            query["symbol"] = symbol
        
        pipeline = [
            {"$match": query},
            {
                "$group": {
                    "_id": "$symbol",
                    "avg_slippage_bps": {"$avg": "$slippage_bps"},
                    "max_slippage_bps": {"$max": "$slippage_bps"},
                    "min_slippage_bps": {"$min": "$slippage_bps"},
                    "total_trades": {"$sum": 1},
                    "total_volume": {"$sum": "$quantity"}
                }
            }
        ]
        
        result = list(self.slippage_metrics.aggregate(pipeline))
        return {r["_id"]: r for r in result}
    
    def stop(self):
        """Stop the service"""
        super().stop()
        
        # Close MongoDB connection
        if self.mongo_client:
            self.mongo_client.close()
            self.logger.info("Closed MongoDB connection")


def main():
    """Main entry point"""
    service = ExecutionPersistence()
    
    # Create required Kafka topics
    service.create_topics([
        "trade-signals",
        "oms-order-intents",
        "risk-checked-orders",
        "execution-orders",
        "broker-events",
        "portfolio-updates",
        "monitoring-logs"
    ])
    
    # Start service
    service.start()


if __name__ == "__main__":
    main()