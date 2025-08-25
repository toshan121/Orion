#!/usr/bin/env python3
"""
EXTREME EDGE CASES
Ultra-comprehensive scenarios that could lose real money
These are the scenarios that blow up trading systems
"""

import sys
from typing import Dict, List
from dataclasses import dataclass

sys.path.append('/Users/toshan/PycharmProjects/Orion')


@dataclass
class ExtremeScenario:
    """Extreme edge case scenario"""
    name: str
    description: str
    what_could_go_wrong: List[str]
    money_at_risk: str
    detection_method: str
    mitigation: str
    test_setup: Dict


class ExtremeEdgeCaseTester:
    """Test the scenarios that destroy trading firms"""
    
    def define_extreme_scenarios(self) -> List[ExtremeScenario]:
        """Define scenarios that have blown up real trading systems"""
        
        scenarios = []
        
        # 1. DARK POOL GAMING
        scenarios.append(ExtremeScenario(
            name="dark_pool_fade",
            description="Dark pool liquidity disappears when you need it most",
            what_could_go_wrong=[
                "Indication of Interest (IOI) was fake",
                "Dark pool routes to lit market at worse price",
                "Information leakage to predatory algos",
                "Minimum quantity not met, order rejected"
            ],
            money_at_risk="$10,000 per trade from slippage",
            detection_method="Track dark pool fill rates vs IOI",
            mitigation="Never rely solely on dark liquidity",
            test_setup={
                "dark_pool_ioi": 100000,
                "actual_liquidity": 0,
                "fallback": "lit_market",
                "expected_slippage": 0.10
            }
        ))
        
        # 2. QUOTE STUFFING ATTACK
        scenarios.append(ExtremeScenario(
            name="quote_stuffing_dos",
            description="HFT floods market with 100,000 quotes/sec to slow competitors",
            what_could_go_wrong=[
                "Your system processes all quotes, CPU maxed",
                "Real quotes missed in the noise",
                "Latency increases 100x",
                "Orders execute at stale prices"
            ],
            money_at_risk="$100,000 from executing on stale quotes",
            detection_method="Quote-to-trade ratio > 1000:1",
            mitigation="Quote throttling and filtering",
            test_setup={
                "quotes_per_second": 100000,
                "real_quotes": 10,
                "noise_ratio": 0.9999,
                "system_latency_impact": 100
            }
        ))
        
        # 3. ICEBERG COLLISION
        scenarios.append(ExtremeScenario(
            name="iceberg_momentum_trap",
            description="Hidden seller with 1M shares shows only 100",
            what_could_go_wrong=[
                "Buy 50,000 thinking supply is limited",
                "Hidden orders refresh continuously",
                "Price doesn't move despite buying",
                "Caught holding bag when iceberg completes"
            ],
            money_at_risk="$500,000 position underwater",
            detection_method="Price doesn't move despite volume",
            mitigation="Probe for hidden liquidity before committing",
            test_setup={
                "visible_size": 100,
                "hidden_size": 1000000,
                "your_order": 50000,
                "price_impact": 0  # No impact despite size
            }
        ))
        
        # 4. SPOOFING TRAP
        scenarios.append(ExtremeScenario(
            name="spoofing_induced_execution",
            description="Fake orders create illusion of support/resistance",
            what_could_go_wrong=[
                "Large bid appears, you sell into it",
                "Bid cancels microseconds before your order",
                "You sell into vacuum, price drops",
                "Spoofer buys from you 5% lower"
            ],
            money_at_risk="$50,000 from induced bad execution",
            detection_method="Orders cancel > 95% within 1 second",
            mitigation="Ignore orders that haven't aged",
            test_setup={
                "spoof_size": 100000,
                "spoof_duration_ms": 500,
                "your_reaction_time": 100,
                "resulting_slippage": 0.05
            }
        ))
        
        # 5. MOMENTUM IGNITION
        scenarios.append(ExtremeScenario(
            name="momentum_ignition_whipsaw",
            description="HFT triggers stops to create momentum then reverses",
            what_could_go_wrong=[
                "Aggressive orders trigger stop losses",
                "Momentum algos pile in",
                "Initiator reverses position",
                "Price snaps back, everyone loses"
            ],
            money_at_risk="$200,000 from false breakout",
            detection_method="Unusual aggression followed by reversal",
            mitigation="Don't chase momentum without confirmation",
            test_setup={
                "ignition_size": 5000,
                "triggered_stops": 50000,
                "momentum_follow": 100000,
                "reversal_speed": "immediate"
            }
        ))
        
        # 6. WASH TRADE CONTAMINATION
        scenarios.append(ExtremeScenario(
            name="wash_trade_false_volume",
            description="Fake volume from wash trading distorts signals",
            what_could_go_wrong=[
                "Volume signals show high activity",
                "VWAP calculations corrupted",
                "Liquidity appears deep but isn't",
                "Execution algos fail"
            ],
            money_at_risk="$75,000 from bad VWAP execution",
            detection_method="Repetitive trade patterns, same size/price",
            mitigation="Filter suspicious volume patterns",
            test_setup={
                "real_volume": 10000,
                "wash_volume": 90000,
                "vwap_distortion": 0.02,
                "liquidity_illusion": True
            }
        ))
        
        # 7. ETF CREATION/REDEMPTION SHOCK
        scenarios.append(ExtremeScenario(
            name="etf_creation_unit_arb",
            description="Large ETF creation causes underlying stock squeeze",
            what_could_go_wrong=[
                "ETF trades at premium",
                "Creation requires buying underlying",
                "Your short gets squeezed",
                "Forced buy-in at loss"
            ],
            money_at_risk="$1,000,000 short squeeze loss",
            detection_method="ETF premium + creation activity",
            mitigation="Monitor ETF flows and premiums",
            test_setup={
                "etf_premium": 0.02,
                "creation_size": 1000000,
                "your_short": 50000,
                "squeeze_magnitude": 0.10
            }
        ))
        
        # 8. INDEX REBALANCING FRONT-RUN
        scenarios.append(ExtremeScenario(
            name="index_rebalance_sandwich",
            description="Getting sandwiched during Russell rebalance",
            what_could_go_wrong=[
                "Everyone knows rebalance is coming",
                "Front-runners accumulate",
                "You buy at inflated prices",
                "Price collapses after rebalance"
            ],
            money_at_risk="$300,000 from rebalance premium",
            detection_method="Unusual accumulation before index date",
            mitigation="Trade early or after rebalance",
            test_setup={
                "days_before_rebalance": 5,
                "front_run_accumulation": 10000000,
                "rebalance_premium": 0.05,
                "post_rebalance_drop": 0.06
            }
        ))
        
        # 9. CORPORATE ACTION CHAOS
        scenarios.append(ExtremeScenario(
            name="special_dividend_arbitrage",
            description="Special dividend causes options havoc",
            what_could_go_wrong=[
                "Stock drops by dividend amount",
                "Options might not adjust",
                "Borrow costs spike for shorts",
                "Tax implications unclear"
            ],
            money_at_risk="$150,000 from mishandled dividend",
            detection_method="Corporate action announcements",
            mitigation="Clear all positions before ex-date",
            test_setup={
                "special_dividend": 10.00,
                "stock_price": 100.00,
                "your_position": 10000,
                "adjustment_error": True
            }
        ))
        
        # 10. CROSS-MARKET ARBITRAGE TRAP
        scenarios.append(ExtremeScenario(
            name="cross_market_latency_arb",
            description="Same stock different prices on different exchanges",
            what_could_go_wrong=[
                "See SPY at 630.00 on NYSE, 630.05 on NASDAQ",
                "Try to arb, but latency kills you",
                "HFTs already captured it",
                "You're left with one-sided position"
            ],
            money_at_risk="$25,000 from failed arbitrage",
            detection_method="Price discrepancies across venues",
            mitigation="Don't compete on latency with HFTs",
            test_setup={
                "price_discrepancy": 0.05,
                "your_latency_ms": 10,
                "hft_latency_ms": 0.1,
                "arb_window_ms": 1
            }
        ))
        
        # 11. PENNY STOCK MANIPULATION
        scenarios.append(ExtremeScenario(
            name="penny_stock_pump_dump",
            description="Coordinated pump and dump in low-float stock",
            what_could_go_wrong=[
                "Stock moves 300% on 'news'",
                "FOMO kicks in, you buy",
                "Promoters dump everything",
                "Stock drops 90% in minutes"
            ],
            money_at_risk="$100,000 total loss potential",
            detection_method="Unusual promotion + volume spike",
            mitigation="Never trade promoted penny stocks",
            test_setup={
                "initial_price": 2.00,
                "pump_target": 8.00,
                "dump_price": 0.50,
                "promotion_channels": ["social", "email", "chat"]
            }
        ))
        
        # 12. BORROW SQUEEZE
        scenarios.append(ExtremeScenario(
            name="hard_to_borrow_squeeze",
            description="Borrow rate goes from 1% to 300% overnight",
            what_could_go_wrong=[
                "Short position becomes expensive",
                "Forced buy-in by broker",
                "No shares available to short",
                "Existing shorts recalled"
            ],
            money_at_risk="$50,000 in borrow fees + forced buy-in loss",
            detection_method="Borrow availability and rate monitoring",
            mitigation="Set borrow rate limits, monitor daily",
            test_setup={
                "initial_borrow_rate": 0.01,
                "spike_borrow_rate": 3.00,
                "shares_available": 0,
                "forced_buy_in": True
            }
        ))
        
        # 13. REGULATORY HALT CASCADE
        scenarios.append(ExtremeScenario(
            name="t1_halt_cascade",
            description="T1 halt triggers cascade of related stocks halting",
            what_could_go_wrong=[
                "Main stock halts on news",
                "Sector ETFs halt",
                "Correlated stocks halt",
                "Entire portfolio frozen"
            ],
            money_at_risk="$500,000 locked in halted positions",
            detection_method="T1 halt code detection",
            mitigation="Diversify across uncorrelated names",
            test_setup={
                "initial_halt": "MEME",
                "cascade_to": ["MEME2", "MEME3", "MEMEETF"],
                "duration_minutes": 30,
                "gap_on_resume": 0.20
            }
        ))
        
        # 14. NASDAQ SPEED BUMP
        scenarios.append(ExtremeScenario(
            name="speed_bump_delay",
            description="Exchange speed bump causes fill at worse price",
            what_could_go_wrong=[
                "Order delayed by 350 microseconds",
                "Market moves during delay",
                "Limit order misses",
                "Market order fills at worse price"
            ],
            money_at_risk="$10,000 per order from delay",
            detection_method="Exchange latency monitoring",
            mitigation="Account for speed bumps in order pricing",
            test_setup={
                "speed_bump_us": 350,
                "market_move_per_us": 0.0001,
                "order_size": 10000,
                "resulting_slippage": 0.035
            }
        ))
        
        # 15. CLOSING AUCTION IMBALANCE
        scenarios.append(ExtremeScenario(
            name="moc_imbalance_trap",
            description="Market-on-close imbalance causes 2% move in last second",
            what_could_go_wrong=[
                "Large MOC sell imbalance",
                "Price drops 2% at 4:00:00 PM",
                "Your limit orders don't fill",
                "Overnight gap risk"
            ],
            money_at_risk="$200,000 from closing price dislocation",
            detection_method="Monitor closing imbalance feed",
            mitigation="Avoid MOC orders in imbalanced stocks",
            test_setup={
                "imbalance_shares": 10000000,
                "imbalance_side": "SELL",
                "price_impact": 0.02,
                "your_moc_order": 10000
            }
        ))
        
        # 16. WEEKEND GAP RISK
        scenarios.append(ExtremeScenario(
            name="weekend_news_gap",
            description="Major news over weekend causes 10% gap",
            what_could_go_wrong=[
                "Acquisition announced Sunday",
                "Stock gaps up 10% Monday",
                "Your short loses $100k instantly",
                "Stop losses don't protect"
            ],
            money_at_risk="$100,000 from weekend gap",
            detection_method="Can't detect - happens when market closed",
            mitigation="Reduce position size before weekends",
            test_setup={
                "friday_close": 100.00,
                "monday_open": 110.00,
                "your_short": 10000,
                "stop_loss": 102.00  # Useless
            }
        ))
        
        # 17. SPLIT-SECOND ARBITRAGE
        scenarios.append(ExtremeScenario(
            name="sub_penny_arbitrage",
            description="Sub-penny pricing advantages for HFTs",
            what_could_go_wrong=[
                "HFT quotes at $100.0001",
                "Your quote at $100.01 never fills",
                "Retail can't compete on price",
                "Systematic disadvantage"
            ],
            money_at_risk="$5,000 per day from missed fills",
            detection_method="Fill rate analysis",
            mitigation="Use midpoint orders or hidden orders",
            test_setup={
                "hft_price": 100.0001,
                "your_price": 100.01,
                "spread": 0.01,
                "fill_rate": 0  # You never fill
            }
        ))
        
        # 18. FIBONACCI HUNT
        scenarios.append(ExtremeScenario(
            name="stop_hunt_fibonacci",
            description="Algos hunt stops at technical levels",
            what_could_go_wrong=[
                "Everyone's stop at 61.8% retracement",
                "Algos push price to trigger stops",
                "Cascade of selling",
                "Price recovers after stops cleared"
            ],
            money_at_risk="$30,000 from hunted stops",
            detection_method="Price action at technical levels",
            mitigation="Don't place stops at obvious levels",
            test_setup={
                "fibonacci_level": 615.43,
                "stops_clustered": 50000,
                "hunt_depth": 0.50,
                "recovery_time": 60  # seconds
            }
        ))
        
        # 19. CORRELATION BREAKDOWN
        scenarios.append(ExtremeScenario(
            name="correlation_breakdown",
            description="Historical correlations break during crisis",
            what_could_go_wrong=[
                "Long XOM, short CVX as pair trade",
                "Correlation breaks from 0.9 to -0.3",
                "Both legs move against you",
                "Double loss instead of hedged"
            ],
            money_at_risk="$400,000 from correlation breakdown",
            detection_method="Rolling correlation monitoring",
            mitigation="Never assume correlations are stable",
            test_setup={
                "normal_correlation": 0.90,
                "crisis_correlation": -0.30,
                "position_size": 100000,
                "both_legs_lose": True
            }
        ))
        
        # 20. RETAIL TRADING HOUR TRAP
        scenarios.append(ExtremeScenario(
            name="retail_hour_exhaustion",
            description="Retail exhaustion at 10:30 AM reverses trend",
            what_could_go_wrong=[
                "Retail buying frenzy until 10:30",
                "Institutional selling begins",
                "Trend reverses sharply",
                "Retail caught at top"
            ],
            money_at_risk="$50,000 from false breakout",
            detection_method="Time-of-day volume patterns",
            mitigation="Avoid trading first hour on high retail days",
            test_setup={
                "retail_buying_until": "10:30",
                "institutional_selling_from": "10:31",
                "reversal_magnitude": 0.02,
                "retail_participation": 0.60
            }
        ))
        
        return scenarios
    
    def analyze_money_at_risk(self, scenarios: List[ExtremeScenario]):
        """Calculate total money at risk from all scenarios"""
        
        print("\n" + "="*70)
        print("💰 MONEY AT RISK ANALYSIS")
        print("="*70)
        
        total_risk = 0
        risks = []
        
        for scenario in scenarios:
            # Extract dollar amount from money_at_risk string
            import re
            match = re.search(r'\$([0-9,]+)', scenario.money_at_risk)
            if match:
                amount = int(match.group(1).replace(',', ''))
                total_risk += amount
                risks.append((scenario.name, amount))
        
        # Sort by risk amount
        risks.sort(key=lambda x: x[1], reverse=True)
        
        print("\n🔴 TOP 10 HIGHEST RISK SCENARIOS:")
        for name, amount in risks[:10]:
            print(f"   ${amount:,} - {name}")
        
        print(f"\n💸 TOTAL POTENTIAL LOSS: ${total_risk:,}")
        print(f"   Average per scenario: ${total_risk // len(scenarios):,}")
        print(f"   This is why we test everything!")
        
    def generate_test_matrix(self, scenarios: List[ExtremeScenario]):
        """Generate test matrix for all scenarios"""
        
        print("\n" + "="*70)
        print("🧪 TEST EXECUTION MATRIX")
        print("="*70)
        
        categories = {}
        for scenario in scenarios:
            detection = scenario.detection_method
            if "Can't detect" in detection:
                cat = "UNDETECTABLE"
            elif "Monitor" in detection:
                cat = "MONITORING"
            elif "Track" in detection:
                cat = "TRACKING"
            else:
                cat = "DETECTION"
            
            if cat not in categories:
                categories[cat] = []
            categories[cat].append(scenario)
        
        for cat, items in categories.items():
            print(f"\n{cat} ({len(items)} scenarios):")
            for scenario in items[:3]:
                print(f"   • {scenario.name}")
                print(f"     Detection: {scenario.detection_method}")
                print(f"     Mitigation: {scenario.mitigation}")
    
    def run_analysis(self):
        """Run complete analysis"""
        
        print("\n" + "="*70)
        print("🚨 EXTREME EDGE CASE ANALYSIS")
        print("="*70)
        
        scenarios = self.define_extreme_scenarios()
        
        print(f"\nDefined {len(scenarios)} extreme scenarios")
        print("These are the scenarios that have blown up real trading firms!")
        
        # Show sample scenario details
        sample = scenarios[0]
        print(f"\n📋 SAMPLE SCENARIO: {sample.name}")
        print(f"   Description: {sample.description}")
        print(f"   💸 Money at Risk: {sample.money_at_risk}")
        print(f"   🔍 Detection: {sample.detection_method}")
        print(f"   🛡️ Mitigation: {sample.mitigation}")
        print(f"\n   What Could Go Wrong:")
        for risk in sample.what_could_go_wrong:
            print(f"      • {risk}")
        
        # Analyze money at risk
        self.analyze_money_at_risk(scenarios)
        
        # Generate test matrix
        self.generate_test_matrix(scenarios)
        
        print("\n" + "="*70)
        print("⚠️ CRITICAL INSIGHTS")
        print("="*70)
        print("\n1. Many failures are UNDETECTABLE until it's too late")
        print("2. Total potential loss from edge cases: MILLIONS")
        print("3. Most failures cascade - one problem triggers many")
        print("4. HFTs have systematic advantages we must account for")
        print("5. Market structure itself can be weaponized against us")
        print("\n🎯 This is why we need comprehensive testing!")
        print("   Not just 'tests pass' but 'money protected'!")


def main():
    tester = ExtremeEdgeCaseTester()
    tester.run_analysis()


if __name__ == "__main__":
    main()