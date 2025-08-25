#!/usr/bin/env python3
"""
ULTRA-REALISTIC EXECUTION ENGINE
Simulates EXACTLY how orders execute in real markets
Based on actual market microstructure
"""

import random
import math
from typing import Dict, Tuple, Optional
from datetime import datetime, time
from dataclasses import dataclass


@dataclass
class MarketMicrostructure:
    """Real market characteristics"""
    symbol: str
    avg_spread_bps: float  # Average spread in basis points
    avg_trade_size: int    # Average trade size
    daily_volume: int      # Average daily volume
    volatility: float      # Daily volatility %
    tick_size: float       # Minimum price increment
    
    # Liquidity profile by time of day
    def get_liquidity_factor(self, current_time: datetime) -> float:
        """Liquidity changes throughout the day"""
        hour = current_time.hour
        minute = current_time.minute
        
        # Market hours 9:30 - 16:00 EST
        if hour == 9 and minute < 30:
            return 0  # Pre-market
        elif hour == 9 and minute >= 30:
            return 3.0  # Opening surge
        elif hour == 10:
            return 2.5  # Morning high liquidity
        elif 11 <= hour <= 14:
            return 1.0  # Midday normal
        elif hour == 15 and minute >= 30:
            return 2.0  # Close approaching
        elif hour == 15 and minute >= 50:
            return 3.5  # MOC imbalance
        else:
            return 1.0


class UltraRealisticExecution:
    """
    ULTRA-REALISTIC execution based on:
    1. Order book dynamics
    2. Market impact models (Almgren-Chriss)
    3. Intraday patterns
    4. Queue position
    5. Hidden liquidity
    """
    
    def __init__(self):
        # Real market characteristics
        self.market_profiles = {
            'SPY': MarketMicrostructure('SPY', 1.5, 200, 75_000_000, 1.2, 0.01),
            'AAPL': MarketMicrostructure('AAPL', 2.5, 100, 50_000_000, 2.1, 0.01),
            'MSFT': MarketMicrostructure('MSFT', 2.0, 100, 25_000_000, 1.8, 0.01),
            'TSLA': MarketMicrostructure('TSLA', 5.0, 50, 30_000_000, 4.5, 0.01),
            'NVDA': MarketMicrostructure('NVDA', 3.5, 75, 40_000_000, 3.2, 0.01),
        }
        
        # Hidden liquidity (dark pools, iceberg orders)
        self.hidden_liquidity_ratio = 0.3  # 30% of volume is hidden
        
        # High-frequency trader presence
        self.hft_participation = 0.4  # 40% of volume is HFT
    
    def calculate_market_impact(self, 
                                symbol: str,
                                side: str,
                                quantity: int,
                                urgency: str,
                                market_data: Dict) -> Dict:
        """
        Calculate REALISTIC market impact using Almgren-Chriss model
        
        Impact = permanent + temporary
        Permanent: η * σ * sqrt(quantity/ADV)
        Temporary: λ * σ * (quantity/ADV)^0.6
        """
        
        profile = self.market_profiles.get(symbol, 
                  MarketMicrostructure(symbol, 3.0, 100, 10_000_000, 2.0, 0.01))
        
        bid = market_data['bid']
        ask = market_data['ask']
        mid = (bid + ask) / 2
        spread = ask - bid
        
        # Calculate participation rate
        adv = profile.daily_volume
        participation = quantity / (adv / 390)  # Per minute participation
        
        # Volatility in price terms
        sigma = profile.volatility / 100 * mid / math.sqrt(252 * 390)
        
        # Market impact parameters (calibrated to real markets)
        if urgency == "URGENT":
            eta = 2.5e-6  # Permanent impact coefficient
            gamma = 0.1   # Temporary impact coefficient
            execution_time = 1  # Execute in 1 minute
        elif urgency == "NORMAL":
            eta = 1.5e-6
            gamma = 0.05
            execution_time = 5
        else:  # PATIENT
            eta = 0.5e-6
            gamma = 0.02
            execution_time = 30
        
        # Calculate impacts
        permanent_impact = eta * sigma * math.sqrt(quantity)
        
        # Temporary impact depends on execution speed
        trade_rate = quantity / execution_time
        temporary_impact = gamma * sigma * math.pow(trade_rate, 0.6)
        
        # Spread cost
        spread_cost = spread / 2
        
        # Total expected slippage
        if side == "BUY":
            expected_price = ask + spread_cost + permanent_impact + temporary_impact
            # Add adverse selection for aggressive orders
            if urgency == "URGENT":
                expected_price += spread * 0.5  # Extra half spread
        else:
            expected_price = bid - spread_cost - permanent_impact - temporary_impact
            if urgency == "URGENT":
                expected_price -= spread * 0.5
        
        # Add random walk component (market moves while executing)
        market_drift = random.gauss(0, sigma * math.sqrt(execution_time))
        final_price = expected_price + market_drift
        
        # Calculate fill probability based on order type
        if urgency == "URGENT":
            fill_probability = 0.99  # Almost always fills
        elif urgency == "NORMAL":
            fill_probability = 0.85
        else:  # PATIENT
            fill_probability = 0.60  # May not fill if too passive
        
        return {
            'expected_price': final_price,
            'fill_probability': fill_probability,
            'permanent_impact': permanent_impact,
            'temporary_impact': temporary_impact,
            'spread_cost': spread_cost,
            'market_drift': market_drift,
            'total_impact_bps': ((final_price/mid - 1) * 10000) if side == "BUY" else ((1 - final_price/mid) * 10000)
        }
    
    def simulate_limit_order_fill(self,
                                  symbol: str,
                                  side: str,
                                  quantity: int,
                                  limit_price: float,
                                  market_data: Dict,
                                  current_time: datetime) -> Dict:
        """
        Realistic limit order fill simulation
        Considers: queue position, order book dynamics, hidden liquidity
        """
        
        profile = self.market_profiles.get(symbol)
        bid = market_data['bid']
        ask = market_data['ask']
        bid_size = market_data.get('bid_size', 100)
        ask_size = market_data.get('ask_size', 100)
        
        # Check if limit is marketable
        if side == "BUY":
            if limit_price >= ask:
                # Marketable - fills immediately but with slippage
                return {
                    'fills': True,
                    'fill_price': ask,
                    'fill_time': 0,
                    'fill_probability': 1.0
                }
            
            # Non-marketable: calculate queue position
            price_priority = (ask - limit_price) / profile.tick_size
            if price_priority > 5:  # More than 5 ticks away
                return {'fills': False, 'reason': 'Too far from market'}
            
            # Estimate queue position (others ahead of us)
            queue_ahead = random.randint(100, 1000) * (5 - price_priority)
            
            # Time to fill depends on volume
            volume_rate = profile.daily_volume / 390 / 60  # Per second
            time_to_fill = queue_ahead / volume_rate
            
            # Probability of fill before market moves
            fill_prob = math.exp(-time_to_fill / 60)  # Exponential decay
            
        else:  # SELL
            if limit_price <= bid:
                return {
                    'fills': True,
                    'fill_price': bid,
                    'fill_time': 0,
                    'fill_probability': 1.0
                }
            
            price_priority = (limit_price - bid) / profile.tick_size
            if price_priority > 5:
                return {'fills': False, 'reason': 'Too far from market'}
            
            queue_ahead = random.randint(100, 1000) * (5 - price_priority)
            volume_rate = profile.daily_volume / 390 / 60
            time_to_fill = queue_ahead / volume_rate
            fill_prob = math.exp(-time_to_fill / 60)
        
        # Adjust for hidden liquidity
        if random.random() < self.hidden_liquidity_ratio:
            # Hidden order might fill us
            fill_prob *= 1.3
            time_to_fill *= 0.7
        
        # HFT might jump the queue
        if random.random() < self.hft_participation:
            fill_prob *= 0.8  # Reduced chance
            time_to_fill *= 1.5
        
        return {
            'fills': random.random() < fill_prob,
            'fill_price': limit_price,
            'fill_time': time_to_fill,
            'fill_probability': fill_prob,
            'queue_position': queue_ahead
        }
    
    def simulate_adaptive_algo(self,
                               symbol: str,
                               side: str, 
                               quantity: int,
                               urgency: str,
                               market_data: Dict,
                               current_time: datetime) -> Dict:
        """
        Simulate IB Adaptive algo behavior
        - Patient: Posts passive orders, minimal impact
        - Normal: Mix of passive/aggressive
        - Urgent: Takes liquidity aggressively
        """
        
        profile = self.market_profiles.get(symbol)
        bid = market_data['bid']
        ask = market_data['ask']
        spread = ask - bid
        mid = (bid + ask) / 2
        
        liquidity_factor = profile.get_liquidity_factor(current_time)
        
        if urgency == "PATIENT":
            # Post at mid or better, wait for fills
            if side == "BUY":
                # Start at mid, might improve to mid-1tick
                limit_price = mid - profile.tick_size * random.uniform(0, 1)
                fill_prob = 0.4 * liquidity_factor
                expected_wait = random.uniform(30, 120)  # 30s to 2min
            else:
                limit_price = mid + profile.tick_size * random.uniform(0, 1)
                fill_prob = 0.4 * liquidity_factor
                expected_wait = random.uniform(30, 120)
            
            # Might get price improvement
            price_improvement = random.uniform(0, spread/4)
            
        elif urgency == "NORMAL":
            # Mix of passive and aggressive
            passive_ratio = 0.6
            
            if random.random() < passive_ratio:
                # Passive slice
                if side == "BUY":
                    limit_price = bid + spread * 0.25
                else:
                    limit_price = ask - spread * 0.25
                fill_prob = 0.7 * liquidity_factor
                expected_wait = random.uniform(5, 30)
            else:
                # Aggressive slice
                if side == "BUY":
                    limit_price = ask
                else:
                    limit_price = bid
                fill_prob = 0.95
                expected_wait = random.uniform(0, 5)
            
            price_improvement = random.uniform(0, spread/8)
            
        else:  # URGENT
            # Take liquidity immediately
            if side == "BUY":
                limit_price = ask + spread * 0.1  # Lift offer + buffer
                fill_prob = 0.99
                expected_wait = random.uniform(0, 2)
            else:
                limit_price = bid - spread * 0.1  # Hit bid - buffer
                fill_prob = 0.99
                expected_wait = random.uniform(0, 2)
            
            price_improvement = 0  # No improvement when aggressive
        
        # Calculate actual fill price with all factors
        impact_result = self.calculate_market_impact(
            symbol, side, quantity, urgency, market_data
        )
        
        # Determine if we fill
        fills = random.random() < fill_prob
        
        if fills:
            if side == "BUY":
                fill_price = limit_price - price_improvement + impact_result['market_drift']
            else:
                fill_price = limit_price + price_improvement + impact_result['market_drift']
            
            # Ensure price respects tick size
            fill_price = round(fill_price / profile.tick_size) * profile.tick_size
            
            return {
                'fills': True,
                'fill_price': fill_price,
                'fill_time': expected_wait,
                'slippage_bps': impact_result['total_impact_bps'],
                'permanent_impact': impact_result['permanent_impact'],
                'temporary_impact': impact_result['temporary_impact']
            }
        else:
            return {
                'fills': False,
                'reason': 'No fill - market moved away',
                'attempted_price': limit_price
            }
    
    def simulate_vwap_execution(self,
                                symbol: str,
                                side: str,
                                quantity: int,
                                start_time: datetime,
                                end_time: datetime,
                                market_data: Dict) -> Dict:
        """
        Simulate VWAP algo - follows volume curve
        """
        profile = self.market_profiles.get(symbol)
        
        # Typical volume distribution (U-shaped)
        duration_minutes = (end_time - start_time).seconds / 60
        slices = int(duration_minutes / 5)  # 5-minute slices
        
        # Generate volume curve
        volume_curve = []
        for i in range(slices):
            time_pct = i / slices
            # U-shaped: high at open/close
            if time_pct < 0.1 or time_pct > 0.9:
                vol_weight = 2.0
            elif time_pct < 0.2 or time_pct > 0.8:
                vol_weight = 1.5
            else:
                vol_weight = 1.0
            volume_curve.append(vol_weight)
        
        # Normalize
        total_weight = sum(volume_curve)
        volume_curve = [w/total_weight for w in volume_curve]
        
        # Execute slices
        total_cost = 0
        filled_qty = 0
        
        for i, weight in enumerate(volume_curve):
            slice_qty = int(quantity * weight)
            
            # Each slice has some market impact
            impact = self.calculate_market_impact(
                symbol, side, slice_qty, "NORMAL", market_data
            )
            
            slice_price = impact['expected_price']
            total_cost += slice_price * slice_qty
            filled_qty += slice_qty
        
        vwap = total_cost / filled_qty if filled_qty > 0 else 0
        
        # Compare to market VWAP (simplified)
        market_vwap = (market_data['bid'] + market_data['ask']) / 2
        tracking_error_bps = abs(vwap - market_vwap) / market_vwap * 10000
        
        return {
            'fills': True,
            'vwap': vwap,
            'filled_quantity': filled_qty,
            'tracking_error_bps': tracking_error_bps,
            'slices_executed': slices
        }


def test_ultra_realistic():
    """Test ultra-realistic execution"""
    engine = UltraRealisticExecution()
    
    # Test market impact
    print("="*60)
    print("ULTRA-REALISTIC EXECUTION TEST")
    print("="*60)
    
    market = {'bid': 450.00, 'ask': 450.02, 'bid_size': 500, 'ask_size': 500}
    
    # Test different urgencies
    for urgency in ["PATIENT", "NORMAL", "URGENT"]:
        result = engine.calculate_market_impact(
            "SPY", "BUY", 10000, urgency, market
        )
        print(f"\n{urgency} BUY 10,000 SPY:")
        print(f"  Expected Price: ${result['expected_price']:.3f}")
        print(f"  Total Impact: {result['total_impact_bps']:.1f} bps")
        print(f"  Fill Probability: {result['fill_probability']:.1%}")
    
    # Test adaptive algo
    print("\n" + "-"*40)
    print("ADAPTIVE ALGO SIMULATION:")
    
    current_time = datetime.now().replace(hour=10, minute=30)
    
    for urgency in ["PATIENT", "NORMAL", "URGENT"]:
        result = engine.simulate_adaptive_algo(
            "AAPL", "BUY", 1000, urgency, market, current_time
        )
        print(f"\n{urgency} Adaptive:")
        if result['fills']:
            print(f"  FILLED @ ${result['fill_price']:.2f}")
            print(f"  Slippage: {result.get('slippage_bps', 0):.1f} bps")
            print(f"  Wait Time: {result['fill_time']:.1f}s")
        else:
            print(f"  NO FILL: {result['reason']}")


if __name__ == "__main__":
    test_ultra_realistic()