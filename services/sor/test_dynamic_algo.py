#!/usr/bin/env python3
"""
Comprehensive test suite for Dynamic Adjusting Algorithm
Tests all three urgency modes with various market conditions
"""

import asyncio
import json
import redis
import time
import pytest
from typing import Dict, List
from datetime import datetime, timedelta
from unittest.mock import MagicMock, patch

# Import the algo
from dynamic_algo_redis import DynamicAlgoSOR, UrgencyMode, OrderState, MarketData


class MockRedisClient:
    """Mock Redis client for testing"""
    
    def __init__(self):
        self.data = {}
        self.published = []
        self.subscriptions = []
        
    def get(self, key):
        return self.data.get(key)
    
    def setex(self, key, ttl, value):
        self.data[key] = value
        
    def publish(self, channel, message):
        self.published.append({
            "channel": channel,
            "message": json.loads(message) if isinstance(message, str) else message,
            "timestamp": datetime.now().isoformat()
        })
        return 1
    
    def pubsub(self):
        return MagicMock()


class MarketSimulator:
    """Simulates different market conditions"""
    
    def __init__(self, redis_mock):
        self.redis_mock = redis_mock
        self.scenarios = {
            "stable": self._stable_market,
            "trending_up": self._trending_up,
            "trending_down": self._trending_down,
            "volatile": self._volatile_market,
            "wide_spread": self._wide_spread_market,
            "no_liquidity": self._no_liquidity_market
        }
        
    def set_market_data(self, symbol: str, bid: float, ask: float, last: float = None):
        """Set market data in mock Redis"""
        if last is None:
            last = (bid + ask) / 2
            
        data = {
            "symbol": symbol,
            "bid": bid,
            "ask": ask,
            "last": last,
            "bid_size": 1000,
            "ask_size": 1000,
            "volume": 1000000,
            "spread": ask - bid,
            "midpoint": round((bid + ask) / 2, 2),
            "timestamp": datetime.now().isoformat()
        }
        
        self.redis_mock.data[f"market:{symbol}"] = json.dumps(data)
        return data
    
    def _stable_market(self, symbol: str, base_price: float = 100.0):
        """Simulate stable market with tight spread"""
        return self.set_market_data(symbol, base_price - 0.01, base_price + 0.01)
    
    def _trending_up(self, symbol: str, base_price: float = 100.0, step: int = 0):
        """Simulate upward trending market"""
        price = base_price + (step * 0.10)
        return self.set_market_data(symbol, price - 0.01, price + 0.01)
    
    def _trending_down(self, symbol: str, base_price: float = 100.0, step: int = 0):
        """Simulate downward trending market"""
        price = base_price - (step * 0.10)
        return self.set_market_data(symbol, price - 0.01, price + 0.01)
    
    def _volatile_market(self, symbol: str, base_price: float = 100.0, step: int = 0):
        """Simulate volatile market with rapid price changes"""
        import random
        price = base_price + random.uniform(-0.50, 0.50)
        spread = random.uniform(0.02, 0.10)
        return self.set_market_data(symbol, price - spread/2, price + spread/2)
    
    def _wide_spread_market(self, symbol: str, base_price: float = 100.0):
        """Simulate market with wide bid-ask spread"""
        return self.set_market_data(symbol, base_price - 0.50, base_price + 0.50)
    
    def _no_liquidity_market(self, symbol: str):
        """Simulate market with no liquidity (no bid/ask)"""
        self.redis_mock.data[f"market:{symbol}"] = json.dumps({
            "symbol": symbol,
            "bid": 0,
            "ask": 0,
            "last": 0,
            "timestamp": datetime.now().isoformat()
        })


class TestDynamicAlgo:
    """Test suite for Dynamic Algo"""
    
    @pytest.fixture
    def setup(self):
        """Setup test environment"""
        redis_mock = MockRedisClient()
        algo = DynamicAlgoSOR()
        algo.redis_client = redis_mock
        simulator = MarketSimulator(redis_mock)
        
        return {
            "algo": algo,
            "redis": redis_mock,
            "simulator": simulator
        }
    
    # ============ URGENT MODE TESTS ============
    
    @pytest.mark.asyncio
    async def test_urgent_buy_takes_liquidity(self, setup):
        """Test URGENT buy takes ask immediately"""
        algo = setup["algo"]
        simulator = setup["simulator"]
        
        # Set market: bid 99.99, ask 100.01
        simulator.set_market_data("AAPL", 99.99, 100.01)
        
        # Execute urgent buy
        result = await algo.process_order({
            "parent_order_id": "test_001",
            "symbol": "AAPL",
            "side": "BUY",
            "quantity": 100,
            "urgency": "urgent"
        })
        
        assert result["success"] == True
        
        # Check order was sent to broker
        published = setup["redis"].published
        assert len(published) > 0
        
        broker_order = published[0]["message"]["data"]
        assert broker_order["symbol"] == "AAPL"
        assert broker_order["side"] == "BUY"
        assert broker_order["limit_price"] == 100.02  # Ask + 0.01
        
    @pytest.mark.asyncio
    async def test_urgent_sell_hits_bid(self, setup):
        """Test URGENT sell hits bid immediately"""
        algo = setup["algo"]
        simulator = setup["simulator"]
        
        # Set market
        simulator.set_market_data("AAPL", 99.99, 100.01)
        
        # Execute urgent sell
        result = await algo.process_order({
            "parent_order_id": "test_002",
            "symbol": "AAPL",
            "side": "SELL",
            "quantity": 100,
            "urgency": "urgent"
        })
        
        assert result["success"] == True
        
        # Check order
        published = setup["redis"].published
        broker_order = published[0]["message"]["data"]
        assert broker_order["limit_price"] == 99.98  # Bid - 0.01
    
    @pytest.mark.asyncio
    async def test_urgent_respects_hard_limit(self, setup):
        """Test URGENT mode respects hard limit (2% max slippage)"""
        algo = setup["algo"]
        simulator = setup["simulator"]
        
        # Set initial market
        simulator.set_market_data("AAPL", 100.00, 100.02)
        
        # Create order
        order_state = OrderState(
            order_id="test_003",
            parent_order_id="parent_003",
            symbol="AAPL",
            side="BUY",
            quantity=100,
            urgency=UrgencyMode.URGENT,
            initial_bid=100.00,
            initial_ask=100.02
        )
        
        # Calculate hard limit (2% above ask)
        order_state.hard_limit = 100.02 * 1.02  # 102.02
        
        # Simulate market moving up significantly
        simulator.set_market_data("AAPL", 103.00, 103.02)
        
        # Check adjustment logic
        market_data = MarketData(**json.loads(setup["redis"].data["market:AAPL"]))
        should_adjust, new_price = algo._should_adjust_urgent(order_state, market_data)
        
        assert should_adjust == True
        assert new_price == 102.02  # Should cap at hard limit, not 103.03
    
    # ============ NORMAL MODE TESTS ============
    
    @pytest.mark.asyncio
    async def test_normal_starts_at_midpoint(self, setup):
        """Test NORMAL mode starts at midpoint"""
        algo = setup["algo"]
        simulator = setup["simulator"]
        
        # Set market with $0.10 spread
        simulator.set_market_data("MSFT", 299.95, 300.05)
        
        # Execute normal order
        result = await algo.process_order({
            "parent_order_id": "test_004",
            "symbol": "MSFT",
            "side": "BUY",
            "quantity": 50,
            "urgency": "normal"
        })
        
        assert result["success"] == True
        
        # Check initial price is midpoint
        published = setup["redis"].published
        broker_order = published[0]["message"]["data"]
        assert broker_order["limit_price"] == 300.00  # Midpoint
    
    @pytest.mark.asyncio
    async def test_normal_adjusts_when_midpoint_moves(self, setup):
        """Test NORMAL adjusts when midpoint moves > $0.05"""
        algo = setup["algo"]
        simulator = setup["simulator"]
        
        # Set initial market
        simulator.set_market_data("MSFT", 300.00, 300.02)
        
        # Create order at midpoint
        order_state = OrderState(
            order_id="test_005",
            parent_order_id="parent_005",
            symbol="MSFT",
            side="BUY",
            quantity=50,
            urgency=UrgencyMode.NORMAL,
            current_price=300.01  # At midpoint
        )
        
        # Market moves up
        simulator.set_market_data("MSFT", 300.10, 300.12)  # New midpoint: 300.11
        
        # Check if should adjust (moved $0.10)
        market_data = MarketData(**json.loads(setup["redis"].data["market:MSFT"]))
        should_adjust, new_price = algo._should_adjust_normal(order_state, market_data)
        
        assert should_adjust == True
        assert new_price == 300.11  # New midpoint
    
    @pytest.mark.asyncio
    async def test_normal_escalates_after_30_seconds(self, setup):
        """Test NORMAL mode moves closer to market after 30 seconds"""
        algo = setup["algo"]
        simulator = setup["simulator"]
        
        # Initial market
        simulator.set_market_data("MSFT", 300.00, 300.10)
        
        # Create order that's been in market for 35 seconds
        order_state = OrderState(
            order_id="test_006",
            parent_order_id="parent_006",
            symbol="MSFT",
            side="BUY",
            quantity=50,
            urgency=UrgencyMode.NORMAL,
            current_price=300.00,  # Initially at old midpoint (299.95 + 300.05)/2
            placed_at=datetime.now() - timedelta(seconds=35)
        )
        
        # Market has moved - new midpoint is 300.05, old was 300.00
        # This creates a $0.05 difference needed to trigger adjustment
        market_data = MarketData(**json.loads(setup["redis"].data["market:MSFT"]))
        should_adjust, new_price = algo._should_adjust_normal(order_state, market_data)
        
        assert should_adjust == True
        # Should move 25% closer to ask after 30 seconds
        midpoint = 300.05
        expected = midpoint + (300.10 - midpoint) * 0.25
        assert abs(new_price - expected) < 0.01
    
    @pytest.mark.asyncio
    async def test_normal_becomes_urgent_after_60_seconds(self, setup):
        """Test NORMAL escalates to URGENT after 60 seconds"""
        algo = setup["algo"]
        simulator = setup["simulator"]
        
        simulator.set_market_data("MSFT", 300.00, 300.10)
        
        # Create order that's been in market for 65 seconds
        order_state = OrderState(
            order_id="test_007",
            parent_order_id="parent_007",
            symbol="MSFT",
            side="BUY",
            quantity=50,
            urgency=UrgencyMode.NORMAL,
            initial_bid=299.90,
            initial_ask=300.00,
            current_price=299.95,  # Order price hasn't moved but market has
            placed_at=datetime.now() - timedelta(seconds=65)
        )
        # Set hard limit for urgent mode (2% above ask)
        order_state.hard_limit = 300.10 * 1.02  # 306.10
        
        # Market midpoint is 300.05, order is at 299.95 - difference > $0.05
        market_data = MarketData(**json.loads(setup["redis"].data["market:MSFT"]))
        should_adjust, new_price = algo._should_adjust_normal(order_state, market_data)
        
        assert should_adjust == True
        assert order_state.urgency == UrgencyMode.URGENT  # Should have escalated
        # After escalation, the new price should be ask + 0.01
        if new_price is not None:
            assert abs(new_price - 300.11) < 0.02  # Ask + 0.01 (urgent mode)
    
    # ============ PATIENT MODE TESTS ============
    
    @pytest.mark.asyncio
    async def test_patient_buy_joins_bid(self, setup):
        """Test PATIENT buy joins the bid"""
        algo = setup["algo"]
        simulator = setup["simulator"]
        
        simulator.set_market_data("GOOGL", 140.00, 140.02)
        
        result = await algo.process_order({
            "parent_order_id": "test_008",
            "symbol": "GOOGL",
            "side": "BUY",
            "quantity": 10,
            "urgency": "patient"
        })
        
        assert result["success"] == True
        
        # Check order placed at bid
        published = setup["redis"].published
        broker_order = published[0]["message"]["data"]
        assert broker_order["limit_price"] == 140.00  # At bid
    
    @pytest.mark.asyncio
    async def test_patient_sell_joins_ask(self, setup):
        """Test PATIENT sell joins the ask"""
        algo = setup["algo"]
        simulator = setup["simulator"]
        
        simulator.set_market_data("GOOGL", 140.00, 140.02)
        
        result = await algo.process_order({
            "parent_order_id": "test_009",
            "symbol": "GOOGL",
            "side": "SELL",
            "quantity": 10,
            "urgency": "patient"
        })
        
        assert result["success"] == True
        
        # Check order placed at ask
        published = setup["redis"].published
        broker_order = published[0]["message"]["data"]
        assert broker_order["limit_price"] == 140.02  # At ask
    
    @pytest.mark.asyncio
    async def test_patient_doesnt_chase_market(self, setup):
        """Test PATIENT doesn't chase when market moves too far"""
        algo = setup["algo"]
        simulator = setup["simulator"]
        
        # Create patient buy order
        order_state = OrderState(
            order_id="test_010",
            parent_order_id="parent_010",
            symbol="GOOGL",
            side="BUY",
            quantity=10,
            urgency=UrgencyMode.PATIENT,
            initial_bid=140.00,
            initial_ask=140.02,
            current_price=140.00,
            placed_at=datetime.now() - timedelta(seconds=15)  # Been waiting 15 seconds
        )
        
        # Market moves up 3% (too far for patient to chase)
        simulator.set_market_data("GOOGL", 144.20, 144.22)
        
        market_data = MarketData(**json.loads(setup["redis"].data["market:GOOGL"]))
        should_adjust, new_price = algo._should_adjust_patient(order_state, market_data)
        
        assert should_adjust == False  # Should NOT chase
    
    # ============ MARKET CONDITION TESTS ============
    
    @pytest.mark.asyncio
    async def test_handles_no_market_data(self, setup):
        """Test handling when no market data available"""
        algo = setup["algo"]
        
        # No market data set
        result = await algo.process_order({
            "parent_order_id": "test_011",
            "symbol": "UNKNOWN",
            "side": "BUY",
            "quantity": 100,
            "urgency": "urgent"
        })
        
        assert result["success"] == False
        assert "No market data" in result["error"]
    
    @pytest.mark.asyncio
    async def test_handles_wide_spread(self, setup):
        """Test behavior with wide spreads"""
        algo = setup["algo"]
        simulator = setup["simulator"]
        
        # Set wide spread ($1.00)
        simulator.set_market_data("ILLIQUID", 100.00, 101.00)
        
        # Create normal order
        order_state = OrderState(
            order_id="test_012",
            parent_order_id="parent_012",
            symbol="ILLIQUID",
            side="BUY",
            quantity=10,
            urgency=UrgencyMode.NORMAL,
            current_price=100.50  # At midpoint
        )
        
        market_data = MarketData(**json.loads(setup["redis"].data["market:ILLIQUID"]))
        should_adjust, new_price = algo._should_adjust_normal(order_state, market_data)
        
        assert should_adjust == True
        # Should be more aggressive in wide spreads
        assert new_price < 100.50  # Should move closer to bid
    
    # ============ FILL HANDLING TESTS ============
    
    def test_partial_fill_tracking(self, setup):
        """Test tracking of partial fills"""
        algo = setup["algo"]
        
        # Create order
        order_state = OrderState(
            order_id="test_013",
            parent_order_id="parent_013",
            symbol="AAPL",
            side="BUY",
            quantity=100,
            urgency=UrgencyMode.NORMAL
        )
        
        algo.active_orders["test_013"] = order_state
        
        # Process partial fill
        algo.process_fill({
            "parent_order_id": "parent_013",
            "filled_quantity": 50,
            "avg_price": 100.05
        })
        
        assert order_state.filled_quantity == 50
        assert order_state.remaining_quantity == 50
        assert order_state.is_complete == False
        
        # Process complete fill
        algo.process_fill({
            "parent_order_id": "parent_013",
            "filled_quantity": 100,
            "avg_price": 100.06
        })
        
        assert order_state.filled_quantity == 100
        assert order_state.is_complete == True
        assert order_state.status == "FILLED"
    
    def test_slippage_calculation(self, setup):
        """Test slippage calculation"""
        algo = setup["algo"]
        
        # Buy order
        buy_order = OrderState(
            order_id="test_014",
            parent_order_id="parent_014",
            symbol="AAPL",
            side="BUY",
            quantity=100,
            urgency=UrgencyMode.URGENT,
            initial_ask=100.00,
            avg_fill_price=100.10  # Paid $0.10 more
        )
        
        slippage = algo._calculate_slippage(buy_order)
        assert abs(slippage - 0.10) < 0.01  # 0.10% slippage
        
        # Sell order
        sell_order = OrderState(
            order_id="test_015",
            parent_order_id="parent_015",
            symbol="AAPL",
            side="SELL",
            quantity=100,
            urgency=UrgencyMode.URGENT,
            initial_bid=100.00,
            avg_fill_price=99.95  # Sold for $0.05 less
        )
        
        slippage = algo._calculate_slippage(sell_order)
        assert abs(slippage - (-0.05)) < 0.01  # -0.05% slippage
    
    # ============ STATISTICS TESTS ============
    
    def test_statistics_tracking(self, setup):
        """Test statistics are properly tracked"""
        algo = setup["algo"]
        
        # Simulate some orders
        algo.stats["total_orders"] = 10
        algo.stats["filled_orders"] = 8
        algo.stats["cancelled_orders"] = 1
        algo.stats["total_adjustments"] = 25
        algo.stats["total_volume"] = 1000
        algo.stats["total_slippage"] = 0.5
        
        stats = algo.get_statistics()
        
        assert stats["total_orders"] == 10
        assert stats["fill_rate"] == 0.8
        assert stats["avg_adjustments"] == 2.5
        assert stats["avg_slippage"] == 0.0625  # 0.5 / 8


# ============ INTEGRATION TESTS ============

class TestIntegration:
    """Integration tests with real Redis (if available)"""
    
    @pytest.mark.integration
    @pytest.mark.asyncio
    async def test_end_to_end_urgent_order(self):
        """Test complete urgent order flow"""
        # This would use real Redis and market data
        # Skip if Redis not available
        try:
            redis_client = redis.Redis(host='localhost', port=6379)
            redis_client.ping()
        except:
            pytest.skip("Redis not available")
        
        algo = DynamicAlgoSOR()
        
        # Would test with real market data
        # ...


# ============ PERFORMANCE TESTS ============

class TestPerformance:
    """Performance and stress tests"""
    
    @pytest.fixture
    def setup(self):
        """Setup test environment"""
        redis_mock = MockRedisClient()
        algo = DynamicAlgoSOR()
        algo.redis_client = redis_mock
        simulator = MarketSimulator(redis_mock)
        
        return {
            "algo": algo,
            "redis": redis_mock,
            "simulator": simulator
        }
    
    @pytest.mark.performance
    @pytest.mark.asyncio
    async def test_high_frequency_adjustments(self, setup):
        """Test algo can handle rapid adjustments"""
        algo = setup["algo"]
        simulator = setup["simulator"]
        
        # Set volatile market
        simulator.set_market_data("NVDA", 800.00, 800.10)
        
        order_state = OrderState(
            order_id="perf_001",
            parent_order_id="parent_perf_001",
            symbol="NVDA",
            side="BUY",
            quantity=100,
            urgency=UrgencyMode.URGENT,
            current_price=800.10
        )
        
        # Simulate 100 rapid price changes
        start_time = time.time()
        
        for i in range(100):
            # Simulate price movement
            new_price = 800.00 + (i % 10) * 0.05
            simulator.set_market_data("NVDA", new_price - 0.05, new_price + 0.05)
            
            market_data = MarketData(**json.loads(setup["redis"].data["market:NVDA"]))
            should_adjust, price = algo._should_adjust_urgent(order_state, market_data)
            
            if should_adjust:
                order_state.adjustment_count += 1
                order_state.current_price = price
        
        elapsed = time.time() - start_time
        
        # Should handle 100 checks in under 1 second
        assert elapsed < 1.0
        print(f"Processed 100 adjustments in {elapsed:.3f} seconds")


def run_tests():
    """Run all tests"""
    print("="*60)
    print("🧪 RUNNING DYNAMIC ALGO TESTS")
    print("="*60)
    
    # Run pytest
    pytest.main([__file__, "-v", "-x"])


if __name__ == "__main__":
    run_tests()