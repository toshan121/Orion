#!/usr/bin/env python3
"""
Transaction Cost Analysis (TCA) Service
Calculates execution quality metrics: slippage, market impact, timing.
Standalone module for post-trade analysis.
"""

import sys
import time
from datetime import datetime, timedelta
from typing import Dict, Optional, List, Tuple
from dataclasses import dataclass
import statistics

sys.path.append('/Users/toshan/PycharmProjects/Orion')

import pymongo
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
import uvicorn
import structlog

from shared.config import config


# FastAPI app
app = FastAPI(title="Orion TCA Service", version="1.0.0")

# Logger
logger = structlog.get_logger("TCAService")

# MongoDB connection
mongo_client = None
db = None
fills_collection = None
tca_collection = None


@dataclass
class TCAMetrics:
    """Complete TCA metrics for a fill"""
    # Basic info
    fill_id: str
    parent_order_id: str
    symbol: str
    side: str
    quantity: int
    fill_price: float
    
    # Market context at order time
    arrival_mid_price: float  # Mid price when signal generated
    arrival_bid: float
    arrival_ask: float
    arrival_spread: float
    
    # Slippage metrics (in basis points)
    slippage_vs_mid_bps: float  # Primary metric
    slippage_vs_arrival_bps: float  # vs price when signal generated
    slippage_vs_bid_ask_bps: float  # vs bid/ask
    
    # Market impact
    market_impact_bps: float  # Permanent impact
    temp_impact_bps: float  # Temporary impact
    
    # Timing metrics (milliseconds)
    signal_to_fill_ms: float  # Total latency
    oms_to_fill_ms: float
    sor_to_fill_ms: float
    broker_latency_ms: float  # Time at broker
    
    # Execution quality scores
    fill_rate: float  # % of order filled
    price_improvement: float  # Positive if better than expected
    execution_score: float  # Overall score 0-100
    
    # Additional context
    order_type: str
    algo_used: Optional[str]
    market_conditions: Dict  # Volume, volatility at time
    timestamp: datetime


class FillAnalysisRequest(BaseModel):
    """Request to analyze a fill"""
    fill_id: str
    parent_order_id: str
    child_order_id: str
    symbol: str
    side: str
    quantity: int
    fill_price: float
    
    # Timing
    signal_timestamp_ns: int
    oms_timestamp_ns: int
    sor_timestamp_ns: int
    fill_timestamp_ns: int
    
    # Market context when order placed
    arrival_bid: float
    arrival_ask: float
    arrival_last: Optional[float] = None
    
    # Optional enhanced context
    post_fill_bid: Optional[float] = None
    post_fill_ask: Optional[float] = None
    daily_volume: Optional[int] = None
    daily_vwap: Optional[float] = None


class TCAReport(BaseModel):
    """TCA report response"""
    fill_id: str
    symbol: str
    side: str
    quantity: int
    fill_price: float
    
    # Key metrics
    slippage_bps: float
    total_cost_bps: float
    execution_score: float
    
    # Timing
    total_latency_ms: float
    broker_latency_ms: float
    
    # Breakdown
    metrics: Dict
    recommendations: List[str]


def calculate_slippage_bps(fill_price: float, reference_price: float, side: str) -> float:
    """
    Calculate slippage in basis points.
    Positive = unfavorable, Negative = favorable
    """
    if reference_price <= 0:
        return 0.0
    
    if side == "BUY":
        # For buys: paying more is bad (positive slippage)
        return ((fill_price / reference_price) - 1) * 10000
    else:
        # For sells: receiving less is bad (positive slippage)
        return (1 - (fill_price / reference_price)) * 10000


def calculate_market_impact(fill: FillAnalysisRequest, 
                           pre_bid: float, pre_ask: float,
                           post_bid: float = None, post_ask: float = None) -> Tuple[float, float]:
    """
    Calculate market impact.
    Returns (permanent_impact_bps, temporary_impact_bps)
    """
    pre_mid = (pre_bid + pre_ask) / 2
    
    if post_bid and post_ask:
        post_mid = (post_bid + post_ask) / 2
        
        if fill.side == "BUY":
            # Permanent: how much mid moved up
            permanent = ((post_mid / pre_mid) - 1) * 10000
            # Temporary: fill price vs post mid
            temporary = ((fill.fill_price / post_mid) - 1) * 10000
        else:
            # Permanent: how much mid moved down (negative is expected)
            permanent = (1 - (post_mid / pre_mid)) * 10000
            # Temporary: fill price vs post mid
            temporary = (1 - (fill.fill_price / post_mid)) * 10000
        
        return max(0, permanent), max(0, temporary)
    
    return 0.0, 0.0


def calculate_execution_score(metrics: Dict) -> float:
    """
    Calculate overall execution quality score (0-100).
    100 = perfect, 0 = terrible
    """
    score = 100.0
    
    # Penalize for slippage (max -40 points)
    slippage = abs(metrics.get("slippage_vs_mid_bps", 0))
    if slippage > 0:
        score -= min(40, slippage * 2)  # 2 points per bp, max 40
    
    # Penalize for latency (max -30 points)
    latency = metrics.get("signal_to_fill_ms", 0)
    if latency > 1000:  # Over 1 second
        score -= min(30, (latency - 1000) / 100)  # 1 point per 100ms over 1s
    
    # Penalize for market impact (max -20 points)
    impact = metrics.get("market_impact_bps", 0)
    if impact > 0:
        score -= min(20, impact)
    
    # Bonus for price improvement (max +10 points)
    if metrics.get("slippage_vs_mid_bps", 0) < 0:
        score += min(10, abs(metrics["slippage_vs_mid_bps"]))
    
    return max(0, min(100, score))


def generate_recommendations(metrics: TCAMetrics) -> List[str]:
    """Generate actionable recommendations based on TCA"""
    recommendations = []
    
    # Slippage analysis
    if metrics.slippage_vs_mid_bps > 5:
        recommendations.append(f"High slippage ({metrics.slippage_vs_mid_bps:.1f}bps) - Consider using VWAP/TWAP algos")
    elif metrics.slippage_vs_mid_bps > 2:
        recommendations.append("Moderate slippage - Consider more patient execution")
    
    # Timing analysis
    if metrics.signal_to_fill_ms > 2000:
        recommendations.append(f"High latency ({metrics.signal_to_fill_ms:.0f}ms) - Review system performance")
        
        # Breakdown where latency is
        if metrics.oms_to_fill_ms > 1000:
            recommendations.append("OMS processing slow - check risk checks")
        if metrics.broker_latency_ms > 500:
            recommendations.append("Broker latency high - consider colocating")
    
    # Spread analysis
    if metrics.arrival_spread > 0.10:
        recommendations.append(f"Wide spread (${metrics.arrival_spread:.2f}) - Use passive orders")
    
    # Market impact
    if metrics.market_impact_bps > 3:
        recommendations.append(f"Market impact {metrics.market_impact_bps:.1f}bps - Reduce order size or use algos")
    
    # Positive feedback
    if metrics.slippage_vs_mid_bps < 0:
        recommendations.append(f"Price improvement of {abs(metrics.slippage_vs_mid_bps):.1f}bps achieved!")
    
    if metrics.signal_to_fill_ms < 500:
        recommendations.append("Excellent execution speed!")
    
    if not recommendations:
        recommendations.append("Execution within normal parameters")
    
    return recommendations


@app.on_event("startup")
async def startup():
    """Initialize connections"""
    global mongo_client, db, fills_collection, tca_collection
    
    try:
        # MongoDB connection
        mongo_client = pymongo.MongoClient(config.mongo.connection_string)
        db = mongo_client[config.mongo.database]
        fills_collection = db["fills"]
        tca_collection = db["tca_metrics"]
        
        # Create indexes
        try:
            tca_collection.create_index([("parent_order_id", 1)])
            tca_collection.create_index([("symbol", 1), ("timestamp", -1)])
            tca_collection.create_index([("slippage_vs_mid_bps", 1)])
        except pymongo.errors.OperationFailure as e:
            logger.warning(f"Could not create indexes (auth/permission issue): {e}")
        except Exception as e:
            logger.warning(f"Could not create indexes: {e}")
        
        logger.info("TCA Service started")
        
    except Exception as e:
        logger.error(f"Startup failed: {e}")


@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {
        "service": "TCA Service",
        "status": "healthy",
        "timestamp": datetime.utcnow().isoformat()
    }


@app.post("/api/v1/analyze_fill")
async def analyze_fill(request: FillAnalysisRequest) -> TCAReport:
    """
    Analyze a single fill and calculate TCA metrics.
    This is the main endpoint for real-time TCA.
    """
    start_ns = time.time_ns()
    
    try:
        # Calculate arrival mid price
        arrival_mid = (request.arrival_bid + request.arrival_ask) / 2
        arrival_spread = request.arrival_ask - request.arrival_bid
        
        # Calculate slippage metrics
        slippage_mid = calculate_slippage_bps(
            request.fill_price, arrival_mid, request.side
        )
        
        slippage_bid_ask = calculate_slippage_bps(
            request.fill_price,
            request.arrival_ask if request.side == "BUY" else request.arrival_bid,
            request.side
        )
        
        # Calculate market impact if post-fill prices available
        permanent_impact, temp_impact = 0.0, 0.0
        if request.post_fill_bid and request.post_fill_ask:
            permanent_impact, temp_impact = calculate_market_impact(
                request,
                request.arrival_bid, request.arrival_ask,
                request.post_fill_bid, request.post_fill_ask
            )
        
        # Calculate timing metrics
        signal_to_fill_ms = (request.fill_timestamp_ns - request.signal_timestamp_ns) / 1_000_000
        oms_to_fill_ms = (request.fill_timestamp_ns - request.oms_timestamp_ns) / 1_000_000
        sor_to_fill_ms = (request.fill_timestamp_ns - request.sor_timestamp_ns) / 1_000_000
        broker_latency_ms = sor_to_fill_ms  # Approximate
        
        # Create metrics object
        metrics = TCAMetrics(
            fill_id=request.fill_id,
            parent_order_id=request.parent_order_id,
            symbol=request.symbol,
            side=request.side,
            quantity=request.quantity,
            fill_price=request.fill_price,
            arrival_mid_price=arrival_mid,
            arrival_bid=request.arrival_bid,
            arrival_ask=request.arrival_ask,
            arrival_spread=arrival_spread,
            slippage_vs_mid_bps=slippage_mid,
            slippage_vs_arrival_bps=slippage_mid,  # Same if no price movement
            slippage_vs_bid_ask_bps=slippage_bid_ask,
            market_impact_bps=permanent_impact,
            temp_impact_bps=temp_impact,
            signal_to_fill_ms=signal_to_fill_ms,
            oms_to_fill_ms=oms_to_fill_ms,
            sor_to_fill_ms=sor_to_fill_ms,
            broker_latency_ms=broker_latency_ms,
            fill_rate=100.0,  # Assuming full fill for now
            price_improvement=-slippage_mid if slippage_mid < 0 else 0,
            execution_score=0.0,  # Calculate below
            order_type="LIMIT",
            algo_used=None,
            market_conditions={
                "spread": arrival_spread,
                "spread_bps": (arrival_spread / arrival_mid) * 10000,
                "volume": request.daily_volume,
                "vwap": request.daily_vwap
            },
            timestamp=datetime.utcnow()
        )
        
        # Calculate execution score
        metrics.execution_score = calculate_execution_score({
            "slippage_vs_mid_bps": metrics.slippage_vs_mid_bps,
            "signal_to_fill_ms": metrics.signal_to_fill_ms,
            "market_impact_bps": metrics.market_impact_bps
        })
        
        # Generate recommendations
        recommendations = generate_recommendations(metrics)
        
        # Save to database (if available)
        try:
            tca_doc = {
                "_id": metrics.fill_id,
                "parent_order_id": metrics.parent_order_id,
                "symbol": metrics.symbol,
                "side": metrics.side,
                "quantity": metrics.quantity,
                "fill_price": metrics.fill_price,
                "arrival_mid": metrics.arrival_mid_price,
                "slippage_bps": metrics.slippage_vs_mid_bps,
                "impact_bps": metrics.market_impact_bps,
                "latency_ms": metrics.signal_to_fill_ms,
                "execution_score": metrics.execution_score,
                "timestamp": metrics.timestamp,
                "full_metrics": metrics.__dict__
            }
            tca_collection.insert_one(tca_doc)
        except Exception as e:
            logger.warning(f"Could not save TCA metrics: {e}")
        
        # Calculate processing time
        processing_time_ms = (time.time_ns() - start_ns) / 1_000_000
        
        logger.info(f"TCA complete: {request.symbol} {request.side} "
                   f"slippage={metrics.slippage_vs_mid_bps:.1f}bps "
                   f"score={metrics.execution_score:.0f} "
                   f"(processed in {processing_time_ms:.2f}ms)")
        
        # Return report
        return TCAReport(
            fill_id=request.fill_id,
            symbol=request.symbol,
            side=request.side,
            quantity=request.quantity,
            fill_price=request.fill_price,
            slippage_bps=metrics.slippage_vs_mid_bps,
            total_cost_bps=metrics.slippage_vs_mid_bps + metrics.market_impact_bps,
            execution_score=metrics.execution_score,
            total_latency_ms=metrics.signal_to_fill_ms,
            broker_latency_ms=metrics.broker_latency_ms,
            metrics={
                "slippage_vs_mid_bps": round(metrics.slippage_vs_mid_bps, 2),
                "slippage_vs_arrival_bps": round(metrics.slippage_vs_arrival_bps, 2),
                "market_impact_bps": round(metrics.market_impact_bps, 2),
                "arrival_spread": round(metrics.arrival_spread, 2),
                "arrival_spread_bps": round(metrics.market_conditions["spread_bps"], 2),
                "signal_to_fill_ms": round(metrics.signal_to_fill_ms, 1),
                "price_improvement": round(metrics.price_improvement, 2)
            },
            recommendations=recommendations
        )
        
    except Exception as e:
        logger.error(f"TCA analysis failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/v1/summary/{symbol}")
async def get_symbol_summary(symbol: str, days: int = 7):
    """Get TCA summary statistics for a symbol"""
    try:
        # Query recent TCA metrics
        cutoff = datetime.utcnow() - timedelta(days=days)
        
        cursor = tca_collection.find({
            "symbol": symbol.upper(),
            "timestamp": {"$gte": cutoff}
        })
        
        metrics = list(cursor)
        
        if not metrics:
            return {"symbol": symbol, "message": "No data available"}
        
        # Calculate statistics
        slippages = [m["slippage_bps"] for m in metrics]
        scores = [m["execution_score"] for m in metrics]
        latencies = [m["latency_ms"] for m in metrics]
        
        return {
            "symbol": symbol.upper(),
            "period_days": days,
            "total_fills": len(metrics),
            "slippage": {
                "mean_bps": round(statistics.mean(slippages), 2),
                "median_bps": round(statistics.median(slippages), 2),
                "std_bps": round(statistics.stdev(slippages), 2) if len(slippages) > 1 else 0,
                "min_bps": round(min(slippages), 2),
                "max_bps": round(max(slippages), 2)
            },
            "execution_score": {
                "mean": round(statistics.mean(scores), 1),
                "median": round(statistics.median(scores), 1),
                "min": round(min(scores), 1),
                "max": round(max(scores), 1)
            },
            "latency": {
                "mean_ms": round(statistics.mean(latencies), 1),
                "median_ms": round(statistics.median(latencies), 1),
                "p95_ms": round(sorted(latencies)[int(len(latencies) * 0.95)], 1) if len(latencies) > 20 else max(latencies)
            }
        }
        
    except Exception as e:
        logger.error(f"Summary query failed: {e}")
        return {"error": str(e)}


@app.get("/api/v1/report/{parent_order_id}")
async def get_order_tca_report(parent_order_id: str):
    """Get complete TCA report for an order"""
    try:
        # Get all fills for this order
        cursor = tca_collection.find({"parent_order_id": parent_order_id})
        fills = list(cursor)
        
        if not fills:
            return {"parent_order_id": parent_order_id, "message": "No fills found"}
        
        # Aggregate metrics
        total_quantity = sum(f["quantity"] for f in fills)
        total_value = sum(f["quantity"] * f["fill_price"] for f in fills)
        avg_price = total_value / total_quantity if total_quantity > 0 else 0
        
        # Weighted average slippage
        weighted_slippage = sum(
            f["slippage_bps"] * f["quantity"] for f in fills
        ) / total_quantity if total_quantity > 0 else 0
        
        return {
            "parent_order_id": parent_order_id,
            "total_fills": len(fills),
            "total_quantity": total_quantity,
            "average_fill_price": round(avg_price, 2),
            "weighted_slippage_bps": round(weighted_slippage, 2),
            "total_cost_bps": round(weighted_slippage + 
                                   sum(f.get("impact_bps", 0) for f in fills) / len(fills), 2),
            "execution_scores": [f["execution_score"] for f in fills],
            "fills": [
                {
                    "fill_id": f["_id"],
                    "quantity": f["quantity"],
                    "price": f["fill_price"],
                    "slippage_bps": f["slippage_bps"],
                    "score": f["execution_score"]
                }
                for f in fills
            ]
        }
        
    except Exception as e:
        logger.error(f"Report query failed: {e}")
        return {"error": str(e)}


def run_standalone():
    """Run as standalone HTTP service"""
    print("="*60)
    print("Starting TCA Service")
    print(f"HTTP API: http://localhost:8003")
    print("="*60)
    
    uvicorn.run(
        app,
        host="0.0.0.0",
        port=8003,
        log_level="info"
    )


if __name__ == "__main__":
    run_standalone()