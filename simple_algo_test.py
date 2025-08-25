#!/usr/bin/env python3
"""
SIMPLE ALGORITHM TEST
Quick test of algorithms with real market data
"""

import os
import json
import time
import redis
from datetime import datetime
from dotenv import load_dotenv

# Load environment
load_dotenv()

import pymongo
from alpaca.trading.client import TradingClient
from alpaca.trading.requests import LimitOrderRequest
from alpaca.trading.enums import OrderSide, TimeInForce

# Connect to market data Redis
market_redis = redis.Redis(host='192.168.0.32', port=6379, decode_responses=True)

# MongoDB
mongo_client = pymongo.MongoClient(os.getenv('MONGO_CONNECTION_STRING'))
db = mongo_client['orion']

# Alpaca
alpaca = TradingClient(
    os.getenv('ALPACA_API_KEY'),
    os.getenv('ALPACA_SECRET_KEY'),
    paper=True
)

def get_market_data(symbol):
    """Get current market data from Redis"""
    
    stream_key = f'alpaca_quotes_{symbol}'
    messages = market_redis.xrevrange(stream_key, count=1)
    
    if messages:
        msg_id, data = messages[0]
        return {
            'bid': float(data.get('bid_price', 0)),
            'ask': float(data.get('ask_price', 0)),
            'spread': float(data.get('ask_price', 0)) - float(data.get('bid_price', 0))
        }
    return None

def test_algorithm(symbol, side, urgency):
    """Test a specific algorithm"""
    
    print(f"\n{'='*50}")
    print(f"Testing: {symbol} {side} ({urgency})")
    print('='*50)
    
    # Get market data
    market = get_market_data(symbol)
    if not market:
        print(f"❌ No market data for {symbol}")
        return
    
    print(f"Market: Bid ${market['bid']:.2f} Ask ${market['ask']:.2f} Spread ${market['spread']:.2f}")
    
    # Determine algorithm and price
    if urgency == 'urgent':
        algo = "AggressiveMarketable"
        if side == 'BUY':
            price = market['ask'] * 1.001  # Above ask
        else:
            price = market['bid'] * 0.999  # Below bid
            
    elif urgency == 'patient':
        algo = "PatientPegged"
        if side == 'BUY':
            price = market['bid']  # At bid
        else:
            price = market['ask']  # At ask
            
    else:  # normal
        algo = "AdaptiveMarketable"
        price = (market['bid'] + market['ask']) / 2  # Midpoint
    
    print(f"Algorithm: {algo}")
    print(f"Limit Price: ${price:.2f}")
    
    # Calculate position size (simple)
    quantity = max(1, int(100 / price))  # About $100 worth
    
    print(f"Quantity: {quantity} shares")
    
    # Place order
    try:
        order = alpaca.submit_order(
            LimitOrderRequest(
                symbol=symbol,
                qty=quantity,
                side=OrderSide.BUY if side == 'BUY' else OrderSide.SELL,
                time_in_force=TimeInForce.DAY,
                limit_price=round(price, 2)
            )
        )
        
        print(f"✅ Order placed: {order.id}")
        
        # Check status after 2 seconds
        time.sleep(2)
        order_status = alpaca.get_order_by_id(order.id)
        print(f"Status: {order_status.status}")
        
        if order_status.filled_qty:
            print(f"Filled: {order_status.filled_qty} @ ${order_status.filled_avg_price}")
        
        # Cancel if not filled
        if order_status.status in ['new', 'accepted', 'pending_new', 'partially_filled']:
            alpaca.cancel_order_by_id(order.id)
            print("Order cancelled")
            
    except Exception as e:
        print(f"❌ Error: {e}")

def main():
    print("""
    =====================================
    SIMPLE ALGORITHM TEST
    =====================================
    Testing algorithms with real market data
    =====================================
    """)
    
    # Test different scenarios
    test_cases = [
        ('SPY', 'BUY', 'urgent'),
        ('SPY', 'SELL', 'patient'),
        ('AAPL', 'BUY', 'normal'),
        ('AAPL', 'SELL', 'urgent'),
        ('MSFT', 'BUY', 'patient'),
        ('NVDA', 'SELL', 'normal'),
    ]
    
    for symbol, side, urgency in test_cases:
        test_algorithm(symbol, side, urgency)
        time.sleep(3)  # Don't overwhelm the system
    
    print("\n" + "="*50)
    print("ALGORITHM SUMMARY")
    print("="*50)
    print("✅ AggressiveMarketable: Crosses spread for urgent orders")
    print("✅ PatientPegged: Sits on bid/ask for patient orders")
    print("✅ AdaptiveMarketable: Starts at midpoint for normal orders")
    print("="*50)

if __name__ == "__main__":
    main()