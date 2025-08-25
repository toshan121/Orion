#!/usr/bin/env python3
"""
Mock IBind Implementation for Testing
Simulates IB Web API responses without authentication
Focus on testing order execution algorithms
"""

import asyncio
import random
import uuid
from datetime import datetime, timezone
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, asdict
import json
import redis
from enum import Enum

class OrderStatus(Enum):
    PENDING = "PendingSubmit"
    SUBMITTED = "Submitted"
    FILLED = "Filled"
    PARTIALLY_FILLED = "PartiallyFilled"
    CANCELLED = "Cancelled"
    REJECTED = "ApiCancelled"

@dataclass
class MarketData:
    symbol: str
    bid: float
    ask: float
    bid_size: int
    ask_size: int
    last: float
    volume: int
    timestamp: str
    
    def spread(self) -> float:
        return self.ask - self.bid
        
    def mid(self) -> float:
        return (self.bid + self.ask) / 2
    
    @property
    def midpoint(self) -> float:
        """Alias for mid() to match expected interface"""
        return self.mid()

@dataclass
class Order:
    order_id: str
    symbol: str
    side: str  # BUY/SELL
    quantity: int
    order_type: str  # LMT/MKT/ALGO
    limit_price: Optional[float]
    status: OrderStatus
    filled_quantity: int
    avg_fill_price: float
    remaining: int
    algo_params: Optional[Dict]
    created_at: str
    updated_at: str
    fills: List[Dict]

class MockMarketSimulator:
    """Simulates realistic market movements"""
    
    def __init__(self):
        self.markets = {}
        self.volatility = 0.001  # 0.1% volatility
        
    def initialize_market(self, symbol: str, base_price: float):
        """Initialize market for a symbol"""
        spread = base_price * 0.0002  # 2bps spread
        self.markets[symbol] = {
            'base': base_price,
            'bid': base_price - spread/2,
            'ask': base_price + spread/2,
            'last': base_price,
            'volume': 0,
            'trend': 0  # -1 to 1
        }
        
    def tick(self, symbol: str) -> MarketData:
        """Generate next market tick"""
        if symbol not in self.markets:
            self.initialize_market(symbol, 100.0)
            
        market = self.markets[symbol]
        
        # Random walk with momentum
        market['trend'] = 0.9 * market['trend'] + 0.1 * (random.random() - 0.5)
        
        # Price movement based on trend and volatility
        movement = market['base'] * self.volatility * (market['trend'] + random.gauss(0, 1))
        
        # Update prices
        market['last'] = market['last'] + movement
        spread = market['base'] * 0.0002 * (1 + abs(market['trend']))  # Wider spread in trending markets
        
        market['bid'] = market['last'] - spread/2
        market['ask'] = market['last'] + spread/2
        market['volume'] += random.randint(100, 1000)
        
        return MarketData(
            symbol=symbol,
            bid=round(market['bid'], 2),
            ask=round(market['ask'], 2),
            bid_size=random.randint(100, 5000),
            ask_size=random.randint(100, 5000),
            last=round(market['last'], 2),
            volume=market['volume'],
            timestamp=datetime.now(timezone.utc).isoformat()
        )

class MockOrderExecutor:
    """Simulates order execution with realistic fills"""
    
    def __init__(self, market_simulator: MockMarketSimulator):
        self.market = market_simulator
        self.orders = {}
        
    def should_fill_order(self, order: Order, market_data: MarketData) -> bool:
        """Determine if order should fill at current market"""
        
        if order.order_type == "MKT":
            return True
            
        if order.order_type == "LMT":
            if order.side == "BUY":
                # Buy limit fills when market ask <= limit price
                return market_data.ask <= order.limit_price
            else:  # SELL
                # Sell limit fills when market bid >= limit price
                return market_data.bid >= order.limit_price
                
        return False
        
    def calculate_fill_price(self, order: Order, market_data: MarketData) -> float:
        """Calculate realistic fill price with slippage"""
        
        if order.order_type == "MKT":
            # Market orders cross the spread
            if order.side == "BUY":
                # Add slippage for large orders
                slippage = 0.01 * (order.quantity / 1000)  # 1 cent per 1000 shares
                return market_data.ask + slippage
            else:
                slippage = 0.01 * (order.quantity / 1000)
                return market_data.bid - slippage
                
        elif order.order_type == "LMT":
            # Limit orders fill at limit price or better
            if order.side == "BUY":
                return min(order.limit_price, market_data.ask)
            else:
                return max(order.limit_price, market_data.bid)
                
        return market_data.last
        
    def execute_order(self, order: Order, market_data: MarketData) -> Optional[Dict]:
        """Simulate order execution"""
        
        if not self.should_fill_order(order, market_data):
            return None
            
        # Calculate fill
        fill_price = self.calculate_fill_price(order, market_data)
        
        # Partial fills for large orders
        max_fill = min(order.remaining, market_data.bid_size if order.side == "SELL" else market_data.ask_size)
        fill_quantity = min(order.remaining, random.randint(1, max_fill))
        
        # Create fill record
        fill = {
            'fill_id': str(uuid.uuid4()),
            'order_id': order.order_id,
            'symbol': order.symbol,
            'side': order.side,
            'quantity': fill_quantity,
            'price': fill_price,
            'timestamp': market_data.timestamp
        }
        
        # Update order
        order.filled_quantity += fill_quantity
        order.remaining -= fill_quantity
        order.fills.append(fill)
        
        # Update average fill price
        if order.filled_quantity > 0:
            total_value = sum(f['price'] * f['quantity'] for f in order.fills)
            order.avg_fill_price = total_value / order.filled_quantity
            
        # Update status
        if order.remaining == 0:
            order.status = OrderStatus.FILLED
        else:
            order.status = OrderStatus.PARTIALLY_FILLED
            
        order.updated_at = market_data.timestamp
        
        return fill

class IbkrClient:
    """Mock REST client for IBKR Web API"""
    
    def __init__(self):
        self.connected = False
        self.account = "DU123456"
        self.market_sim = MockMarketSimulator()
        self.executor = MockOrderExecutor(self.market_sim)
        self.orders = {}
        
        # Initialize some symbols
        self.market_sim.initialize_market("AAPL", 150.00)
        self.market_sim.initialize_market("GOOGL", 140.00)
        self.market_sim.initialize_market("MSFT", 380.00)
        self.market_sim.initialize_market("TSLA", 200.00)
        
    async def connect(self) -> bool:
        """Simulate connection"""
        await asyncio.sleep(0.1)
        self.connected = True
        print("✅ Mock IbkrClient connected")
        return True
        
    async def get_accounts(self) -> List[str]:
        """Get account list"""
        return [self.account]
        
    async def get_positions(self) -> List[Dict]:
        """Get current positions"""
        return [
            {"symbol": "AAPL", "position": 100, "avgCost": 145.50},
            {"symbol": "GOOGL", "position": -50, "avgCost": 142.00}
        ]
        
    async def get_market_data(self, symbol: str) -> Dict:
        """Get market data snapshot"""
        data = self.market_sim.tick(symbol)
        return asdict(data)
        
    async def place_order(self, order_request: Dict) -> Dict:
        """Place an order"""
        order_id = str(uuid.uuid4())
        
        order = Order(
            order_id=order_id,
            symbol=order_request['symbol'],
            side=order_request['side'],
            quantity=order_request['quantity'],
            order_type=order_request.get('orderType', 'LMT'),
            limit_price=order_request.get('price'),
            status=OrderStatus.SUBMITTED,
            filled_quantity=0,
            avg_fill_price=0,
            remaining=order_request['quantity'],
            algo_params=order_request.get('algoParams'),
            created_at=datetime.now(timezone.utc).isoformat(),
            updated_at=datetime.now(timezone.utc).isoformat(),
            fills=[]
        )
        
        self.orders[order_id] = order
        self.executor.orders[order_id] = order
        
        print(f"📝 Order placed: {order.symbol} {order.side} {order.quantity} @ {order.limit_price or 'MKT'}")
        
        return {
            'orderId': order_id,
            'status': 'Submitted',
            'message': 'Order submitted successfully'
        }
        
    async def modify_order(self, order_id: str, modifications: Dict) -> Dict:
        """Modify an existing order"""
        if order_id not in self.orders:
            return {'error': 'Order not found'}
            
        order = self.orders[order_id]
        
        # Update price if provided
        if 'price' in modifications:
            order.limit_price = modifications['price']
            print(f"✏️ Order {order_id[:8]} modified: new price = {order.limit_price}")
            
        # Update quantity if provided
        if 'quantity' in modifications:
            new_qty = modifications['quantity']
            if new_qty < order.filled_quantity:
                return {'error': 'Cannot reduce below filled quantity'}
            order.quantity = new_qty
            order.remaining = new_qty - order.filled_quantity
            
        order.updated_at = datetime.now(timezone.utc).isoformat()
        
        return {'orderId': order_id, 'status': 'Modified'}
        
    async def cancel_order(self, order_id: str) -> Dict:
        """Cancel an order"""
        if order_id not in self.orders:
            return {'error': 'Order not found'}
            
        order = self.orders[order_id]
        if order.status in [OrderStatus.FILLED, OrderStatus.CANCELLED]:
            return {'error': f'Cannot cancel {order.status.value} order'}
            
        order.status = OrderStatus.CANCELLED
        order.updated_at = datetime.now(timezone.utc).isoformat()
        
        print(f"❌ Order {order_id[:8]} cancelled")
        
        return {'orderId': order_id, 'status': 'Cancelled'}
        
    async def get_order_status(self, order_id: str) -> Dict:
        """Get order status"""
        if order_id not in self.orders:
            return {'error': 'Order not found'}
            
        order = self.orders[order_id]
        return {
            'orderId': order.order_id,
            'status': order.status.value,
            'filled': order.filled_quantity,
            'remaining': order.remaining,
            'avgFillPrice': order.avg_fill_price
        }

class IbkrWsClient:
    """Mock WebSocket client for streaming data"""
    
    def __init__(self, client: IbkrClient):
        self.client = client
        self.subscriptions = {}
        self.callbacks = {}
        self.running = False
        
    async def connect(self) -> bool:
        """Connect WebSocket"""
        self.running = True
        print("✅ Mock WebSocket connected")
        return True
        
    async def subscribe_market_data(self, symbol: str, callback) -> bool:
        """Subscribe to market data"""
        self.subscriptions[symbol] = True
        self.callbacks[f"md_{symbol}"] = callback
        
        # Start streaming
        asyncio.create_task(self._stream_market_data(symbol))
        
        print(f"📊 Subscribed to {symbol} market data")
        return True
        
    async def subscribe_orders(self, callback) -> bool:
        """Subscribe to order updates"""
        self.callbacks['orders'] = callback
        
        # Start order executor
        asyncio.create_task(self._execute_orders())
        
        print("📋 Subscribed to order updates")
        return True
        
    async def _stream_market_data(self, symbol: str):
        """Stream market data for a symbol"""
        while self.running and self.subscriptions.get(symbol):
            # Generate tick
            data = self.client.market_sim.tick(symbol)
            
            # Call callback
            if f"md_{symbol}" in self.callbacks:
                await self.callbacks[f"md_{symbol}"](asdict(data))
                
            # Random interval between ticks (100ms to 1s)
            await asyncio.sleep(random.uniform(0.1, 1.0))
            
    async def _execute_orders(self):
        """Simulate order execution"""
        while self.running:
            for order_id, order in list(self.client.orders.items()):
                if order.status not in [OrderStatus.SUBMITTED, OrderStatus.PARTIALLY_FILLED]:
                    continue
                    
                # Get market data
                market_data = self.client.market_sim.tick(order.symbol)
                
                # Try to execute
                fill = self.client.executor.execute_order(order, market_data)
                
                if fill and 'orders' in self.callbacks:
                    # Send order update
                    update = {
                        'type': 'order_update',
                        'orderId': order.order_id,
                        'status': order.status.value,
                        'filled': order.filled_quantity,
                        'remaining': order.remaining,
                        'avgFillPrice': order.avg_fill_price,
                        'lastFill': fill
                    }
                    await self.callbacks['orders'](update)
                    
            await asyncio.sleep(0.5)  # Check every 500ms
            
    async def disconnect(self):
        """Disconnect WebSocket"""
        self.running = False
        self.subscriptions.clear()
        print("🔌 WebSocket disconnected")

# Convenience functions to match ibind interface
async def connect_ibind():
    """Create and connect mock ibind clients"""
    client = IbkrClient()
    ws_client = IbkrWsClient(client)
    
    await client.connect()
    await ws_client.connect()
    
    return client, ws_client

if __name__ == "__main__":
    # Test the mock implementation
    async def test():
        # Connect
        client, ws = await connect_ibind()
        
        # Place a test order
        order_resp = await client.place_order({
            'symbol': 'AAPL',
            'side': 'BUY',
            'quantity': 100,
            'orderType': 'LMT',
            'price': 149.50
        })
        
        print(f"Order placed: {order_resp}")
        
        # Subscribe to market data
        async def on_market_data(data):
            print(f"Market: {data['symbol']} Bid:{data['bid']} Ask:{data['ask']}")
            
        await ws.subscribe_market_data('AAPL', on_market_data)
        
        # Subscribe to orders
        async def on_order_update(update):
            print(f"Order Update: {update}")
            
        await ws.subscribe_orders(on_order_update)
        
        # Run for 10 seconds
        await asyncio.sleep(10)
        
        # Disconnect
        await ws.disconnect()
        
    asyncio.run(test())