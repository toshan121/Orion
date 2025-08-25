#!/usr/bin/env python3
"""
Partial Fill Manager for Dynamic Algorithms
Handles cancellation and resubmission when price moves away
Uses formula based on spread and volatility (not ML yet)
"""

import math
from datetime import datetime, timedelta
from typing import Dict, Tuple, Optional
from dataclasses import dataclass
from enum import Enum

from services.sor.dynamic_algo_redis import OrderState, UrgencyMode, MarketData

@dataclass
class PartialFillDecision:
    """Decision on what to do with partially filled order"""
    action: str  # "HOLD", "CANCEL_REPLACE", "CANCEL_STOP"
    reason: str
    new_price: Optional[float] = None
    remaining_qty: int = 0
    price_distance_bps: float = 0.0
    time_elapsed_seconds: float = 0.0
    
class PartialFillManager:
    """
    Manages partial fills and decides when to cancel/replace
    
    WARNING: Using static calculations based on spread and volatility
    TODO: Replace with ML model in future for better decisions
    """
    
    def __init__(self):
        print("⚠️ WARNING: Using STATIC formulas for partial fill management")
        print("⚠️ These are arbitrary thresholds - ML model needed for production")
        print("⚠️ Especially critical for illiquid small caps with wide spreads")
        
        # Static thresholds (will be replaced by ML)
        self.config = {
            UrgencyMode.URGENT: {
                "max_price_move_bps": 50,      # Cancel if price moves 50bps away
                "max_wait_seconds": 30,         # Max 30 seconds for urgent
                "min_fill_pct": 0.25,          # Need at least 25% fill to wait
                "spread_multiplier": 2.0,       # Cancel if price > 2x spread away
            },
            UrgencyMode.NORMAL: {
                "max_price_move_bps": 100,     # More tolerance for normal
                "max_wait_seconds": 120,        # 2 minutes max
                "min_fill_pct": 0.33,           # Need 33% fill to wait
                "spread_multiplier": 3.0,       # 3x spread tolerance
            },
            UrgencyMode.PATIENT: {
                "max_price_move_bps": 200,     # Very patient
                "max_wait_seconds": 300,        # 5 minutes max
                "min_fill_pct": 0.10,           # Will wait even with 10% fill
                "spread_multiplier": 5.0,       # 5x spread tolerance
            }
        }
        
    def should_cancel_partial_fill(
        self, 
        order_state: OrderState,
        market_data: MarketData,
        volatility: float = 0.01  # Default 1% volatility
    ) -> PartialFillDecision:
        """
        Decide if we should cancel a partially filled order
        
        Formula considers:
        1. How far price moved (in bps and spread multiples)
        2. How long we've been waiting
        3. What % is filled
        4. Current spread and volatility
        5. Urgency mode
        """
        
        # Skip if not partially filled
        if order_state.filled_quantity == 0:
            return PartialFillDecision("HOLD", "No fills yet")
            
        if order_state.filled_quantity >= order_state.quantity:
            return PartialFillDecision("HOLD", "Fully filled")
            
        config = self.config[order_state.urgency]
        
        # Calculate metrics
        fill_pct = order_state.filled_quantity / order_state.quantity
        remaining_qty = order_state.quantity - order_state.filled_quantity
        time_elapsed = (datetime.now() - order_state.placed_at).total_seconds()
        spread = market_data.ask - market_data.bid
        
        # Calculate price distance
        if order_state.side == "BUY":
            # For buy, check how far ask moved up
            current_target = market_data.ask
            price_distance = current_target - order_state.current_price
            favorable_move = price_distance < 0  # Price came down
        else:
            # For sell, check how far bid moved down
            current_target = market_data.bid
            price_distance = order_state.current_price - current_target
            favorable_move = price_distance < 0  # Price went up
            
        price_distance_bps = abs(price_distance) / order_state.current_price * 10000
        
        # Adjust thresholds for wide spreads (illiquid stocks)
        spread_bps = spread / market_data.midpoint * 10000
        is_wide_spread = spread_bps > 20  # More than 20bps is wide
        
        if is_wide_spread:
            print(f"⚠️ Wide spread detected: {spread_bps:.1f}bps - adjusting thresholds")
            # For illiquid stocks, be more patient
            adjusted_max_move = config["max_price_move_bps"] * (1 + spread_bps/100)
            adjusted_max_wait = config["max_wait_seconds"] * 1.5
        else:
            adjusted_max_move = config["max_price_move_bps"]
            adjusted_max_wait = config["max_wait_seconds"]
            
        # Volatility adjustment
        volatility_factor = 1 + (volatility * 10)  # Scale volatility impact
        adjusted_max_move *= volatility_factor
        
        # Decision logic
        decision = PartialFillDecision(
            action="HOLD",
            reason="Within tolerance",
            remaining_qty=remaining_qty,
            price_distance_bps=price_distance_bps,
            time_elapsed_seconds=time_elapsed
        )
        
        # Check if price moved too far
        if not favorable_move and price_distance_bps > adjusted_max_move:
            if fill_pct < config["min_fill_pct"]:
                # Not enough filled, cancel completely
                decision.action = "CANCEL_STOP"
                decision.reason = f"Price moved {price_distance_bps:.1f}bps with only {fill_pct*100:.0f}% filled"
            else:
                # Decent fill, replace for remaining
                decision.action = "CANCEL_REPLACE"
                decision.reason = f"Price moved {price_distance_bps:.1f}bps, replacing for {remaining_qty} shares"
                decision.new_price = self._calculate_new_price(
                    order_state, market_data, spread_bps
                )
                
        # Check if waited too long
        elif time_elapsed > adjusted_max_wait:
            if fill_pct < 0.5:
                decision.action = "CANCEL_REPLACE"
                decision.reason = f"Timeout after {time_elapsed:.0f}s with {fill_pct*100:.0f}% filled"
                decision.new_price = self._calculate_new_price(
                    order_state, market_data, spread_bps
                )
            else:
                # More than half filled, might just hold
                decision.action = "HOLD"
                decision.reason = f"Timeout but {fill_pct*100:.0f}% filled, holding"
                
        # Check spread multiple rule
        elif price_distance > spread * config["spread_multiplier"]:
            decision.action = "CANCEL_REPLACE"
            decision.reason = f"Price moved {price_distance/spread:.1f}x spread away"
            decision.new_price = self._calculate_new_price(
                order_state, market_data, spread_bps
            )
            
        return decision
        
    def _calculate_new_price(
        self, 
        order_state: OrderState,
        market_data: MarketData,
        spread_bps: float
    ) -> float:
        """
        Calculate new price for replacement order
        Becomes more aggressive after partial fill
        """
        
        # WARNING: Arbitrary formula - needs ML
        print(f"⚠️ Using arbitrary price calculation - ML model needed")
        
        if order_state.urgency == UrgencyMode.URGENT:
            # Very aggressive - cross spread more
            if order_state.side == "BUY":
                # Pay up more for remaining shares
                extra_cross = 0.01 * (1 + spread_bps/100)  # More for wide spreads
                new_price = market_data.ask + extra_cross
            else:
                extra_cross = 0.01 * (1 + spread_bps/100)
                new_price = market_data.bid - extra_cross
                
        elif order_state.urgency == UrgencyMode.NORMAL:
            # Move toward aggressive side of spread
            if order_state.side == "BUY":
                # Move from mid toward ask
                aggression = 0.75  # 75% toward ask
                new_price = market_data.bid + (spread * aggression)
            else:
                aggression = 0.75
                new_price = market_data.ask - (spread * aggression)
                
        else:  # PATIENT
            # Still patient but inch closer
            if order_state.side == "BUY":
                # Move up from bid slightly
                inch_up = spread * 0.1  # 10% of spread
                new_price = market_data.bid + inch_up
            else:
                inch_down = spread * 0.1
                new_price = market_data.ask - inch_down
                
        return round(new_price, 2)
        
    def calculate_wait_time(
        self,
        order_state: OrderState,
        spread_bps: float,
        volatility: float
    ) -> float:
        """
        Calculate how long to wait before next check
        Based on urgency, spread, and volatility
        
        WARNING: Arbitrary formula - replace with ML
        """
        
        base_wait = {
            UrgencyMode.URGENT: 1.0,   # Check every second
            UrgencyMode.NORMAL: 3.0,   # Every 3 seconds
            UrgencyMode.PATIENT: 5.0   # Every 5 seconds
        }[order_state.urgency]
        
        # Adjust for wide spreads (wait longer for illiquid)
        if spread_bps > 50:
            base_wait *= 2
        elif spread_bps > 20:
            base_wait *= 1.5
            
        # Adjust for volatility (check more often if volatile)
        if volatility > 0.02:  # >2% volatility
            base_wait *= 0.5
            
        return base_wait

class PreMarketHandler:
    """
    Special handling for pre-market trading
    Spreads are typically HUGE in pre-market
    """
    
    def __init__(self):
        print("⚠️ Pre-market handler initialized")
        print("⚠️ Expecting WIDE spreads - using conservative approach")
        
    def adjust_for_premarket(
        self,
        order_state: OrderState,
        market_data: MarketData,
        is_premarket: bool
    ) -> Dict:
        """
        Adjust strategy for pre-market conditions
        """
        
        if not is_premarket:
            return {}
            
        spread_bps = (market_data.ask - market_data.bid) / market_data.midpoint * 10000
        
        adjustments = {
            "max_spread_cross": 0.05,  # Don't cross more than 5 cents
            "patience_multiplier": 2.0,  # Be 2x more patient
            "min_fill_for_wait": 0.5,  # Need 50% fill to wait
            "warning": f"PRE-MARKET: Spread is {spread_bps:.1f}bps"
        }
        
        if spread_bps > 100:  # More than 1% spread
            print(f"🚨 EXTREME PRE-MARKET SPREAD: {spread_bps:.1f}bps")
            adjustments["recommend_action"] = "USE_LIMIT_ORDERS_ONLY"
            adjustments["max_spread_cross"] = 0.02  # Max 2 cents
            
        return adjustments

# Example usage
if __name__ == "__main__":
    
    print("""
    =====================================
    Partial Fill Management System
    =====================================
    WARNING: Using STATIC formulas
    TODO: Build ML model for production
    =====================================
    """)
    
    manager = PartialFillManager()
    premarket = PreMarketHandler()
    
    # Test scenario: Partial fill with price movement
    order = OrderState(
        order_id="test-001",
        parent_order_id="parent-001",
        symbol="ILLIQUID",
        side="BUY",
        quantity=1000,
        filled_quantity=300,  # 30% filled
        urgency=UrgencyMode.NORMAL,
        current_price=10.50,
        placed_at=datetime.now() - timedelta(seconds=45)
    )
    
    # Market moved against us
    market = MarketData(
        symbol="ILLIQUID",
        bid=10.48,
        ask=10.58,  # Ask moved up 8 cents!
        bid_size=100,
        ask_size=200,
        last=10.53,
        volume=50000
    )
    
    decision = manager.should_cancel_partial_fill(order, market, volatility=0.02)
    
    print(f"\nOrder Status:")
    print(f"  Filled: {order.filled_quantity}/{order.quantity} ({order.filled_quantity/order.quantity*100:.0f}%)")
    print(f"  Current Price: ${order.current_price}")
    print(f"  Time Elapsed: {(datetime.now() - order.placed_at).total_seconds():.0f}s")
    
    print(f"\nMarket Status:")
    print(f"  Bid: ${market.bid} Ask: ${market.ask}")
    print(f"  Spread: ${market.ask - market.bid:.2f} ({(market.ask-market.bid)/market.midpoint*10000:.1f}bps)")
    
    print(f"\nDecision: {decision.action}")
    print(f"Reason: {decision.reason}")
    if decision.new_price:
        print(f"New Price: ${decision.new_price}")
        
    # Test pre-market scenario
    print("\n" + "="*40)
    print("Pre-Market Scenario")
    print("="*40)
    
    wide_market = MarketData(
        symbol="SMALLCAP",
        bid=5.00,
        ask=5.15,  # 15 cent spread!
        bid_size=10,
        ask_size=10,
        last=5.05,
        volume=1000
    )
    
    pm_adjust = premarket.adjust_for_premarket(order, wide_market, is_premarket=True)
    for key, value in pm_adjust.items():
        print(f"{key}: {value}")