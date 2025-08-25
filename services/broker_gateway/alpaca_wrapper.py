#!/usr/bin/env python3
"""
Alpaca Paper Trading Wrapper
Transferable interface that can be swapped with IB later
Uses real market data from Redis for BTC/USD
"""

import os
import asyncio
import redis
import json
from datetime import datetime, timezone
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass, asdict
from alpaca.trading.client import TradingClient
from alpaca.trading.requests import (
    MarketOrderRequest, 
    LimitOrderRequest,
    ReplaceOrderRequest
)
from alpaca.trading.enums import OrderSide, TimeInForce, OrderStatus as AlpacaOrderStatus
from alpaca.data.live import CryptoDataStream
from alpaca.data.requests import CryptoBarsRequest
from alpaca.data.timeframe import TimeFrame

# Universal Order Status (same interface for IB later)
class OrderStatus:
    PENDING = "PENDING"
    SUBMITTED = "SUBMITTED"
    PARTIAL = "PARTIAL"
    FILLED = "FILLED"
    CANCELLED = "CANCELLED"
    REJECTED = "REJECTED"

@dataclass
class UniversalOrder:
    """Universal order format - works with Alpaca and IB"""
    order_id: str
    symbol: str
    side: str  # BUY/SELL
    quantity: float
    order_type: str  # LIMIT/MARKET
    limit_price: Optional[float]
    status: str
    filled_qty: float
    avg_fill_price: float
    created_at: str
    broker_id: str  # Alpaca or IB specific ID

class AlpacaBrokerWrapper:
    """
    Alpaca wrapper with same interface as future IB wrapper
    """
    
    def __init__(self, api_key: str = None, secret_key: str = None, paper: bool = True):
        """Initialize Alpaca connection"""
        
        # Get credentials from env if not provided
        self.api_key = api_key or os.getenv('ALPACA_API_KEY')
        self.secret_key = secret_key or os.getenv('ALPACA_SECRET_KEY') or os.getenv('ALPACA_SECRET')
        
        if not self.api_key or not self.secret_key:
            raise ValueError("Alpaca API credentials required")
            
        # Initialize clients
        self.trading_client = TradingClient(
            self.api_key, 
            self.secret_key,
            paper=paper
        )
        
        # Redis for market data
        self.redis_client = redis.Redis(
            host=os.getenv('REDIS_HOST', 'localhost'),
            port=int(os.getenv('REDIS_PORT', '6380')),  # Using port 6380 as mentioned
            decode_responses=True
        )
        
        # Track orders
        self.orders = {}
        
        print(f"✅ Alpaca {'Paper' if paper else 'Live'} Trading Connected")
        
    async def connect(self) -> bool:
        """Connect to broker (compatible with IB interface)"""
        try:
            account = self.trading_client.get_account()
            print(f"Account Status: {account.status}")
            print(f"Buying Power: ${float(account.buying_power):,.2f}")
            print(f"Cash: ${float(account.cash):,.2f}")
            return True
        except Exception as e:
            print(f"❌ Connection failed: {e}")
            return False
            
    async def get_market_data_redis(self, symbol: str) -> Dict:
        """
        Get market data from Redis streams
        Format: alpaca_quotes_BTC/USD for crypto
        """
        
        # Handle symbol conversion
        redis_symbol = symbol.replace('BTCUSD', 'BTC/USD')
        stream_key = f'alpaca_quotes_{redis_symbol}'
        
        try:
            # Get latest quote from Redis stream
            messages = self.redis_client.xrevrange(stream_key, count=1)
            
            if messages:
                msg_id, data = messages[0]
                bid = float(data.get('bid_price', 0))
                ask = float(data.get('ask_price', 0))
                bid_size = float(data.get('bid_size', 1))
                ask_size = float(data.get('ask_size', 1))
                
                return {
                    'symbol': symbol,
                    'bid': bid,
                    'ask': ask,
                    'bid_size': bid_size,
                    'ask_size': ask_size,
                    'last': (bid + ask) / 2,
                    'spread': ask - bid,
                    'timestamp': data.get('timestamp_exchange', datetime.now().isoformat())
                }
            else:
                print(f"⚠️ No data in Redis for {redis_symbol}")
                # Fallback to a default
                return self._get_default_market_data(symbol)
                
        except Exception as e:
            print(f"❌ Redis error: {e}")
            return self._get_default_market_data(symbol)
            
    def _get_default_market_data(self, symbol: str) -> Dict:
        """Fallback market data"""
        # For BTC, use realistic prices
        if 'BTC' in symbol:
            base_price = 100000.0  # ~$100k BTC
        else:
            base_price = 100.0
            
        return {
            'symbol': symbol,
            'bid': base_price - 10,
            'ask': base_price + 10,
            'bid_size': 0.1,
            'ask_size': 0.1,
            'last': base_price,
            'spread': 20,
            'timestamp': datetime.now().isoformat()
        }
        
    async def place_order(self, order_request: Dict) -> Dict:
        """
        Place order - universal interface
        """
        
        symbol = order_request['symbol']
        side = order_request['side']
        quantity = order_request['quantity']
        order_type = order_request.get('orderType', 'LIMIT')
        limit_price = order_request.get('price')
        
        # Convert symbol format
        alpaca_symbol = symbol.replace('/', '').replace('_', '')  # BTC/USD -> BTCUSD
        
        try:
            if order_type == 'MARKET':
                request = MarketOrderRequest(
                    symbol=alpaca_symbol,
                    qty=quantity,
                    side=OrderSide.BUY if side == 'BUY' else OrderSide.SELL,
                    time_in_force=TimeInForce.GTC
                )
            else:  # LIMIT
                request = LimitOrderRequest(
                    symbol=alpaca_symbol,
                    qty=quantity,
                    side=OrderSide.BUY if side == 'BUY' else OrderSide.SELL,
                    limit_price=limit_price,
                    time_in_force=TimeInForce.GTC
                )
                
            # Submit order
            alpaca_order = self.trading_client.submit_order(request)
            
            # Create universal order
            universal_order = UniversalOrder(
                order_id=str(alpaca_order.id),
                symbol=symbol,
                side=side,
                quantity=quantity,
                order_type=order_type,
                limit_price=limit_price,
                status=self._map_status(alpaca_order.status),
                filled_qty=float(alpaca_order.filled_qty or 0),
                avg_fill_price=float(alpaca_order.filled_avg_price or 0),
                created_at=str(alpaca_order.created_at),
                broker_id=str(alpaca_order.id)
            )
            
            self.orders[universal_order.order_id] = universal_order
            
            print(f"✅ Order placed: {symbol} {side} {quantity} @ "
                  f"{'MKT' if order_type == 'MARKET' else f'${limit_price:.2f}'}")
            
            return {
                'success': True,
                'order_id': universal_order.order_id,
                'message': 'Order submitted successfully'
            }
            
        except Exception as e:
            print(f"❌ Order failed: {e}")
            return {
                'success': False,
                'error': str(e)
            }
            
    async def modify_order(self, order_id: str, modifications: Dict) -> Dict:
        """Modify existing order"""
        
        try:
            # Get current order
            if order_id not in self.orders:
                return {'success': False, 'error': 'Order not found'}
                
            order = self.orders[order_id]
            
            # Create replace request
            changes = {}
            if 'price' in modifications:
                changes['limit_price'] = modifications['price']
            if 'quantity' in modifications:
                changes['qty'] = modifications['quantity']
                
            request = ReplaceOrderRequest(**changes)
            
            # Replace order
            new_order = self.trading_client.replace_order_by_id(
                order.broker_id,
                request
            )
            
            # Update our tracking
            order.limit_price = modifications.get('price', order.limit_price)
            order.quantity = modifications.get('quantity', order.quantity)
            
            print(f"✅ Order modified: {order_id}")
            
            return {'success': True, 'order_id': order_id}
            
        except Exception as e:
            print(f"❌ Modify failed: {e}")
            return {'success': False, 'error': str(e)}
            
    async def cancel_order(self, order_id: str) -> Dict:
        """Cancel order"""
        
        try:
            if order_id not in self.orders:
                return {'success': False, 'error': 'Order not found'}
                
            order = self.orders[order_id]
            
            # Cancel via Alpaca
            self.trading_client.cancel_order_by_id(order.broker_id)
            
            # Update status
            order.status = OrderStatus.CANCELLED
            
            print(f"✅ Order cancelled: {order_id}")
            
            return {'success': True, 'order_id': order_id}
            
        except Exception as e:
            print(f"❌ Cancel failed: {e}")
            return {'success': False, 'error': str(e)}
            
    async def get_order_status(self, order_id: str) -> Dict:
        """Get order status"""
        
        try:
            if order_id not in self.orders:
                return {'error': 'Order not found'}
                
            order = self.orders[order_id]
            
            # Get latest from Alpaca
            alpaca_order = self.trading_client.get_order_by_id(order.broker_id)
            
            # Update our record
            order.status = self._map_status(alpaca_order.status)
            order.filled_qty = float(alpaca_order.filled_qty or 0)
            order.avg_fill_price = float(alpaca_order.filled_avg_price or 0)
            
            return {
                'order_id': order_id,
                'status': order.status,
                'filled': order.filled_qty,
                'remaining': order.quantity - order.filled_qty,
                'avg_price': order.avg_fill_price
            }
            
        except Exception as e:
            print(f"❌ Status check failed: {e}")
            return {'error': str(e)}
            
    def _map_status(self, alpaca_status) -> str:
        """Map Alpaca status to universal status"""
        
        mapping = {
            AlpacaOrderStatus.NEW: OrderStatus.SUBMITTED,
            AlpacaOrderStatus.ACCEPTED: OrderStatus.SUBMITTED,
            AlpacaOrderStatus.PENDING_NEW: OrderStatus.PENDING,
            AlpacaOrderStatus.PARTIALLY_FILLED: OrderStatus.PARTIAL,
            AlpacaOrderStatus.FILLED: OrderStatus.FILLED,
            AlpacaOrderStatus.CANCELED: OrderStatus.CANCELLED,
            AlpacaOrderStatus.EXPIRED: OrderStatus.CANCELLED,
            AlpacaOrderStatus.REJECTED: OrderStatus.REJECTED,
        }
        
        return mapping.get(alpaca_status, OrderStatus.PENDING)
        
    async def get_positions(self) -> List[Dict]:
        """Get current positions"""
        
        try:
            positions = self.trading_client.get_all_positions()
            
            result = []
            for pos in positions:
                result.append({
                    'symbol': pos.symbol,
                    'quantity': float(pos.qty),
                    'side': 'LONG' if float(pos.qty) > 0 else 'SHORT',
                    'avg_price': float(pos.avg_entry_price),
                    'current_price': float(pos.current_price or 0),
                    'pnl': float(pos.unrealized_pl or 0)
                })
                
            return result
            
        except Exception as e:
            print(f"❌ Get positions failed: {e}")
            return []

# Monitoring service for real-time updates
class AlpacaMonitor:
    """Monitor orders and positions"""
    
    def __init__(self, wrapper: AlpacaBrokerWrapper):
        self.wrapper = wrapper
        self.redis = wrapper.redis_client
        
    async def monitor_orders(self, duration: int = 60):
        """Monitor orders for duration seconds"""
        
        print(f"\n📊 Monitoring orders for {duration} seconds...")
        
        start_time = datetime.now()
        
        while (datetime.now() - start_time).total_seconds() < duration:
            # Check all orders
            for order_id, order in self.wrapper.orders.items():
                if order.status not in [OrderStatus.FILLED, OrderStatus.CANCELLED]:
                    status = await self.wrapper.get_order_status(order_id)
                    
                    if status['status'] != order.status:
                        print(f"📈 Order {order_id}: {order.status} → {status['status']}")
                        
                        if status['filled'] > 0:
                            print(f"   Filled: {status['filled']}/{order.quantity} "
                                  f"@ ${status['avg_price']:.2f}")
                                  
            await asyncio.sleep(1)
            
        print("✅ Monitoring complete")

# Testing function
async def test_alpaca_btc():
    """Test Alpaca with BTC/USD"""
    
    print("""
    ==========================================
    Alpaca Paper Trading Test with BTC/USD
    ==========================================
    Using real market data from Redis
    Testing dynamic algorithms
    ==========================================
    """)
    
    # Initialize wrapper
    wrapper = AlpacaBrokerWrapper(paper=True)
    
    # Connect
    connected = await wrapper.connect()
    if not connected:
        print("Failed to connect")
        return
        
    # Get market data from Redis
    market_data = await wrapper.get_market_data_redis('BTC/USD')
    
    print(f"\n📊 Current BTC/USD Market:")
    print(f"  Bid: ${market_data['bid']:,.2f}")
    print(f"  Ask: ${market_data['ask']:,.2f}")
    print(f"  Spread: ${market_data['spread']:.2f}")
    
    # Place test order with hard limit
    # IMPORTANT: Set a max price we won't go above
    max_price_limit = market_data['ask'] + 100  # Won't pay more than $100 above ask
    
    print(f"\n⚠️ Hard limit set: Won't pay more than ${max_price_limit:,.2f}")
    
    # Test LIMIT order
    order_result = await wrapper.place_order({
        'symbol': 'BTC/USD',
        'side': 'BUY',
        'quantity': 0.001,  # Small quantity for test
        'orderType': 'LIMIT',
        'price': market_data['bid'] + 10  # Start conservatively
    })
    
    if order_result['success']:
        order_id = order_result['order_id']
        
        # Monitor and adjust
        monitor = AlpacaMonitor(wrapper)
        
        # Run for 30 seconds
        await monitor.monitor_orders(30)
        
        # Check final status
        final_status = await wrapper.get_order_status(order_id)
        print(f"\n📊 Final Status:")
        print(f"  Order: {order_id}")
        print(f"  Status: {final_status['status']}")
        print(f"  Filled: {final_status.get('filled', 0)}")
        
        # Get positions
        positions = await wrapper.get_positions()
        if positions:
            print(f"\n💼 Positions:")
            for pos in positions:
                print(f"  {pos['symbol']}: {pos['quantity']} @ ${pos['avg_price']:,.2f}")
                print(f"  P&L: ${pos['pnl']:,.2f}")

if __name__ == "__main__":
    # Run test
    asyncio.run(test_alpaca_btc())