#!/usr/bin/env python3
"""
ENHANCED ORDER MONITOR
Properly tracks and adjusts limit orders based on market movements
"""

import asyncio
import logging
from datetime import datetime, timezone
from typing import Dict, Optional
from dataclasses import dataclass, field
from enum import Enum

logger = logging.getLogger(__name__)

class AdjustmentReason(Enum):
    NO_FILL = "no_fill_timeout"
    MARKET_MOVED_AWAY = "market_moved_away"  
    CHASE_FILL = "chase_fill"
    IMPROVE_PROBABILITY = "improve_fill_probability"
    SPREAD_NARROWED = "spread_narrowed"
    STALE_ORDER = "stale_order"

@dataclass
class OrderState:
    """Track complete state of an order"""
    order_id: str
    alpaca_id: str
    symbol: str
    side: str
    quantity: float
    urgency: str
    
    # Pricing
    original_price: float
    current_price: float
    max_price: float  # For buys
    min_price: float = 0  # For sells
    
    # Market tracking
    initial_bid: float = 0
    initial_ask: float = 0
    initial_spread: float = 0
    
    # State
    placed_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    last_adjusted_at: Optional[datetime] = None
    adjustment_count: int = 0
    filled_qty: float = 0
    status: str = "NEW"
    
    # Strategy params based on urgency
    check_interval: int = 30  # seconds
    max_adjustments: int = 10
    adjustment_threshold: float = 0.001  # 0.1% for crypto
    chase_aggressiveness: float = 0.25  # How much of spread to move
    timeout_seconds: int = 300  # 5 minutes default

    def __post_init__(self):
        """Set strategy params based on urgency"""
        if self.urgency == "urgent":
            self.check_interval = 5
            self.max_adjustments = 20
            self.adjustment_threshold = 0.0005  # 0.05% - very sensitive
            self.chase_aggressiveness = 1.0  # Cross the spread if needed
            self.timeout_seconds = 60
        elif self.urgency == "normal":
            self.check_interval = 30
            self.max_adjustments = 10
            self.adjustment_threshold = 0.002  # 0.2%
            self.chase_aggressiveness = 0.25  # Move 25% toward market
            self.timeout_seconds = 300
        else:  # patient
            self.check_interval = 60
            self.max_adjustments = 5
            self.adjustment_threshold = 0.005  # 0.5% - only big moves
            self.chase_aggressiveness = 0.1  # Minimal movement
            self.timeout_seconds = 900  # 15 minutes
    
    def time_since_placed(self) -> float:
        """Seconds since order was placed"""
        return (datetime.now(timezone.utc) - self.placed_at).total_seconds()
    
    def should_timeout(self) -> bool:
        """Check if order should be cancelled due to timeout"""
        return self.time_since_placed() > self.timeout_seconds
    
    def fill_rate(self) -> float:
        """What percentage has been filled"""
        if self.quantity <= 0:
            return 0
        return self.filled_qty / self.quantity


class EnhancedOrderMonitor:
    """
    Advanced order monitoring with market analysis and progressive adjustments
    """
    
    def __init__(self, alpaca_client, db, risk_manager):
        self.alpaca = alpaca_client
        self.db = db
        self.risk_manager = risk_manager
        self.orders: Dict[str, OrderState] = {}
        self.monitoring_tasks = {}
        logger.info("Enhanced Order Monitor initialized")
    
    def _get_market_data(self, symbol: str) -> Dict:
        """Get current market bid/ask"""
        try:
            # Use risk manager's real price fetching
            if 'USD' in symbol:
                # Crypto
                from alpaca.data.live import CryptoDataStream
                crypto_symbol = symbol.replace('USD', '/USD')
                # Use server's market data if available
                if hasattr(self.server, '_get_market_data'):
                    import asyncio
                    try:
                        loop = asyncio.get_event_loop()
                        return loop.run_until_complete(self.server._get_market_data(symbol))
                    except Exception as market_data_error:
                        logger.error(f"❌ CRITICAL ERROR getting market data for {symbol}: {type(market_data_error).__name__}: {market_data_error}", exc_info=True)
                        logger.error(f"   Context: Order monitor attempting to get live market data")
                        logger.error(f"   Symbol: {symbol}")
                        logger.error(f"   Falling back to default prices for monitoring")
                        # Continue with fallback - don't let market data failure stop monitoring
                # Fallback prices for monitoring
                return {'bid': 100.0, 'ask': 101.0, 'mid': 100.5, 'spread': 1.0}
            else:
                # Stock
                quote = self.alpaca.get_latest_quote(symbol)
                return {
                    'bid': float(quote.bid_price),
                    'ask': float(quote.ask_price),
                    'spread': float(quote.ask_price) - float(quote.bid_price),
                    'mid': (float(quote.bid_price) + float(quote.ask_price)) / 2
                }
        except Exception as e:
            logger.error(f"Failed to get market data for {symbol}: {e}")
            # Fallback to risk manager
            price = self.risk_manager._get_market_price(symbol)
            return {
                'bid': price * 0.999,
                'ask': price * 1.001,
                'spread': price * 0.002,
                'mid': price
            }
    
    def _calculate_new_price(self, state: OrderState, market: Dict, reason: AdjustmentReason) -> Optional[float]:
        """
        Calculate adjusted price based on strategy and market conditions
        """
        current_price = state.current_price
        
        if state.side == "BUY":
            # For BUY orders
            if state.urgency == "urgent":
                # Urgent: Chase aggressively, cross spread if needed
                if reason == AdjustmentReason.NO_FILL:
                    # Move to ask or beyond
                    new_price = market['ask'] * 1.001
                elif reason == AdjustmentReason.MARKET_MOVED_AWAY:
                    # Market moved up, chase it
                    new_price = market['ask'] * 1.002
                else:
                    # General chase
                    new_price = market['ask']
                    
            elif state.urgency == "normal":
                # Normal: Move progressively toward ask
                if state.adjustment_count == 0:
                    # First adjustment: move to 75% of spread
                    new_price = market['bid'] + (market['spread'] * 0.75)
                elif state.adjustment_count == 1:
                    # Second: move to 90% of spread
                    new_price = market['bid'] + (market['spread'] * 0.9)
                else:
                    # Further adjustments: at the ask
                    new_price = market['ask']
                    
            else:  # patient
                # Patient: Stay on bid unless market moved significantly
                if market['bid'] > state.initial_bid * 1.005:
                    # Market moved up significantly, follow it
                    new_price = market['bid']
                else:
                    # Stay passive
                    new_price = min(market['bid'] * 1.001, current_price)
                    
            # Respect max price
            new_price = min(new_price, state.max_price)
            
        else:  # SELL
            # For SELL orders
            if state.urgency == "urgent":
                # Urgent: Hit the bid if needed
                if reason == AdjustmentReason.NO_FILL:
                    new_price = market['bid'] * 0.999
                elif reason == AdjustmentReason.MARKET_MOVED_AWAY:
                    new_price = market['bid'] * 0.998
                else:
                    new_price = market['bid']
                    
            elif state.urgency == "normal":
                # Normal: Move progressively toward bid
                if state.adjustment_count == 0:
                    new_price = market['ask'] - (market['spread'] * 0.75)
                elif state.adjustment_count == 1:
                    new_price = market['ask'] - (market['spread'] * 0.9)
                else:
                    new_price = market['bid']
                    
            else:  # patient
                # Patient: Stay on ask unless market moved significantly
                if market['ask'] < state.initial_ask * 0.995:
                    new_price = market['ask']
                else:
                    new_price = max(market['ask'] * 0.999, current_price)
                    
            # Respect min price
            new_price = max(new_price, state.min_price)
        
        # Only adjust if price change is meaningful
        price_change = abs(new_price - current_price) / current_price
        if price_change < 0.0001:  # Less than 0.01% change
            return None
            
        return new_price
    
    def _should_adjust(self, state: OrderState, market: Dict) -> tuple[bool, AdjustmentReason]:
        """
        Determine if order should be adjusted and why
        """
        # Check if we've exceeded max adjustments
        if state.adjustment_count >= state.max_adjustments:
            return False, None
            
        # Check timeout for no fills
        time_since_last = datetime.now(timezone.utc) - (state.last_adjusted_at or state.placed_at)
        
        if state.urgency == "urgent":
            # Urgent: adjust frequently if not filling
            if time_since_last.total_seconds() > 10 and state.fill_rate() < 0.1:
                return True, AdjustmentReason.NO_FILL
                
            # Check if market moved away
            if state.side == "BUY":
                if market['ask'] > state.current_price * 1.001:
                    return True, AdjustmentReason.MARKET_MOVED_AWAY
            else:
                if market['bid'] < state.current_price * 0.999:
                    return True, AdjustmentReason.MARKET_MOVED_AWAY
                    
        elif state.urgency == "normal":
            # Normal: adjust periodically if not filling
            if time_since_last.total_seconds() > 30 and state.fill_rate() < 0.5:
                return True, AdjustmentReason.IMPROVE_PROBABILITY
                
            # Check if we're too far from market
            if state.side == "BUY":
                if state.current_price < market['bid'] * 0.995:
                    return True, AdjustmentReason.MARKET_MOVED_AWAY
            else:
                if state.current_price > market['ask'] * 1.005:
                    return True, AdjustmentReason.MARKET_MOVED_AWAY
                    
        else:  # patient
            # Patient: only adjust if market moved significantly
            if state.side == "BUY":
                if market['bid'] > state.initial_bid * 1.01:  # 1% move
                    return True, AdjustmentReason.MARKET_MOVED_AWAY
            else:
                if market['ask'] < state.initial_ask * 0.99:  # 1% move
                    return True, AdjustmentReason.MARKET_MOVED_AWAY
                    
            # Check if order is very stale
            if time_since_last.total_seconds() > 300:  # 5 minutes
                return True, AdjustmentReason.STALE_ORDER
                
        return False, None
    
    async def start_monitoring(self, order_id: str, alpaca_id: str, order_details: Dict):
        """
        Start monitoring an order with full state tracking
        """
        try:
            # Get initial market data
            market = self._get_market_data(order_details['symbol'])
            
            # Create order state
            state = OrderState(
                order_id=order_id,
                alpaca_id=alpaca_id,
                symbol=order_details['symbol'],
                side=order_details['side'],
                quantity=order_details['quantity'],
                urgency=order_details.get('urgency', 'normal'),
                original_price=order_details.get('limit_price', market['mid']),
                current_price=order_details.get('limit_price', market['mid']),
                max_price=order_details.get('max_price', float('inf')),
                initial_bid=market['bid'],
                initial_ask=market['ask'],
                initial_spread=market['spread']
            )
            
            self.orders[order_id] = state
            
            # Start monitoring task
            self.monitoring_tasks[order_id] = asyncio.create_task(
                self._monitor_order(state)
            )
            
            logger.info(f"Started enhanced monitoring for {order_id}")
            logger.info(f"  Initial: Bid=${market['bid']:.6f}, Ask=${market['ask']:.6f}, Price=${state.current_price:.6f}")
            
        except Exception as e:
            logger.error(f"Failed to start monitoring for {order_id}: {e}")
    
    async def _monitor_order(self, state: OrderState):
        """
        Main monitoring loop for an order
        """
        while not state.should_timeout():
            try:
                await asyncio.sleep(state.check_interval)
                
                # Check order status
                alpaca_order = self.alpaca.get_order_by_id(state.alpaca_id)
                
                # Update fill status
                if alpaca_order.filled_qty:
                    state.filled_qty = float(alpaca_order.filled_qty)
                
                # Check if filled
                if alpaca_order.status == 'filled':
                    logger.info(f"✅ {state.order_id} FILLED @ ${alpaca_order.filled_avg_price}")
                    self._log_fill(state, float(alpaca_order.filled_avg_price))
                    break
                    
                # Check if cancelled
                if alpaca_order.status in ['canceled', 'cancelled']:
                    logger.info(f"❌ {state.order_id} CANCELLED")
                    break
                    
                # Get current market
                market = self._get_market_data(state.symbol)
                
                # Check if we should adjust
                should_adjust, reason = self._should_adjust(state, market)
                
                if should_adjust:
                    new_price = self._calculate_new_price(state, market, reason)
                    
                    if new_price and abs(new_price - state.current_price) > 0.00001:
                        # Cancel and replace
                        success = await self._cancel_and_replace(state, new_price, market, reason)
                        
                        if success:
                            state.current_price = new_price
                            state.last_adjusted_at = datetime.now(timezone.utc)
                            state.adjustment_count += 1
                            
            except Exception as e:
                logger.error(f"Monitor error for {state.order_id}: {e}")
                
        # Handle timeout
        if state.should_timeout():
            await self._handle_timeout(state)
    
    async def _cancel_and_replace(self, state: OrderState, new_price: float, 
                                 market: Dict, reason: AdjustmentReason) -> bool:
        """
        Cancel current order and place new one at adjusted price
        """
        try:
            logger.info(f"📊 Adjusting {state.order_id}:")
            logger.info(f"  Reason: {reason.value}")
            logger.info(f"  Market: Bid=${market['bid']:.6f}, Ask=${market['ask']:.6f}")
            logger.info(f"  Price: ${state.current_price:.6f} → ${new_price:.6f}")
            
            # Cancel current order
            self.alpaca.cancel_order_by_id(state.alpaca_id)
            await asyncio.sleep(0.5)
            
            # Place new order
            from alpaca.trading.requests import LimitOrderRequest
            from alpaca.trading.enums import OrderSide, TimeInForce
            
            symbol_for_order = state.symbol.replace('USD', '/USD') if 'USD' in state.symbol else state.symbol
            qty_to_submit = int(state.quantity) if 'USD' in state.symbol else float(state.quantity)
            
            new_order = self.alpaca.submit_order(
                LimitOrderRequest(
                    symbol=symbol_for_order,
                    qty=qty_to_submit,
                    side=OrderSide.BUY if state.side == "BUY" else OrderSide.SELL,
                    time_in_force=TimeInForce.GTC if 'USD' in state.symbol else TimeInForce.DAY,
                    limit_price=new_price
                )
            )
            
            # Update state with new order ID
            state.alpaca_id = new_order.id
            
            # Log adjustment
            self._log_adjustment(state, reason, new_price, market)
            
            return True
            
        except Exception as e:
            logger.error(f"Failed to adjust order {state.order_id}: {e}")
            return False
    
    async def _handle_timeout(self, state: OrderState):
        """
        Handle order timeout based on urgency
        """
        try:
            if state.urgency == "urgent" and state.fill_rate() < 0.5:
                # Convert to market order for urgent
                logger.warning(f"⏱️ {state.order_id} timeout - converting to MARKET")
                
                self.alpaca.cancel_order_by_id(state.alpaca_id)
                await asyncio.sleep(0.5)
                
                # Place market order for remaining quantity
                from alpaca.trading.requests import MarketOrderRequest
                from alpaca.trading.enums import OrderSide, TimeInForce
                
                remaining_qty = state.quantity - state.filled_qty
                if remaining_qty > 0:
                    symbol_for_order = state.symbol.replace('USD', '/USD') if 'USD' in state.symbol else state.symbol
                    qty_to_submit = int(remaining_qty) if 'USD' in state.symbol else float(remaining_qty)
                    
                    self.alpaca.submit_order(
                        MarketOrderRequest(
                            symbol=symbol_for_order,
                            qty=qty_to_submit,
                            side=OrderSide.BUY if state.side == "BUY" else OrderSide.SELL,
                            time_in_force=TimeInForce.GTC if 'USD' in state.symbol else TimeInForce.DAY
                        )
                    )
                    logger.info(f"  Placed MARKET order for {remaining_qty} units")
            else:
                # Just cancel for normal/patient
                logger.info(f"⏱️ {state.order_id} TIMEOUT - cancelling")
                self.alpaca.cancel_order_by_id(state.alpaca_id)
                
        except Exception as e:
            logger.error(f"Failed to handle timeout for {state.order_id}: {e}")
    
    def _log_adjustment(self, state: OrderState, reason: AdjustmentReason, 
                       new_price: float, market: Dict):
        """Log adjustment to database"""
        self.db.order_adjustments.insert_one({
            'order_id': state.order_id,
            'timestamp': datetime.now(timezone.utc),
            'adjustment_number': state.adjustment_count,
            'reason': reason.value,
            'old_price': state.current_price,
            'new_price': new_price,
            'market_bid': market['bid'],
            'market_ask': market['ask'],
            'market_spread': market['spread'],
            'urgency': state.urgency,
            'filled_qty': state.filled_qty,
            'total_qty': state.quantity
        })
    
    def _log_fill(self, state: OrderState, fill_price: float):
        """Log successful fill"""
        self.db.order_fills.insert_one({
            'order_id': state.order_id,
            'timestamp': datetime.now(timezone.utc),
            'fill_price': fill_price,
            'quantity': state.quantity,
            'urgency': state.urgency,
            'adjustment_count': state.adjustment_count,
            'time_to_fill': state.time_since_placed(),
            'original_price': state.original_price,
            'slippage': fill_price - state.original_price
        })
    
    def get_order_status(self, order_id: str) -> Optional[Dict]:
        """Get current status of monitored order"""
        if order_id in self.orders:
            state = self.orders[order_id]
            return {
                'order_id': order_id,
                'status': state.status,
                'filled_qty': state.filled_qty,
                'total_qty': state.quantity,
                'current_price': state.current_price,
                'adjustments': state.adjustment_count,
                'time_elapsed': state.time_since_placed(),
                'urgency': state.urgency
            }
        return None