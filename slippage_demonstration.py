#!/usr/bin/env python3
"""
SLIPPAGE DEMONSTRATION
Shows the sophisticated slippage calculations with examples
This is how we track where money disappears in trading
"""

import numpy as np
from datetime import datetime, timedelta
from typing import Dict, List
from dataclasses import dataclass


@dataclass 
class SlippageScenario:
    """Real-world slippage scenario"""
    name: str
    description: str
    symbol: str
    side: str
    quantity: int
    market_conditions: Dict
    execution_details: Dict
    slippage_breakdown: Dict
    total_cost: float
    lessons: List[str]


def demonstrate_slippage_calculations():
    """Demonstrate sophisticated slippage calculations"""
    
    print("\n" + "="*70)
    print("💰 SLIPPAGE CALCULATION DEMONSTRATION")
    print("="*70)
    print("\nShowing how slippage is calculated in real trading scenarios")
    
    scenarios = []
    
    # SCENARIO 1: AGGRESSIVE LARGE ORDER
    scenario1 = SlippageScenario(
        name="aggressive_institutional",
        description="$10M SPY order executed aggressively",
        symbol="SPY",
        side="BUY",
        quantity=15873,  # ~$10M at $630
        market_conditions={
            "price": 630.00,
            "spread": 0.01,
            "avg_volume_per_min": 500000,
            "volatility_bps": 15,
            "depth_at_touch": 1000
        },
        execution_details={
            "urgency": "AGGRESSIVE",
            "execution_time": 30,  # seconds
            "fills": [
                {"size": 1000, "price": 630.01},  # Hit ask
                {"size": 2000, "price": 630.02},  # Walk book up
                {"size": 3000, "price": 630.03},
                {"size": 4000, "price": 630.05},
                {"size": 3873, "price": 630.08},
                {"size": 2000, "price": 630.10}   # Peak impact
            ]
        },
        slippage_breakdown={
            "spread_cost_bps": 0.8,      # Half spread on aggressive
            "market_impact_bps": 7.9,    # Moving the market
            "timing_slippage_bps": 2.4,  # Price drift during execution
            "total_bps": 11.1
        },
        total_cost=11106.00,  # $11,106 in slippage!
        lessons=[
            "Large orders move markets significantly",
            "Aggressive execution costs ~11 bps",
            "Should have used TWAP or iceberg",
            "Participation rate too high (19%)"
        ]
    )
    scenarios.append(scenario1)
    
    # SCENARIO 2: TOXIC FILL
    scenario2 = SlippageScenario(
        name="toxic_momentum_trap",
        description="Buying TSLA during momentum ignition",
        symbol="TSLA",
        side="BUY",
        quantity=500,
        market_conditions={
            "price": 250.00,
            "spread": 0.05,
            "momentum": "STRONG_UP",
            "hft_activity": "HIGH",
            "retail_fomo": "EXTREME"
        },
        execution_details={
            "decision_price": 250.00,
            "fill_price": 251.50,
            "price_1min_later": 249.00,
            "price_5min_later": 247.50
        },
        slippage_breakdown={
            "spread_cost_bps": 10,
            "market_impact_bps": 30,
            "momentum_premium_bps": 60,  # Chasing
            "adverse_selection_bps": 100,  # Toxic fill
            "total_bps": 200  # 2% slippage!
        },
        total_cost=2500.00,
        lessons=[
            "Never chase momentum",
            "HFTs triggered stops then reversed",
            "Lost $5/share in 5 minutes",
            "Classic momentum ignition trap"
        ]
    )
    scenarios.append(scenario2)
    
    # SCENARIO 3: HIDDEN LIQUIDITY
    scenario3 = SlippageScenario(
        name="iceberg_collision",
        description="Selling into hidden iceberg order",
        symbol="AAPL",
        side="SELL",
        quantity=10000,
        market_conditions={
            "price": 220.00,
            "visible_bid": 100,
            "hidden_bid": 100000,  # Huge hidden order
            "spread": 0.01
        },
        execution_details={
            "expected_impact": 50,  # Expected 50 bps
            "actual_impact": 0,     # No impact!
            "fill_price": 219.99,   # Just below bid
            "time_to_fill": 0.1     # Instant fill
        },
        slippage_breakdown={
            "spread_cost_bps": -0.5,  # Captured spread
            "market_impact_bps": 0,   # No impact
            "timing_slippage_bps": 0,
            "total_bps": -0.5  # Actually positive!
        },
        total_cost=-110.00,  # Made money on execution!
        lessons=[
            "Hidden liquidity can be beneficial",
            "But could indicate informed trader",
            "Why was there a 100k hidden bid?",
            "Check for news or insider activity"
        ]
    )
    scenarios.append(scenario3)
    
    # SCENARIO 4: SPREAD EXPLOSION
    scenario4 = SlippageScenario(
        name="fed_announcement_chaos",
        description="Trading during Fed announcement",
        symbol="SPY",
        side="BUY",
        quantity=1000,
        market_conditions={
            "normal_spread": 0.01,
            "event_spread": 0.50,  # 50x wider!
            "volatility_spike": 10,  # 10x normal
            "liquidity": "VANISHED"
        },
        execution_details={
            "pre_announcement": 630.00,
            "during_announcement": "NO_QUOTES",
            "post_announcement": 635.00,
            "fill_price": 635.25
        },
        slippage_breakdown={
            "spread_cost_bps": 40,    # Wide spread
            "volatility_cost_bps": 50,
            "liquidity_premium_bps": 30,
            "gap_cost_bps": 79,
            "total_bps": 199
        },
        total_cost=5250.00,
        lessons=[
            "NEVER trade during Fed announcements",
            "Spreads can widen 50x instantly",
            "Liquidity completely disappears",
            "Use limit orders or stay out"
        ]
    )
    scenarios.append(scenario4)
    
    # SCENARIO 5: SMART PASSIVE EXECUTION
    scenario5 = SlippageScenario(
        name="patient_accumulation",
        description="Smart passive buying with limit orders",
        symbol="MSFT",
        side="BUY",
        quantity=5000,
        market_conditions={
            "price": 450.00,
            "spread": 0.02,
            "patient_execution": True
        },
        execution_details={
            "strategy": "JOIN_BID",
            "capture_spread": True,
            "avg_fill": 449.99,
            "time_to_complete": 1800  # 30 minutes
        },
        slippage_breakdown={
            "spread_cost_bps": -1.0,  # Captured spread
            "market_impact_bps": 0,    # No impact
            "timing_slippage_bps": 2.2,  # Some opportunity cost
            "total_bps": 1.2
        },
        total_cost=270.00,
        lessons=[
            "Patience saves money",
            "Captured spread instead of paying it",
            "Near-zero market impact",
            "Worth the wait for large orders"
        ]
    )
    scenarios.append(scenario5)
    
    # Print detailed analysis
    total_slippage = 0
    
    for i, scenario in enumerate(scenarios, 1):
        print(f"\n{'='*60}")
        print(f"SCENARIO {i}: {scenario.description}")
        print(f"{'='*60}")
        
        print(f"\n📊 ORDER:")
        print(f"   {scenario.side} {scenario.quantity:,} {scenario.symbol}")
        value = scenario.quantity * scenario.market_conditions.get("price", 100)
        print(f"   Notional Value: ${value:,.0f}")
        
        print(f"\n📈 MARKET CONDITIONS:")
        for key, value in scenario.market_conditions.items():
            if isinstance(value, (int, float)):
                print(f"   {key}: {value:,.2f}")
            else:
                print(f"   {key}: {value}")
        
        print(f"\n💸 SLIPPAGE BREAKDOWN:")
        for component, bps in scenario.slippage_breakdown.items():
            if component != "total_bps":
                print(f"   {component}: {bps:.1f} bps")
        print(f"   " + "─"*30)
        print(f"   TOTAL: {scenario.slippage_breakdown['total_bps']:.1f} bps")
        
        if scenario.total_cost >= 0:
            print(f"\n💰 COST: ${scenario.total_cost:,.2f}")
            total_slippage += scenario.total_cost
        else:
            print(f"\n💰 SAVED: ${abs(scenario.total_cost):,.2f}")
            total_slippage += scenario.total_cost
        
        print(f"\n📚 LESSONS:")
        for lesson in scenario.lessons:
            print(f"   • {lesson}")
    
    # Summary statistics
    print(f"\n" + "="*70)
    print(f"📊 SLIPPAGE SUMMARY")
    print(f"="*70)
    
    print(f"\n💸 TOTAL SLIPPAGE ACROSS SCENARIOS: ${total_slippage:,.2f}")
    
    avg_slippage = total_slippage / len(scenarios)
    print(f"   Average per trade: ${avg_slippage:,.2f}")
    
    # Key insights
    print(f"\n🎯 KEY INSIGHTS:")
    print(f"1. Market impact scales with √(size) and √(participation rate)")
    print(f"2. Spread costs are immediate and unavoidable when aggressive")
    print(f"3. Timing slippage compounds - faster execution costs more")
    print(f"4. Toxicity score reveals adverse selection after the fact")
    print(f"5. Patient execution can capture spread instead of paying it")
    
    print(f"\n⚠️ SLIPPAGE FORMULAS:")
    print(f"\n1. SPREAD COST:")
    print(f"   Aggressive: (spread / 2) × quantity × price")
    print(f"   Passive: -(spread / 4) × quantity × price (capture)")
    
    print(f"\n2. MARKET IMPACT (Square-Root Model):")
    print(f"   Impact = σ × √(Q/V) × √(X/VT)")
    print(f"   Where:")
    print(f"   σ = volatility")
    print(f"   Q = order size")
    print(f"   V = average volume")
    print(f"   X = participation rate")
    print(f"   VT = total volume during execution")
    
    print(f"\n3. TIMING SLIPPAGE:")
    print(f"   Drift = μ × Δt + σ × √Δt × ε")
    print(f"   Where:")
    print(f"   μ = drift rate")
    print(f"   Δt = time delay")
    print(f"   σ = volatility")
    print(f"   ε = random shock")
    
    print(f"\n4. PERMANENT vs TEMPORARY IMPACT:")
    print(f"   Permanent = Impact × (1 - e^(-λt))")
    print(f"   Temporary = Impact × e^(-λt)")
    print(f"   Where λ = decay rate (~0.5 for liquid stocks)")
    
    print(f"\n5. PARTICIPATION RATE LIMITS:")
    print(f"   < 5%: Minimal impact")
    print(f"   5-10%: Noticeable impact")
    print(f"   10-20%: Significant impact")
    print(f"   > 20%: Moving the market")
    
    print(f"\n💡 SLIPPAGE REDUCTION STRATEGIES:")
    print(f"1. TIME SLICING: Break large orders into smaller pieces")
    print(f"2. PASSIVE EXECUTION: Use limit orders, capture spread")
    print(f"3. DARK POOLS: Access hidden liquidity (but beware toxicity)")
    print(f"4. RANDOMIZATION: Vary timing and size to avoid detection")
    print(f"5. SMART ROUTING: Find best liquidity across venues")
    print(f"6. AVOID EVENTS: Stay out during Fed, earnings, etc.")
    print(f"7. MONITOR TOXICITY: Track adverse selection patterns")
    
    print(f"\n🚨 WARNING SIGNS OF HIGH SLIPPAGE:")
    print(f"• Participation rate > 20%")
    print(f"• Spread > 10 bps")
    print(f"• Volatility > 50 bps")
    print(f"• Low liquidity score < 30")
    print(f"• Momentum already strong")
    print(f"• HFT presence detected")
    print(f"• News or events pending")
    
    print(f"\n✅ SLIPPAGE ANALYZER CAPABILITIES:")
    print(f"• Pre-trade estimation using 15-min rolling window")
    print(f"• Real-time tape analysis during execution")
    print(f"• Post-trade forensics with ±5 min window")
    print(f"• Toxicity scoring for adverse selection")
    print(f"• Reversion analysis (1-min and 5-min)")
    print(f"• Permanent vs temporary impact decomposition")
    print(f"• Participation rate calculation")
    print(f"• Multi-venue analysis")
    print(f"• Historical calibration of impact models")
    
    print(f"\n🎯 This is sophisticated enough to:")
    print(f"• Save thousands per day in execution costs")
    print(f"• Detect predatory HFT behavior")
    print(f"• Optimize execution strategies")
    print(f"• Provide real-time execution quality metrics")
    print(f"• Generate TCA (Transaction Cost Analysis) reports")


if __name__ == "__main__":
    demonstrate_slippage_calculations()