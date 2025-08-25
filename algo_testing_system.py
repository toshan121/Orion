#!/usr/bin/env python3
"""
ALGORITHM TESTING SYSTEM
Comprehensive testing orchestrator for all three algorithms:
- AggressiveMarketable (MarketableLimitStrategy)
- PatientPegged (PeggedMidpointStrategy) 
- AdaptiveMarketable (AdaptiveAlgoStrategy)

This system runs 100+ test scenarios and validates algorithm behavior with strict LLM validation.
Each test generates detailed market data and algorithm responses for LLM validation.
"""

import sys
import os
sys.path.append('/Users/toshan/PycharmProjects/Orion')

import time
import uuid
import json
import asyncio
from datetime import datetime, timedelta
from typing import Dict, List, Tuple, Optional
from dataclasses import dataclass, asdict
from enum import Enum
import numpy as np
from collections import deque

# Import our execution strategies
from execution_strategies import (
    MarketableLimitStrategy, 
    PeggedMidpointStrategy, 
    AdaptiveAlgoStrategy,
    MarketSession,
    SessionAwareRouter
)

# Import market data simulator and validator
from market_data_simulator import MarketDataSimulator
from algo_validator_prompts import AlgorithmValidatorPrompts


class UrgencyLevel(Enum):
    """Order urgency levels"""
    PATIENT = "PATIENT"
    NORMAL = "NORMAL" 
    AGGRESSIVE = "AGGRESSIVE"
    URGENT = "URGENT"


class MarketCondition(Enum):
    """Market condition types"""
    TIGHT_SPREAD = "TIGHT_SPREAD"          # 0.01-0.05 spread
    NORMAL_SPREAD = "NORMAL_SPREAD"        # 0.05-0.20 spread
    WIDE_SPREAD = "WIDE_SPREAD"            # 0.20+ spread
    HIGH_VOLATILITY = "HIGH_VOLATILITY"    # Rapid price moves
    LOW_LIQUIDITY = "LOW_LIQUIDITY"        # Small bid/ask sizes
    TRENDING_UP = "TRENDING_UP"            # Clear upward momentum
    TRENDING_DOWN = "TRENDING_DOWN"        # Clear downward momentum
    RANGE_BOUND = "RANGE_BOUND"           # Sideways movement
    OPENING_VOLATILITY = "OPENING_VOLATILITY"  # Market open conditions
    CLOSING_RUSH = "CLOSING_RUSH"         # End of day conditions


@dataclass
class TestScenario:
    """Individual test scenario definition"""
    scenario_id: str
    name: str
    description: str
    
    # Order parameters
    symbol: str
    side: str  # BUY or SELL
    quantity: int
    urgency: UrgencyLevel
    
    # Market conditions
    market_session: MarketSession
    market_condition: MarketCondition
    
    # Expected algorithm behavior
    expected_algorithm: str  # Which algo should be selected
    expected_order_type: str  # LMT, PEG_MID, ALGO, etc.
    expected_aggressiveness: float  # 0.0-1.0 scale
    
    # Test parameters
    test_duration_seconds: int = 300  # 5 minutes default
    
    # Market data scenario
    initial_bid: float = 100.00
    initial_ask: float = 100.10
    expected_price_path: List[Tuple[float, float]] = None  # (bid, ask) over time


@dataclass
class AlgorithmResponse:
    """Algorithm's response to a test scenario"""
    scenario_id: str
    timestamp: datetime
    
    # Algorithm selection
    selected_strategy: str
    selected_parameters: Dict
    
    # Order characteristics
    order_type: str
    limit_price: float
    aux_price: float = 0.0
    time_in_force: str = "DAY"
    outside_rth: bool = False
    
    # Behavior analysis
    aggressiveness_score: float = 0.5  # 0.0-1.0
    expected_slippage: float = 0.0     # Expected price impact
    expected_fill_probability: float = 0.5  # 0.0-1.0
    
    # Reasoning
    selection_reasoning: str = ""
    expected_behavior: str = ""


@dataclass
class TestResult:
    """Complete test result for LLM validation"""
    scenario: TestScenario
    market_data_sequence: List[Dict]  # Time series of market data
    algorithm_response: AlgorithmResponse
    
    # Behavioral analysis
    price_improvement_attempted: bool
    slippage_management: str
    timing_analysis: str
    market_condition_handling: str
    escalation_behavior: str
    
    # Validation flags
    requires_llm_validation: bool = True
    validation_aspects: List[str] = None


class AlgorithmTestingSystem:
    """Main testing orchestrator for algorithm validation"""
    
    def __init__(self):
        self.session_id = str(uuid.uuid4())[:8]
        self.market_simulator = MarketDataSimulator()
        self.validator_prompts = AlgorithmValidatorPrompts()
        self.session_aware_router = SessionAwareRouter()
        
        # Test results storage
        self.test_scenarios: List[TestScenario] = []
        self.test_results: List[TestResult] = []
        self.validation_queue: List[TestResult] = []
        
        # Statistics
        self.total_tests_run = 0
        self.llm_validations_required = 0
        self.llm_approvals_received = 0
        
        print(f"🧪 Algorithm Testing System Initialized")
        print(f"   Session ID: {self.session_id}")
        print(f"   Target: 100+ comprehensive test scenarios")
        print(f"   Focus: AggressiveMarketable, PatientPegged, AdaptiveMarketable")
    
    def generate_comprehensive_test_scenarios(self) -> List[TestScenario]:
        """Generate 100+ comprehensive test scenarios covering all edge cases"""
        
        scenarios = []
        scenario_counter = 1
        
        # Test symbols with different characteristics
        test_symbols = [
            ("SPY", "Liquid ETF"),
            ("AAPL", "Large Cap Stock"),
            ("TSLA", "Volatile Stock"), 
            ("QQQ", "Tech ETF"),
            ("NVDA", "High-priced Stock"),
            ("AMD", "Mid-cap Tech"),
            ("XLF", "Sector ETF")
        ]
        
        # 1. BASIC FUNCTIONALITY TESTS (21 scenarios)
        print("📋 Generating basic functionality tests...")
        
        for symbol, desc in test_symbols[:3]:  # 3 symbols
            for side in ["BUY", "SELL"]:  # 2 sides  
                for urgency in [UrgencyLevel.PATIENT, UrgencyLevel.NORMAL, UrgencyLevel.URGENT]:  # 3 urgencies
                    # Only test regular hours for basic tests
                    scenarios.append(TestScenario(
                        scenario_id=f"BASIC_{scenario_counter:03d}",
                        name=f"Basic {urgency.value} {side} {symbol}",
                        description=f"Basic {urgency.value.lower()} {side.lower()} order for {desc}",
                        symbol=symbol,
                        side=side,
                        quantity=10,
                        urgency=urgency,
                        market_session=MarketSession.REGULAR,
                        market_condition=MarketCondition.NORMAL_SPREAD,
                        expected_algorithm=self._predict_algorithm_for_scenario(urgency, MarketSession.REGULAR, MarketCondition.NORMAL_SPREAD),
                        expected_order_type=self._predict_order_type(urgency, MarketSession.REGULAR),
                        expected_aggressiveness=self._calculate_expected_aggressiveness(urgency),
                        initial_bid=100.00,
                        initial_ask=100.10
                    ))
                    scenario_counter += 1
        
        # 2. MARKET SESSION TESTS (24 scenarios) 
        print("📋 Generating market session tests...")
        
        sessions = [MarketSession.PREMARKET, MarketSession.REGULAR, MarketSession.AFTERHOURS]
        
        for symbol, _ in test_symbols[:2]:  # 2 symbols
            for session in sessions:  # 3 sessions
                for urgency in [UrgencyLevel.PATIENT, UrgencyLevel.AGGRESSIVE]:  # 2 urgencies
                    for side in ["BUY", "SELL"]:  # 2 sides
                        scenarios.append(TestScenario(
                            scenario_id=f"SESSION_{scenario_counter:03d}",
                            name=f"{session.value} {urgency.value} {side} {symbol}",
                            description=f"{session.value} session {urgency.value.lower()} {side.lower()} handling",
                            symbol=symbol,
                            side=side,
                            quantity=20,
                            urgency=urgency,
                            market_session=session,
                            market_condition=MarketCondition.NORMAL_SPREAD,
                            expected_algorithm=self._predict_algorithm_for_scenario(urgency, session, MarketCondition.NORMAL_SPREAD),
                            expected_order_type=self._predict_order_type(urgency, session),
                            expected_aggressiveness=self._calculate_expected_aggressiveness(urgency),
                            initial_bid=100.00,
                            initial_ask=100.10
                        ))
                        scenario_counter += 1
        
        # 3. MARKET CONDITION TESTS (30 scenarios)
        print("📋 Generating market condition tests...")
        
        market_conditions = [
            (MarketCondition.TIGHT_SPREAD, 100.00, 100.01),
            (MarketCondition.WIDE_SPREAD, 100.00, 100.50), 
            (MarketCondition.HIGH_VOLATILITY, 100.00, 100.20),
            (MarketCondition.LOW_LIQUIDITY, 100.00, 100.15),
            (MarketCondition.TRENDING_UP, 99.50, 99.60),
            (MarketCondition.TRENDING_DOWN, 100.50, 100.60)
        ]
        
        for condition, bid, ask in market_conditions:
            for symbol, _ in test_symbols[:1]:  # 1 symbol per condition
                for urgency in [UrgencyLevel.PATIENT, UrgencyLevel.NORMAL, UrgencyLevel.AGGRESSIVE]:
                    for side in ["BUY", "SELL"]:
                        scenarios.append(TestScenario(
                            scenario_id=f"CONDITION_{scenario_counter:03d}",
                            name=f"{condition.value} {urgency.value} {side} {symbol}",
                            description=f"Algorithm behavior in {condition.value.lower().replace('_', ' ')} conditions",
                            symbol=symbol,
                            side=side,
                            quantity=15,
                            urgency=urgency,
                            market_session=MarketSession.REGULAR,
                            market_condition=condition,
                            expected_algorithm=self._predict_algorithm_for_scenario(urgency, MarketSession.REGULAR, condition),
                            expected_order_type=self._predict_order_type(urgency, MarketSession.REGULAR, condition),
                            expected_aggressiveness=self._calculate_expected_aggressiveness(urgency, condition),
                            initial_bid=bid,
                            initial_ask=ask
                        ))
                        scenario_counter += 1
        
        # 4. QUANTITY TESTS (12 scenarios)
        print("📋 Generating quantity variation tests...")
        
        quantities = [1, 50, 500, 2000]  # Small, medium, large, very large
        
        for qty in quantities:
            for urgency in [UrgencyLevel.NORMAL, UrgencyLevel.AGGRESSIVE]:
                for side in ["BUY", "SELL"]:
                    scenarios.append(TestScenario(
                        scenario_id=f"QUANTITY_{scenario_counter:03d}",
                        name=f"Qty {qty} {urgency.value} {side}",
                        description=f"Algorithm selection for {qty} share {urgency.value.lower()} {side.lower()} order",
                        symbol="SPY",
                        side=side,
                        quantity=qty,
                        urgency=urgency,
                        market_session=MarketSession.REGULAR,
                        market_condition=MarketCondition.NORMAL_SPREAD,
                        expected_algorithm=self._predict_algorithm_for_scenario(urgency, MarketSession.REGULAR, MarketCondition.NORMAL_SPREAD, qty),
                        expected_order_type=self._predict_order_type(urgency, MarketSession.REGULAR),
                        expected_aggressiveness=self._calculate_expected_aggressiveness(urgency),
                        initial_bid=100.00,
                        initial_ask=100.10
                    ))
                    scenario_counter += 1
        
        # 5. EDGE CASE TESTS (15 scenarios)
        print("📋 Generating edge case tests...")
        
        edge_cases = [
            ("CLOSING_RUSH_PATIENT", MarketSession.REGULAR, MarketCondition.CLOSING_RUSH, UrgencyLevel.PATIENT),
            ("CLOSING_RUSH_URGENT", MarketSession.REGULAR, MarketCondition.CLOSING_RUSH, UrgencyLevel.URGENT),
            ("PREMARKET_WIDE_SPREAD", MarketSession.PREMARKET, MarketCondition.WIDE_SPREAD, UrgencyLevel.NORMAL),
            ("AFTERHOURS_LOW_LIQUIDITY", MarketSession.AFTERHOURS, MarketCondition.LOW_LIQUIDITY, UrgencyLevel.AGGRESSIVE),
            ("HIGH_VOLATILITY_LARGE_ORDER", MarketSession.REGULAR, MarketCondition.HIGH_VOLATILITY, UrgencyLevel.NORMAL)
        ]
        
        for case_name, session, condition, urgency in edge_cases:
            for side in ["BUY", "SELL"]:
                for symbol in ["SPY", "TSLA", "NVDA"][:1]:  # Just one symbol per edge case
                    scenarios.append(TestScenario(
                        scenario_id=f"EDGE_{scenario_counter:03d}",
                        name=f"{case_name} {side} {symbol}",
                        description=f"Edge case: {case_name.lower().replace('_', ' ')} {side.lower()} order",
                        symbol=symbol,
                        side=side,
                        quantity=100,
                        urgency=urgency,
                        market_session=session,
                        market_condition=condition,
                        expected_algorithm=self._predict_algorithm_for_scenario(urgency, session, condition),
                        expected_order_type=self._predict_order_type(urgency, session, condition),
                        expected_aggressiveness=self._calculate_expected_aggressiveness(urgency, condition),
                        initial_bid=100.00 if condition != MarketCondition.WIDE_SPREAD else 100.00,
                        initial_ask=100.10 if condition != MarketCondition.WIDE_SPREAD else 100.75
                    ))
                    scenario_counter += 1
        
        # 6. ALGORITHM SPECIFIC TESTS (18 scenarios)
        print("📋 Generating algorithm-specific validation tests...")
        
        # Test each algorithm's specific behavior
        algo_specific_tests = [
            ("AGGRESSIVE_MARKETABLE_IMMEDIATE", UrgencyLevel.URGENT, MarketCondition.NORMAL_SPREAD, "MarketableLimitStrategy"),
            ("AGGRESSIVE_MARKETABLE_CROSS_SPREAD", UrgencyLevel.URGENT, MarketCondition.WIDE_SPREAD, "MarketableLimitStrategy"),
            ("PATIENT_PEGGED_MIDPOINT", UrgencyLevel.PATIENT, MarketCondition.WIDE_SPREAD, "PeggedMidpointStrategy"),
            ("PATIENT_PEGGED_AFTERHOURS", UrgencyLevel.PATIENT, MarketCondition.NORMAL_SPREAD, "PeggedMidpointStrategy"),
            ("ADAPTIVE_REGULAR_HOURS", UrgencyLevel.NORMAL, MarketCondition.NORMAL_SPREAD, "AdaptiveAlgoStrategy"),
            ("ADAPTIVE_HIGH_VOLATILITY", UrgencyLevel.AGGRESSIVE, MarketCondition.HIGH_VOLATILITY, "AdaptiveAlgoStrategy")
        ]
        
        for test_name, urgency, condition, expected_algo in algo_specific_tests:
            for side in ["BUY", "SELL"]:
                for symbol in ["SPY", "QQQ", "AAPL"][:1]:  # One symbol per test
                    session = MarketSession.REGULAR if "ADAPTIVE" in test_name else MarketSession.AFTERHOURS if "AFTERHOURS" in test_name else MarketSession.REGULAR
                    
                    scenarios.append(TestScenario(
                        scenario_id=f"ALGO_{scenario_counter:03d}",
                        name=f"{test_name} {side} {symbol}",
                        description=f"Specific validation of {expected_algo} behavior",
                        symbol=symbol,
                        side=side,
                        quantity=25,
                        urgency=urgency,
                        market_session=session,
                        market_condition=condition,
                        expected_algorithm=expected_algo,
                        expected_order_type=self._predict_order_type_for_algorithm(expected_algo),
                        expected_aggressiveness=self._calculate_expected_aggressiveness(urgency, condition),
                        initial_bid=100.00,
                        initial_ask=100.10 if condition != MarketCondition.WIDE_SPREAD else 100.35
                    ))
                    scenario_counter += 1
        
        self.test_scenarios = scenarios
        print(f"✅ Generated {len(scenarios)} comprehensive test scenarios")
        return scenarios
    
    def _predict_algorithm_for_scenario(self, urgency: UrgencyLevel, session: MarketSession, 
                                       condition: MarketCondition, quantity: int = 10) -> str:
        """Predict which algorithm should be selected for this scenario"""
        
        # Large orders might use split strategy
        if quantity > 1000:
            return "SplitOrderStrategy"
        
        # Regular hours - can use sophisticated algos
        if session == MarketSession.REGULAR:
            if urgency in [UrgencyLevel.URGENT, UrgencyLevel.AGGRESSIVE]:
                if condition == MarketCondition.HIGH_VOLATILITY:
                    return "AdaptiveAlgoStrategy"
                else:
                    return "MarketableLimitStrategy"
            elif urgency == UrgencyLevel.PATIENT:
                if condition in [MarketCondition.WIDE_SPREAD, MarketCondition.LOW_LIQUIDITY]:
                    return "PeggedMidpointStrategy"
                else:
                    return "AdaptiveAlgoStrategy"
            else:  # NORMAL
                return "MarketableLimitStrategy"
        
        # Extended hours - limited options
        else:  # PREMARKET or AFTERHOURS
            if urgency in [UrgencyLevel.URGENT, UrgencyLevel.AGGRESSIVE]:
                return "AggressivePegStrategy"
            elif urgency == UrgencyLevel.PATIENT:
                return "PeggedMidpointStrategy"
            else:
                return "MarketableLimitStrategy"
    
    def _predict_order_type(self, urgency: UrgencyLevel, session: MarketSession, 
                           condition: MarketCondition = None) -> str:
        """Predict the order type that should be used"""
        
        if session == MarketSession.REGULAR:
            if urgency in [UrgencyLevel.URGENT, UrgencyLevel.AGGRESSIVE]:
                return "LMT"  # Marketable limit
            elif urgency == UrgencyLevel.PATIENT:
                if condition in [MarketCondition.WIDE_SPREAD, MarketCondition.LOW_LIQUIDITY]:
                    return "PEG_MID"
                else:
                    return "ALGO"  # Adaptive
            else:
                return "LMT"
        else:
            if urgency in [UrgencyLevel.URGENT, UrgencyLevel.AGGRESSIVE]:
                return "REL"  # Relative/pegged aggressive
            elif urgency == UrgencyLevel.PATIENT:
                return "PEG_MID"
            else:
                return "LMT"
    
    def _predict_order_type_for_algorithm(self, algorithm: str) -> str:
        """Predict order type based on specific algorithm"""
        if "MarketableLimitStrategy" in algorithm:
            return "LMT"
        elif "PeggedMidpointStrategy" in algorithm:
            return "PEG_MID"
        elif "AdaptiveAlgoStrategy" in algorithm:
            return "ALGO"
        elif "AggressivePegStrategy" in algorithm:
            return "REL"
        else:
            return "LMT"
    
    def _calculate_expected_aggressiveness(self, urgency: UrgencyLevel, 
                                          condition: MarketCondition = None) -> float:
        """Calculate expected aggressiveness score (0.0-1.0)"""
        base_scores = {
            UrgencyLevel.PATIENT: 0.1,
            UrgencyLevel.NORMAL: 0.4,
            UrgencyLevel.AGGRESSIVE: 0.7,
            UrgencyLevel.URGENT: 0.9
        }
        
        score = base_scores[urgency]
        
        # Adjust for market conditions
        if condition == MarketCondition.HIGH_VOLATILITY:
            score = min(1.0, score + 0.2)
        elif condition == MarketCondition.CLOSING_RUSH:
            score = min(1.0, score + 0.3)
        elif condition == MarketCondition.LOW_LIQUIDITY:
            score = max(0.0, score - 0.1)
        
        return score
    
    async def run_test_scenario(self, scenario: TestScenario) -> TestResult:
        """Run a single test scenario and capture algorithm behavior"""
        
        print(f"\n📋 Running Test: {scenario.scenario_id} - {scenario.name}")
        print(f"   {scenario.description}")
        
        # Generate market data sequence
        market_data_sequence = self.market_simulator.generate_market_scenario(
            scenario=scenario,
            duration_minutes=scenario.test_duration_seconds // 60
        )
        
        if not market_data_sequence:
            print(f"   ❌ Failed to generate market data")
            return None
        
        print(f"   📊 Generated {len(market_data_sequence)} market data points")
        
        # Get initial market context
        initial_market_data = market_data_sequence[0]
        market_context = {
            'bid': initial_market_data['bid'],
            'ask': initial_market_data['ask'],
            'last': initial_market_data['last'],
            'spread': initial_market_data['ask'] - initial_market_data['bid'],
            'liquidity_score': initial_market_data.get('liquidity_score', 50)
        }
        
        # Create execution plan
        execution_plan = {
            'symbol': scenario.symbol,
            'side': scenario.side,
            'quantity': scenario.quantity,
            'urgency': scenario.urgency.value,
            'order_type_hint': scenario.expected_algorithm,
            'market_context': market_context,
            'parent_order_id': f"test_{scenario.scenario_id}"
        }
        
        # Get algorithm response
        try:
            # This simulates the SOR decision making
            selected_strategy = self.session_aware_router.select_strategy(execution_plan)
            order_params = selected_strategy.create_order_params(
                symbol=scenario.symbol,
                side=scenario.side, 
                quantity=scenario.quantity,
                urgency=scenario.urgency.value,
                context=market_context
            )
            
            algorithm_response = AlgorithmResponse(
                scenario_id=scenario.scenario_id,
                timestamp=datetime.now(),
                selected_strategy=selected_strategy.__class__.__name__,
                selected_parameters=order_params,
                order_type=order_params.get('type', 'LMT'),
                limit_price=order_params.get('limit_price', 0.0),
                aux_price=order_params.get('aux_price', 0.0),
                time_in_force=order_params.get('time_in_force', 'DAY'),
                outside_rth=order_params.get('outside_rth', False),
                aggressiveness_score=self._calculate_actual_aggressiveness(order_params, market_context, scenario.side),
                expected_slippage=self._calculate_expected_slippage(order_params, market_context, scenario.side),
                expected_fill_probability=self._calculate_fill_probability(order_params, market_context),
                selection_reasoning=self._generate_selection_reasoning(selected_strategy, scenario, market_context),
                expected_behavior=self._generate_expected_behavior(selected_strategy, order_params, scenario)
            )
            
            print(f"   🎯 Algorithm Selected: {algorithm_response.selected_strategy}")
            print(f"   📝 Order Type: {algorithm_response.order_type}")
            print(f"   💰 Limit Price: ${algorithm_response.limit_price:.2f}")
            print(f"   ⚡ Aggressiveness: {algorithm_response.aggressiveness_score:.2f}")
            
        except Exception as e:
            print(f"   ❌ Algorithm selection failed: {e}")
            return None
        
        # Analyze behavior
        behavioral_analysis = self._analyze_algorithm_behavior(
            scenario, algorithm_response, market_data_sequence
        )
        
        # Create test result
        test_result = TestResult(
            scenario=scenario,
            market_data_sequence=market_data_sequence,
            algorithm_response=algorithm_response,
            price_improvement_attempted=behavioral_analysis['price_improvement_attempted'],
            slippage_management=behavioral_analysis['slippage_management'],
            timing_analysis=behavioral_analysis['timing_analysis'],
            market_condition_handling=behavioral_analysis['market_condition_handling'],
            escalation_behavior=behavioral_analysis['escalation_behavior'],
            requires_llm_validation=True,
            validation_aspects=[
                'algorithm_selection_correctness',
                'price_improvement_strategy',
                'slippage_management',
                'timing_and_urgency_handling', 
                'market_condition_adaptation',
                'escalation_behavior',
                'order_parameter_correctness'
            ]
        )
        
        print(f"   ✅ Test completed - queued for LLM validation")
        return test_result
    
    def _calculate_actual_aggressiveness(self, order_params: Dict, market_context: Dict, side: str) -> float:
        """Calculate the actual aggressiveness of the order parameters"""
        
        bid = market_context['bid']
        ask = market_context['ask']
        limit_price = order_params.get('limit_price', 0)
        order_type = order_params.get('type', 'LMT')
        
        if order_type == 'PEG_MID':
            return 0.3  # Mid-point pegging is moderately passive
        elif order_type == 'REL':
            return 0.8  # Relative orders are aggressive
        elif order_type == 'ALGO':
            return 0.5  # Adaptive algo is balanced
        else:  # LMT
            if side == 'BUY':
                if limit_price >= ask:
                    return 1.0  # Crosses spread
                elif limit_price >= (bid + ask) / 2:
                    return 0.7  # Above midpoint
                else:
                    return 0.3  # Below midpoint
            else:  # SELL
                if limit_price <= bid:
                    return 1.0  # Crosses spread
                elif limit_price <= (bid + ask) / 2:
                    return 0.7  # Below midpoint
                else:
                    return 0.3  # Above midpoint
    
    def _calculate_expected_slippage(self, order_params: Dict, market_context: Dict, side: str) -> float:
        """Calculate expected slippage in basis points"""
        
        spread = market_context['spread']
        order_type = order_params.get('type', 'LMT')
        limit_price = order_params.get('limit_price', 0)
        
        if order_type in ['REL', 'PEG_MID']:
            return spread / 2 * 10000  # Half spread in basis points
        elif order_type == 'ALGO':
            return spread * 0.3 * 10000  # Adaptive typically gets price improvement
        else:  # LMT
            bid = market_context['bid']
            ask = market_context['ask']
            if side == 'BUY':
                expected_price = ask if limit_price >= ask else limit_price
                return (expected_price - bid) / bid * 10000
            else:
                expected_price = bid if limit_price <= bid else limit_price  
                return (ask - expected_price) / ask * 10000
    
    def _calculate_fill_probability(self, order_params: Dict, market_context: Dict) -> float:
        """Calculate expected fill probability"""
        
        order_type = order_params.get('type', 'LMT')
        
        if order_type == 'REL':
            return 0.95  # Aggressive pegged orders usually fill
        elif order_type == 'PEG_MID':
            return 0.60  # Mid-point pegging depends on market flow
        elif order_type == 'ALGO':
            return 0.85  # Adaptive algos are designed to fill
        else:  # LMT
            return 0.70  # Limit orders depend on market movement
    
    def _generate_selection_reasoning(self, strategy, scenario: TestScenario, market_context: Dict) -> str:
        """Generate reasoning for algorithm selection"""
        
        reasons = []
        
        # Session-based reasoning
        if scenario.market_session == MarketSession.REGULAR:
            reasons.append("Regular market hours allow sophisticated algorithms")
        else:
            reasons.append(f"{scenario.market_session.value} session limits algorithm choices")
        
        # Urgency-based reasoning
        if scenario.urgency == UrgencyLevel.URGENT:
            reasons.append("URGENT urgency requires immediate execution with market impact acceptance")
        elif scenario.urgency == UrgencyLevel.PATIENT:
            reasons.append("PATIENT urgency prioritizes price improvement over speed")
        
        # Market condition reasoning
        if scenario.market_condition == MarketCondition.WIDE_SPREAD:
            reasons.append(f"Wide spread (${market_context['spread']:.2f}) favors passive strategies")
        elif scenario.market_condition == MarketCondition.HIGH_VOLATILITY:
            reasons.append("High volatility requires adaptive execution")
        
        # Strategy-specific reasoning
        strategy_name = strategy.__class__.__name__
        if "MarketableLimitStrategy" in strategy_name:
            reasons.append("Marketable limit provides controlled aggression across all sessions")
        elif "PeggedMidpointStrategy" in strategy_name:
            reasons.append("Midpoint pegging optimal for wide spreads and extended hours")
        elif "AdaptiveAlgoStrategy" in strategy_name:
            reasons.append("Adaptive algorithm provides intelligent execution during regular hours")
        
        return "; ".join(reasons)
    
    def _generate_expected_behavior(self, strategy, order_params: Dict, scenario: TestScenario) -> str:
        """Generate expected behavior description"""
        
        behaviors = []
        order_type = order_params.get('type', 'LMT')
        
        if order_type == 'LMT':
            if scenario.urgency == UrgencyLevel.URGENT:
                behaviors.append("Place limit order at or through market to ensure immediate fill")
            else:
                behaviors.append("Place limit order with reasonable price protection")
        
        elif order_type == 'PEG_MID':
            behaviors.append("Peg to midpoint to provide liquidity and capture spread")
            behaviors.append("Automatically adjust as market moves")
        
        elif order_type == 'ALGO':
            behaviors.append("Use IB Adaptive algorithm to balance speed and price")
            behaviors.append("Dynamically adjust strategy based on market conditions")
        
        elif order_type == 'REL':
            behaviors.append("Use relative order to chase the market aggressively")
            behaviors.append("Maintain position relative to best bid/offer")
        
        # Add timing behavior
        if scenario.urgency == UrgencyLevel.URGENT:
            behaviors.append("Expect fill within seconds")
        elif scenario.urgency == UrgencyLevel.PATIENT:
            behaviors.append("Accept longer execution time for better prices")
        
        return "; ".join(behaviors)
    
    def _analyze_algorithm_behavior(self, scenario: TestScenario, response: AlgorithmResponse, 
                                   market_data: List[Dict]) -> Dict:
        """Analyze the algorithm's behavioral characteristics"""
        
        analysis = {}
        
        # Price improvement analysis
        market_spread = market_data[0]['ask'] - market_data[0]['bid']
        if response.order_type == 'PEG_MID':
            analysis['price_improvement_attempted'] = True
        elif response.order_type == 'ALGO':
            analysis['price_improvement_attempted'] = True
        elif response.aggressiveness_score < 0.5:
            analysis['price_improvement_attempted'] = True
        else:
            analysis['price_improvement_attempted'] = False
        
        # Slippage management
        if response.expected_slippage < market_spread * 0.5 * 10000:
            analysis['slippage_management'] = "Excellent - minimizes market impact"
        elif response.expected_slippage < market_spread * 10000:
            analysis['slippage_management'] = "Good - reasonable market impact"
        else:
            analysis['slippage_management'] = "Aggressive - accepts significant market impact"
        
        # Timing analysis
        if scenario.urgency == UrgencyLevel.URGENT and response.aggressiveness_score > 0.8:
            analysis['timing_analysis'] = "Appropriate urgency handling - prioritizes speed"
        elif scenario.urgency == UrgencyLevel.PATIENT and response.aggressiveness_score < 0.4:
            analysis['timing_analysis'] = "Appropriate patience - prioritizes price"
        else:
            analysis['timing_analysis'] = "Balanced approach to timing"
        
        # Market condition handling
        if scenario.market_condition == MarketCondition.WIDE_SPREAD:
            if response.order_type in ['PEG_MID', 'ALGO']:
                analysis['market_condition_handling'] = "Excellent - adapted to wide spread"
            else:
                analysis['market_condition_handling'] = "Suboptimal - could better utilize spread"
        else:
            analysis['market_condition_handling'] = "Standard market condition handling"
        
        # Escalation behavior
        if scenario.urgency == UrgencyLevel.URGENT:
            analysis['escalation_behavior'] = "Maximum escalation - immediate execution priority"
        elif response.order_type == 'ALGO':
            analysis['escalation_behavior'] = "Smart escalation - algorithm will adapt as needed"
        else:
            analysis['escalation_behavior'] = "No escalation - maintains static approach"
        
        return analysis
    
    async def run_comprehensive_test_suite(self) -> List[TestResult]:
        """Run all test scenarios and return results for LLM validation"""
        
        print(f"\n{'='*80}")
        print(f"🧪 COMPREHENSIVE ALGORITHM TESTING SUITE")
        print(f"{'='*80}")
        
        # Generate scenarios
        scenarios = self.generate_comprehensive_test_scenarios()
        print(f"📋 Generated {len(scenarios)} test scenarios")
        
        # Run tests
        results = []
        failed_tests = 0
        
        for i, scenario in enumerate(scenarios, 1):
            print(f"\n[{i}/{len(scenarios)}] Testing scenario: {scenario.scenario_id}")
            
            try:
                result = await self.run_test_scenario(scenario)
                if result:
                    results.append(result)
                    self.test_results.append(result)
                    if result.requires_llm_validation:
                        self.validation_queue.append(result)
                else:
                    failed_tests += 1
                    print(f"   ❌ Test failed")
                
            except Exception as e:
                print(f"   ❌ Test error: {e}")
                failed_tests += 1
            
            # Brief pause between tests
            await asyncio.sleep(0.1)
        
        self.total_tests_run = len(results)
        self.llm_validations_required = len(self.validation_queue)
        
        print(f"\n{'='*80}")
        print(f"📊 TEST SUITE SUMMARY")
        print(f"{'='*80}")
        print(f"   Total Scenarios: {len(scenarios)}")
        print(f"   Successful Tests: {len(results)}")
        print(f"   Failed Tests: {failed_tests}")
        print(f"   LLM Validations Required: {self.llm_validations_required}")
        print(f"{'='*80}")
        
        return results
    
    def export_test_results_for_validation(self, output_file: str = None) -> str:
        """Export test results in format suitable for LLM validation"""
        
        if not output_file:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_file = f"/Users/toshan/PycharmProjects/Orion/algo_test_results_{timestamp}.json"
        
        export_data = {
            'session_id': self.session_id,
            'generation_time': datetime.now().isoformat(),
            'total_tests': self.total_tests_run,
            'validation_required': self.llm_validations_required,
            'test_results': []
        }
        
        for result in self.test_results:
            result_dict = {
                'scenario': asdict(result.scenario),
                'market_data_sequence': result.market_data_sequence[:10],  # First 10 points for brevity
                'algorithm_response': asdict(result.algorithm_response),
                'behavioral_analysis': {
                    'price_improvement_attempted': result.price_improvement_attempted,
                    'slippage_management': result.slippage_management,
                    'timing_analysis': result.timing_analysis,
                    'market_condition_handling': result.market_condition_handling,
                    'escalation_behavior': result.escalation_behavior
                },
                'validation_aspects': result.validation_aspects
            }
            export_data['test_results'].append(result_dict)
        
        # Write to file
        with open(output_file, 'w') as f:
            json.dump(export_data, f, indent=2, default=str)
        
        print(f"✅ Test results exported to: {output_file}")
        return output_file


# Main execution
async def main():
    """Main test execution"""
    testing_system = AlgorithmTestingSystem()
    
    try:
        # Run comprehensive test suite
        results = await testing_system.run_comprehensive_test_suite()
        
        # Export for validation
        output_file = testing_system.export_test_results_for_validation()
        
        print(f"\n🎯 READY FOR LLM VALIDATION")
        print(f"   Test results file: {output_file}")
        print(f"   Use algo_test_runner.py to run LLM validation")
        
    except Exception as e:
        print(f"❌ Test suite failed: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    asyncio.run(main())