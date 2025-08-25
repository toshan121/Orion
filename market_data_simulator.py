#!/usr/bin/env python3
"""
MARKET DATA SIMULATOR
Generates realistic market scenarios for algorithm testing.
Creates time series of bid/ask/volume data that reflects real market conditions
for comprehensive algorithm validation.

Supports various market conditions:
- Different spread widths
- Volatility patterns  
- Liquidity levels
- Trending and range-bound markets
- Session-specific behaviors
"""

import sys
import os
sys.path.append('/Users/toshan/PycharmProjects/Orion')

import time
import uuid
import numpy as np
from datetime import datetime, timedelta
from typing import Dict, List, Tuple, Optional
from dataclasses import dataclass
from enum import Enum
import random
import math


class MarketRegime(Enum):
    """Different market behavior regimes"""
    TRENDING_BULL = "TRENDING_BULL"
    TRENDING_BEAR = "TRENDING_BEAR"
    RANGE_BOUND = "RANGE_BOUND"
    HIGH_VOLATILITY = "HIGH_VOLATILITY"
    LOW_VOLATILITY = "LOW_VOLATILITY"
    OPENING_VOLATILITY = "OPENING_VOLATILITY"
    CLOSING_ACTIVITY = "CLOSING_ACTIVITY"
    LUNCH_LULL = "LUNCH_LULL"


@dataclass
class MarketDataPoint:
    """Single point of market data"""
    timestamp: datetime
    bid: float
    ask: float
    last: float
    bid_size: int
    ask_size: int
    volume: int
    regime: MarketRegime
    liquidity_score: int  # 0-100
    volatility_measure: float
    spread_bps: float  # Spread in basis points
    
    @property
    def spread(self) -> float:
        return self.ask - self.bid
    
    @property
    def midpoint(self) -> float:
        return (self.bid + self.ask) / 2


class MarketDataSimulator:
    """
    Generates realistic market data scenarios for algorithm testing.
    Creates scenarios that test algorithm behavior under various market conditions.
    """
    
    def __init__(self, random_seed: int = None):
        if random_seed:
            np.random.seed(random_seed)
            random.seed(random_seed)
        
        # Market microstructure parameters
        self.tick_size = 0.01
        self.min_spread = 0.01
        self.typical_lot_size = 100
        
        # Volatility parameters (annualized)
        self.low_volatility = 0.15      # 15% annual vol
        self.normal_volatility = 0.25   # 25% annual vol  
        self.high_volatility = 0.45     # 45% annual vol
        
        # Liquidity parameters
        self.high_liquidity_min_size = 500
        self.normal_liquidity_min_size = 100
        self.low_liquidity_min_size = 10
        
        print("📊 Market Data Simulator initialized")
        print(f"   Tick size: ${self.tick_size}")
        print(f"   Min spread: ${self.min_spread}")
    
    def generate_market_scenario(self, scenario, duration_minutes: int = 5) -> List[Dict]:
        """
        Generate a complete market data scenario for algorithm testing.
        Returns time series of market data that reflects the specified conditions.
        """
        
        # Handle both Dict and TestScenario dataclass
        if hasattr(scenario, 'scenario_id'):
            # It's a TestScenario dataclass
            scenario_id = scenario.scenario_id
            symbol = scenario.symbol
            market_condition = scenario.market_condition
            market_session = scenario.market_session
            initial_bid = float(scenario.initial_bid)
            initial_ask = float(scenario.initial_ask)
        else:
            # It's a dict
            scenario_id = scenario.get('scenario_id', 'Unknown')
            symbol = scenario.get('symbol', 'SPY')
            market_condition = scenario.get('market_condition', 'NORMAL_SPREAD')
            market_session = scenario.get('market_session', 'REGULAR')
            initial_bid = float(scenario.get('initial_bid', 100.00))
            initial_ask = float(scenario.get('initial_ask', 100.10))
        
        print(f"📊 Generating market scenario: {scenario_id}")
        print(f"   Duration: {duration_minutes} minutes")
        print(f"   Market Condition: {market_condition}")
        
        # Determine market regime from condition
        regime = self._map_condition_to_regime(market_condition, market_session)
        
        # Generate base price path
        price_path = self._generate_price_path(
            initial_price=(initial_bid + initial_ask) / 2,
            duration_minutes=duration_minutes,
            regime=regime
        )
        
        # Generate market microstructure data
        market_data_sequence = []
        
        for i, (timestamp, mid_price) in enumerate(price_path):
            # Generate spread based on market condition
            spread = self._generate_spread(market_condition, mid_price, i, len(price_path))
            
            # Generate bid/ask from midpoint and spread
            bid = self._round_to_tick(mid_price - spread / 2)
            ask = self._round_to_tick(mid_price + spread / 2)
            
            # Ensure minimum spread
            if ask - bid < self.min_spread:
                ask = bid + self.min_spread
            
            # Generate last price (recent trade)
            last = self._generate_last_price(bid, ask, regime)
            
            # Generate sizes based on liquidity condition
            bid_size, ask_size = self._generate_sizes(market_condition, regime)
            
            # Generate volume
            volume = self._generate_volume(regime, i, len(price_path))
            
            # Calculate metrics
            liquidity_score = self._calculate_liquidity_score(bid_size, ask_size, spread, mid_price)
            volatility_measure = self._calculate_volatility_measure(price_path, i)
            spread_bps = (ask - bid) / mid_price * 10000
            
            market_data_point = {
                'timestamp': timestamp,
                'bid': bid,
                'ask': ask,
                'last': last,
                'bid_size': bid_size,
                'ask_size': ask_size,
                'volume': volume,
                'regime': regime.value,
                'liquidity_score': int(liquidity_score),
                'volatility_measure': volatility_measure,
                'spread_bps': spread_bps
            }
            
            market_data_sequence.append(market_data_point)
        
        print(f"   ✅ Generated {len(market_data_sequence)} market data points")
        print(f"   Average spread: ${np.mean([d['ask'] - d['bid'] for d in market_data_sequence]):.3f}")
        print(f"   Average liquidity score: {np.mean([d['liquidity_score'] for d in market_data_sequence]):.0f}")
        
        return market_data_sequence
    
    def _map_condition_to_regime(self, market_condition: str, market_session: str) -> MarketRegime:
        """Map test market condition to internal market regime"""
        
        # Session-based mapping
        if market_session == 'PREMARKET':
            return MarketRegime.OPENING_VOLATILITY
        elif market_session == 'AFTERHOURS':
            return MarketRegime.LOW_VOLATILITY
        
        # Condition-based mapping
        condition_mapping = {
            'TIGHT_SPREAD': MarketRegime.HIGH_VOLATILITY,
            'WIDE_SPREAD': MarketRegime.LOW_VOLATILITY,
            'HIGH_VOLATILITY': MarketRegime.HIGH_VOLATILITY,
            'LOW_LIQUIDITY': MarketRegime.LOW_VOLATILITY,
            'TRENDING_UP': MarketRegime.TRENDING_BULL,
            'TRENDING_DOWN': MarketRegime.TRENDING_BEAR,
            'RANGE_BOUND': MarketRegime.RANGE_BOUND,
            'OPENING_VOLATILITY': MarketRegime.OPENING_VOLATILITY,
            'CLOSING_RUSH': MarketRegime.CLOSING_ACTIVITY,
            'NORMAL_SPREAD': MarketRegime.RANGE_BOUND
        }
        
        return condition_mapping.get(market_condition, MarketRegime.RANGE_BOUND)
    
    def _generate_price_path(self, initial_price: float, duration_minutes: int, 
                            regime: MarketRegime) -> List[Tuple[datetime, float]]:
        """Generate realistic price path based on market regime"""
        
        # Calculate time points (every 10 seconds for detailed data)
        num_points = duration_minutes * 6  # 6 points per minute
        time_points = []
        base_time = datetime.now()
        
        for i in range(num_points):
            timestamp = base_time + timedelta(seconds=i * 10)
            time_points.append(timestamp)
        
        # Generate price movements based on regime
        prices = [initial_price]
        current_price = initial_price
        
        # Set regime-specific parameters
        if regime == MarketRegime.TRENDING_BULL:
            drift = 0.0001  # Positive drift
            volatility = self.normal_volatility
            mean_reversion = 0.05
        elif regime == MarketRegime.TRENDING_BEAR:
            drift = -0.0001  # Negative drift
            volatility = self.normal_volatility
            mean_reversion = 0.05
        elif regime == MarketRegime.HIGH_VOLATILITY:
            drift = 0.0
            volatility = self.high_volatility
            mean_reversion = 0.1
        elif regime == MarketRegime.LOW_VOLATILITY:
            drift = 0.0
            volatility = self.low_volatility
            mean_reversion = 0.2
        elif regime == MarketRegime.OPENING_VOLATILITY:
            drift = 0.0
            volatility = self.high_volatility * 1.5  # Extra volatile at open
            mean_reversion = 0.05
        elif regime == MarketRegime.CLOSING_ACTIVITY:
            drift = 0.0
            volatility = self.normal_volatility * 1.2
            mean_reversion = 0.15
        else:  # RANGE_BOUND, LUNCH_LULL
            drift = 0.0
            volatility = self.low_volatility
            mean_reversion = 0.3
        
        # Generate price path using mean-reverting random walk
        dt = 10 / (252 * 24 * 60 * 60)  # 10 seconds as fraction of trading year
        
        for i in range(1, num_points):
            # Mean reversion component
            mean_revert = mean_reversion * (initial_price - current_price) * dt
            
            # Random shock
            random_shock = np.random.normal(0, volatility * math.sqrt(dt))
            
            # Drift component
            drift_component = drift * dt * current_price
            
            # Update price
            price_change = drift_component + mean_revert + random_shock * current_price
            current_price += price_change
            
            # Add occasional jumps for realism
            if np.random.random() < 0.02:  # 2% chance of jump
                jump_size = np.random.normal(0, 0.001) * current_price
                current_price += jump_size
            
            # Ensure reasonable bounds
            current_price = max(current_price, initial_price * 0.95)
            current_price = min(current_price, initial_price * 1.05)
            
            prices.append(current_price)
        
        return list(zip(time_points, prices))
    
    def _generate_spread(self, market_condition: str, mid_price: float, 
                        time_index: int, total_points: int) -> float:
        """Generate realistic spread based on market condition"""
        
        # Base spread as percentage of price
        if market_condition == 'TIGHT_SPREAD':
            base_spread_pct = 0.0001  # 1 basis point
        elif market_condition == 'WIDE_SPREAD':
            base_spread_pct = 0.0050  # 50 basis points
        elif market_condition == 'HIGH_VOLATILITY':
            base_spread_pct = 0.0020  # 20 basis points
        elif market_condition == 'LOW_LIQUIDITY':
            base_spread_pct = 0.0030  # 30 basis points
        else:  # NORMAL_SPREAD
            base_spread_pct = 0.0010  # 10 basis points
        
        base_spread = mid_price * base_spread_pct
        
        # Add time-of-day effects
        progress = time_index / total_points
        
        if market_condition == 'OPENING_VOLATILITY':
            # Wide spreads at start, narrow over time
            time_factor = 2.0 - progress
        elif market_condition == 'CLOSING_RUSH':
            # Spreads narrow towards close
            time_factor = 1.5 - 0.5 * progress
        else:
            # Gentle U-shape (wider at start/end)
            time_factor = 1.0 + 0.5 * abs(0.5 - progress)
        
        # Add random variation
        random_factor = np.random.lognormal(0, 0.2)
        
        spread = base_spread * time_factor * random_factor
        
        # Ensure minimum spread
        spread = max(spread, self.min_spread)
        
        # Round to tick size
        spread = self._round_to_tick(spread)
        
        return spread
    
    def _generate_sizes(self, market_condition: str, regime: MarketRegime) -> Tuple[int, int]:
        """Generate bid and ask sizes based on market condition"""
        
        # Determine base liquidity level
        if market_condition == 'LOW_LIQUIDITY':
            base_size = self.low_liquidity_min_size
            size_variance = 2.0
        elif market_condition == 'HIGH_VOLATILITY':
            base_size = self.normal_liquidity_min_size
            size_variance = 3.0  # More variable in volatile markets
        elif market_condition == 'WIDE_SPREAD':
            base_size = self.low_liquidity_min_size
            size_variance = 1.5
        else:  # Normal conditions
            base_size = self.normal_liquidity_min_size
            size_variance = 2.0
        
        # Generate sizes with lognormal distribution (realistic for order sizes)
        bid_size = int(np.random.lognormal(np.log(base_size), size_variance))
        ask_size = int(np.random.lognormal(np.log(base_size), size_variance))
        
        # Round to typical lot sizes
        bid_size = max(self.typical_lot_size, 
                      (bid_size // self.typical_lot_size) * self.typical_lot_size)
        ask_size = max(self.typical_lot_size,
                      (ask_size // self.typical_lot_size) * self.typical_lot_size)
        
        # Add regime-specific adjustments
        if regime == MarketRegime.OPENING_VOLATILITY:
            # Lower sizes at market open
            bid_size = int(bid_size * 0.6)
            ask_size = int(ask_size * 0.6)
        elif regime == MarketRegime.CLOSING_ACTIVITY:
            # Higher sizes near close
            bid_size = int(bid_size * 1.5)
            ask_size = int(ask_size * 1.5)
        
        return bid_size, ask_size
    
    def _generate_last_price(self, bid: float, ask: float, regime: MarketRegime) -> float:
        """Generate realistic last trade price"""
        
        # Most trades occur within the spread
        if regime == MarketRegime.TRENDING_BULL:
            # Bias towards ask in bull trend
            weights = [0.2, 0.3, 0.5]  # bid, mid, ask
        elif regime == MarketRegime.TRENDING_BEAR:
            # Bias towards bid in bear trend  
            weights = [0.5, 0.3, 0.2]
        else:
            # Balanced distribution
            weights = [0.3, 0.4, 0.3]
        
        price_levels = [bid, (bid + ask) / 2, ask]
        last_price = np.random.choice(price_levels, p=weights)
        
        # Add small random variation
        noise = np.random.normal(0, (ask - bid) * 0.1)
        last_price += noise
        
        # Ensure within bounds
        last_price = max(bid - 0.01, min(ask + 0.01, last_price))
        
        return self._round_to_tick(last_price)
    
    def _generate_volume(self, regime: MarketRegime, time_index: int, 
                        total_points: int) -> int:
        """Generate realistic volume based on regime and time"""
        
        # Base volume by regime
        base_volumes = {
            MarketRegime.HIGH_VOLATILITY: 10000,
            MarketRegime.OPENING_VOLATILITY: 15000,
            MarketRegime.CLOSING_ACTIVITY: 12000,
            MarketRegime.TRENDING_BULL: 8000,
            MarketRegime.TRENDING_BEAR: 8000,
            MarketRegime.LOW_VOLATILITY: 3000,
            MarketRegime.RANGE_BOUND: 5000,
            MarketRegime.LUNCH_LULL: 2000
        }
        
        base_volume = base_volumes.get(regime, 5000)
        
        # Add time-of-day pattern (U-shape)
        progress = time_index / total_points
        time_factor = 1.0 + 0.5 * (abs(progress - 0.5) * 2)
        
        # Add random variation
        random_factor = np.random.lognormal(0, 0.5)
        
        volume = int(base_volume * time_factor * random_factor)
        
        # Ensure minimum volume
        volume = max(100, volume)
        
        return volume
    
    def _calculate_liquidity_score(self, bid_size: int, ask_size: int, 
                                  spread: float, mid_price: float) -> float:
        """Calculate liquidity score (0-100) based on size and spread"""
        
        # Size component (40% of score)
        avg_size = (bid_size + ask_size) / 2
        size_score = min(100, (avg_size / 1000) * 40)  # 1000 shares = 40 points
        
        # Spread component (60% of score)
        spread_bps = spread / mid_price * 10000
        if spread_bps <= 5:
            spread_score = 60
        elif spread_bps <= 20:
            spread_score = 60 - (spread_bps - 5) * 2
        else:
            spread_score = max(0, 30 - (spread_bps - 20))
        
        total_score = size_score + spread_score
        return min(100, total_score)
    
    def _calculate_volatility_measure(self, price_path: List[Tuple[datetime, float]], 
                                     current_index: int) -> float:
        """Calculate recent volatility measure"""
        
        if current_index < 5:
            return 0.0
        
        # Get last 5 prices
        recent_prices = [price for _, price in price_path[max(0, current_index-5):current_index+1]]
        
        if len(recent_prices) < 2:
            return 0.0
        
        # Calculate price changes
        price_changes = []
        for i in range(1, len(recent_prices)):
            change = (recent_prices[i] - recent_prices[i-1]) / recent_prices[i-1]
            price_changes.append(change)
        
        if not price_changes:
            return 0.0
        
        # Return standard deviation of returns (annualized)
        vol = np.std(price_changes) * math.sqrt(252 * 24 * 360)  # Convert to annual vol
        return vol
    
    def _round_to_tick(self, price: float) -> float:
        """Round price to nearest tick size"""
        return round(price / self.tick_size) * self.tick_size
    
    def generate_stress_test_scenarios(self) -> List[Dict]:
        """
        Generate extreme market scenarios for stress testing algorithms.
        These scenarios test algorithm behavior at the edges of normal market conditions.
        """
        
        stress_scenarios = []
        
        # 1. Flash crash scenario
        stress_scenarios.append({
            'name': 'Flash Crash',
            'description': 'Rapid price decline with widening spreads',
            'regime': MarketRegime.HIGH_VOLATILITY,
            'initial_price': 100.00,
            'price_change': -0.05,  # 5% drop
            'spread_multiplier': 10,
            'liquidity_factor': 0.1,
            'duration_minutes': 2
        })
        
        # 2. Gap up scenario
        stress_scenarios.append({
            'name': 'Gap Up Opening',
            'description': 'Large overnight gap with initial wide spreads',
            'regime': MarketRegime.OPENING_VOLATILITY,
            'initial_price': 105.00,  # 5% gap up
            'price_change': 0.02,
            'spread_multiplier': 5,
            'liquidity_factor': 0.3,
            'duration_minutes': 3
        })
        
        # 3. Illiquid market scenario
        stress_scenarios.append({
            'name': 'Illiquid Market',
            'description': 'Very low liquidity with wide spreads',
            'regime': MarketRegime.LOW_VOLATILITY,
            'initial_price': 100.00,
            'price_change': 0.0,
            'spread_multiplier': 20,
            'liquidity_factor': 0.05,
            'duration_minutes': 5
        })
        
        # 4. End of day rush scenario
        stress_scenarios.append({
            'name': 'EOD Rush',
            'description': 'High volume and volatility near market close',
            'regime': MarketRegime.CLOSING_ACTIVITY,
            'initial_price': 100.00,
            'price_change': 0.01,
            'spread_multiplier': 2,
            'liquidity_factor': 2.0,
            'duration_minutes': 4
        })
        
        return stress_scenarios
    
    def export_scenario_data(self, scenario_data: List[Dict], filename: str = None) -> str:
        """Export generated scenario data for analysis"""
        
        if not filename:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"/Users/toshan/PycharmProjects/Orion/market_scenario_{timestamp}.csv"
        
        import csv
        
        if not scenario_data:
            print("No scenario data to export")
            return filename
        
        # Write CSV file
        with open(filename, 'w', newline='') as csvfile:
            fieldnames = scenario_data[0].keys()
            writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
            
            writer.writeheader()
            for row in scenario_data:
                # Convert datetime to string
                row_copy = row.copy()
                if 'timestamp' in row_copy:
                    row_copy['timestamp'] = row_copy['timestamp'].isoformat()
                writer.writerow(row_copy)
        
        print(f"✅ Market scenario data exported to: {filename}")
        return filename


# Example usage and testing
def test_market_simulator():
    """Test the market data simulator with various scenarios"""
    
    print("="*80)
    print("🧪 TESTING MARKET DATA SIMULATOR")
    print("="*80)
    
    simulator = MarketDataSimulator(random_seed=42)
    
    # Test scenarios
    test_scenarios = [
        {
            'scenario_id': 'TEST_001',
            'name': 'Normal Market',
            'symbol': 'SPY',
            'market_condition': 'NORMAL_SPREAD',
            'market_session': 'REGULAR',
            'initial_bid': 100.00,
            'initial_ask': 100.10
        },
        {
            'scenario_id': 'TEST_002', 
            'name': 'Wide Spread Afterhours',
            'symbol': 'AAPL',
            'market_condition': 'WIDE_SPREAD',
            'market_session': 'AFTERHOURS',
            'initial_bid': 150.00,
            'initial_ask': 150.50
        },
        {
            'scenario_id': 'TEST_003',
            'name': 'High Volatility',
            'symbol': 'TSLA',
            'market_condition': 'HIGH_VOLATILITY',
            'market_session': 'REGULAR',
            'initial_bid': 200.00,
            'initial_ask': 200.20
        }
    ]
    
    # Generate scenarios
    for scenario in test_scenarios:
        print(f"\n📊 Testing scenario: {scenario['name']}")
        
        market_data = simulator.generate_market_scenario(scenario, duration_minutes=3)
        
        if market_data:
            print(f"   ✅ Generated {len(market_data)} data points")
            
            # Show sample data
            first_point = market_data[0]
            last_point = market_data[-1]
            
            print(f"   First: Bid ${first_point['bid']:.2f} Ask ${first_point['ask']:.2f}")
            print(f"   Last:  Bid ${last_point['bid']:.2f} Ask ${last_point['ask']:.2f}")
            print(f"   Avg Spread: ${np.mean([d['ask'] - d['bid'] for d in market_data]):.3f}")
            print(f"   Avg Liquidity: {np.mean([d['liquidity_score'] for d in market_data]):.0f}")
        else:
            print(f"   ❌ Failed to generate market data")
    
    print(f"\n✅ Market simulator testing complete")


if __name__ == "__main__":
    test_market_simulator()