#!/usr/bin/env python3
"""
CRYPTO-ENABLED TRADING SERVER
- Handles crypto integer limitation with price scaling
- Stocks work normally (no scaling)
- Real market data from Redis or Alpaca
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
from alpaca.data import CryptoHistoricalDataClient
from alpaca.data.requests import CryptoLatestQuoteRequest

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Configuration
MARKET_DATA_REDIS_HOST = '192.168.0.32'
MARKET_DATA_REDIS_PORT = 6379
LOCAL_REDIS_HOST = 'localhost'
LOCAL_REDIS_PORT = 6380

# Crypto scaling factor
CRYPTO_SCALE = 1000  # Divide price by this, multiply quantity by this

# ==================== Models ====================

class Urgency(str, Enum):
    URGENT = "urgent"
    NORMAL = "normal"
    PATIENT = "patient"

class SignalRequest(BaseModel):
    symbol: str = Field(..., description="Stock or crypto symbol")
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
    quantity: float  # Can be fractional for internal use
    urgency: Urgency
    max_price: float
    strategy_id: str

# ==================== OMS with Crypto Support ====================

class CryptoEnabledOMS:
    """OMS that handles both crypto and stocks"""
    
    def __init__(self, db, market_redis, local_redis):
        self.db = db
        self.market_redis = market_redis
        self.local_redis = local_redis
        
        # Risk parameters
        self.risk_per_trade_gbp = 100
        self.max_gap_risk_pct = 0.15
        
        logger.info("Crypto-Enabled OMS initialized")
    
    def is_crypto(self, symbol: str) -> bool:
        """Check if symbol is crypto"""
        return symbol.endswith('USD') and symbol not in ['SPY', 'QQQ']
    
    async def process_signal(self, signal: SignalRequest) -> Dict:
        """Process signal for crypto or stocks"""
        
        signal_id = f"sig-{datetime.now().strftime('%Y%m%d-%H%M%S')}"
        
        # Get market data
        market = self._get_market_data(signal.symbol)
        
        if not market:
            logger.warning(f"No market data for {signal.symbol}")
            return {
                'status': 'ERROR',
                'reason': f'No market data for {signal.symbol}'
            }
        
        # Calculate position size
        is_crypto = self.is_crypto(signal.symbol)
        
        if is_crypto:
            # For crypto, calculate based on dollar value
            position_value_gbp = self.risk_per_trade_gbp / self.max_gap_risk_pct
            position_value_usd = position_value_gbp * 1.3  # Rough GBP/USD
            
            # Calculate fractional shares needed
            fractional_shares = position_value_usd / market['mid']
            
            # For paper trading, we'll scale this up
            # Instead of 0.001 BTC, we'll trade 1 unit at 1/1000th price
            scaled_quantity = max(1, int(fractional_shares * CRYPTO_SCALE))
            
            logger.info(f"Crypto position: {fractional_shares:.6f} {signal.symbol} "
                       f"scaled to {scaled_quantity} units")
        else:
            # Stocks - normal integer shares
            position_value_gbp = self.risk_per_trade_gbp / self.max_gap_risk_pct
            raw_shares = position_value_gbp / market['mid']
            shares = max(1, int(round(raw_shares)))
            scaled_quantity = shares
        
        # Log signal
        signal_doc = {
            'signal_id': signal_id,
            'timestamp': datetime.now(timezone.utc),
            'symbol': signal.symbol,
            'side': signal.side,
            'signal_strength': signal.signal_strength,
            'urgency': signal.urgency,
            'strategy_id': signal.strategy_id,
            'market_snapshot': market,
            'is_crypto': is_crypto
        }
        
        self.db['signals'].insert_one(signal_doc)
        
        # Create order
        order_id = f"ord-{datetime.now().strftime('%Y%m%d-%H%M%S-%f')}"
        
        order = {
            'order_id': order_id,
            'signal_id': signal_id,
            'symbol': signal.symbol,
            'side': signal.side,
            'quantity': scaled_quantity,
            'original_quantity': fractional_shares if is_crypto else scaled_quantity,
            'urgency': signal.urgency,
            'max_price': market['ask'] * 1.01 if signal.side == 'BUY' else market['bid'] * 0.99,
            'strategy_id': signal.strategy_id,
            'is_crypto': is_crypto,
            'scaling_applied': is_crypto
        }
        
        # Store order
        order_doc = {
            **order,
            'timestamp': datetime.now(timezone.utc),
            'status': 'PENDING',
            'market_snapshot': market
        }
        
        self.db['orders'].insert_one(order_doc)
        
        logger.info(f"Order created: {order_id} for {signal.symbol} "
                   f"qty={scaled_quantity} {'(scaled)' if is_crypto else ''}")
        
        return {
            'status': 'OK',
            'signal_id': signal_id,
            'order': order
        }
    
    def _get_market_data(self, symbol: str) -> Optional[Dict]:
        """Get market data from Redis or Alpaca"""
        
        # Try Redis first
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
                    'timestamp': data.get('timestamp_exchange', ''),
                    'source': 'redis_stream'
                }
        except Exception as e:
            logger.error(f"Redis error: {e}")
        
        # Fallback to Alpaca for crypto
        if self.is_crypto(symbol):
            try:
                crypto_client = CryptoHistoricalDataClient()
                # Convert BTCUSD to BTC/USD format
                alpaca_symbol = symbol.replace('USD', '/USD')
                request = CryptoLatestQuoteRequest(symbol_or_symbols=alpaca_symbol)
                quotes = crypto_client.get_crypto_latest_quote(request)
                
                if alpaca_symbol in quotes:
                    quote = quotes[alpaca_symbol]
                    return {
                        'bid': float(quote.bid_price),
                        'ask': float(quote.ask_price),
                        'mid': (float(quote.bid_price) + float(quote.ask_price)) / 2,
                        'spread': float(quote.ask_price) - float(quote.bid_price),
                        'timestamp': str(quote.timestamp),
                        'source': 'alpaca_direct'
                    }
            except Exception as e:
                logger.error(f"Alpaca crypto error: {e}")
        
        return None

# ==================== SOR with Crypto Support ====================

class CryptoEnabledSOR:
    """Smart Order Router with crypto support"""
    
    def __init__(self, alpaca, market_redis, db):
        self.alpaca = alpaca
        self.market_redis = market_redis
        self.db = db
        self.active_orders = {}
        
        logger.info("Crypto-Enabled SOR initialized")
    
    async def route_order(self, order: OrderRequest) -> Dict:
        """Route order with appropriate algorithm"""
        
        # Check for wash trades
        existing_orders = self._check_wash_trade(order.symbol, order.side)
        if existing_orders:
            logger.warning(f"Wash trade prevented for {order.symbol}")
            return {
                'order_id': order.order_id,
                'status': 'ERROR',
                'error': f'Wash trade prevented - existing {existing_orders[0]["side"]} order'
            }
        
        # Select algorithm
        if order.urgency == Urgency.URGENT:
            algo_name = "AggressiveMarketable"
        elif order.urgency == Urgency.PATIENT:
            algo_name = "PatientPegged"
        else:
            algo_name = "AdaptiveMarketable"
        
        logger.info(f"Selected {algo_name} for {order.symbol}")
        
        # Get current market
        is_crypto = order.symbol.endswith('USD') and order.symbol not in ['SPY', 'QQQ']
        market = self._get_market_data(order.symbol, is_crypto)
        
        if not market:
            return {
                'order_id': order.order_id,
                'status': 'ERROR',
                'error': 'No market data available'
            }
        
        # Calculate limit price based on algorithm
        if algo_name == "AggressiveMarketable":
            # Cross the spread
            limit_price = market['ask'] * 1.001 if order.side == 'BUY' else market['bid'] * 0.999
        elif algo_name == "PatientPegged":
            # Sit on bid/ask
            limit_price = market['bid'] if order.side == 'BUY' else market['ask']
        else:
            # Start at midpoint
            limit_price = market['mid']
        
        # Apply scaling for crypto
        if is_crypto:
            # Scale price down for paper trading
            scaled_price = limit_price / CRYPTO_SCALE
            scaled_quantity = int(order.quantity)  # Already scaled in OMS
            
            logger.info(f"Crypto order scaling: Price {limit_price:.2f} -> {scaled_price:.2f}, "
                       f"Qty {order.quantity}")
        else:
            scaled_price = limit_price
            scaled_quantity = int(order.quantity)
        
        # Place order with Alpaca
        try:
            # Convert symbol format for crypto (BTCUSD -> BTC/USD)
            alpaca_symbol = order.symbol.replace('USD', '/USD') if is_crypto else order.symbol
            
            order_data = LimitOrderRequest(
                symbol=alpaca_symbol,
                qty=scaled_quantity,
                side=OrderSide.BUY if order.side == 'BUY' else OrderSide.SELL,
                type='limit',
                limit_price=round(scaled_price, 2),
                time_in_force=TimeInForce.GTC if is_crypto else TimeInForce.DAY
            )
            
            alpaca_order = self.alpaca.submit_order(order_data)
            
            # Track order
            self.active_orders[order.order_id] = {
                'alpaca_id': str(alpaca_order.id),
                'symbol': order.symbol,
                'side': order.side,
                'algorithm': algo_name,
                'original_price': limit_price,
                'scaled_price': scaled_price,
                'is_crypto': is_crypto
            }
            
            # Update MongoDB
            self.db['orders'].update_one(
                {'order_id': order.order_id},
                {'$set': {
                    'alpaca_id': str(alpaca_order.id),
                    'status': 'WORKING',
                    'algorithm': algo_name,
                    'initial_price': limit_price,
                    'scaled_price': scaled_price
                }}
            )
            
            logger.info(f"✅ Order placed: {alpaca_order.id} at ${scaled_price:.2f}")
            
            return {
                'order_id': order.order_id,
                'alpaca_id': str(alpaca_order.id),
                'status': 'WORKING',
                'algorithm': algo_name,
                'initial_price': limit_price,
                'scaled_price': scaled_price,
                'is_crypto': is_crypto
            }
            
        except Exception as e:
            logger.error(f"❌ Failed to place order: {e}")
            return {
                'order_id': order.order_id,
                'status': 'ERROR',
                'error': str(e)
            }
    
    def _get_market_data(self, symbol: str, is_crypto: bool) -> Optional[Dict]:
        """Get market data"""
        
        stream_key = f'alpaca_quotes_{symbol}'
        
        try:
            messages = self.market_redis.xrevrange(stream_key, count=1)
            
            if messages:
                msg_id, data = messages[0]
                
                return {
                    'bid': float(data.get('bid_price', 0)),
                    'ask': float(data.get('ask_price', 0)),
                    'mid': (float(data.get('bid_price', 0)) + float(data.get('ask_price', 0))) / 2,
                    'spread': float(data.get('ask_price', 0)) - float(data.get('bid_price', 0))
                }
        except Exception as redis_market_error:
            logger.error(f"❌ CRITICAL ERROR getting market data from Redis: {type(redis_market_error).__name__}: {redis_market_error}", exc_info=True)
            logger.error(f"   Context: Retrieving market data from Redis stream")
            logger.error(f"   Symbol: {symbol}")
            logger.error(f"   Stream key: {stream_key}")
            logger.error(f"   Falling back to Alpaca API")
            # Continue to Alpaca fallback
        
        # Fallback to Alpaca for crypto
        if is_crypto:
            try:
                crypto_client = CryptoHistoricalDataClient()
                alpaca_symbol = symbol.replace('USD', '/USD')
                request = CryptoLatestQuoteRequest(symbol_or_symbols=alpaca_symbol)
                quotes = crypto_client.get_crypto_latest_quote(request)
                
                if alpaca_symbol in quotes:
                    quote = quotes[alpaca_symbol]
                    return {
                        'bid': float(quote.bid_price),
                        'ask': float(quote.ask_price),
                        'mid': (float(quote.bid_price) + float(quote.ask_price)) / 2,
                        'spread': float(quote.ask_price) - float(quote.bid_price)
                    }
            except Exception as alpaca_crypto_error:
                logger.error(f"❌ CRITICAL ERROR getting crypto data from Alpaca: {type(alpaca_crypto_error).__name__}: {alpaca_crypto_error}", exc_info=True)
                logger.error(f"   Context: Retrieving crypto market data from Alpaca API")
                logger.error(f"   Symbol: {symbol}")
                logger.error(f"   Alpaca symbol: {alpaca_symbol}")
                logger.error(f"   This could affect trading decisions!")
                # Continue to final fallback
        
        return None
    
    def _check_wash_trade(self, symbol: str, side: str) -> List[Dict]:
        """Check for potential wash trades"""
        
        conflicting = []
        for order_id, order_data in self.active_orders.items():
            if order_data['symbol'] == symbol and order_data['side'] != side:
                conflicting.append(order_data)
        
        return conflicting

# ==================== Server ====================

class CryptoEnabledServer:
    """Main server with crypto support"""
    
    def __init__(self):
        # Market data Redis
        self.market_redis = redis.Redis(
            host=MARKET_DATA_REDIS_HOST,
            port=MARKET_DATA_REDIS_PORT,
            decode_responses=True
        )
        
        # Local Redis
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
        self.oms = CryptoEnabledOMS(self.db, self.market_redis, self.local_redis)
        self.sor = CryptoEnabledSOR(self.alpaca, self.market_redis, self.db)
        
        logger.info("""
        =====================================
        CRYPTO-ENABLED TRADING SERVER
        =====================================
        - Crypto trading with price scaling
        - Stocks work normally
        - Real-time market data
        - Weekend testing ready!
        =====================================
        """)
    
    async def process_signal(self, signal: SignalRequest) -> Dict:
        """Process signal through pipeline"""
        
        try:
            # OMS: Create order
            oms_result = await self.oms.process_signal(signal)
            
            if oms_result.get('status') in ['ERROR']:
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
        """Get order status"""
        
        if order_id in self.sor.active_orders:
            order_data = self.sor.active_orders[order_id]
            alpaca_id = order_data['alpaca_id']
            
            try:
                alpaca_order = self.alpaca.get_order_by_id(alpaca_id)
                
                return {
                    'order_id': order_id,
                    'status': str(alpaca_order.status),
                    'filled_qty': float(alpaca_order.filled_qty or 0),
                    'avg_price': float(alpaca_order.filled_avg_price or 0),
                    'algorithm': order_data['algorithm'],
                    'is_crypto': order_data.get('is_crypto', False)
                }
            except Exception as e:
                logger.error(f"Error getting order status: {e}")
                return {'error': str(e)}
        
        return {'status': 'NOT_FOUND'}

# ==================== FastAPI App ====================

app = FastAPI(title="Crypto-Enabled Trading Server")
server = None

@app.on_event("startup")
async def startup():
    global server
    server = CryptoEnabledServer()

@app.get("/")
async def root():
    return {
        "server": "Crypto-Enabled Trading Server",
        "features": [
            "Crypto trading with price scaling",
            "Stocks work normally", 
            "Real-time market data",
            "Weekend testing ready"
        ]
    }

@app.post("/api/signal")
async def process_signal(signal: SignalRequest):
    """Process trading signal"""
    
    # Validate signal strength
    if signal.signal_strength <= 0 or signal.signal_strength > 1:
        return JSONResponse(content={
            'status': 'ERROR',
            'error': f'Invalid signal strength {signal.signal_strength}'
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
    """Cancel an order"""
    try:
        alpaca_id = None
        
        if order_id in server.sor.active_orders:
            alpaca_id = server.sor.active_orders[order_id]['alpaca_id']
        else:
            order_doc = server.db['orders'].find_one({'order_id': order_id})
            if order_doc and 'alpaca_id' in order_doc:
                alpaca_id = order_doc['alpaca_id']
        
        if alpaca_id:
            server.alpaca.cancel_order_by_id(alpaca_id)
            
            if order_id in server.sor.active_orders:
                del server.sor.active_orders[order_id]
            
            server.db['orders'].update_one(
                {'order_id': order_id},
                {'$set': {'status': 'CANCELLED'}}
            )
            
            return JSONResponse(content={
                'status': 'SUCCESS',
                'order_id': order_id,
                'alpaca_id': str(alpaca_id)
            })
        
        return JSONResponse(content={'status': 'NOT_FOUND'}, status_code=404)
        
    except Exception as e:
        logger.error(f"Error cancelling order {order_id}: {e}")
        return JSONResponse(content={'status': 'ERROR', 'error': str(e)}, status_code=500)

@app.get("/api/market/{symbol}")
async def get_market_data(symbol: str):
    """Get current market data"""
    
    is_crypto = server.oms.is_crypto(symbol)
    market = server.oms._get_market_data(symbol)
    
    if market:
        market['is_crypto'] = is_crypto
        return JSONResponse(content=market)
    
    return JSONResponse(content={'error': 'No market data'}, status_code=404)

@app.get("/api/health")
async def health():
    """Health check"""
    return {"status": "healthy"}

@app.get("/api/status")
async def status():
    """System status"""
    clock = server.alpaca.get_clock()
    
    return {
        "market_open": clock.is_open,
        "next_open": str(clock.next_open),
        "next_close": str(clock.next_close),
        "active_orders": len(server.sor.active_orders)
    }

@app.get("/api/metrics")
async def metrics():
    """System metrics"""
    
    # Get recent orders
    recent_orders = list(server.db['orders'].find(
        {},
        {'_id': 0}
    ).sort('timestamp', -1).limit(10))
    
    # Convert datetime objects to strings
    for order in recent_orders:
        if 'timestamp' in order and hasattr(order['timestamp'], 'isoformat'):
            order['timestamp'] = order['timestamp'].isoformat()
    
    return {
        "recent_orders": recent_orders,
        "active_orders": len(server.sor.active_orders)
    }

if __name__ == "__main__":
    import uvicorn
    
    print("""
    =====================================
    STARTING CRYPTO-ENABLED SERVER
    =====================================
    Market Data: Redis or Alpaca
    Crypto: Price scaling for paper trading
    Stocks: Normal operation
    =====================================
    """)
    
    uvicorn.run(app, host="0.0.0.0", port=8000)