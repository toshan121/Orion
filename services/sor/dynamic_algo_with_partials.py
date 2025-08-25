#!/usr/bin/env python3
"""
Enhanced Dynamic Algorithm with Partial Fill Management
Handles cancellation and resubmission for partially filled orders
"""

import asyncio
import redis
import json
from datetime import datetime, timedelta
from typing import Dict, Tuple, Optional, List
from dataclasses import dataclass, field
from enum import Enum

from services.sor.dynamic_algo_redis import DynamicAlgoSOR, OrderState, UrgencyMode, MarketData
from services.sor.partial_fill_manager import PartialFillManager, PreMarketHandler, PartialFillDecision

class EnhancedDynamicAlgoSOR(DynamicAlgoSOR):
    """
    Enhanced version with partial fill management
    """
    
    def __init__(self):
        super().__init__()
        self.partial_manager = PartialFillManager()
        self.premarket_handler = PreMarketHandler()
        
        # Track order history for learning (future ML)
        self.order_history = []
        
        print("✅ Enhanced Dynamic Algo with Partial Fill Management")
        print("⚠️ WARNING: Using static formulas for partial fills")
        print("⚠️ ML model needed for production optimization")
        
    async def manage_order_lifecycle(
        self,
        order_state: OrderState,
        broker_client
    ):
        """
        Complete lifecycle management including partial fills
        """
        
        print(f"\n{'='*50}")
        print(f"Managing Order: {order_state.order_id}")
        print(f"Symbol: {order_state.symbol} {order_state.side} {order_state.quantity}")
        print(f"Urgency: {order_state.urgency.value}")
        print(f"{'='*50}")
        
        # Track metrics
        total_adjustments = 0
        total_cancellations = 0
        start_time = datetime.now()
        
        while order_state.filled_quantity < order_state.quantity:
            
            # Get current market data
            market_data = await self._get_market_data(order_state.symbol)
            
            # Check if it's pre-market
            is_premarket = self._is_premarket()
            if is_premarket:
                pm_adjustments = self.premarket_handler.adjust_for_premarket(
                    order_state, market_data, is_premarket
                )
                if pm_adjustments.get("warning"):
                    print(f"⚠️ {pm_adjustments['warning']}")
            
            # Calculate spread metrics
            spread_bps = (market_data.ask - market_data.bid) / market_data.midpoint * 10000
            volatility = await self._estimate_volatility(order_state.symbol)
            
            # Check if we have partial fill
            if order_state.filled_quantity > 0:
                # Evaluate partial fill situation
                decision = self.partial_manager.should_cancel_partial_fill(
                    order_state, market_data, volatility
                )
                
                print(f"\n📊 Partial Fill Status:")
                print(f"  Filled: {order_state.filled_quantity}/{order_state.quantity} "
                      f"({order_state.filled_quantity/order_state.quantity*100:.1f}%)")
                print(f"  Price Distance: {decision.price_distance_bps:.1f}bps")
                print(f"  Time Elapsed: {decision.time_elapsed_seconds:.0f}s")
                print(f"  Decision: {decision.action} - {decision.reason}")
                
                if decision.action == "CANCEL_REPLACE":
                    # Cancel and replace with new price
                    print(f"🔄 CANCEL & REPLACE: New price ${decision.new_price:.2f}")
                    
                    # Cancel current order
                    await broker_client.cancel_order(order_state.order_id)
                    total_cancellations += 1
                    
                    # Create new order for remaining shares
                    new_order_id = f"{order_state.order_id}-R{total_cancellations}"
                    remaining_qty = order_state.quantity - order_state.filled_quantity
                    
                    new_order = await broker_client.place_order({
                        'order_id': new_order_id,
                        'symbol': order_state.symbol,
                        'side': order_state.side,
                        'quantity': remaining_qty,
                        'orderType': 'LMT',
                        'price': decision.new_price
                    })
                    
                    # Update order state
                    order_state.order_id = new_order_id
                    order_state.current_price = decision.new_price
                    order_state.quantity = remaining_qty
                    order_state.filled_quantity = 0  # Reset for new order
                    
                    print(f"✅ Replaced with order {new_order_id} for {remaining_qty} @ ${decision.new_price:.2f}")
                    
                elif decision.action == "CANCEL_STOP":
                    # Cancel and stop trying
                    print(f"❌ CANCELLING: {decision.reason}")
                    await broker_client.cancel_order(order_state.order_id)
                    
                    # Record for learning
                    self._record_outcome(order_state, "CANCELLED", decision.reason)
                    break
                    
            else:
                # No fill yet, use normal adjustment logic
                should_adjust, new_price = self._should_adjust(order_state, market_data)
                
                if should_adjust and new_price:
                    # Modify order
                    print(f"📝 Adjusting: ${order_state.current_price:.2f} → ${new_price:.2f}")
                    
                    await broker_client.modify_order(
                        order_state.order_id,
                        {'price': new_price}
                    )
                    
                    order_state.current_price = new_price
                    order_state.last_adjusted = datetime.now()
                    order_state.adjustment_count += 1
                    total_adjustments += 1
                    
                    # Check if too many adjustments (something might be wrong)
                    if total_adjustments > 50:
                        print(f"⚠️ Too many adjustments ({total_adjustments}), stopping")
                        await broker_client.cancel_order(order_state.order_id)
                        break
            
            # Wait before next check
            wait_time = self.partial_manager.calculate_wait_time(
                order_state, spread_bps, volatility
            )
            print(f"⏰ Next check in {wait_time:.1f} seconds...")
            await asyncio.sleep(wait_time)
            
            # Update fill status
            status = await broker_client.get_order_status(order_state.order_id)
            if status['status'] == 'Filled':
                order_state.filled_quantity = order_state.quantity
                print(f"✅ ORDER FILLED: Avg price ${status['avgFillPrice']:.2f}")
                self._record_outcome(order_state, "FILLED", f"Adjustments: {total_adjustments}")
                break
            elif status['filled'] > order_state.filled_quantity:
                # Partial fill update
                new_fills = status['filled'] - order_state.filled_quantity
                order_state.filled_quantity = status['filled']
                print(f"📈 Partial fill: +{new_fills} shares (total: {order_state.filled_quantity})")
                
        # Final summary
        elapsed_time = (datetime.now() - start_time).total_seconds()
        print(f"\n{'='*50}")
        print(f"Order Complete")
        print(f"  Total Time: {elapsed_time:.1f}s")
        print(f"  Adjustments: {total_adjustments}")
        print(f"  Cancellations: {total_cancellations}")
        print(f"  Final Status: {order_state.filled_quantity}/{order_state.quantity} filled")
        print(f"{'='*50}\n")
        
    async def _get_market_data(self, symbol: str) -> MarketData:
        """Get current market data from Redis or broker"""
        
        # Try Redis cache first
        bid = self.redis_client.get(f'market:{symbol}:bid')
        ask = self.redis_client.get(f'market:{symbol}:ask')
        
        if bid and ask:
            return MarketData(
                symbol=symbol,
                bid=float(bid),
                ask=float(ask),
                bid_size=1000,
                ask_size=1000,
                last=(float(bid) + float(ask)) / 2,
                volume=100000
            )
        
        # Fallback to generating test data
        return MarketData(
            symbol=symbol,
            bid=100.00,
            ask=100.02,
            bid_size=1000,
            ask_size=1000,
            last=100.01,
            volume=100000
        )
        
    async def _estimate_volatility(self, symbol: str) -> float:
        """
        Estimate current volatility
        TODO: Replace with actual calculation from historical data
        """
        
        # WARNING: Placeholder - needs real implementation
        print(f"⚠️ Using placeholder volatility - implement real calculation")
        
        # For now, return based on symbol characteristics
        if symbol in ['TSLA', 'GME', 'AMC']:
            return 0.05  # 5% - high volatility
        elif symbol in ['AAPL', 'MSFT', 'GOOGL']:
            return 0.01  # 1% - normal volatility
        else:
            return 0.02  # 2% - default
            
    def _is_premarket(self) -> bool:
        """Check if currently in pre-market hours"""
        now = datetime.now()
        
        # Pre-market: 4:00 AM - 9:30 AM ET
        # After-hours: 4:00 PM - 8:00 PM ET
        
        market_open = now.replace(hour=9, minute=30, second=0)
        market_close = now.replace(hour=16, minute=0, second=0)
        premarket_start = now.replace(hour=4, minute=0, second=0)
        afterhours_end = now.replace(hour=20, minute=0, second=0)
        
        is_premarket = (premarket_start <= now < market_open)
        is_afterhours = (market_close < now <= afterhours_end)
        
        return is_premarket or is_afterhours
        
    def _record_outcome(self, order_state: OrderState, outcome: str, notes: str):
        """
        Record order outcome for future ML training
        """
        
        record = {
            'timestamp': datetime.now().isoformat(),
            'order_id': order_state.order_id,
            'symbol': order_state.symbol,
            'side': order_state.side,
            'urgency': order_state.urgency.value,
            'quantity': order_state.quantity,
            'filled_quantity': order_state.filled_quantity,
            'initial_price': order_state.initial_midpoint,
            'adjustments': order_state.adjustment_count,
            'outcome': outcome,
            'notes': notes
        }
        
        self.order_history.append(record)
        
        # Save to Redis for persistence
        self.redis_client.lpush('order_history', json.dumps(record))
        
        # Future: Use this data to train ML model
        print(f"📝 Recorded: {outcome} - {notes}")

# Testing
async def test_partial_fill_scenario():
    """Test partial fill handling"""
    
    print("""
    ====================================
    Testing Partial Fill Management
    ====================================
    """)
    
    from services.broker_gateway.ibind_mock import connect_ibind
    
    # Setup
    algo = EnhancedDynamicAlgoSOR()
    client, ws = await connect_ibind()
    
    # Create order that will partially fill
    order_state = OrderState(
        order_id="test-partial-001",
        parent_order_id="parent-001",
        symbol="ILLIQUID",
        side="BUY",
        quantity=1000,
        urgency=UrgencyMode.NORMAL,
        current_price=10.50,
        hard_limit=11.00
    )
    
    # Place initial order
    await client.place_order({
        'symbol': order_state.symbol,
        'side': order_state.side,
        'quantity': order_state.quantity,
        'orderType': 'LMT',
        'price': order_state.current_price
    })
    
    # Simulate partial fill
    order_state.filled_quantity = 300  # 30% filled
    
    # Run lifecycle management
    await algo.manage_order_lifecycle(order_state, client)
    
    await ws.disconnect()

if __name__ == "__main__":
    asyncio.run(test_partial_fill_scenario())