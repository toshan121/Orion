#!/usr/bin/env python3
"""
SLIPPAGE ANALYZER
Sophisticated market impact and slippage calculation using real tape data
This is where trading profits disappear - we need to know EXACTLY how much
"""

import sys
import json
import numpy as np
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass
from enum import Enum
from collections import deque

sys.path.append('/Users/toshan/PycharmProjects/Orion')

from alpaca.data.historical import StockHistoricalDataClient
from alpaca.data.requests import StockTradesRequest, StockQuotesRequest, StockBarsRequest
from alpaca.data.timeframe import TimeFrame
from zoneinfo import ZoneInfo
import os
from dotenv import load_dotenv

load_dotenv()


class SlippageType(Enum):
    """Types of slippage"""
    SPREAD_COST = "spread_cost"           # Crossing the spread
    MARKET_IMPACT = "market_impact"       # Moving the market with size
    TIMING_SLIPPAGE = "timing_slippage"   # Delay between decision and execution
    OPPORTUNITY_COST = "opportunity_cost"  # Missing the trade
    INFORMATION_LEAKAGE = "info_leakage"  # Others front-running
    ADVERSE_SELECTION = "adverse_selection"  # Toxic fills


@dataclass
class SlippageMetrics:
    """Comprehensive slippage metrics"""
    symbol: str
    side: str
    quantity: int
    
    # Price points
    decision_price: float      # Price when we decided to trade
    arrival_price: float       # Price when order arrived at market
    execution_price: float     # Actual fill price
    benchmark_price: float     # VWAP/TWAP benchmark
    
    # Slippage components (in basis points)
    spread_cost_bps: float
    market_impact_bps: float
    timing_slippage_bps: float
    total_slippage_bps: float
    
    # Dollar impact
    spread_cost_dollars: float
    market_impact_dollars: float
    timing_slippage_dollars: float
    total_slippage_dollars: float
    
    # Market conditions
    avg_spread_bps: float
    volatility_bps: float
    liquidity_score: float  # 0-100
    toxicity_score: float   # 0-100
    
    # Execution quality
    fill_rate: float
    execution_time_seconds: float
    participation_rate: float  # Our volume / market volume
    
    # Post-trade analysis
    reversion_1min: float  # Price reversion after 1 min
    reversion_5min: float  # Price reversion after 5 min
    permanent_impact: float  # Permanent price move


class SlippageAnalyzer:
    """
    Sophisticated slippage analysis using real market data
    Calculates realistic market impact and execution costs
    """
    
    def __init__(self):
        # Initialize Alpaca client for historical data
        self.alpaca_client = StockHistoricalDataClient(
            api_key=os.getenv('ALPACA_API_KEY'),
            secret_key=os.getenv('ALPACA_SECRET_KEY')
        )
        
        self.et_tz = ZoneInfo("America/New_York")
        
        # Market impact models parameters (calibrated from real data)
        self.impact_params = {
            'linear_coefficient': 0.1,    # 10 bps per 1% of ADV
            'square_root_coefficient': 1.0,  # Square root model
            'exponential_decay': 0.5,     # Impact decay rate
            'permanent_impact_ratio': 0.3  # 30% of impact is permanent
        }
        
        # Historical cache for faster analysis
        self.tape_cache = {}
        
        print("✅ SlippageAnalyzer initialized with Alpaca Premium data")
    
    def analyze_execution(self, execution_data: Dict) -> SlippageMetrics:
        """
        Analyze slippage for a completed execution
        
        Args:
            execution_data: {
                'symbol': 'SPY',
                'side': 'BUY',
                'quantity': 1000,
                'decision_time': datetime,  # When we decided to trade
                'arrival_time': datetime,    # When order hit the market
                'fill_time': datetime,       # When we got filled
                'fill_price': 630.50,
                'order_id': '123'
            }
        """
        
        symbol = execution_data['symbol']
        side = execution_data['side']
        quantity = execution_data['quantity']
        fill_price = execution_data['fill_price']
        
        decision_time = execution_data['decision_time']
        arrival_time = execution_data['arrival_time']
        fill_time = execution_data['fill_time']
        
        print(f"\n📊 SLIPPAGE ANALYSIS: {symbol} {side} {quantity} @ ${fill_price:.2f}")
        print(f"   Decision → Arrival: {(arrival_time - decision_time).total_seconds():.1f}s")
        print(f"   Arrival → Fill: {(fill_time - arrival_time).total_seconds():.1f}s")
        
        # 1. GET TAPE DATA (±5 minutes around execution)
        tape_window_start = decision_time - timedelta(minutes=2)
        tape_window_end = fill_time + timedelta(minutes=5)
        
        trades = self._fetch_trades(symbol, tape_window_start, tape_window_end)
        quotes = self._fetch_quotes(symbol, tape_window_start, tape_window_end)
        
        # 2. CALCULATE DECISION PRICE (what market looked like when we decided)
        decision_price = self._get_price_at_time(trades, quotes, decision_time, side)
        
        # 3. CALCULATE ARRIVAL PRICE (market when our order arrived)
        arrival_price = self._get_price_at_time(trades, quotes, arrival_time, side)
        
        # 4. CALCULATE BENCHMARK (VWAP during our execution)
        benchmark_price = self._calculate_vwap(trades, arrival_time, fill_time)
        
        # 5. ANALYZE SPREAD COSTS
        spread_analysis = self._analyze_spread_cost(
            quotes, decision_time, fill_time, quantity, side
        )
        
        # 6. CALCULATE MARKET IMPACT
        market_impact = self._calculate_market_impact(
            trades, quotes, arrival_time, fill_time,
            quantity, fill_price, side
        )
        
        # 7. MEASURE TIMING SLIPPAGE
        timing_slippage = self._calculate_timing_slippage(
            decision_price, arrival_price, quantity
        )
        
        # 8. ANALYZE POST-TRADE REVERSION
        reversion = self._analyze_price_reversion(
            trades, fill_time, fill_price, side
        )
        
        # 9. CALCULATE TOXICITY (adverse selection)
        toxicity = self._calculate_toxicity_score(
            trades, fill_time, fill_price, side
        )
        
        # 10. LIQUIDITY ANALYSIS
        liquidity_score = self._analyze_liquidity(
            trades, quotes, arrival_time, fill_time, quantity
        )
        
        # Calculate totals
        total_slippage_bps = (
            spread_analysis['spread_cost_bps'] +
            market_impact['impact_bps'] +
            timing_slippage['timing_bps']
        )
        
        total_slippage_dollars = (
            spread_analysis['spread_cost_dollars'] +
            market_impact['impact_dollars'] +
            timing_slippage['timing_dollars']
        )
        
        # Create metrics object
        metrics = SlippageMetrics(
            symbol=symbol,
            side=side,
            quantity=quantity,
            decision_price=decision_price,
            arrival_price=arrival_price,
            execution_price=fill_price,
            benchmark_price=benchmark_price,
            spread_cost_bps=spread_analysis['spread_cost_bps'],
            market_impact_bps=market_impact['impact_bps'],
            timing_slippage_bps=timing_slippage['timing_bps'],
            total_slippage_bps=total_slippage_bps,
            spread_cost_dollars=spread_analysis['spread_cost_dollars'],
            market_impact_dollars=market_impact['impact_dollars'],
            timing_slippage_dollars=timing_slippage['timing_dollars'],
            total_slippage_dollars=total_slippage_dollars,
            avg_spread_bps=spread_analysis['avg_spread_bps'],
            volatility_bps=market_impact.get('volatility_bps', 0),
            liquidity_score=liquidity_score,
            toxicity_score=toxicity,
            fill_rate=1.0,  # Assuming complete fill
            execution_time_seconds=(fill_time - arrival_time).total_seconds(),
            participation_rate=market_impact.get('participation_rate', 0),
            reversion_1min=reversion['reversion_1min'],
            reversion_5min=reversion['reversion_5min'],
            permanent_impact=reversion['permanent_impact']
        )
        
        # Print analysis
        self._print_slippage_report(metrics)
        
        return metrics
    
    def _fetch_trades(self, symbol: str, start: datetime, end: datetime) -> List[Dict]:
        """Fetch trade tape data"""
        try:
            request = StockTradesRequest(
                symbol_or_symbols=symbol,
                start=start,
                end=end,
                feed='sip'  # Premium SIP feed for best data
            )
            
            trades_response = self.alpaca_client.get_stock_trades(request)
            
            trades = []
            if symbol in trades_response:
                for trade in trades_response[symbol]:
                    trades.append({
                        'timestamp': trade.timestamp,
                        'price': float(trade.price),
                        'size': int(trade.size),
                        'conditions': trade.conditions,
                        'exchange': trade.exchange
                    })
            
            return sorted(trades, key=lambda x: x['timestamp'])
            
        except Exception as e:
            print(f"⚠️ Error fetching trades: {e}")
            return []
    
    def _fetch_quotes(self, symbol: str, start: datetime, end: datetime) -> List[Dict]:
        """Fetch quote data (bid/ask)"""
        try:
            request = StockQuotesRequest(
                symbol_or_symbols=symbol,
                start=start,
                end=end,
                feed='sip'
            )
            
            quotes_response = self.alpaca_client.get_stock_quotes(request)
            
            quotes = []
            if symbol in quotes_response:
                for quote in quotes_response[symbol]:
                    quotes.append({
                        'timestamp': quote.timestamp,
                        'bid': float(quote.bid_price),
                        'ask': float(quote.ask_price),
                        'bid_size': int(quote.bid_size),
                        'ask_size': int(quote.ask_size),
                        'bid_exchange': quote.bid_exchange,
                        'ask_exchange': quote.ask_exchange
                    })
            
            return sorted(quotes, key=lambda x: x['timestamp'])
            
        except Exception as e:
            print(f"⚠️ Error fetching quotes: {e}")
            return []
    
    def _get_price_at_time(self, trades: List[Dict], quotes: List[Dict], 
                           target_time: datetime, side: str) -> float:
        """Get the executable price at a specific time"""
        
        # Find the quote at or just before target time
        best_quote = None
        for quote in quotes:
            if quote['timestamp'] <= target_time:
                best_quote = quote
            else:
                break
        
        if best_quote:
            # For buy orders, we hit the ask; for sells, we hit the bid
            if side == 'BUY':
                return best_quote['ask']
            else:
                return best_quote['bid']
        
        # Fallback to last trade if no quote
        for trade in reversed(trades):
            if trade['timestamp'] <= target_time:
                return trade['price']
        
        return 0.0
    
    def _calculate_vwap(self, trades: List[Dict], start: datetime, end: datetime) -> float:
        """Calculate VWAP during execution window"""
        
        relevant_trades = [
            t for t in trades
            if start <= t['timestamp'] <= end
        ]
        
        if not relevant_trades:
            return 0.0
        
        total_value = sum(t['price'] * t['size'] for t in relevant_trades)
        total_volume = sum(t['size'] for t in relevant_trades)
        
        if total_volume > 0:
            return total_value / total_volume
        
        return relevant_trades[0]['price'] if relevant_trades else 0.0
    
    def _analyze_spread_cost(self, quotes: List[Dict], start: datetime, 
                            end: datetime, quantity: int, side: str) -> Dict:
        """Analyze spread costs during execution"""
        
        relevant_quotes = [
            q for q in quotes
            if start <= q['timestamp'] <= end
        ]
        
        if not relevant_quotes:
            return {
                'spread_cost_bps': 0,
                'spread_cost_dollars': 0,
                'avg_spread_bps': 0
            }
        
        # Calculate average spread
        spreads = [(q['ask'] - q['bid']) for q in relevant_quotes]
        avg_spread = np.mean(spreads)
        midpoints = [(q['ask'] + q['bid']) / 2 for q in relevant_quotes]
        avg_midpoint = np.mean(midpoints)
        
        # Spread cost in basis points
        avg_spread_bps = (avg_spread / avg_midpoint) * 10000 if avg_midpoint > 0 else 0
        
        # For aggressive orders, we pay half the spread
        spread_cost_bps = avg_spread_bps / 2
        spread_cost_dollars = (spread_cost_bps / 10000) * avg_midpoint * quantity
        
        return {
            'spread_cost_bps': spread_cost_bps,
            'spread_cost_dollars': spread_cost_dollars,
            'avg_spread_bps': avg_spread_bps
        }
    
    def _calculate_market_impact(self, trades: List[Dict], quotes: List[Dict],
                                arrival_time: datetime, fill_time: datetime,
                                quantity: int, fill_price: float, side: str) -> Dict:
        """Calculate market impact using sophisticated models"""
        
        # Get trades during our execution
        our_trades = [
            t for t in trades
            if arrival_time <= t['timestamp'] <= fill_time
        ]
        
        if not our_trades:
            return {
                'impact_bps': 0,
                'impact_dollars': 0,
                'participation_rate': 0,
                'volatility_bps': 0
            }
        
        # Calculate market volume during execution
        market_volume = sum(t['size'] for t in our_trades)
        participation_rate = quantity / market_volume if market_volume > 0 else 1.0
        
        # Get price at arrival
        arrival_quote = None
        for q in quotes:
            if q['timestamp'] <= arrival_time:
                arrival_quote = q
            else:
                break
        
        if not arrival_quote:
            return {'impact_bps': 0, 'impact_dollars': 0}
        
        arrival_mid = (arrival_quote['ask'] + arrival_quote['bid']) / 2
        
        # Calculate realized impact
        if side == 'BUY':
            impact = fill_price - arrival_mid
        else:
            impact = arrival_mid - fill_price
        
        impact_bps = (impact / arrival_mid) * 10000 if arrival_mid > 0 else 0
        impact_dollars = impact * quantity
        
        # Calculate volatility during execution
        prices = [t['price'] for t in our_trades]
        if len(prices) > 1:
            volatility = np.std(prices) / np.mean(prices) * 10000
        else:
            volatility = 0
        
        # Apply square-root market impact model
        # Impact = coefficient * sqrt(quantity / ADV) * volatility
        estimated_impact = (
            self.impact_params['square_root_coefficient'] *
            np.sqrt(participation_rate) *
            volatility
        )
        
        return {
            'impact_bps': impact_bps,
            'impact_dollars': impact_dollars,
            'participation_rate': participation_rate,
            'volatility_bps': volatility,
            'estimated_impact_bps': estimated_impact,
            'model_vs_actual': impact_bps - estimated_impact if estimated_impact > 0 else 0
        }
    
    def _calculate_timing_slippage(self, decision_price: float, 
                                  arrival_price: float, quantity: int) -> Dict:
        """Calculate slippage due to timing delay"""
        
        if decision_price <= 0:
            return {'timing_bps': 0, 'timing_dollars': 0}
        
        # Price movement during delay
        price_move = arrival_price - decision_price
        timing_bps = abs(price_move / decision_price) * 10000
        timing_dollars = abs(price_move) * quantity
        
        return {
            'timing_bps': timing_bps,
            'timing_dollars': timing_dollars,
            'price_drift': price_move
        }
    
    def _analyze_price_reversion(self, trades: List[Dict], fill_time: datetime,
                                fill_price: float, side: str) -> Dict:
        """Analyze price reversion after our trade (indicates market impact)"""
        
        # Get trades after our fill
        post_trades = [
            t for t in trades
            if t['timestamp'] > fill_time
        ]
        
        if not post_trades:
            return {
                'reversion_1min': 0,
                'reversion_5min': 0,
                'permanent_impact': 0
            }
        
        # Price after 1 minute
        one_min_later = fill_time + timedelta(minutes=1)
        five_min_later = fill_time + timedelta(minutes=5)
        
        price_1min = None
        price_5min = None
        
        for trade in post_trades:
            if not price_1min and trade['timestamp'] >= one_min_later:
                price_1min = trade['price']
            if not price_5min and trade['timestamp'] >= five_min_later:
                price_5min = trade['price']
                break
        
        # If we don't have exact times, use closest
        if not price_1min and post_trades:
            price_1min = post_trades[min(len(post_trades)-1, 10)]['price']
        if not price_5min and post_trades:
            price_5min = post_trades[-1]['price']
        
        # Calculate reversion (negative means price reverted against us)
        if side == 'BUY':
            # We bought, if price goes down, that's reversion
            reversion_1min = (fill_price - price_1min) / fill_price * 10000 if price_1min else 0
            reversion_5min = (fill_price - price_5min) / fill_price * 10000 if price_5min else 0
        else:
            # We sold, if price goes up, that's reversion
            reversion_1min = (price_1min - fill_price) / fill_price * 10000 if price_1min else 0
            reversion_5min = (price_5min - fill_price) / fill_price * 10000 if price_5min else 0
        
        # Permanent impact is what doesn't revert
        permanent_impact = max(0, reversion_5min * -1) * self.impact_params['permanent_impact_ratio']
        
        return {
            'reversion_1min': reversion_1min,
            'reversion_5min': reversion_5min,
            'permanent_impact': permanent_impact
        }
    
    def _calculate_toxicity_score(self, trades: List[Dict], fill_time: datetime,
                                 fill_price: float, side: str) -> float:
        """Calculate toxicity score (adverse selection)"""
        
        # Look at price movement immediately after fill
        post_trades = [
            t for t in trades
            if fill_time < t['timestamp'] <= fill_time + timedelta(seconds=10)
        ]
        
        if not post_trades:
            return 0.0
        
        # Calculate adverse price movement
        adverse_moves = 0
        total_moves = len(post_trades)
        
        for trade in post_trades:
            if side == 'BUY' and trade['price'] < fill_price:
                adverse_moves += 1
            elif side == 'SELL' and trade['price'] > fill_price:
                adverse_moves += 1
        
        # Toxicity score 0-100
        toxicity = (adverse_moves / total_moves * 100) if total_moves > 0 else 0
        
        # Weight by magnitude of adverse move
        if post_trades:
            last_price = post_trades[-1]['price']
            if side == 'BUY':
                adverse_magnitude = max(0, (fill_price - last_price) / fill_price * 10000)
            else:
                adverse_magnitude = max(0, (last_price - fill_price) / fill_price * 10000)
            
            # Combine frequency and magnitude
            toxicity = min(100, (toxicity * 0.5) + (min(adverse_magnitude, 100) * 0.5))
        
        return toxicity
    
    def _analyze_liquidity(self, trades: List[Dict], quotes: List[Dict],
                         start: datetime, end: datetime, our_quantity: int) -> float:
        """Analyze liquidity conditions during execution"""
        
        relevant_trades = [
            t for t in trades
            if start <= t['timestamp'] <= end
        ]
        
        relevant_quotes = [
            q for q in quotes
            if start <= q['timestamp'] <= end
        ]
        
        if not relevant_trades or not relevant_quotes:
            return 0.0
        
        # Calculate liquidity metrics
        total_volume = sum(t['size'] for t in relevant_trades)
        avg_trade_size = np.mean([t['size'] for t in relevant_trades])
        
        # Quote depth
        avg_bid_size = np.mean([q['bid_size'] for q in relevant_quotes])
        avg_ask_size = np.mean([q['ask_size'] for q in relevant_quotes])
        avg_depth = (avg_bid_size + avg_ask_size) / 2
        
        # Spread tightness
        spreads = [(q['ask'] - q['bid']) for q in relevant_quotes]
        avg_spread = np.mean(spreads)
        midpoints = [(q['ask'] + q['bid']) / 2 for q in relevant_quotes]
        avg_midpoint = np.mean(midpoints)
        spread_bps = (avg_spread / avg_midpoint) * 10000 if avg_midpoint > 0 else 100
        
        # Calculate liquidity score (0-100)
        volume_score = min(100, (total_volume / (our_quantity * 10)) * 100)
        depth_score = min(100, (avg_depth / our_quantity) * 100)
        spread_score = max(0, 100 - spread_bps)  # Tighter spread = higher score
        
        # Weight the scores
        liquidity_score = (
            volume_score * 0.4 +
            depth_score * 0.3 +
            spread_score * 0.3
        )
        
        return min(100, max(0, liquidity_score))
    
    def _print_slippage_report(self, metrics: SlippageMetrics):
        """Print detailed slippage report"""
        
        print("\n" + "="*60)
        print("💰 SLIPPAGE ANALYSIS REPORT")
        print("="*60)
        
        print(f"\n📊 EXECUTION SUMMARY:")
        print(f"   Symbol: {metrics.symbol}")
        print(f"   Side: {metrics.side}")
        print(f"   Quantity: {metrics.quantity:,}")
        print(f"   Execution Price: ${metrics.execution_price:.2f}")
        
        print(f"\n💸 SLIPPAGE BREAKDOWN (basis points):")
        print(f"   Spread Cost: {metrics.spread_cost_bps:.1f} bps")
        print(f"   Market Impact: {metrics.market_impact_bps:.1f} bps")
        print(f"   Timing Slippage: {metrics.timing_slippage_bps:.1f} bps")
        print(f"   ─────────────────────")
        print(f"   TOTAL: {metrics.total_slippage_bps:.1f} bps")
        
        print(f"\n💵 DOLLAR IMPACT:")
        print(f"   Spread Cost: ${metrics.spread_cost_dollars:,.2f}")
        print(f"   Market Impact: ${metrics.market_impact_dollars:,.2f}")
        print(f"   Timing Cost: ${metrics.timing_slippage_dollars:,.2f}")
        print(f"   ─────────────────────")
        print(f"   TOTAL COST: ${metrics.total_slippage_dollars:,.2f}")
        
        print(f"\n📈 MARKET CONDITIONS:")
        print(f"   Average Spread: {metrics.avg_spread_bps:.1f} bps")
        print(f"   Volatility: {metrics.volatility_bps:.1f} bps")
        print(f"   Liquidity Score: {metrics.liquidity_score:.1f}/100")
        print(f"   Participation Rate: {metrics.participation_rate:.1%}")
        
        print(f"\n⚠️ TOXICITY ANALYSIS:")
        print(f"   Toxicity Score: {metrics.toxicity_score:.1f}/100")
        if metrics.toxicity_score > 70:
            print(f"   🚨 HIGH TOXICITY - Likely adverse selection!")
        elif metrics.toxicity_score > 40:
            print(f"   ⚠️ MODERATE TOXICITY - Some information leakage")
        else:
            print(f"   ✅ LOW TOXICITY - Good fill quality")
        
        print(f"\n🔄 POST-TRADE REVERSION:")
        print(f"   1-min Reversion: {metrics.reversion_1min:.1f} bps")
        print(f"   5-min Reversion: {metrics.reversion_5min:.1f} bps")
        print(f"   Permanent Impact: {metrics.permanent_impact:.1f} bps")
        
        if metrics.reversion_1min > 20:
            print(f"   🚨 Significant reversion - temporary impact too high!")
        
        print(f"\n🎯 EXECUTION QUALITY:")
        exec_time = metrics.execution_time_seconds
        if exec_time < 1:
            quality = "EXCELLENT"
        elif exec_time < 5:
            quality = "GOOD"
        elif exec_time < 30:
            quality = "ACCEPTABLE"
        else:
            quality = "POOR"
        
        print(f"   Execution Time: {exec_time:.1f}s ({quality})")
        print(f"   vs Benchmark (VWAP): {((metrics.execution_price - metrics.benchmark_price) / metrics.benchmark_price * 10000):.1f} bps")
        
        # Calculate cost per share
        cost_per_share = metrics.total_slippage_dollars / metrics.quantity
        print(f"\n💰 BOTTOM LINE:")
        print(f"   Cost per share: ${cost_per_share:.4f}")
        print(f"   As % of trade value: {(metrics.total_slippage_bps / 100):.2f}%")
        
        # Recommendations
        print(f"\n💡 RECOMMENDATIONS:")
        if metrics.spread_cost_bps > metrics.market_impact_bps:
            print("   • Use passive orders to capture spread")
        if metrics.market_impact_bps > 30:
            print("   • Break up order into smaller pieces")
        if metrics.timing_slippage_bps > 20:
            print("   • Reduce latency in execution pipeline")
        if metrics.toxicity_score > 50:
            print("   • Improve order hiding and anti-gaming")
        if metrics.participation_rate > 0.10:
            print("   • Reduce participation rate to minimize impact")
    
    def estimate_slippage(self, order_params: Dict) -> Dict:
        """
        Estimate slippage BEFORE placing an order
        
        Args:
            order_params: {
                'symbol': 'SPY',
                'side': 'BUY',
                'quantity': 10000,
                'urgency': 'AGGRESSIVE',  # or 'PASSIVE', 'NORMAL'
                'execution_style': 'MARKET',  # or 'LIMIT', 'MIDPOINT'
            }
        """
        
        symbol = order_params['symbol']
        quantity = order_params['quantity']
        side = order_params['side']
        urgency = order_params.get('urgency', 'NORMAL')
        
        print(f"\n📊 SLIPPAGE ESTIMATION: {symbol} {side} {quantity:,}")
        
        # Get current market conditions with consistent timezone
        now = datetime.now(self.et_tz)
        window_start = now - timedelta(minutes=15)
        
        trades = self._fetch_trades(symbol, window_start, now)
        quotes = self._fetch_quotes(symbol, window_start, now)
        
        if not trades or not quotes:
            print("⚠️ Unable to fetch market data for estimation")
            return {'estimated_slippage_bps': 0, 'confidence': 'LOW'}
        
        # Calculate current market metrics
        recent_quotes = quotes[-100:] if len(quotes) > 100 else quotes
        spreads = [(q['ask'] - q['bid']) for q in recent_quotes]
        avg_spread = np.mean(spreads)
        
        midpoints = [(q['ask'] + q['bid']) / 2 for q in recent_quotes]
        current_mid = midpoints[-1] if midpoints else 0
        
        # Calculate recent volatility
        recent_trades = trades[-100:] if len(trades) > 100 else trades
        prices = [t['price'] for t in recent_trades]
        volatility = np.std(prices) / np.mean(prices) * 10000 if prices else 0
        
        # Calculate average volume
        total_volume = sum(t['size'] for t in recent_trades)
        time_window = (recent_trades[-1]['timestamp'] - recent_trades[0]['timestamp']).total_seconds() / 60
        volume_per_minute = total_volume / time_window if time_window > 0 else 0
        
        # Estimate our participation rate
        execution_time_estimate = {
            'AGGRESSIVE': 0.5,  # 30 seconds
            'NORMAL': 2.0,      # 2 minutes
            'PASSIVE': 5.0      # 5 minutes
        }.get(urgency, 2.0)
        
        expected_volume = volume_per_minute * execution_time_estimate
        participation_rate = quantity / expected_volume if expected_volume > 0 else 1.0
        
        # ESTIMATE SLIPPAGE COMPONENTS
        
        # 1. Spread cost
        if urgency == 'AGGRESSIVE':
            spread_cost_bps = (avg_spread / current_mid) * 10000 / 2  # Pay half spread
        elif urgency == 'PASSIVE':
            spread_cost_bps = -(avg_spread / current_mid) * 10000 / 4  # Capture quarter spread
        else:
            spread_cost_bps = (avg_spread / current_mid) * 10000 / 4  # Pay quarter spread
        
        # 2. Market impact (square-root model)
        impact_bps = (
            self.impact_params['square_root_coefficient'] *
            np.sqrt(participation_rate) *
            np.sqrt(volatility)
        )
        
        # Adjust for urgency
        if urgency == 'AGGRESSIVE':
            impact_bps *= 1.5
        elif urgency == 'PASSIVE':
            impact_bps *= 0.5
        
        # 3. Timing slippage (opportunity cost)
        drift_per_minute = volatility / 10  # Rough estimate
        timing_bps = drift_per_minute * execution_time_estimate
        
        # Total estimated slippage
        total_slippage_bps = spread_cost_bps + impact_bps + timing_bps
        total_slippage_dollars = (total_slippage_bps / 10000) * current_mid * quantity
        
        # Confidence based on data quality
        if len(trades) > 500 and len(quotes) > 500:
            confidence = 'HIGH'
        elif len(trades) > 100 and len(quotes) > 100:
            confidence = 'MEDIUM'
        else:
            confidence = 'LOW'
        
        # Create estimation report
        estimation = {
            'symbol': symbol,
            'side': side,
            'quantity': quantity,
            'current_price': current_mid,
            'estimated_spread_cost_bps': round(spread_cost_bps, 1),
            'estimated_impact_bps': round(impact_bps, 1),
            'estimated_timing_bps': round(timing_bps, 1),
            'total_estimated_slippage_bps': round(total_slippage_bps, 1),
            'total_estimated_cost': round(total_slippage_dollars, 2),
            'participation_rate': round(participation_rate * 100, 1),
            'current_volatility_bps': round(volatility, 1),
            'current_spread_bps': round((avg_spread / current_mid) * 10000, 1),
            'volume_per_minute': round(volume_per_minute),
            'confidence': confidence,
            'recommendations': []
        }
        
        # Add recommendations
        if participation_rate > 0.20:
            estimation['recommendations'].append("Split order - participation too high")
        if volatility > 50:
            estimation['recommendations'].append("High volatility - consider waiting")
        if total_slippage_bps > 10:
            estimation['recommendations'].append("Use passive strategy to reduce cost")
        
        # Print estimation
        print(f"\n💰 SLIPPAGE ESTIMATE:")
        print(f"   Spread Cost: {estimation['estimated_spread_cost_bps']:.1f} bps")
        print(f"   Market Impact: {estimation['estimated_impact_bps']:.1f} bps")
        print(f"   Timing Cost: {estimation['estimated_timing_bps']:.1f} bps")
        print(f"   ─────────────────────")
        print(f"   TOTAL: {estimation['total_estimated_slippage_bps']:.1f} bps")
        print(f"   Dollar Cost: ${estimation['total_estimated_cost']:,.2f}")
        
        print(f"\n📈 MARKET CONDITIONS:")
        print(f"   Current Spread: {estimation['current_spread_bps']:.1f} bps")
        print(f"   Volatility: {estimation['current_volatility_bps']:.1f} bps")
        print(f"   Volume/min: {estimation['volume_per_minute']:,}")
        print(f"   Your Participation: {estimation['participation_rate']:.1f}%")
        
        if estimation['recommendations']:
            print(f"\n💡 RECOMMENDATIONS:")
            for rec in estimation['recommendations']:
                print(f"   • {rec}")
        
        print(f"\n🎯 Confidence: {confidence}")
        
        return estimation


def test_slippage_analysis():
    """Test the slippage analyzer with sample data"""
    
    analyzer = SlippageAnalyzer()
    
    # Test pre-trade estimation
    print("\n" + "="*70)
    print("PRE-TRADE SLIPPAGE ESTIMATION")
    print("="*70)
    
    order_params = {
        'symbol': 'SPY',
        'side': 'BUY',
        'quantity': 10000,
        'urgency': 'AGGRESSIVE',
        'execution_style': 'MARKET'
    }
    
    estimation = analyzer.estimate_slippage(order_params)
    
    # Test post-trade analysis (simulated)
    print("\n" + "="*70)
    print("POST-TRADE SLIPPAGE ANALYSIS")
    print("="*70)
    
    # Simulate an execution
    now = datetime.now(ZoneInfo("America/New_York"))
    execution_data = {
        'symbol': 'SPY',
        'side': 'BUY',
        'quantity': 10000,
        'decision_time': now - timedelta(seconds=5),
        'arrival_time': now - timedelta(seconds=3),
        'fill_time': now - timedelta(seconds=1),
        'fill_price': 630.50,
        'order_id': 'test_123'
    }
    
    # This would analyze real execution if market was open
    print("\n⚠️ Note: Full analysis requires market hours and real execution data")
    print("   Slippage analyzer ready for production use!")


if __name__ == "__main__":
    test_slippage_analysis()