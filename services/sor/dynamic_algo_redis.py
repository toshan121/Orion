#!/usr/bin/env python3
"""
Dynamic Adjusting Algorithm with Redis Integration
Consumes market data from Redis, executes sophisticated order strategies
Three modes: URGENT (take liquidity), NORMAL (midpoint), PATIENT (provide liquidity)
"""

import asyncio
import json
import redis
import time
import uuid
from typing import Dict, Optional, Tuple, List
from datetime import datetime, timedelta
from enum import Enum
from dataclasses import dataclass, field
from collections import deque


class UrgencyMode(Enum):
    """Order urgency modes"""
    URGENT = "urgent"    # Take liquidity, fill quickly
    NORMAL = "normal"    # Balance price and speed
    PATIENT = "patient"  # Provide liquidity, best price


@dataclass
class MarketData:
    """Market data from Redis"""
    symbol: str
    bid: float = 0.0
    ask: float = 0.0
    last: float = 0.0
    bid_size: int = 0
    ask_size: int = 0
    volume: int = 0
    spread: float = 0.0
    midpoint: float = 0.0
    timestamp: str = ""


@dataclass 
class OrderState:
    """Track order state and adjustments"""
    order_id: str
    parent_order_id: str  # From OMS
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
    initial_midpoint: float = 0
    current_price: float = 0
    hard_limit: float = 0  # Max price for buy, min for sell
    
    # Fills
    filled_quantity: int = 0
    avg_fill_price: float = 0
    partial_fills: List[Dict] = field(default_factory=list)
    
    # Status
    status: str = "PENDING"  # PENDING, WORKING, FILLED, CANCELLED
    
    @property
    def remaining_quantity(self) -> int:
        return self.quantity - self.filled_quantity
    
    @property
    def is_complete(self) -> bool:
        return self.filled_quantity >= self.quantity
    
    @property
    def time_in_market(self) -> float:
        return (datetime.now() - self.placed_at).total_seconds()


class DynamicAlgoSOR:
    """
    Smart Order Router with Dynamic Adjusting Algorithm
    Consumes market data from Redis, routes orders to broker gateway
    """
    
    def __init__(self):
        # Redis connection
        self.redis_client = redis.Redis(
            host='localhost',
            port=6379,
            decode_responses=True
        )
        print("✅ Dynamic Algo SOR connected to Redis")
        
        # Active orders
        self.active_orders: Dict[str, OrderState] = {}
        self.monitoring_tasks: Dict[str, asyncio.Task] = {}
        
        # Configuration by urgency mode
        self.config = {
            UrgencyMode.URGENT: {
                "initial_offset": 0.01,      # $0.01 from bid/ask
                "hard_limit_pct": 0.02,      # 2% max slippage
                "adjust_interval": 2,         # Adjust every 2 seconds
                "max_adjustments": 20,        # Max 20 adjustments
                "timeout": 60                 # 60 second timeout
            },
            UrgencyMode.NORMAL: {
                "adjust_threshold": 0.05,     # $0.05 movement triggers adjustment
                "time_escalation": [30, 60],  # Escalate at 30s, 60s
                "wide_spread": 0.50,         # $0.50 is wide spread
                "close_to_market_pct": 0.25, # Move 25% closer when escalating
                "timeout": 120                # 2 minute timeout
            },
            UrgencyMode.PATIENT: {
                "adjust_threshold_pct": 0.01, # 1% movement triggers adjustment
                "max_distance_pct": 0.02,     # Don't chase beyond 2%
                "min_wait_time": 10,          # Wait at least 10 seconds before adjusting
                "timeout": None               # No timeout for patient orders
            }
        }
        
        # Statistics
        self.stats = {
            "total_orders": 0,
            "filled_orders": 0,
            "cancelled_orders": 0,
            "total_adjustments": 0,
            "total_volume": 0,
            "total_slippage": 0
        }
    
    def get_market_data(self, symbol: str) -> Optional[MarketData]:
        """Get market data from Redis"""
        try:
            key = f"market:{symbol}"
            data = self.redis_client.get(key)
            
            if not data:
                # Request subscription
                self.redis_client.publish(
                    "market:subscribe",
                    json.dumps({"symbol": symbol})
                )
                return None
            
            market_json = json.loads(data)
            return MarketData(**market_json)
            
        except Exception as e:
            print(f"❌ Error getting market data for {symbol}: {e}")
            return None
    
    async def process_order(self, order_data: Dict) -> Dict:
        """Process an order from risk manager"""
        
        parent_order_id = order_data.get('parent_order_id')
        symbol = order_data.get('symbol')
        side = order_data.get('side')
        quantity = order_data.get('quantity')
        urgency = order_data.get('urgency', 'normal')
        
        print(f"\n{'='*60}")
        print(f"🎯 DYNAMIC ALGO: {symbol} {side} x{quantity} ({urgency})")
        print(f"   Parent Order: {parent_order_id}")
        
        # Get market data
        market_data = self.get_market_data(symbol)
        
        if not market_data or market_data.bid == 0 or market_data.ask == 0:
            # Wait a bit for market data
            await asyncio.sleep(0.5)
            market_data = self.get_market_data(symbol)
            
            if not market_data or market_data.bid == 0 or market_data.ask == 0:
                print(f"❌ No market data available for {symbol}")
                return {"success": False, "error": "No market data"}
        
        print(f"   Market: Bid ${market_data.bid:.2f} Ask ${market_data.ask:.2f} "
              f"Spread ${market_data.spread:.2f}")
        
        # Create order state
        urgency_mode = UrgencyMode(urgency.lower())
        order_id = f"dyn_{uuid.uuid4().hex[:8]}"
        
        order_state = OrderState(
            order_id=order_id,
            parent_order_id=parent_order_id,
            symbol=symbol,
            side=side,
            quantity=quantity,
            urgency=urgency_mode,
            initial_bid=market_data.bid,
            initial_ask=market_data.ask,
            initial_midpoint=market_data.midpoint
        )
        
        # Calculate hard limit
        self._calculate_hard_limit(order_state, market_data)
        
        # Store order
        self.active_orders[order_id] = order_state
        self.stats["total_orders"] += 1
        
        # Calculate initial price
        initial_price = self._calculate_initial_price(order_state, market_data)
        order_state.current_price = initial_price
        
        print(f"   Initial price: ${initial_price:.2f}")
        if order_state.hard_limit > 0:
            print(f"   Hard limit: ${order_state.hard_limit:.2f}")
        
        # Send initial order to broker gateway
        success = await self._send_to_broker(order_state, initial_price)
        
        if not success:
            order_state.status = "FAILED"
            return {"success": False, "error": "Failed to send to broker"}
        
        order_state.status = "WORKING"
        
        # Start monitoring task
        monitor_task = asyncio.create_task(
            self._monitor_and_adjust(order_state)
        )
        self.monitoring_tasks[order_id] = monitor_task
        
        return {
            "success": True,
            "order_id": order_id,
            "initial_price": initial_price,
            "urgency": urgency_mode.value
        }
    
    def _calculate_hard_limit(self, order_state: OrderState, market_data: MarketData):
        """Calculate hard limit price based on urgency"""
        
        if order_state.urgency == UrgencyMode.URGENT:
            limit_pct = self.config[UrgencyMode.URGENT]["hard_limit_pct"]
            
            if order_state.side == "BUY":
                # Don't pay more than X% above current ask
                order_state.hard_limit = round(market_data.ask * (1 + limit_pct), 2)
            else:  # SELL
                # Don't sell for less than X% below current bid
                order_state.hard_limit = round(market_data.bid * (1 - limit_pct), 2)
                
        elif order_state.urgency == UrgencyMode.NORMAL:
            # Normal mode escalates to urgent, so similar limits
            if order_state.side == "BUY":
                order_state.hard_limit = round(market_data.ask * 1.03, 2)  # 3% above ask
            else:
                order_state.hard_limit = round(market_data.bid * 0.97, 2)  # 3% below bid
                
        else:  # PATIENT
            # Patient mode has softer limits
            if order_state.side == "BUY":
                order_state.hard_limit = round(order_state.initial_ask * 1.02, 2)  # 2% above initial
            else:
                order_state.hard_limit = round(order_state.initial_bid * 0.98, 2)  # 2% below initial
    
    def _calculate_initial_price(self, order_state: OrderState, market_data: MarketData) -> float:
        """Calculate initial order price based on urgency"""
        
        if order_state.urgency == UrgencyMode.URGENT:
            # Take liquidity immediately
            offset = self.config[UrgencyMode.URGENT]["initial_offset"]
            
            if order_state.side == "BUY":
                # Place at or above ask to take offer
                price = market_data.ask + offset
            else:  # SELL
                # Place at or below bid to hit bid
                price = market_data.bid - offset
                
        elif order_state.urgency == UrgencyMode.NORMAL:
            # Start at midpoint
            price = market_data.midpoint
            
        else:  # PATIENT
            # Provide liquidity - join the book
            if order_state.side == "BUY":
                price = market_data.bid  # Join the bid
            else:  # SELL
                price = market_data.ask  # Join the ask
        
        return round(price, 2)
    
    async def _send_to_broker(self, order_state: OrderState, price: float) -> bool:
        """Send order to broker gateway via Redis"""
        try:
            # Create child order for broker
            child_order = {
                "child_order_id": f"{order_state.order_id}_{order_state.adjustment_count}",
                "parent_order_id": order_state.parent_order_id,
                "symbol": order_state.symbol,
                "side": order_state.side,
                "quantity": order_state.remaining_quantity,
                "order_type": "LIMIT",
                "limit_price": price,
                "time_in_force": "GTC",
                "algo": "DYNAMIC_ADJUST",
                "urgency": order_state.urgency.value,
                "metadata": {
                    "adjustment_count": order_state.adjustment_count,
                    "time_in_market": order_state.time_in_market,
                    "initial_midpoint": order_state.initial_midpoint
                }
            }
            
            # If replacing, include cancel instruction
            if order_state.adjustment_count > 0:
                child_order["cancel_previous"] = f"{order_state.order_id}_{order_state.adjustment_count - 1}"
            
            # Publish to broker gateway
            message = {
                "type": "execution_order",
                "timestamp": datetime.now().isoformat(),
                "data": child_order
            }
            
            self.redis_client.publish(
                "orion:execution_orders",
                json.dumps(message)
            )
            
            return True
            
        except Exception as e:
            print(f"❌ Failed to send to broker: {e}")
            return False
    
    async def _cancel_order(self, order_state: OrderState) -> bool:
        """Cancel current order"""
        try:
            cancel_request = {
                "order_id": f"{order_state.order_id}_{order_state.adjustment_count}",
                "parent_order_id": order_state.parent_order_id,
                "reason": "ADJUSTMENT"
            }
            
            message = {
                "type": "cancel_request",
                "timestamp": datetime.now().isoformat(),
                "data": cancel_request
            }
            
            self.redis_client.publish(
                "orion:cancel_requests",
                json.dumps(message)
            )
            
            return True
            
        except Exception as e:
            print(f"❌ Failed to cancel order: {e}")
            return False
    
    async def _monitor_and_adjust(self, order_state: OrderState):
        """Monitor and dynamically adjust order"""
        
        config = self.config[order_state.urgency]
        
        while order_state.status == "WORKING" and not order_state.is_complete:
            try:
                # Wait based on urgency
                if order_state.urgency == UrgencyMode.URGENT:
                    await asyncio.sleep(config["adjust_interval"])
                else:
                    await asyncio.sleep(1)  # Check every second
                
                # Check timeout
                if config.get("timeout") and order_state.time_in_market > config["timeout"]:
                    print(f"   ⏱️ Order timeout after {order_state.time_in_market:.0f}s")
                    await self._cancel_order(order_state)
                    order_state.status = "CANCELLED"
                    self.stats["cancelled_orders"] += 1
                    break
                
                # Get current market data
                market_data = self.get_market_data(order_state.symbol)
                if not market_data:
                    continue
                
                # Check if adjustment needed
                should_adjust, new_price = self._should_adjust(order_state, market_data)
                
                if should_adjust and new_price:
                    # Check max adjustments
                    max_adj = config.get("max_adjustments", 100)
                    if order_state.adjustment_count >= max_adj:
                        print(f"   ⚠️ Max adjustments reached ({max_adj})")
                        break
                    
                    # Adjust order
                    order_state.adjustment_count += 1
                    order_state.last_adjusted = datetime.now()
                    order_state.current_price = new_price
                    self.stats["total_adjustments"] += 1
                    
                    print(f"   📝 Adjustment #{order_state.adjustment_count}: "
                          f"${new_price:.2f} (was ${order_state.current_price:.2f})")
                    
                    await self._send_to_broker(order_state, new_price)
                
            except Exception as e:
                print(f"❌ Monitor error: {e}")
                await asyncio.sleep(1)
    
    def _should_adjust(self, order_state: OrderState, 
                      market_data: MarketData) -> Tuple[bool, Optional[float]]:
        """Determine if order needs adjustment"""
        
        if order_state.urgency == UrgencyMode.URGENT:
            return self._should_adjust_urgent(order_state, market_data)
        elif order_state.urgency == UrgencyMode.NORMAL:
            return self._should_adjust_normal(order_state, market_data)
        else:  # PATIENT
            return self._should_adjust_patient(order_state, market_data)
    
    def _should_adjust_urgent(self, order_state: OrderState,
                             market_data: MarketData) -> Tuple[bool, Optional[float]]:
        """URGENT: Re-peg to bid/ask like a pegged order"""
        
        config = self.config[UrgencyMode.URGENT]
        offset = config["initial_offset"]
        
        if order_state.side == "BUY":
            # Peg to ask
            new_price = market_data.ask + offset
            
            # Respect hard limit
            if new_price > order_state.hard_limit:
                new_price = order_state.hard_limit
            
            # Adjust if price moved
            if abs(new_price - order_state.current_price) >= 0.01:
                return True, round(new_price, 2)
                
        else:  # SELL
            # Peg to bid
            new_price = market_data.bid - offset
            
            # Respect hard limit
            if new_price < order_state.hard_limit:
                new_price = order_state.hard_limit
            
            # Adjust if price moved
            if abs(new_price - order_state.current_price) >= 0.01:
                return True, round(new_price, 2)
        
        return False, None
    
    def _should_adjust_normal(self, order_state: OrderState,
                             market_data: MarketData) -> Tuple[bool, Optional[float]]:
        """NORMAL: Track midpoint with time-based escalation"""
        
        config = self.config[UrgencyMode.NORMAL]
        
        # Check if midpoint moved significantly
        price_diff = abs(market_data.midpoint - order_state.current_price)
        
        if price_diff >= config["adjust_threshold"]:
            time_in_market = order_state.time_in_market
            
            # Time-based escalation
            if time_in_market > config["time_escalation"][1]:  # > 60s
                # Switch to urgent mode
                print(f"   ⚡ Escalating to URGENT after {time_in_market:.0f}s")
                order_state.urgency = UrgencyMode.URGENT
                return self._should_adjust_urgent(order_state, market_data)
                
            elif time_in_market > config["time_escalation"][0]:  # > 30s
                # Move closer to market
                close_pct = config["close_to_market_pct"]
                
                if order_state.side == "BUY":
                    # Move toward ask
                    new_price = market_data.midpoint + (market_data.ask - market_data.midpoint) * close_pct
                else:  # SELL
                    # Move toward bid
                    new_price = market_data.midpoint - (market_data.midpoint - market_data.bid) * close_pct
                
                return True, round(new_price, 2)
            else:
                # Just track midpoint
                return True, market_data.midpoint
        
        # Check for wide spread
        if market_data.spread > config["wide_spread"]:
            # Be more aggressive in wide spreads
            if order_state.side == "BUY":
                new_price = market_data.bid + min(0.10, market_data.spread * 0.3)
            else:
                new_price = market_data.ask - min(0.10, market_data.spread * 0.3)
            
            if abs(new_price - order_state.current_price) >= 0.02:
                return True, round(new_price, 2)
        
        return False, None
    
    def _should_adjust_patient(self, order_state: OrderState,
                              market_data: MarketData) -> Tuple[bool, Optional[float]]:
        """PATIENT: Rarely adjust, provide liquidity"""
        
        config = self.config[UrgencyMode.PATIENT]
        
        # Don't adjust too quickly
        if order_state.time_in_market < config["min_wait_time"]:
            return False, None
        
        # Calculate price movement percentage
        if order_state.side == "BUY":
            ref_price = order_state.initial_bid
            current_price = market_data.bid
            new_price = market_data.bid  # Re-join bid if adjusting
        else:  # SELL
            ref_price = order_state.initial_ask
            current_price = market_data.ask
            new_price = market_data.ask  # Re-join ask if adjusting
        
        if ref_price == 0:
            return False, None
        
        pct_change = abs(current_price - ref_price) / ref_price
        
        # Only adjust if market moved significantly
        if pct_change > config["adjust_threshold_pct"]:
            # But don't chase too far
            max_distance = config["max_distance_pct"]
            
            if order_state.side == "BUY" and new_price > ref_price * (1 + max_distance):
                return False, None  # Don't chase
            if order_state.side == "SELL" and new_price < ref_price * (1 - max_distance):
                return False, None  # Don't chase
            
            return True, round(new_price, 2)
        
        return False, None
    
    def process_fill(self, fill_data: Dict):
        """Process fill notification from broker"""
        
        parent_order_id = fill_data.get('parent_order_id')
        filled_qty = fill_data.get('filled_quantity', 0)
        avg_price = fill_data.get('avg_price', 0)
        
        # Find order by parent ID
        order_state = None
        for order in self.active_orders.values():
            if order.parent_order_id == parent_order_id:
                order_state = order
                break
        
        if not order_state:
            return
        
        # Update fill info
        order_state.filled_quantity = filled_qty
        order_state.avg_fill_price = avg_price
        order_state.partial_fills.append({
            "quantity": filled_qty,
            "price": avg_price,
            "timestamp": datetime.now().isoformat()
        })
        
        self.stats["total_volume"] += filled_qty
        
        if order_state.is_complete:
            # Order complete
            order_state.status = "FILLED"
            self.stats["filled_orders"] += 1
            
            # Cancel monitoring task
            if order_state.order_id in self.monitoring_tasks:
                self.monitoring_tasks[order_state.order_id].cancel()
                del self.monitoring_tasks[order_state.order_id]
            
            # Calculate slippage
            slippage = self._calculate_slippage(order_state)
            self.stats["total_slippage"] += abs(slippage)
            
            print(f"   ✅ Order FILLED: {filled_qty} @ ${avg_price:.2f} "
                  f"(slippage: {slippage:+.2f}%, adjustments: {order_state.adjustment_count})")
    
    def _calculate_slippage(self, order_state: OrderState) -> float:
        """Calculate slippage percentage"""
        
        if order_state.side == "BUY":
            ref_price = order_state.initial_ask
        else:
            ref_price = order_state.initial_bid
        
        if ref_price == 0:
            return 0
        
        return ((order_state.avg_fill_price - ref_price) / ref_price) * 100
    
    def get_statistics(self) -> Dict:
        """Get execution statistics"""
        return {
            "total_orders": self.stats["total_orders"],
            "filled_orders": self.stats["filled_orders"],
            "cancelled_orders": self.stats["cancelled_orders"],
            "fill_rate": self.stats["filled_orders"] / self.stats["total_orders"] 
                        if self.stats["total_orders"] > 0 else 0,
            "total_adjustments": self.stats["total_adjustments"],
            "avg_adjustments": self.stats["total_adjustments"] / self.stats["total_orders"]
                              if self.stats["total_orders"] > 0 else 0,
            "total_volume": self.stats["total_volume"],
            "avg_slippage": self.stats["total_slippage"] / self.stats["filled_orders"]
                           if self.stats["filled_orders"] > 0 else 0,
            "active_orders": len([o for o in self.active_orders.values() if o.status == "WORKING"])
        }
    
    async def run(self):
        """Main SOR loop - listen for orders from risk manager"""
        
        print("\n" + "="*60)
        print("🎯 DYNAMIC ADJUSTING ALGO SOR")
        print("="*60)
        
        # Subscribe to risk-approved orders
        pubsub = self.redis_client.pubsub()
        pubsub.subscribe("orion:risk_checked_orders")
        print("📡 Listening for orders on orion:risk_checked_orders")
        
        # Also subscribe to fill notifications
        fill_pubsub = self.redis_client.pubsub()
        fill_pubsub.subscribe("orion:broker_events")
        
        # Process fills in background
        async def process_fills():
            for message in fill_pubsub.listen():
                if message['type'] == 'message':
                    try:
                        data = json.loads(message['data'])
                        if data.get('type') == 'FILL':
                            self.process_fill(data.get('data', {}))
                    except Exception as e:
                        print(f"❌ Error processing fill: {e}")
        
        asyncio.create_task(process_fills())
        
        # Process orders
        while True:
            try:
                # Check for new orders (non-blocking)
                message = pubsub.get_message()
                
                if message and message['type'] == 'message':
                    data = json.loads(message['data'])
                    order_data = data.get('data', data)
                    
                    # Process order asynchronously
                    asyncio.create_task(self.process_order(order_data))
                
                # Small delay to prevent CPU spinning
                await asyncio.sleep(0.01)
                
                # Periodic stats
                if int(time.time()) % 30 == 0:
                    stats = self.get_statistics()
                    if stats["total_orders"] > 0:
                        print(f"\n📊 Stats: {stats}")
                
            except Exception as e:
                print(f"❌ Error in main loop: {e}")
                await asyncio.sleep(1)


async def main():
    """Run the Dynamic Algo SOR"""
    sor = DynamicAlgoSOR()
    
    try:
        await sor.run()
    except KeyboardInterrupt:
        print("\n⚠️ Dynamic Algo SOR shutting down...")
        print(f"📊 Final statistics: {sor.get_statistics()}")
    except Exception as e:
        print(f"🚨 CRITICAL ERROR: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    asyncio.run(main())