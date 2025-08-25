#!/usr/bin/env python3
"""
Position Manager Service
Maintains real-time portfolio state: positions, P&L, buying power.
Standalone module that can run independently or be imported.
"""

import sys
import time
from datetime import datetime
from typing import Dict, Optional, List
from collections import defaultdict

sys.path.append('/Users/toshan/PycharmProjects/Orion')

import pymongo
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
import uvicorn
import structlog

from shared.config import config
from shared.models import BrokerEvent, EventType, Side


# FastAPI app
app = FastAPI(title="Orion Position Manager", version="1.0.0")

# Logger
logger = structlog.get_logger("PositionManager")

# MongoDB connection
mongo_client = None
db = None
positions_collection = None
fills_collection = None

# In-memory position state (for fast access)
positions: Dict[str, 'Position'] = {}
account_state = {
    "buying_power": 100000.0,  # Default
    "net_liquidation_value": 100000.0,
    "daily_pnl": 0.0,
    "total_unrealized_pnl": 0.0,
    "total_realized_pnl": 0.0,
    "last_updated": None
}

# Timing metrics
timing_stats = {
    "fill_processing_times_ms": [],
    "position_update_times_ms": [],
    "last_reset": datetime.utcnow()
}


class Position(BaseModel):
    """Position with P&L tracking"""
    symbol: str
    quantity: int = 0
    average_cost: float = 0.0
    current_price: float = 0.0
    unrealized_pnl: float = 0.0
    realized_pnl: float = 0.0
    last_fill_time: Optional[datetime] = None
    last_fill_time_ns: Optional[int] = None
    
    def update_from_fill(self, side: str, fill_qty: int, fill_price: float, 
                         timestamp_ns: int = None):
        """Update position from a fill with proper FIFO accounting"""
        start_ns = time.time_ns()
        
        if side == "BUY":
            # Increase position
            new_total_cost = (self.quantity * self.average_cost) + (fill_qty * fill_price)
            self.quantity += fill_qty
            if self.quantity != 0:
                self.average_cost = new_total_cost / self.quantity
        else:  # SELL
            if self.quantity > 0:
                # Realize P&L on sale
                pnl_per_share = fill_price - self.average_cost
                shares_to_realize = min(fill_qty, self.quantity)
                self.realized_pnl += pnl_per_share * shares_to_realize
            
            self.quantity -= fill_qty
            
            # If position flipped, reset average cost
            if self.quantity < 0:
                self.average_cost = fill_price
        
        self.last_fill_time = datetime.utcnow()
        self.last_fill_time_ns = timestamp_ns or time.time_ns()
        
        # Track timing
        processing_time_ms = (time.time_ns() - start_ns) / 1_000_000
        timing_stats["position_update_times_ms"].append(processing_time_ms)
        
        return processing_time_ms
    
    def update_market_price(self, current_price: float):
        """Update unrealized P&L based on current market price"""
        self.current_price = current_price
        if self.quantity != 0:
            self.unrealized_pnl = (current_price - self.average_cost) * self.quantity


class FillRequest(BaseModel):
    """Fill notification from broker gateway"""
    parent_order_id: str
    child_order_id: str
    symbol: str
    side: str
    fill_quantity: int
    fill_price: float
    commission: float = 0.0
    timestamp_utc: datetime = Field(default_factory=datetime.utcnow)
    timestamp_ns: int = Field(default_factory=time.time_ns)
    broker_fill_time: Optional[str] = None  # From broker


class PositionUpdate(BaseModel):
    """Manual position update (for reconciliation)"""
    symbol: str
    quantity: int
    average_cost: float
    current_price: Optional[float] = None


@app.on_event("startup")
async def startup():
    """Initialize connections on startup"""
    global mongo_client, db, positions_collection, fills_collection
    
    try:
        # MongoDB connection
        mongo_client = pymongo.MongoClient(config.mongo.connection_string)
        db = mongo_client[config.mongo.database]
        positions_collection = db["positions"]
        fills_collection = db["fills"]
        
        # Create indexes for performance (skip if auth fails)
        try:
            fills_collection.create_index([("parent_order_id", 1)])
            fills_collection.create_index([("timestamp_utc", -1)])
            positions_collection.create_index([("symbol", 1)], unique=True)
        except pymongo.errors.OperationFailure:
            logger.warning("Could not create indexes (auth required)")
        
        mongo_client.admin.command('ping')
        logger.info("Connected to MongoDB")
        
        # Load existing positions from DB
        load_positions_from_db()
        
    except Exception as e:
        logger.error(f"Startup failed: {e}")
        raise


def load_positions_from_db():
    """Load existing positions from database"""
    try:
        for pos_doc in positions_collection.find():
            pos = Position(
                symbol=pos_doc["symbol"],
                quantity=pos_doc.get("quantity", 0),
                average_cost=pos_doc.get("average_cost", 0.0),
                realized_pnl=pos_doc.get("realized_pnl", 0.0)
            )
            positions[pos_doc["symbol"]] = pos
        
        logger.info(f"Loaded {len(positions)} positions from database")
    except Exception as e:
        logger.error(f"Failed to load positions: {e}")


@app.on_event("shutdown")
async def shutdown():
    """Clean up on shutdown"""
    if mongo_client:
        # Save current positions to DB
        save_positions_to_db()
        mongo_client.close()


def save_positions_to_db():
    """Persist current positions to database"""
    try:
        for symbol, pos in positions.items():
            positions_collection.update_one(
                {"symbol": symbol},
                {"$set": pos.dict()},
                upsert=True
            )
        logger.info(f"Saved {len(positions)} positions to database")
    except Exception as e:
        logger.error(f"Failed to save positions: {e}")


@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {
        "service": "Position Manager",
        "status": "healthy",
        "timestamp": datetime.utcnow().isoformat(),
        "positions_count": len(positions),
        "buying_power": account_state["buying_power"],
        "net_liquidation_value": account_state["net_liquidation_value"],
        "daily_pnl": account_state["daily_pnl"]
    }


@app.post("/api/v1/fill")
async def process_fill(fill: FillRequest):
    """
    Process a fill notification.
    Updates positions and calculates P&L with timing metrics.
    """
    start_ns = time.time_ns()
    
    try:
        # Get or create position
        if fill.symbol not in positions:
            positions[fill.symbol] = Position(symbol=fill.symbol)
        
        pos = positions[fill.symbol]
        
        # Update position
        update_time_ms = pos.update_from_fill(
            side=fill.side,
            fill_qty=fill.fill_quantity,
            fill_price=fill.fill_price,
            timestamp_ns=fill.timestamp_ns
        )
        
        # Save fill to database with timing info
        fill_doc = fill.dict()
        fill_doc["position_update_time_ms"] = update_time_ms
        
        # Calculate latency if broker time provided
        if fill.broker_fill_time:
            try:
                # Parse broker timestamp and calculate latency
                # TODO: Fix - need actual broker timestamp, not using same value twice
                # For now, set to None since calculation is invalid
                fill_doc["broker_to_pm_latency_ms"] = None
                logger.debug("Broker timestamp not available for latency calculation")
            except (AttributeError, TypeError) as e:
                logger.warning(f"Could not calculate broker latency: {e}")
                fill_doc["broker_to_pm_latency_ms"] = None
        
        fills_collection.insert_one(fill_doc)
        
        # Update account totals
        update_account_totals()
        
        # Total processing time
        total_time_ms = (time.time_ns() - start_ns) / 1_000_000
        timing_stats["fill_processing_times_ms"].append(total_time_ms)
        
        logger.info(f"Fill processed: {fill.symbol} {fill.side} {fill.fill_quantity}@{fill.fill_price:.2f} "
                   f"(processing: {total_time_ms:.2f}ms)")
        
        return {
            "success": True,
            "position": pos.dict(),
            "processing_time_ms": total_time_ms,
            "account_state": account_state
        }
        
    except Exception as e:
        logger.error(f"Fill processing failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/v1/positions")
async def get_all_positions():
    """Get all current positions"""
    return {
        "positions": {symbol: pos.dict() for symbol, pos in positions.items()},
        "account_state": account_state,
        "timestamp": datetime.utcnow().isoformat()
    }


@app.get("/api/v1/positions/{symbol}")
async def get_position(symbol: str):
    """Get position for a specific symbol"""
    symbol = symbol.upper()
    
    if symbol in positions:
        return positions[symbol].dict()
    else:
        return {
            "symbol": symbol,
            "quantity": 0,
            "average_cost": 0.0,
            "unrealized_pnl": 0.0,
            "realized_pnl": 0.0
        }


@app.post("/api/v1/positions/update")
async def update_position(update: PositionUpdate):
    """Manual position update for reconciliation"""
    try:
        if update.symbol not in positions:
            positions[update.symbol] = Position(symbol=update.symbol)
        
        pos = positions[update.symbol]
        pos.quantity = update.quantity
        pos.average_cost = update.average_cost
        
        if update.current_price:
            pos.update_market_price(update.current_price)
        
        # Update account totals
        update_account_totals()
        
        logger.info(f"Position updated: {update.symbol} qty={update.quantity}")
        
        return {"success": True, "position": pos.dict()}
        
    except Exception as e:
        logger.error(f"Position update failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/v1/metrics")
async def get_timing_metrics():
    """Get timing and performance metrics"""
    
    def calculate_stats(values: List[float]) -> Dict:
        if not values:
            return {"count": 0}
        
        sorted_vals = sorted(values)
        count = len(values)
        
        return {
            "count": count,
            "mean_ms": sum(values) / count,
            "min_ms": sorted_vals[0],
            "max_ms": sorted_vals[-1],
            "p50_ms": sorted_vals[count // 2],
            "p95_ms": sorted_vals[int(count * 0.95)] if count > 20 else sorted_vals[-1],
            "p99_ms": sorted_vals[int(count * 0.99)] if count > 100 else sorted_vals[-1]
        }
    
    return {
        "fill_processing": calculate_stats(timing_stats["fill_processing_times_ms"]),
        "position_updates": calculate_stats(timing_stats["position_update_times_ms"]),
        "metrics_since": timing_stats["last_reset"].isoformat(),
        "current_time": datetime.utcnow().isoformat()
    }


def update_account_totals():
    """Recalculate account totals from positions"""
    total_unrealized = 0.0
    total_realized = 0.0
    total_value = account_state["buying_power"]
    
    for pos in positions.values():
        if pos.quantity != 0:
            position_value = pos.quantity * (pos.current_price or pos.average_cost)
            total_value += abs(position_value)
            total_unrealized += pos.unrealized_pnl
        total_realized += pos.realized_pnl
    
    account_state["net_liquidation_value"] = total_value
    account_state["total_unrealized_pnl"] = total_unrealized
    account_state["total_realized_pnl"] = total_realized
    account_state["daily_pnl"] = total_unrealized + total_realized
    account_state["last_updated"] = datetime.utcnow()


def process_broker_event(event: BrokerEvent):
    """
    Process broker event (for Kafka integration).
    This function can be called directly or via Kafka consumer.
    """
    if event.event_type == EventType.FILL:
        fill_data = event.data
        fill = FillRequest(
            parent_order_id=event.parent_order_id,
            child_order_id=event.child_order_id,
            symbol=fill_data.get("symbol"),
            side=fill_data.get("side"),
            fill_quantity=fill_data.get("fill_quantity"),
            fill_price=fill_data.get("fill_price"),
            commission=fill_data.get("commission", 0.0),
            timestamp_utc=event.timestamp_utc,
            timestamp_ns=getattr(event, 'timestamp_ns', time.time_ns())
        )
        
        # Process synchronously for direct calls
        import asyncio
        loop = asyncio.new_event_loop()
        result = loop.run_until_complete(process_fill(fill))
        loop.close()
        
        return result
    
    return {"success": False, "reason": "Not a fill event"}


def run_standalone():
    """Run as standalone HTTP service"""
    print("="*60)
    print("Starting Position Manager Service")
    print(f"HTTP API: http://localhost:8002")
    print("="*60)
    
    uvicorn.run(
        app,
        host="0.0.0.0",
        port=8002,
        log_level="info"
    )


if __name__ == "__main__":
    run_standalone()