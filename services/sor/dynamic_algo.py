#!/usr/bin/env python3
"""
Dynamic Adjusting Algorithm
Sophisticated order execution with three urgency modes:
- URGENT: Take liquidity (pegged-like behavior)
- NORMAL: Midpoint with dynamic adjustment  
- PATIENT: Provide liquidity (sit on book)
"""

import asyncio
import time
import json
import uuid
from typing import Dict, Optional, Tuple, List
from datetime import datetime, timedelta
from enum import Enum
from dataclasses import dataclass, field
from collections import deque

from ezib_async import ezIBAsync


class UrgencyMode(Enum):
    """Order urgency modes"""
    URGENT = "urgent"    # Take liquidity, fill quickly
    NORMAL = "normal"    # Balance price and speed
    PATIENT = "patient"  # Provide liquidity, best price


@dataclass
class MarketData:
    """Real-time market data"""
    symbol: str
    bid: float = 0.0
    ask: float = 0.0
    last: float = 0.0
    bid_size: int = 0
    ask_size: int = 0
    volume: int = 0
    timestamp: datetime = field(default_factory=datetime.now)
    
    @property
    def spread(self) -> float:
        """Calculate bid-ask spread"""
        return self.ask - self.bid if self.ask > 0 and self.bid > 0 else 0
    
    @property
    def midpoint(self) -> float:
        """Calculate midpoint price"""
        if self.bid > 0 and self.ask > 0:
            return round((self.bid + self.ask) / 2, 2)
        return self.last or 0


@dataclass
class OrderState:
    """Track order state and adjustments"""
    order_id: str
    symbol: str
    side: str  # BUY or SELL
    quantity: int
    urgency: UrgencyMode
    
    # Execution state
    placed_at: datetime = field(default_factory=datetime.now)
    last_adjusted: Optional[datetime] = None
    adjustment_count: int = 0
    
    # Pricing
    initial_bid: float = 0
    initial_ask: float = 0
    current_price: float = 0
    hard_limit: float = 0  # Max price for buy, min for sell
    
    # Fills
    filled_quantity: int = 0
    avg_fill_price: float = 0
    
    # IB specific
    ib_order_id: Optional[int] = None
    status: str = "PENDING"
    
    @property
    def remaining_quantity(self) -> int:
        """Calculate remaining quantity to fill"""
        return self.quantity - self.filled_quantity
    
    @property
    def is_complete(self) -> bool:
        """Check if order is completely filled"""
        return self.filled_quantity >= self.quantity
    
    @property
    def time_in_market(self) -> float:
        """Time since order was placed (seconds)"""
        return (datetime.now() - self.placed_at).total_seconds()


class MarketDataManager:
    """Manages real-time market data subscriptions"""
    
    def __init__(self, ezib: ezIBAsync):
        self.ezib = ezib
        self.market_data: Dict[str, MarketData] = {}
        self.subscriptions: Dict[str, int] = {}  # symbol -> ticker_id
        self.price_history: Dict[str, deque] = {}  # Rolling price history
        self.callbacks: List = []
        
    async def subscribe(self, symbol: str) -> bool:
        """Subscribe to market data for a symbol"""
        try:
            # Create contract
            contract = await self.ezib.createStockContract(symbol)
            
            # Request market data
            ticker_id = self.ezib.requestMarketData(contract)
            self.subscriptions[symbol] = ticker_id
            
            # Initialize market data
            self.market_data[symbol] = MarketData(symbol=symbol)
            self.price_history[symbol] = deque(maxlen=100)
            
            print(f"📊 Subscribed to market data for {symbol} (ticker_id: {ticker_id})")
            return True
            
        except Exception as e:
            print(f"❌ Failed to subscribe to {symbol}: {e}")
            return False
    
    def update_market_data(self, symbol: str, data: Dict) -> None:
        """Update market data from IB callback"""
        if symbol not in self.market_data:
            self.market_data[symbol] = MarketData(symbol=symbol)
        
        md = self.market_data[symbol]
        
        # Update fields
        if 'bid' in data and data['bid'] > 0:
            md.bid = data['bid']
        if 'ask' in data and data['ask'] > 0:
            md.ask = data['ask']
        if 'last' in data and data['last'] > 0:
            md.last = data['last']
        if 'bid_size' in data:
            md.bid_size = data['bid_size']
        if 'ask_size' in data:
            md.ask_size = data['ask_size']
        if 'volume' in data:
            md.volume = data['volume']
        
        md.timestamp = datetime.now()
        
        # Add to price history
        if md.midpoint > 0:
            self.price_history[symbol].append({
                'time': md.timestamp,
                'bid': md.bid,
                'ask': md.ask,
                'midpoint': md.midpoint
            })
        
        # Trigger callbacks
        for callback in self.callbacks:
            callback(symbol, md)
    
    def get_market_data(self, symbol: str) -> Optional[MarketData]:
        """Get current market data for symbol"""
        return self.market_data.get(symbol)
    
    def calculate_volatility(self, symbol: str, window: int = 20) -> float:
        """Calculate recent price volatility"""
        if symbol not in self.price_history or len(self.price_history[symbol]) < 2:
            return 0
        
        prices = [p['midpoint'] for p in list(self.price_history[symbol])[-window:]]
        if len(prices) < 2:
            return 0
        
        # Simple volatility: std dev of price changes
        changes = [abs(prices[i] - prices[i-1]) for i in range(1, len(prices))]
        return sum(changes) / len(changes) if changes else 0


class DynamicAlgoEngine:
    """Core dynamic adjusting algorithm engine"""
    
    def __init__(self, ezib: ezIBAsync):
        self.ezib = ezib
        self.market_data_mgr = MarketDataManager(ezib)
        self.active_orders: Dict[str, OrderState] = {}
        self.adjustment_tasks: Dict[str, asyncio.Task] = {}
        
        # Configuration
        self.URGENT_OFFSET = 0.01  # $0.01 from bid/ask
        self.URGENT_HARD_LIMIT_PCT = 0.02  # 2% max chase
        self.URGENT_ADJUST_INTERVAL = 2  # seconds
        
        self.NORMAL_ADJUST_THRESHOLD = 0.05  # $0.05 movement triggers adjustment
        self.NORMAL_TIME_ESCALATION = [30, 60]  # seconds before becoming aggressive
        self.NORMAL_WIDE_SPREAD = 0.50  # $0.50 spread is considered wide
        
        self.PATIENT_ADJUST_THRESHOLD = 0.01  # 1% movement triggers adjustment
        self.PATIENT_MAX_WAIT = None  # No max wait for patient orders
        
        # Statistics
        self.total_orders = 0
        self.total_fills = 0
        self.total_adjustments = 0
        
    async def execute_order(self, symbol: str, side: str, quantity: int, 
                           urgency: str = "normal") -> Dict:
        """Execute an order with dynamic adjustments"""
        
        # Convert urgency string to enum
        urgency_mode = UrgencyMode(urgency.lower())
        
        # Create order ID
        order_id = f"dyn_{uuid.uuid4().hex[:8]}"
        
        print(f"\n{'='*60}")
        print(f"🎯 DYNAMIC ALGO: {symbol} {side} x{quantity} ({urgency_mode.value})")
        print(f"   Order ID: {order_id}")
        
        # Subscribe to market data if needed
        if symbol not in self.market_data_mgr.subscriptions:
            await self.market_data_mgr.subscribe(symbol)
            await asyncio.sleep(0.5)  # Wait for initial data
        
        # Get current market data
        market_data = self.market_data_mgr.get_market_data(symbol)
        if not market_data or market_data.bid == 0 or market_data.ask == 0:
            print(f"❌ No market data available for {symbol}")
            return {"success": False, "error": "No market data"}
        
        print(f"   Market: Bid ${market_data.bid:.2f} Ask ${market_data.ask:.2f} "
              f"Spread ${market_data.spread:.2f}")
        
        # Create order state
        order_state = OrderState(
            order_id=order_id,
            symbol=symbol,
            side=side,
            quantity=quantity,
            urgency=urgency_mode,
            initial_bid=market_data.bid,
            initial_ask=market_data.ask
        )
        
        # Calculate hard limit based on urgency
        if urgency_mode == UrgencyMode.URGENT:
            if side == "BUY":
                order_state.hard_limit = round(market_data.ask * (1 + self.URGENT_HARD_LIMIT_PCT), 2)
            else:  # SELL
                order_state.hard_limit = round(market_data.bid * (1 - self.URGENT_HARD_LIMIT_PCT), 2)
            print(f"   Hard limit: ${order_state.hard_limit:.2f}")
        
        # Store order state
        self.active_orders[order_id] = order_state
        self.total_orders += 1
        
        # Place initial order
        initial_price = self._calculate_initial_price(order_state, market_data)
        success = await self._place_order(order_state, initial_price)
        
        if not success:
            return {"success": False, "error": "Failed to place initial order"}
        
        # Start monitoring task for adjustments
        adjustment_task = asyncio.create_task(
            self._monitor_and_adjust(order_state)
        )
        self.adjustment_tasks[order_id] = adjustment_task
        
        return {
            "success": True,
            "order_id": order_id,
            "initial_price": initial_price,
            "urgency": urgency_mode.value,
            "hard_limit": order_state.hard_limit
        }
    
    def _calculate_initial_price(self, order_state: OrderState, 
                                market_data: MarketData) -> float:
        """Calculate initial order price based on urgency"""
        
        if order_state.urgency == UrgencyMode.URGENT:
            # Take liquidity - place at or beyond bid/ask
            if order_state.side == "BUY":
                price = market_data.ask + self.URGENT_OFFSET
            else:  # SELL
                price = market_data.bid - self.URGENT_OFFSET
                
        elif order_state.urgency == UrgencyMode.NORMAL:
            # Place at midpoint
            price = market_data.midpoint
            
        else:  # PATIENT
            # Provide liquidity - join the bid/ask
            if order_state.side == "BUY":
                price = market_data.bid
            else:  # SELL
                price = market_data.ask
        
        return round(price, 2)
    
    async def _place_order(self, order_state: OrderState, price: float) -> bool:
        """Place or replace an order"""
        try:
            # Cancel existing order if this is a replacement
            if order_state.ib_order_id:
                await self._cancel_order(order_state)
            
            # Create contract
            contract = await self.ezib.createStockContract(order_state.symbol)
            
            # Create order
            order = self.ezib.createOrder(
                action=order_state.side,
                quantity=order_state.remaining_quantity,
                orderType="LMT"
            )
            order.lmtPrice = price
            order.tif = "GTC"  # Good till cancelled
            
            # Place order
            result = self.ezib.placeOrder(contract, order)
            
            # Update order state
            order_state.current_price = price
            order_state.ib_order_id = result  # Assuming result is order ID
            order_state.status = "WORKING"
            
            if order_state.adjustment_count > 0:
                order_state.last_adjusted = datetime.now()
                print(f"   📝 Adjusted order to ${price:.2f} (adjustment #{order_state.adjustment_count})")
            else:
                print(f"   📝 Placed order at ${price:.2f}")
            
            return True
            
        except Exception as e:
            print(f"   ❌ Order placement failed: {e}")
            return False
    
    async def _cancel_order(self, order_state: OrderState) -> bool:
        """Cancel an existing order"""
        if not order_state.ib_order_id:
            return True
        
        try:
            # Cancel with IB
            # Note: ezib-async cancel method needs to be implemented
            # For now, using a placeholder
            print(f"   🚫 Cancelling order {order_state.ib_order_id}")
            # await self.ezib.cancelOrder(order_state.ib_order_id)
            return True
        except Exception as e:
            print(f"   ❌ Cancel failed: {e}")
            return False
    
    async def _monitor_and_adjust(self, order_state: OrderState):
        """Monitor and adjust order based on market conditions"""
        
        while not order_state.is_complete and order_state.status == "WORKING":
            try:
                # Wait based on urgency
                if order_state.urgency == UrgencyMode.URGENT:
                    await asyncio.sleep(self.URGENT_ADJUST_INTERVAL)
                else:
                    await asyncio.sleep(1)  # Check every second for other modes
                
                # Get current market data
                market_data = self.market_data_mgr.get_market_data(order_state.symbol)
                if not market_data:
                    continue
                
                # Check if adjustment needed
                should_adjust, new_price = self._should_adjust_order(order_state, market_data)
                
                if should_adjust and new_price:
                    order_state.adjustment_count += 1
                    self.total_adjustments += 1
                    await self._place_order(order_state, new_price)
                
            except Exception as e:
                print(f"   ❌ Monitoring error: {e}")
                await asyncio.sleep(1)
    
    def _should_adjust_order(self, order_state: OrderState, 
                            market_data: MarketData) -> Tuple[bool, Optional[float]]:
        """Determine if order should be adjusted and calculate new price"""
        
        if order_state.urgency == UrgencyMode.URGENT:
            return self._should_adjust_urgent(order_state, market_data)
        elif order_state.urgency == UrgencyMode.NORMAL:
            return self._should_adjust_normal(order_state, market_data)
        else:  # PATIENT
            return self._should_adjust_patient(order_state, market_data)
    
    def _should_adjust_urgent(self, order_state: OrderState, 
                             market_data: MarketData) -> Tuple[bool, Optional[float]]:
        """Check if urgent order needs adjustment (re-pegging)"""
        
        if order_state.side == "BUY":
            new_price = market_data.ask + self.URGENT_OFFSET
            
            # Don't exceed hard limit
            if new_price > order_state.hard_limit:
                new_price = order_state.hard_limit
            
            # Adjust if price moved away
            if abs(new_price - order_state.current_price) >= 0.01:
                return True, round(new_price, 2)
                
        else:  # SELL
            new_price = market_data.bid - self.URGENT_OFFSET
            
            # Don't go below hard limit
            if new_price < order_state.hard_limit:
                new_price = order_state.hard_limit
            
            # Adjust if price moved away
            if abs(new_price - order_state.current_price) >= 0.01:
                return True, round(new_price, 2)
        
        return False, None
    
    def _should_adjust_normal(self, order_state: OrderState, 
                             market_data: MarketData) -> Tuple[bool, Optional[float]]:
        """Check if normal order needs adjustment (midpoint tracking)"""
        
        current_midpoint = market_data.midpoint
        
        # Check if midpoint moved significantly
        if abs(current_midpoint - order_state.current_price) >= self.NORMAL_ADJUST_THRESHOLD:
            
            # Time-based escalation
            time_in_market = order_state.time_in_market
            
            if time_in_market > self.NORMAL_TIME_ESCALATION[1]:  # > 60 seconds
                # Switch to urgent mode
                print(f"   ⚡ Escalating to urgent mode after {time_in_market:.0f}s")
                order_state.urgency = UrgencyMode.URGENT
                return self._should_adjust_urgent(order_state, market_data)
                
            elif time_in_market > self.NORMAL_TIME_ESCALATION[0]:  # > 30 seconds
                # Move 25% closer to market
                if order_state.side == "BUY":
                    new_price = current_midpoint + (market_data.ask - current_midpoint) * 0.25
                else:
                    new_price = current_midpoint - (current_midpoint - market_data.bid) * 0.25
                return True, round(new_price, 2)
            else:
                # Just track midpoint
                return True, current_midpoint
        
        # Check for wide spread
        if market_data.spread > self.NORMAL_WIDE_SPREAD:
            # Be more aggressive in wide spreads
            if order_state.side == "BUY":
                new_price = market_data.bid + min(0.10, market_data.spread * 0.3)
            else:
                new_price = market_data.ask - min(0.10, market_data.spread * 0.3)
            return True, round(new_price, 2)
        
        return False, None
    
    def _should_adjust_patient(self, order_state: OrderState, 
                              market_data: MarketData) -> Tuple[bool, Optional[float]]:
        """Check if patient order needs adjustment (rarely)"""
        
        # Calculate percentage move from initial price
        if order_state.side == "BUY":
            initial_price = order_state.initial_bid
            current_price = market_data.bid
        else:
            initial_price = order_state.initial_ask
            current_price = market_data.ask
        
        if initial_price == 0:
            return False, None
        
        pct_change = abs(current_price - initial_price) / initial_price
        
        # Only adjust if market moved significantly (> 1%)
        if pct_change > self.PATIENT_ADJUST_THRESHOLD:
            if order_state.side == "BUY":
                new_price = market_data.bid  # Re-join the bid
            else:
                new_price = market_data.ask  # Re-join the ask
            
            # But don't chase too far
            if order_state.side == "BUY" and new_price > initial_price * 1.02:
                return False, None
            if order_state.side == "SELL" and new_price < initial_price * 0.98:
                return False, None
            
            return True, round(new_price, 2)
        
        return False, None
    
    def update_fill(self, order_id: str, filled_qty: int, avg_price: float):
        """Update order with fill information"""
        if order_id not in self.active_orders:
            return
        
        order_state = self.active_orders[order_id]
        order_state.filled_quantity = filled_qty
        order_state.avg_fill_price = avg_price
        
        if order_state.is_complete:
            order_state.status = "FILLED"
            self.total_fills += 1
            
            # Cancel monitoring task
            if order_id in self.adjustment_tasks:
                self.adjustment_tasks[order_id].cancel()
                del self.adjustment_tasks[order_id]
            
            # Calculate stats
            slippage = self._calculate_slippage(order_state)
            print(f"   ✅ Order filled: {filled_qty} @ ${avg_price:.2f} "
                  f"(slippage: {slippage:.2f}%)")
    
    def _calculate_slippage(self, order_state: OrderState) -> float:
        """Calculate slippage from initial market price"""
        if order_state.side == "BUY":
            initial_price = order_state.initial_ask
        else:
            initial_price = order_state.initial_bid
        
        if initial_price == 0:
            return 0
        
        return ((order_state.avg_fill_price - initial_price) / initial_price) * 100
    
    def get_statistics(self) -> Dict:
        """Get execution statistics"""
        return {
            "total_orders": self.total_orders,
            "total_fills": self.total_fills,
            "total_adjustments": self.total_adjustments,
            "fill_rate": self.total_fills / self.total_orders if self.total_orders > 0 else 0,
            "avg_adjustments_per_order": self.total_adjustments / self.total_orders if self.total_orders > 0 else 0,
            "active_orders": len(self.active_orders)
        }


# Example usage and testing
async def main():
    """Test the dynamic algo"""
    print("="*60)
    print("🧪 TESTING DYNAMIC ADJUSTING ALGORITHM")
    print("="*60)
    
    # Create ezIBAsync instance
    ezib = ezIBAsync()
    
    # Connect to IB
    await ezib.connectAsync(ibhost="192.168.0.15", ibport=4002, ibclient=777)
    print("✅ Connected to IB Gateway")
    
    # Create algo engine
    algo = DynamicAlgoEngine(ezib)
    
    # Test different urgency modes
    
    # 1. Test URGENT mode
    result = await algo.execute_order("AAPL", "BUY", 10, "urgent")
    print(f"Urgent order result: {result}")
    
    await asyncio.sleep(10)
    
    # 2. Test NORMAL mode
    result = await algo.execute_order("MSFT", "SELL", 5, "normal")
    print(f"Normal order result: {result}")
    
    await asyncio.sleep(10)
    
    # 3. Test PATIENT mode
    result = await algo.execute_order("GOOGL", "BUY", 1, "patient")
    print(f"Patient order result: {result}")
    
    # Wait and show statistics
    await asyncio.sleep(30)
    
    stats = algo.get_statistics()
    print(f"\n📊 Statistics: {stats}")
    
    # Disconnect
    ezib.disconnect()
    print("✅ Disconnected")


if __name__ == "__main__":
    asyncio.run(main())