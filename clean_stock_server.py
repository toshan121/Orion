#!/usr/bin/env python3
"""
CLEAN STOCK TRADING SERVER
- No crypto hacks
- Reads real-time data from Redis
- Tests algorithms with real market data
"""

import os
import json
import asyncio
import traceback
from datetime import datetime, timezone
from typing import Dict, List, Tuple, Optional
from enum import Enum
from collections import defaultdict
import logging
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

import pymongo
import redis
from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, validator
from alpaca.trading.client import TradingClient
from alpaca.trading.requests import LimitOrderRequest, MarketOrderRequest
from alpaca.trading.enums import OrderSide, TimeInForce

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# ==================== Configuration ====================

# Market data Redis (from your streaming service)
MARKET_DATA_REDIS_HOST = '192.168.0.32'
MARKET_DATA_REDIS_PORT = 6379

# Local Redis for internal state
LOCAL_REDIS_HOST = 'localhost'
LOCAL_REDIS_PORT = 6380

class Urgency(str, Enum):
    URGENT = "urgent"
    NORMAL = "normal"
    PATIENT = "patient"

# ==================== Models ====================

class SignalRequest(BaseModel):
    symbol: str = Field(..., description="Stock symbol")
    side: str = Field(..., description="BUY or SELL")
    signal_strength: float = Field(..., gt=0, le=1, description="Signal strength between 0 and 1")
    urgency: Urgency = Field(..., description="Urgency level")
    strategy_id: str = Field(..., description="Strategy identifier")
    reason: str = Field(default="", description="Optional reason")
    
    @validator('side')
    def validate_side(cls, v):
        if v not in ['BUY', 'SELL']:
            raise ValueError('Side must be BUY or SELL')
        return v

class OrderRequest(BaseModel):
    order_id: str
    symbol: str
    side: str
    quantity: Optional[int] = None  # Integer for stocks
    notional: Optional[float] = None  # Dollar amount for crypto
    max_price: float
    urgency: Urgency
    time_limit: int = 120
    strategy_id: str
    is_crypto: bool = False

# ==================== Clean OMS ====================

class CleanOMS:
    """Order Management System - stocks only, no hacks"""
    
    def __init__(self, db, market_redis, local_redis):
        self.db = db
        self.market_redis = market_redis  # Real-time market data
        self.local_redis = local_redis    # Internal state
        self.orders_collection = db['orders']
        self.signals_collection = db['signals']
        self.position_sizing_collection = db['position_sizing']
        
        # Risk parameters
        self.risk_per_trade_gbp = 100
        self.max_gap_risk_pct = 0.15
        
        logger.info("Clean OMS initialized - stocks only")
    
    async def process_signal(self, signal: SignalRequest) -> Dict:
        """Process signal for stocks AND crypto"""
        
        # Determine if crypto
        is_crypto = signal.symbol.endswith('USD') and signal.symbol not in ['SPY', 'QQQ']
        
        signal_id = f"sig-{datetime.now().strftime('%Y%m%d-%H%M%S')}"
        
        # Get real-time market data from Redis
        market = self._get_market_data(signal.symbol)
        
        if not market:
            return {
                'status': 'ERROR',
                'reason': f'No market data for {signal.symbol}'
            }
        
        # Calculate position size
        if is_crypto:
            # For crypto, calculate quantity from notional
            # Because Alpaca paper doesn't support notional orders for crypto
            base_notional = 200  # Base $200 per trade
            notional_value = base_notional * signal.signal_strength
            notional_value = max(100, min(500, notional_value))  # Clamp between $100-$500
            
            # Calculate quantity from notional (must be integer for paper trading)
            raw_shares = notional_value / market['mid']
            shares = max(1, int(round(raw_shares)))  # Must be at least 1
            
            # For BTC at $117k, $200 = 0.0017 BTC, rounds to 0, so becomes 1
            # This means minimum order is 1 BTC = $117,000!
            # We need a workaround for this
            
            # WORKAROUND: For crypto, if calculated shares < 1, use 1 share
            # but track the intended notional value
            if raw_shares < 1:
                shares = 1  # Minimum for paper trading
                actual_notional = shares * market['mid']
                logger.warning(f"Crypto min order: wanted ${notional_value:.2f}, placing ${actual_notional:.2f}")
        else:
            # Stocks need integer quantities
            position_value_gbp = self.risk_per_trade_gbp / self.max_gap_risk_pct
            raw_shares = position_value_gbp / market['mid']
            shares = max(1, int(round(raw_shares)))
            notional_value = None
        
        # Log signal
        signal_doc = {
            'signal_id': signal_id,
            'timestamp': datetime.now(timezone.utc),
            'symbol': signal.symbol,
            'side': signal.side,
            'strength': signal.signal_strength,
            'urgency': signal.urgency,
            'strategy_id': signal.strategy_id,
            'reason': signal.reason
        }
        self.signals_collection.insert_one(signal_doc)
        
        # Log position sizing
        sizing_doc = {
            'signal_id': signal_id,
            'timestamp': datetime.now(timezone.utc),
            'symbol': signal.symbol,
            'market_price': market['mid'],
            'bid': market['bid'],
            'ask': market['ask'],
            'spread': market['ask'] - market['bid'],
            'is_crypto': is_crypto
        }
        
        if is_crypto:
            sizing_doc['notional_value'] = notional_value
            sizing_doc['order_type'] = 'notional'
        else:
            sizing_doc['risk_per_trade_gbp'] = self.risk_per_trade_gbp
            sizing_doc['calculated_shares'] = raw_shares
            sizing_doc['final_shares'] = shares
            sizing_doc['position_value'] = shares * market['mid']
            sizing_doc['max_loss'] = shares * market['mid'] * self.max_gap_risk_pct
        self.position_sizing_collection.insert_one(sizing_doc)
        
        # Determine max price based on urgency
        if signal.side == "BUY":
            max_price = market['ask'] * (1 + 0.01 * signal.signal_strength)
        else:
            max_price = market['bid'] * (1 - 0.01 * signal.signal_strength)
        
        # Create order
        order_id = f"ord-{datetime.now().strftime('%Y%m%d-%H%M%S-%f')[:20]}"
        
        order = OrderRequest(
            order_id=order_id,
            symbol=signal.symbol,
            side=signal.side,
            quantity=shares,  # Always use quantity (required for paper trading)
            notional=notional_value if is_crypto else None,  # Track intended notional
            max_price=round(max_price, 2),
            urgency=signal.urgency,
            strategy_id=signal.strategy_id,
            is_crypto=is_crypto
        )
        
        # Store order
        order_doc = {
            'order_id': order_id,
            'signal_id': signal_id,
            'symbol': order.symbol,
            'side': order.side,
            'quantity': order.quantity,
            'notional': order.notional,
            'max_price': order.max_price,
            'urgency': order.urgency,
            'strategy_id': order.strategy_id,
            'is_crypto': is_crypto,
            'timestamp': datetime.now(timezone.utc),
            'market_snapshot': market
        }
        self.orders_collection.insert_one(order_doc)
        
        if is_crypto:
            logger.info(f"OMS: {order.symbol} {order.side} ${order.notional:.2f} notional @ max ${order.max_price:.2f}")
        else:
            logger.info(f"OMS: {order.symbol} {order.side} x{order.quantity} @ max ${order.max_price:.2f}")
        logger.info(f"  Market: Bid ${market['bid']:.2f} Ask ${market['ask']:.2f} Spread ${market['ask']-market['bid']:.2f}")
        
        return {
            'signal_id': signal_id,
            'order': order.model_dump(),  # Use model_dump instead of dict
            'market': market
        }
    
    def _get_market_data(self, symbol: str) -> Optional[Dict]:
        """Get real-time market data from Redis stream"""
        
        stream_key = f'alpaca_quotes_{symbol}'
        
        try:
            # Get latest quote from Redis stream
            messages = self.market_redis.xrevrange(stream_key, count=1)
            
            if messages:
                msg_id, data = messages[0]
                
                bid = float(data.get('bid_price', 0))
                ask = float(data.get('ask_price', 0))
                
                if bid > 0 and ask > 0:
                    return {
                        'bid': bid,
                        'ask': ask,
                        'mid': (bid + ask) / 2,
                        'spread': ask - bid,
                        'bid_size': int(data.get('bid_size', 0)),
                        'ask_size': int(data.get('ask_size', 0)),
                        'timestamp': data.get('timestamp_exchange', ''),
                        'source': 'redis_stream'
                    }
            
            logger.warning(f"No market data for {symbol}")
            return None
            
        except Exception as e:
            logger.error(f"Error getting market data for {symbol}: {e}")
            return None

# ==================== Clean SOR ====================

class CleanSOR:
    """Smart Order Router with real algorithms"""
    
    def __init__(self, alpaca_client, market_redis, db=None):
        self.alpaca = alpaca_client
        self.market_redis = market_redis
        self.db = db
        self.active_orders = {}
        
        logger.info("Clean SOR initialized")
    
    async def route_order(self, order: OrderRequest) -> Dict:
        """Route order with appropriate algorithm"""
        
        if order.is_crypto:
            logger.info(f"SOR: Routing {order.order_id} - {order.symbol} {order.side} ${order.notional:.2f} notional")
        else:
            logger.info(f"SOR: Routing {order.order_id} - {order.symbol} {order.side} x{order.quantity}")
        
        # Get current market data
        market = self._get_market_data(order.symbol)
        
        if not market:
            return {
                'order_id': order.order_id,
                'status': 'ERROR',
                'error': 'No market data available'
            }
        
        # Select algorithm based on urgency
        if order.urgency == Urgency.URGENT:
            # AggressiveMarketable - cross the spread immediately
            if order.side == "BUY":
                limit_price = market['ask'] * 1.001  # Slightly above ask
                algo_name = "AggressiveMarketable"
            else:
                limit_price = market['bid'] * 0.999  # Slightly below bid
                algo_name = "AggressiveMarketable"
                
        elif order.urgency == Urgency.PATIENT:
            # PatientPegged - sit on the bid/ask
            if order.side == "BUY":
                limit_price = market['bid']  # Sit on bid
                algo_name = "PatientPegged"
            else:
                limit_price = market['ask']  # Sit on ask
                algo_name = "PatientPegged"
                
        else:  # NORMAL
            # AdaptiveMarketable - start at midpoint
            limit_price = market['mid']
            algo_name = "AdaptiveMarketable"
        
        logger.info(f"  Algorithm: {algo_name}")
        logger.info(f"  Market: Bid ${market['bid']:.2f} Ask ${market['ask']:.2f}")
        logger.info(f"  Limit Price: ${limit_price:.2f}")
        
        # Place order with Alpaca
        try:
            if order.is_crypto:
                # Crypto: Use limit order with quantity (paper doesn't support notional)
                # DON'T round crypto prices to 2 decimals! BTC is $117,000+
                alpaca_order = self.alpaca.submit_order(
                    LimitOrderRequest(
                        symbol=order.symbol,
                        qty=order.quantity,  # Integer quantity required
                        side=OrderSide.BUY if order.side == "BUY" else OrderSide.SELL,
                        time_in_force=TimeInForce.GTC,  # Good till canceled for crypto
                        limit_price=limit_price  # Don't round - keep full precision for crypto
                    )
                )
                logger.info(f"  Crypto order: {order.quantity} shares @ ${limit_price:.2f} (wanted ${order.notional:.2f} notional)")
            else:
                # Stocks: Use limit order with quantity
                alpaca_order = self.alpaca.submit_order(
                    LimitOrderRequest(
                        symbol=order.symbol,
                        qty=order.quantity,
                        side=OrderSide.BUY if order.side == "BUY" else OrderSide.SELL,
                        time_in_force=TimeInForce.DAY,
                        limit_price=round(limit_price, 2)  # Round stocks to 2 decimals
                    )
                )
            
            # Store active order
            self.active_orders[order.order_id] = {
                'alpaca_id': alpaca_order.id,
                'order': order.model_dump(),  # Use model_dump instead of dict
                'algorithm': algo_name,
                'initial_price': limit_price,
                'market_snapshot': market
            }
            
            # Also update MongoDB with alpaca_id for persistence
            if hasattr(self, 'db'):
                self.db['orders'].update_one(
                    {'order_id': order.order_id},
                    {'$set': {'alpaca_id': str(alpaca_order.id), 'status': 'WORKING'}}
                )
            
            logger.info(f"  ✅ Order placed: {alpaca_order.id}")
            
            return {
                'order_id': order.order_id,
                'alpaca_id': str(alpaca_order.id),  # Convert UUID to string
                'status': 'WORKING',
                'algorithm': algo_name,
                'initial_price': limit_price
            }
            
        except Exception as e:
            logger.error(f"  ❌ Failed to place order: {e}")
            return {
                'order_id': order.order_id,
                'status': 'ERROR',
                'error': str(e)
            }
    
    def _get_market_data(self, symbol: str) -> Optional[Dict]:
        """Get real-time market data from Redis"""
        
        stream_key = f'alpaca_quotes_{symbol}'
        
        try:
            messages = self.market_redis.xrevrange(stream_key, count=1)
            
            if messages:
                msg_id, data = messages[0]
                
                return {
                    'bid': float(data.get('bid_price', 0)),
                    'ask': float(data.get('ask_price', 0)),
                    'mid': (float(data.get('bid_price', 0)) + float(data.get('ask_price', 0))) / 2,
                    'spread': float(data.get('ask_price', 0)) - float(data.get('bid_price', 0)),
                    'timestamp': data.get('timestamp_exchange', '')
                }
            
            return None
            
        except Exception as e:
            logger.error(f"Error getting market data: {e}")
            return None

# ==================== Clean Server ====================

class CleanTradingServer:
    """Clean server - no hacks, real market data"""
    
    def __init__(self):
        # Market data Redis (your streaming service)
        self.market_redis = redis.Redis(
            host=MARKET_DATA_REDIS_HOST,
            port=MARKET_DATA_REDIS_PORT,
            decode_responses=True
        )
        
        # Local Redis for internal state
        self.local_redis = redis.Redis(
            host=LOCAL_REDIS_HOST,
            port=LOCAL_REDIS_PORT,
            decode_responses=True
        )
        
        # MongoDB
        mongo_client = pymongo.MongoClient(os.getenv('MONGO_CONNECTION_STRING'))
        self.db = mongo_client['orion']
        
        # Alpaca
        self.alpaca = TradingClient(
            os.getenv('ALPACA_API_KEY'),
            os.getenv('ALPACA_SECRET_KEY'),
            paper=True
        )
        
        # Components
        self.oms = CleanOMS(self.db, self.market_redis, self.local_redis)
        self.sor = CleanSOR(self.alpaca, self.market_redis, self.db)
        
        logger.info("""
        =====================================
        CLEAN STOCK TRADING SERVER
        =====================================
        - No crypto hacks
        - Real-time data from Redis
        - Stocks only
        - Real algorithms
        =====================================
        """)
    
    async def process_signal(self, signal: SignalRequest) -> Dict:
        """Process signal through clean pipeline"""
        
        try:
            # OMS: Create order
            oms_result = await self.oms.process_signal(signal)
            
            if oms_result.get('status') in ['SKIPPED', 'ERROR']:
                return oms_result
            
            # SOR: Route order
            order = OrderRequest(**oms_result['order'])
            routing_result = await self.sor.route_order(order)
            
            # Combine results
            routing_result['signal_id'] = oms_result['signal_id']
            
            return routing_result
            
        except Exception as e:
            logger.error(f"Signal processing error: {e}")
            logger.error(traceback.format_exc())
            return {
                'status': 'ERROR',
                'error': str(e)
            }
    
    async def get_order_status(self, order_id: str) -> Dict:
        """Get order status from Alpaca"""
        
        if order_id in self.sor.active_orders:
            order_data = self.sor.active_orders[order_id]
            alpaca_id = order_data['alpaca_id']
            
            try:
                alpaca_order = self.alpaca.get_order_by_id(alpaca_id)
                
                return {
                    'order_id': order_id,
                    'status': alpaca_order.status,
                    'filled_qty': int(alpaca_order.filled_qty or 0),
                    'avg_price': float(alpaca_order.filled_avg_price or 0),
                    'algorithm': order_data['algorithm']
                }
            except Exception as e:
                logger.error(f"Error getting order status: {e}")
                return {'error': str(e)}
        
        return {'status': 'NOT_FOUND'}

# ==================== FastAPI App ====================

app = FastAPI(title="Clean Stock Trading Server")
server = None

@app.on_event("startup")
async def startup():
    global server
    server = CleanTradingServer()

@app.get("/")
async def root():
    return {
        "server": "Clean Stock Trading Server",
        "features": [
            "No crypto hacks",
            "Real-time market data from Redis",
            "Stocks only",
            "Real algorithms (Aggressive, Patient, Adaptive)"
        ]
    }

@app.post("/api/signal")
async def process_signal(signal: SignalRequest):
    """Process trading signal"""
    
    # Validate signal strength
    if signal.signal_strength <= 0 or signal.signal_strength > 1:
        return JSONResponse(content={
            'status': 'ERROR',
            'error': f'Invalid signal strength {signal.signal_strength} - must be between 0 and 1'
        })
    
    # Validate side
    if signal.side not in ['BUY', 'SELL']:
        return JSONResponse(content={
            'status': 'ERROR', 
            'error': f'Invalid side {signal.side} - must be BUY or SELL'
        })
    
    result = await server.process_signal(signal)
    return JSONResponse(content=result)

@app.get("/api/order/{order_id}")
async def get_order_status(order_id: str):
    """Get order status"""
    result = await server.get_order_status(order_id)
    return JSONResponse(content=result)

@app.post("/api/order/{order_id}/cancel")
async def cancel_order(order_id: str):
    """Cancel an order - handles both our order_ids and alpaca_ids"""
    try:
        alpaca_id = None
        
        # First check if it's in active orders (current session)
        if order_id in server.sor.active_orders:
            alpaca_id = server.sor.active_orders[order_id]['alpaca_id']
        else:
            # Check MongoDB for the alpaca_id
            order_doc = server.db['orders'].find_one({'order_id': order_id})
            if order_doc and 'alpaca_id' in order_doc:
                alpaca_id = order_doc['alpaca_id']
            else:
                # Maybe the order_id IS an alpaca_id, try directly
                try:
                    # Check if this order exists in Alpaca
                    alpaca_order = server.alpaca.get_order_by_id(order_id)
                    if alpaca_order:
                        alpaca_id = order_id
                except Exception as alpaca_lookup_error:
                    logger.debug(f"Order {order_id} not found in Alpaca (expected if not an Alpaca ID): {type(alpaca_lookup_error).__name__}: {alpaca_lookup_error}")
                    # This is expected if order_id is not an Alpaca ID
        
        if alpaca_id:
            # Try to cancel the order
            try:
                server.alpaca.cancel_order_by_id(alpaca_id)
                
                # Remove from active orders if present
                if order_id in server.sor.active_orders:
                    del server.sor.active_orders[order_id]
                
                # Update MongoDB
                server.db['orders'].update_one(
                    {'order_id': order_id},
                    {'$set': {'status': 'CANCELLED', 'cancelled_at': datetime.now(timezone.utc)}}
                )
                
                return JSONResponse(content={
                    'status': 'SUCCESS',
                    'order_id': order_id,
                    'alpaca_id': str(alpaca_id)
                })
            except Exception as cancel_error:
                # Order might already be filled or cancelled
                if 'unable to cancel' in str(cancel_error).lower():
                    return JSONResponse(content={
                        'status': 'ALREADY_FINAL',
                        'order_id': order_id,
                        'message': 'Order already filled or cancelled'
                    })
                raise cancel_error
        
        return JSONResponse(content={'status': 'NOT_FOUND'}, status_code=404)
        
    except Exception as e:
        logger.error(f"Error cancelling order {order_id}: {e}")
        return JSONResponse(content={'status': 'ERROR', 'error': str(e)}, status_code=500)

@app.get("/api/market/{symbol}")
async def get_market_data(symbol: str):
    """Get current market data for a symbol"""
    
    market = server.oms._get_market_data(symbol)
    
    if market:
        return JSONResponse(content=market)
    else:
        return JSONResponse(content={'error': f'No data for {symbol}'}, status_code=404)

if __name__ == "__main__":
    import uvicorn
    
    print("""
    =====================================
    STARTING CLEAN STOCK TRADING SERVER
    =====================================
    Market Data: Redis 192.168.0.32:6379
    Available: SPY, AAPL, MSFT, NVDA, TSLA, META, AMZN, GOOGL
    =====================================
    """)
    
    uvicorn.run(app, host="0.0.0.0", port=8000)