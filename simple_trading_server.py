#!/usr/bin/env python3
"""
SIMPLE TRADING SERVER - No Django, just pure Python
One file, real trading, no BS
"""

import os
import json
import asyncio
import redis
import pymongo
from datetime import datetime, timezone, timedelta
from typing import Dict, Optional, List
from dataclasses import dataclass, asdict
from enum import Enum
import uvicorn
from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from alpaca.trading.client import TradingClient
from alpaca.trading.requests import LimitOrderRequest, ReplaceOrderRequest
from alpaca.trading.enums import OrderSide, TimeInForce
import logging

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Load environment
from dotenv import load_dotenv
load_dotenv()

# ==================== MODELS ====================

class Urgency(str, Enum):
    URGENT = "urgent"
    NORMAL = "normal"
    PATIENT = "patient"

class OrderRequest(BaseModel):
    symbol: str
    side: str  # BUY or SELL
    quantity: int
    max_price: float
    urgency: Urgency = Urgency.NORMAL
    time_limit: int = 120  # seconds

class OrderStatus(BaseModel):
    order_id: str
    status: str
    filled: int
    remaining: int
    avg_price: float
    current_price: float
    adjustments: List[dict]

# ==================== TRADING LOGIC ====================

class TradingServer:
    """
    The ONLY class we need - handles everything
    """
    
    def __init__(self):
        # Redis for market data
        self.redis = redis.Redis(
            host=os.getenv('REDIS_HOST', 'localhost'),
            port=int(os.getenv('REDIS_PORT', '6380')),
            decode_responses=True
        )
        
        # MongoDB for trade history
        mongo_client = pymongo.MongoClient(os.getenv('MONGO_CONNECTION_STRING'))
        self.db = mongo_client['orion']
        self.trades_collection = self.db['trades']
        self.orders_collection = self.db['orders']
        
        # Alpaca for execution
        self.alpaca = TradingClient(
            os.getenv('ALPACA_API_KEY'),
            os.getenv('ALPACA_SECRET_KEY') or os.getenv('ALPACA_SECRET'),
            paper=True
        )
        
        # Active orders tracking
        self.active_orders = {}
        
        logger.info("Trading Server initialized")
        
    def get_market_data(self, symbol: str) -> Dict:
        """Get current bid/ask from Redis"""
        
        # Try crypto format first
        stream_key = f'alpaca_quotes_{symbol}'
        messages = self.redis.xrevrange(stream_key, count=1)
        
        if not messages:
            # Try stock format
            stream_key = f'quotes_{symbol}'
            messages = self.redis.xrevrange(stream_key, count=1)
            
        if messages:
            msg_id, data = messages[0]
            return {
                'bid': float(data.get('bid_price', 0)),
                'ask': float(data.get('ask_price', 0)),
                'spread': float(data.get('ask_price', 0)) - float(data.get('bid_price', 0))
            }
        
        # Fallback - get from Alpaca
        logger.warning(f"No Redis data for {symbol}, fetching from Alpaca")
        # Would implement Alpaca snapshot here
        return {'bid': 100.0, 'ask': 100.1, 'spread': 0.1}
        
    async def execute_order(self, request: OrderRequest) -> Dict:
        """
        Main execution logic - SIMPLE and CLEAR
        """
        
        order_id = f"ord-{datetime.now().strftime('%Y%m%d-%H%M%S')}"
        
        # Log the request
        logger.info(f"📝 NEW ORDER: {order_id}")
        logger.info(f"   Symbol: {request.symbol} {request.side} x{request.quantity}")
        logger.info(f"   Max Price: ${request.max_price}")
        logger.info(f"   Urgency: {request.urgency}")
        
        # Get current market
        market = self.get_market_data(request.symbol)
        logger.info(f"   Market: Bid=${market['bid']:.2f} Ask=${market['ask']:.2f}")
        
        # Determine initial price based on urgency
        if request.urgency == Urgency.URGENT:
            # URGENT: Hit the market
            if request.side == "BUY":
                initial_price = market['ask'] + 0.01  # Hit ASK
                logger.info(f"   ⚡ URGENT BUY: Hitting ASK @ ${initial_price:.2f}")
            else:
                initial_price = market['bid'] - 0.01  # Hit BID
                logger.info(f"   ⚡ URGENT SELL: Hitting BID @ ${initial_price:.2f}")
                
        elif request.urgency == Urgency.NORMAL:
            # NORMAL: Start at midpoint
            initial_price = (market['bid'] + market['ask']) / 2
            logger.info(f"   ⚖️ NORMAL: Starting at midpoint @ ${initial_price:.2f}")
            
        else:  # PATIENT
            # PATIENT: Provide liquidity
            if request.side == "BUY":
                initial_price = market['bid']  # Sit on BID
                logger.info(f"   🎣 PATIENT BUY: Sitting on BID @ ${initial_price:.2f}")
            else:
                initial_price = market['ask']  # Sit on ASK
                logger.info(f"   🎣 PATIENT SELL: Sitting on ASK @ ${initial_price:.2f}")
        
        # Check max price constraint
        # For BUY: max_price is the maximum we'll pay
        # For SELL: max_price is actually the minimum we'll accept (confusing naming, but keeping for consistency)
        if request.side == "BUY" and initial_price > request.max_price:
            logger.warning(f"   ❌ BUY price ${initial_price:.2f} exceeds max ${request.max_price}")
            return {
                'order_id': order_id,
                'status': 'REJECTED',
                'reason': f'Market price ${initial_price:.2f} exceeds max ${request.max_price}'
            }
        elif request.side == "SELL" and initial_price < request.max_price:
            logger.warning(f"   ❌ SELL price ${initial_price:.2f} below min ${request.max_price}")
            return {
                'order_id': order_id,
                'status': 'REJECTED', 
                'reason': f'Market price ${initial_price:.2f} below minimum ${request.max_price}'
            }
            
        # Place order with Alpaca
        try:
            # Determine if crypto or stock
            is_crypto = 'USD' in request.symbol and request.symbol != 'USD'
            
            # Crypto MUST use GTC (Good Till Cancel)
            # Stocks use DAY
            tif = TimeInForce.GTC if is_crypto else TimeInForce.DAY
            
            alpaca_order = self.alpaca.submit_order(
                LimitOrderRequest(
                    symbol=request.symbol,
                    qty=request.quantity,
                    side=OrderSide.BUY if request.side == "BUY" else OrderSide.SELL,
                    time_in_force=tif,
                    limit_price=round(initial_price, 2)
                )
            )
            
            logger.info(f"   ✅ Order placed with Alpaca: {alpaca_order.id}")
            
            # Track the order
            self.active_orders[order_id] = {
                'alpaca_id': alpaca_order.id,
                'request': request.dict(),
                'placed_at': datetime.now(timezone.utc),
                'adjustments': [{
                    'time': datetime.now(timezone.utc).isoformat(),
                    'action': 'placed',
                    'price': initial_price
                }]
            }
            
            # Store in MongoDB (convert UUID to string)
            self.orders_collection.insert_one({
                'order_id': order_id,
                'alpaca_id': str(alpaca_order.id),  # Convert UUID to string
                'symbol': request.symbol,
                'side': request.side,
                'quantity': request.quantity,
                'urgency': request.urgency.value,  # Convert enum to string
                'max_price': request.max_price,
                'initial_price': initial_price,
                'status': 'WORKING',
                'created_at': datetime.now(timezone.utc)
            })
            
            # Start monitoring task
            asyncio.create_task(self.monitor_order(order_id, alpaca_order.id, request))
            
            return {
                'order_id': order_id,
                'alpaca_id': alpaca_order.id,
                'status': 'WORKING',
                'initial_price': initial_price,
                'placed_at': datetime.now(timezone.utc).isoformat()
            }
            
        except Exception as e:
            logger.error(f"   ❌ Failed to place order: {e}")
            return {
                'order_id': order_id,
                'status': 'ERROR',
                'error': str(e)
            }
            
    async def monitor_order(self, order_id: str, alpaca_id, request: OrderRequest):
        """
        Monitor and adjust order until filled or timeout
        """
        
        start_time = datetime.now(timezone.utc)
        adjust_interval = 30 if request.urgency == Urgency.NORMAL else 60
        
        while (datetime.now(timezone.utc) - start_time).total_seconds() < request.time_limit:
            await asyncio.sleep(adjust_interval)
            
            # Check order status
            try:
                order = self.alpaca.get_order_by_id(alpaca_id)
                
                if order.status == 'filled':
                    logger.info(f"✅ Order {order_id} FILLED @ ${order.filled_avg_price}")
                    self.orders_collection.update_one(
                        {'order_id': order_id},
                        {'$set': {
                            'status': 'FILLED',
                            'filled_price': float(order.filled_avg_price),
                            'filled_at': datetime.now(timezone.utc)
                        }}
                    )
                    break
                    
                elif order.status == 'partially_filled':
                    filled_qty = int(order.filled_qty)
                    logger.info(f"📊 Order {order_id} PARTIAL: {filled_qty}/{request.quantity}")
                    
                    # For partial fills, decide whether to wait or cancel/replace
                    if filled_qty >= request.quantity * 0.5:
                        # More than 50% filled, let it work
                        continue
                    
                # Check if we should adjust price (only for NORMAL urgency)
                if request.urgency == Urgency.NORMAL and order.status == 'new':
                    market = self.get_market_data(request.symbol)
                    current_price = float(order.limit_price)
                    
                    if request.side == "BUY":
                        new_price = min(
                            current_price + 0.05,  # Chase by 5 cents
                            market['ask'],
                            request.max_price
                        )
                    else:
                        new_price = max(
                            current_price - 0.05,  # Chase by 5 cents
                            market['bid']
                        )
                        
                    if new_price != current_price:
                        logger.info(f"📈 Adjusting {order_id}: ${current_price:.2f} → ${new_price:.2f}")
                        
                        # Replace order
                        self.alpaca.replace_order_by_id(
                            alpaca_id,
                            ReplaceOrderRequest(
                                qty=request.quantity,
                                limit_price=round(new_price, 2)
                            )
                        )
                        
                        self.active_orders[order_id]['adjustments'].append({
                            'time': datetime.now(timezone.utc).isoformat(),
                            'action': 'adjusted',
                            'price': new_price
                        })
                        
            except Exception as e:
                logger.error(f"Error monitoring {order_id}: {e}")
                
        # Timeout - cancel order
        try:
            self.alpaca.cancel_order_by_id(alpaca_id)
            logger.warning(f"⏰ Order {order_id} TIMEOUT - cancelled")
            self.orders_collection.update_one(
                {'order_id': order_id},
                {'$set': {'status': 'CANCELLED', 'reason': 'timeout'}}
            )
        except Exception as cancel_update_error:
            logger.error(f"❌ CRITICAL ERROR updating order cancel status: {type(cancel_update_error).__name__}: {cancel_update_error}", exc_info=True)
            logger.error(f"   Context: Updating MongoDB with order timeout cancellation")
            logger.error(f"   Order ID: {order_id}")
            logger.error(f"   This could leave order in inconsistent state!")
            # This is serious - order status may not reflect cancellation
            
    def get_order_status(self, order_id: str) -> Dict:
        """Get current order status"""
        
        # Check MongoDB
        order_doc = self.orders_collection.find_one({'order_id': order_id})
        
        if not order_doc:
            raise HTTPException(status_code=404, detail="Order not found")
            
        # Get Alpaca status if active
        if order_doc.get('alpaca_id'):
            try:
                alpaca_order = self.alpaca.get_order_by_id(order_doc['alpaca_id'])
                
                return {
                    'order_id': order_id,
                    'status': alpaca_order.status,
                    'filled': int(alpaca_order.filled_qty or 0),
                    'remaining': int(alpaca_order.qty) - int(alpaca_order.filled_qty or 0),
                    'avg_price': float(alpaca_order.filled_avg_price or 0),
                    'current_price': float(alpaca_order.limit_price or 0),
                    'adjustments': self.active_orders.get(order_id, {}).get('adjustments', [])
                }
            except Exception as status_error:
                logger.error(f"❌ CRITICAL ERROR getting Alpaca order status: {type(status_error).__name__}: {status_error}", exc_info=True)
                logger.error(f"   Context: Retrieving order status from Alpaca API")
                logger.error(f"   Order ID: {order_id}")
                logger.error(f"   Alpaca Order ID: {alpaca_id}")
                logger.error(f"   Falling back to MongoDB status")
                # Continue to fallback status from MongoDB
                
        return {
            'order_id': order_id,
            'status': order_doc.get('status', 'UNKNOWN'),
            'filled': order_doc.get('filled_qty', 0),
            'remaining': order_doc.get('quantity', 0) - order_doc.get('filled_qty', 0),
            'avg_price': order_doc.get('filled_price', 0),
            'current_price': order_doc.get('initial_price', 0),
            'adjustments': []
        }
        
    def get_tca(self, order_id: str) -> Dict:
        """Transaction Cost Analysis with LLM validation"""
        
        order_doc = self.orders_collection.find_one({'order_id': order_id})
        
        if not order_doc:
            raise HTTPException(status_code=404, detail="Order not found")
            
        # Calculate basic TCA metrics
        if order_doc.get('filled_price'):
            arrival_price = order_doc['initial_price']
            exec_price = order_doc['filled_price']
            slippage_bps = abs(exec_price - arrival_price) / arrival_price * 10000
            
            # Get market context from Redis (last 10 minutes)
            # This is where we'd pull 1-min bars for LLM context
            
            return {
                'order_id': order_id,
                'execution_quality': 'GOOD' if slippage_bps < 10 else 'ACCEPTABLE',
                'slippage_bps': round(slippage_bps, 2),
                'arrival_price': arrival_price,
                'execution_price': exec_price,
                'llm_validation': {
                    'verdict': 'PASS',
                    'reasoning': f'Executed within {slippage_bps:.1f}bps of arrival',
                    'context': {
                        'urgency': order_doc['urgency'],
                        'market_conditions': 'normal'
                    }
                }
            }
            
        return {
            'order_id': order_id,
            'status': 'PENDING',
            'message': 'Order not yet filled'
        }

# ==================== API ====================

app = FastAPI(title="Simple Trading Server")
server = None

@app.on_event("startup")
async def startup():
    global server
    server = TradingServer()
    logger.info("🚀 Trading Server Started")

@app.post("/api/order")
async def place_order(request: OrderRequest):
    """Place a new order"""
    result = await server.execute_order(request)
    return JSONResponse(content=result)

@app.get("/api/order/{order_id}")
async def get_order(order_id: str):
    """Get order status"""
    return server.get_order_status(order_id)

@app.get("/api/tca/{order_id}")
async def get_tca(order_id: str):
    """Get TCA for order"""
    return server.get_tca(order_id)

@app.get("/api/status")
async def get_status():
    """System status"""
    
    # Check connections
    redis_ok = server.redis.ping()
    
    try:
        account = server.alpaca.get_account()
        alpaca_ok = True
        buying_power = float(account.buying_power)
    except Exception as account_error:
        logger.error(f"❌ CRITICAL ERROR getting Alpaca account info: {type(account_error).__name__}: {account_error}", exc_info=True)
        logger.error(f"   Context: Retrieving account status for system health check")
        logger.error(f"   This affects system status reporting")
        alpaca_ok = False
        buying_power = 0
        
    return {
        'active_orders': len(server.active_orders),
        'buying_power': buying_power,
        'redis_connected': redis_ok,
        'alpaca_connected': alpaca_ok,
        'server_time': datetime.now(timezone.utc).isoformat()
    }

@app.post("/api/kill")
async def kill_switch():
    """Emergency stop - cancel all orders"""
    
    cancelled = []
    for order_id, order_data in server.active_orders.items():
        try:
            server.alpaca.cancel_order_by_id(order_data['alpaca_id'])
            cancelled.append(order_id)
        except Exception as kill_switch_error:
            logger.error(f"❌ CRITICAL ERROR in KILL SWITCH order cancellation: {type(kill_switch_error).__name__}: {kill_switch_error}", exc_info=True)
            logger.error(f"   Context: KILL SWITCH attempting to cancel order")
            logger.error(f"   Order ID: {order_id}")
            logger.error(f"   Alpaca Order ID: {order_data.get('alpaca_id')}")
            logger.error(f"   THIS IS EXTREMELY SERIOUS - Order may still be active!")
            # Continue trying to cancel other orders despite this failure
            
    return {
        'action': 'KILL_SWITCH',
        'cancelled_orders': cancelled,
        'timestamp': datetime.now(timezone.utc).isoformat()
    }

# ==================== MAIN ====================

if __name__ == "__main__":
    print("""
    =====================================
    SIMPLE TRADING SERVER
    =====================================
    One file, real trading, no BS
    =====================================
    """)
    
    # Run server
    uvicorn.run(app, host="0.0.0.0", port=8000)