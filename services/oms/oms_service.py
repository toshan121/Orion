#!/usr/bin/env python3
"""
Order Management Service (OMS)
Lean implementation - receives signals, creates orders, stores in MongoDB.
No over-engineering, just what's needed.
Now with Redis pub/sub integration!
"""

import sys
import uuid
import json
import threading
from datetime import datetime
from typing import Dict, Any, Optional, List

sys.path.append('/Users/toshan/PycharmProjects/Orion')

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
import pymongo
import uvicorn
import redis

from shared.config import config
from shared.models import TradeSignal, OrderIntent, OrderStatus, Side


# FastAPI app
app = FastAPI(title="Orion OMS", version="1.0.0")

# MongoDB connection (direct, no abstraction)
mongo_client = None
db = None
orders_collection = None

# Redis connection for pub/sub
redis_client = None
redis_subscriber = None
subscriber_thread = None


class MarketContext(BaseModel):
    """Market data context from alpha"""
    bid: float
    ask: float
    bid_size: int
    ask_size: int
    last_price: float
    last_size: int
    timestamp: str
    recent_trades: Optional[List[Dict]] = None  # Last few trades
    recent_quotes: Optional[List[Dict]] = None  # Last few quotes
    daily_volume: Optional[int] = None
    daily_vwap: Optional[float] = None

class SignalRequest(BaseModel):
    """HTTP request for trade signal with market context"""
    signal_id: Optional[str] = None  # Unique signal ID
    trace_id: Optional[str] = None  # Trace ID for lifecycle tracking
    strategy_id: str
    symbol: str
    side: str  # "BUY" or "SELL"
    signal_strength: float = Field(ge=0.0, le=1.0)
    quantity: Optional[int] = None  # Explicit quantity for testing
    order_type_hint: Optional[str] = None  # "MARKET", "LIMIT", "EOD_ACCELERATION"
    algorithm_hint: Optional[str] = None  # Specific algorithm to use
    urgency: Optional[str] = None  # "high", "medium", "low"
    price_hint: Optional[float] = None  # Target price from alpha
    market_context: Optional[MarketContext] = None  # Market data that alpha used
    use_market_data: bool = False  # Whether SOR should fetch current prices (for testing)
    callback_url: Optional[str] = None  # URL to callback when complete


def get_position_size(symbol: str, signal_strength: float, urgency: str = 'medium') -> int:
    """
    Institutional-grade position sizing for intraday trading.
    Uses Kelly Criterion-inspired sizing with risk limits.
    """
    # Base parameters from config
    base_size = config.system.test_order_size if config.system.test_mode else 25
    max_size = config.risk.max_order_size
    
    # Adjust base for urgency (intraday needs speed)
    urgency_multiplier = {
        'high': 1.5,    # Urgent signal, take bigger position
        'medium': 1.0,  # Normal
        'low': 0.5      # Patient, smaller position
    }.get(urgency, 1.0)
    
    # Kelly-inspired sizing: f = (p*b - q)/b
    # Where p = probability of win (signal_strength)
    # b = win/loss ratio (assumed 1:1 for intraday)
    # q = 1-p
    kelly_fraction = (signal_strength - (1 - signal_strength)) / 1
    kelly_fraction = max(0, min(kelly_fraction, 0.25))  # Cap at 25% Kelly
    
    # Calculate position
    size = int(base_size * (1 + kelly_fraction * 2) * urgency_multiplier)
    
    # Apply limits
    return min(size, max_size)


def handle_redis_signals():
    """Background thread to handle Redis signals"""
    global redis_subscriber
    
    try:
        # Subscribe to signals channel
        redis_subscriber.subscribe('orion:signals')
        print("📡 Subscribed to Redis channel: orion:signals")
        
        for message in redis_subscriber.listen():
            if message['type'] == 'message':
                try:
                    # Parse signal
                    data = json.loads(message['data'])
                    signal_data = data.get('data', {})
                    
                    print(f"📨 Received signal from Redis: {signal_data.get('signal_id')}")
                    
                    # Process signal (same as HTTP endpoint)
                    process_signal(signal_data)
                    
                except Exception as e:
                    print(f"❌ Error processing Redis signal: {e}")
                    
    except Exception as e:
        print(f"❌ Redis subscriber error: {e}")


def process_signal(signal_data: Dict) -> Dict:
    """Process a signal and create an order"""
    
    print(f"\n{'='*60}")
    print(f"🔵 [OMS] INCOMING SIGNAL: {signal_data.get('signal_id')}")
    print(f"   Symbol: {signal_data.get('symbol')}, Side: {signal_data.get('side')}")
    print(f"   Strength: {signal_data.get('signal_strength')}, Urgency: {signal_data.get('urgency', 'medium')}")
    
    # Create order ID
    order_id = f"ord-{signal_data.get('signal_id', uuid.uuid4())}"
    
    # Use trace_id if provided, otherwise create one
    trace_id = signal_data.get('trace_id', str(uuid.uuid4()))
    
    # Calculate position size - OMS decides based on signal strength and urgency
    signal_strength = signal_data.get('signal_strength', 0.5)
    urgency = signal_data.get('urgency', 'medium')
    
    # Allow explicit quantity for testing
    if 'quantity' in signal_data and signal_data['quantity'] is not None:
        quantity = int(signal_data['quantity'])
        print(f"   Using explicit quantity: {quantity}")
    else:
        quantity = get_position_size(signal_data.get('symbol'), signal_strength, urgency)
        print(f"   Using calculated quantity: {quantity}")
    
    # Create order document - OMS decides everything
    order = {
        "_id": order_id,
        "trace_id": trace_id,
        "parent_order_id": order_id,
        "strategy_id": signal_data.get('strategy_id', 'unknown'),
        "symbol": signal_data.get('symbol'),
        "side": signal_data.get('side'),
        "total_quantity": quantity,  # OMS calculated this
        "urgency": signal_data.get('urgency', 'medium'),  # Just a hint
        "order_type_hint": signal_data.get('order_type_hint', 'MARKETABLE_LIMIT'),  # Default to safe algo
        "algorithm_hint": signal_data.get('algorithm_hint', 'IB_MARKETABLE_LIMIT'),
        "signal_strength": signal_strength,
        "status": OrderStatus.NEW_PENDING_RISK_CHECK.value,
        "created_at": datetime.utcnow(),
        "filled_quantity": 0,
        "children": [],
        "metadata": signal_data.get('metadata', {})
    }
    
    # Store in MongoDB
    orders_collection.insert_one(order)
    
    print(f"📝 Order created: {order_id}")
    print(f"   Trace ID: {trace_id}")
    print(f"   {order['symbol']} {order['side']} x{quantity}")
    
    # Notify lifecycle tracker if callback requested
    if signal_data.get('callback_url'):
        try:
            import requests
            requests.post(
                "http://localhost:8007/api/v1/track",
                json={
                    "trace_id": trace_id,
                    "callback_url": signal_data.get('callback_url'),
                    "timeout_seconds": 300
                },
                timeout=2
            )
            print(f"   📍 Lifecycle tracking started")
        except Exception as e:
            logger.debug(f"Could not start lifecycle tracking: {e}")
    
    # Publish to order_intents channel for Risk Manager
    order_intent = {
        'trace_id': trace_id,  # Include trace_id
        'parent_order_id': order_id,
        'strategy_id': order['strategy_id'],
        'symbol': order['symbol'],
        'side': order['side'],
        'total_quantity': quantity,
        'order_type_hint': order['order_type_hint'],
        'signal_strength': signal_strength,
        'status': 'NEW_PENDING_RISK_CHECK'
    }
    
    redis_client.publish('orion:order_intents', json.dumps({
        'timestamp': datetime.utcnow().isoformat(),
        'data': order_intent
    }))
    
    print(f"   ➡️  FORWARDING TO RISK MANAGER via orion:order_intents")
    print(f"   Order: {order_id[:12]}... Qty: {quantity}")
    print(f"{'='*60}\n")
    
    return order


@app.on_event("startup")
async def startup():
    """Initialize MongoDB and Redis connections on startup"""
    global mongo_client, db, orders_collection, redis_client, redis_subscriber, subscriber_thread
    
    try:
        # Connect to MongoDB - connection string already has auth from .env
        mongo_client = pymongo.MongoClient(
            config.mongo.connection_string,
            authSource='admin'  # Explicitly specify auth database
        )
        db = mongo_client[config.mongo.database]
        orders_collection = db["orders"]
        
        # Test connection with actual database operation
        mongo_client.admin.command('ping')
        print(f"✅ Connected to MongoDB: {config.mongo.database}")
        
        # Connect to Redis
        redis_client = redis.Redis(
            host='localhost',
            port=6379,
            decode_responses=True
        )
        
        # Test Redis connection
        redis_client.ping()
        print("✅ Connected to Redis")
        
        # Create subscriber connection
        redis_subscriber = redis_client.pubsub()
        
        # Start background thread for Redis signals
        subscriber_thread = threading.Thread(target=handle_redis_signals, daemon=True)
        subscriber_thread.start()
        print("🚀 Redis subscriber thread started")
        
    except Exception as e:
        print(f"❌ Connection failed: {e}")
        raise


@app.on_event("shutdown")
async def shutdown():
    """Clean up on shutdown"""
    if mongo_client:
        mongo_client.close()
        print("Disconnected from MongoDB")


@app.get("/health")
async def health_check():
    """Health check endpoint"""
    try:
        # Check MongoDB
        mongo_client.admin.command('ping')
        mongo_status = "healthy"
    except Exception as e:
        logger.warning(f"MongoDB ping failed: {e}")
        mongo_status = "unhealthy"
    
    return {
        "service": "OMS",
        "status": "healthy" if mongo_status == "healthy" else "degraded",
        "timestamp": datetime.utcnow().isoformat(),
        "mongodb": mongo_status
    }


@app.post("/api/v1/signal")
async def receive_signal(signal: SignalRequest):
    """
    Main endpoint to receive trade signals.
    Creates an order and stores it in MongoDB.
    Now publishes to Redis instead of Kafka!
    """
    try:
        # Validate side
        if signal.side not in ["BUY", "SELL"]:
            raise HTTPException(status_code=400, detail="Side must be BUY or SELL")
        
        # Process the signal
        signal_data = {
            'signal_id': signal.signal_id or str(uuid.uuid4()),
            'trace_id': signal.trace_id or str(uuid.uuid4()),
            'strategy_id': signal.strategy_id,
            'symbol': signal.symbol,
            'side': signal.side,
            'signal_strength': signal.signal_strength,
            'order_type_hint': signal.order_type_hint or "LIMIT",
            'callback_url': signal.callback_url
        }
        
        # Pass optional fields if provided
        if hasattr(signal, 'quantity') and signal.quantity is not None:
            signal_data['quantity'] = signal.quantity
        if hasattr(signal, 'algorithm_hint') and signal.algorithm_hint is not None:
            signal_data['algorithm_hint'] = signal.algorithm_hint
        if hasattr(signal, 'urgency') and signal.urgency is not None:
            signal_data['urgency'] = signal.urgency
        
        order = process_signal(signal_data)
        
        return {
            "success": True,
            "order_id": order["_id"],
            "symbol": order["symbol"],
            "side": order["side"],
            "quantity": order["total_quantity"],
            "status": order["status"]
        }
        
    except Exception as e:
        print(f"❌ Error processing signal: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/v1/orders/{order_id}")
async def get_order(order_id: str):
    """Get order details by ID"""
    order = orders_collection.find_one({"_id": order_id})
    
    if not order:
        from datetime import datetime, timezone
        raise HTTPException(status_code=404, detail={
            "error": "Order not found",
            "error_code": "ORDER_NOT_FOUND",
            "request_id": order_id,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "component": "order_management_service",
            "details": {
                "order_id": order_id,
                "searched_collection": "orders",
                "suggested_action": "Verify order_id exists and format is correct"
            }
        })
    
    # Convert datetime to string for JSON
    order["created_at"] = order["created_at"].isoformat()
    if "completed_at" in order:
        order["completed_at"] = order["completed_at"].isoformat()
    
    return order


@app.get("/api/v1/orders")
async def list_orders(limit: int = 20):
    """List recent orders"""
    orders = list(orders_collection.find().sort("created_at", -1).limit(limit))
    
    # Convert datetimes
    for order in orders:
        order["created_at"] = order["created_at"].isoformat()
        if "completed_at" in order:
            order["completed_at"] = order["completed_at"].isoformat()
    
    return {
        "count": len(orders),
        "orders": orders
    }


@app.post("/api/v1/orders/{order_id}/cancel")
async def cancel_order(order_id: str):
    """Cancel an order"""
    order = orders_collection.find_one({"_id": order_id})
    
    if not order:
        from datetime import datetime, timezone
        raise HTTPException(status_code=404, detail={
            "error": "Order not found for cancellation",
            "error_code": "ORDER_NOT_FOUND_FOR_CANCEL",
            "request_id": order_id,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "component": "order_management_service",
            "details": {
                "order_id": order_id,
                "operation": "cancel",
                "suggested_action": "Verify order_id exists and hasn't been deleted"
            }
        })
    
    if order["status"] in ["FILLED", "CANCELLED"]:
        from datetime import datetime, timezone
        raise HTTPException(status_code=400, detail={
            "error": "Cannot cancel order",
            "error_code": "ORDER_NOT_CANCELABLE",
            "request_id": order_id,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "component": "order_management_service",
            "details": {
                "order_id": order_id,
                "current_status": order['status'],
                "cancelable_statuses": ["NEW", "PENDING", "PARTIALLY_FILLED"],
                "suggested_action": "Only orders in NEW, PENDING, or PARTIALLY_FILLED status can be cancelled"
            }
        })
    
    # Update status
    orders_collection.update_one(
        {"_id": order_id},
        {
            "$set": {
                "status": OrderStatus.CANCELLED.value,
                "completed_at": datetime.utcnow()
            }
        }
    )
    
    print(f"❌ Order cancelled: {order_id}")
    
    return {"success": True, "order_id": order_id, "status": "CANCELLED"}


def run_server():
    """Run the OMS server"""
    print("="*60)
    print("Starting OMS Service")
    print(f"HTTP API: http://{config.system.oms_api_host}:{config.system.oms_api_port}")
    print("="*60)
    
    uvicorn.run(
        app,
        host=config.system.oms_api_host or "0.0.0.0",
        port=config.system.oms_api_port or 8000,
        log_level="info"
    )


if __name__ == "__main__":
    run_server()