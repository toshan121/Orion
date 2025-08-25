#!/usr/bin/env python3
"""
EXECUTION STRATEGIES MODULE
Different strategies for different market sessions
Part of the Smart Order Router (SOR)
"""

from abc import ABC, abstractmethod
from datetime import datetime
from typing import Dict, Optional
from enum import Enum
from zoneinfo import ZoneInfo


class MarketSession(Enum):
    """Market session types"""
    PREMARKET = "PREMARKET"      # 4:00 AM - 9:30 AM ET
    REGULAR = "REGULAR"          # 9:30 AM - 4:00 PM ET  
    AFTERHOURS = "AFTERHOURS"    # 4:00 PM - 8:00 PM ET
    CLOSED = "CLOSED"            # 8:00 PM - 4:00 AM ET


class ExecutionStrategy(ABC):
    """Base class for all execution strategies"""
    
    @abstractmethod
    def create_order_params(self, symbol: str, side: str, quantity: int, 
                           urgency: str, context: Dict) -> Dict:
        """Create order parameters for this strategy"""
        pass
    
    @abstractmethod
    def supports_session(self, session: MarketSession) -> bool:
        """Check if this strategy supports the given session"""
        pass


class MarketableLimitStrategy(ExecutionStrategy):
    """
    Places LIMIT order slightly worse than opposite side
    Works in ALL sessions
    """
    
    def create_order_params(self, symbol: str, side: str, quantity: int,
                           urgency: str, context: Dict) -> Dict:
        
        # Get market data from context
        bid = context.get('bid', 100.0)
        ask = context.get('ask', 100.0)
        spread = ask - bid
        
        # Calculate limit price based on urgency
        if side == 'BUY':
            if urgency == 'AGGRESSIVE':
                limit_price = ask + (spread * 0.1)  # Cross spread
            elif urgency == 'NORMAL':
                limit_price = ask  # At ask
            else:  # PATIENT
                limit_price = bid + (spread * 0.5)  # Mid
        else:  # SELL
            if urgency == 'AGGRESSIVE':
                limit_price = bid - (spread * 0.1)  # Cross spread
            elif urgency == 'NORMAL':
                limit_price = bid  # At bid
            else:  # PATIENT
                limit_price = ask - (spread * 0.5)  # Mid
        
        return {
            'type': 'LIMIT',
            'limit_price': round(limit_price, 2),
            'time_in_force': 'DAY',
            'outside_rth': True  # Works afterhours
        }
    
    def supports_session(self, session: MarketSession) -> bool:
        """Supports ALL sessions"""
        return session != MarketSession.CLOSED


class PeggedMidpointStrategy(ExecutionStrategy):
    """
    Pegs to midpoint - adds liquidity
    Best for extended hours with wide spreads
    """
    
    def create_order_params(self, symbol: str, side: str, quantity: int,
                           urgency: str, context: Dict) -> Dict:
        
        # Safety cap - 5% from expected price
        expected = context.get('last', 100.0)
        if side == 'BUY':
            max_price = expected * 1.05
        else:
            max_price = expected * 0.95
        
        return {
            'type': 'PEG_MID',
            'limit_price': round(max_price, 2),  # Safety cap
            'aux_price': 0.0,  # No offset from mid
            'display_size': min(100, quantity),  # Iceberg
            'outside_rth': True
        }
    
    def supports_session(self, session: MarketSession) -> bool:
        """Best for extended hours"""
        return session in [MarketSession.PREMARKET, MarketSession.AFTERHOURS]


class AggressivePegStrategy(ExecutionStrategy):
    """
    REL order that chases the market
    For must-fill scenarios
    """
    
    def create_order_params(self, symbol: str, side: str, quantity: int,
                           urgency: str, context: Dict) -> Dict:
        
        # Safety cap based on urgency
        expected = context.get('last', 100.0)
        if urgency == 'URGENT':
            buffer = 0.10  # 10% buffer
        elif urgency == 'AGGRESSIVE':
            buffer = 0.05  # 5% buffer
        else:
            buffer = 0.02  # 2% buffer
        
        if side == 'BUY':
            max_price = expected * (1 + buffer)
        else:
            max_price = expected * (1 - buffer)
        
        return {
            'type': 'REL',
            'limit_price': round(max_price, 2),  # Safety cap
            'aux_price': 0.0,  # No offset - chase opposite side
            'display_size': min(100, quantity),  # Iceberg
            'outside_rth': True
        }
    
    def supports_session(self, session: MarketSession) -> bool:
        """Works in all active sessions"""
        return session != MarketSession.CLOSED


class AdaptiveAlgoStrategy(ExecutionStrategy):
    """
    IB's Adaptive algo - REGULAR HOURS ONLY
    Sophisticated execution for liquid markets
    """
    
    def create_order_params(self, symbol: str, side: str, quantity: int,
                           urgency: str, context: Dict) -> Dict:
        
        # Map urgency to Adaptive priority
        priority_map = {
            'URGENT': 'Urgent',
            'AGGRESSIVE': 'Aggressive', 
            'NORMAL': 'Normal',
            'PATIENT': 'Patient'
        }
        
        # Get reasonable limit
        expected = context.get('last', 100.0)
        if side == 'BUY':
            limit_price = expected * 1.02
        else:
            limit_price = expected * 0.98
        
        return {
            'type': 'ALGO',
            'algo_strategy': 'Adaptive',
            'algo_params': {
                'adaptivePriority': priority_map.get(urgency, 'Normal')
            },
            'limit_price': round(limit_price, 2),
            'outside_rth': False  # RTH only!
        }
    
    def supports_session(self, session: MarketSession) -> bool:
        """ONLY works in regular hours"""
        return session == MarketSession.REGULAR


class SplitOrderStrategy(ExecutionStrategy):
    """
    Splits large orders into smaller pieces
    Good for low liquidity situations
    """
    
    def create_order_params(self, symbol: str, side: str, quantity: int,
                           urgency: str, context: Dict) -> Dict:
        
        # Determine split count based on quantity and liquidity
        liquidity_score = context.get('liquidity_score', 50)
        
        if quantity <= 10:
            num_splits = 1
        elif quantity <= 100:
            num_splits = min(3, quantity // 10)
        elif liquidity_score >= 80:
            num_splits = min(5, quantity // 50)
        else:
            num_splits = min(10, quantity // 10)
        
        return {
            'type': 'SPLIT',
            'num_splits': num_splits,
            'base_strategy': 'MARKETABLE_LIMIT',
            'urgency_cascade': ['AGGRESSIVE', 'NORMAL', 'PATIENT'],
            'outside_rth': True
        }
    
    def supports_session(self, session: MarketSession) -> bool:
        """Works in all sessions"""
        return session != MarketSession.CLOSED


class SessionAwareRouter:
    """
    Routes to appropriate strategy based on session and conditions
    This is the brain of the SOR
    """
    
    def __init__(self):
        self.et_tz = ZoneInfo("America/New_York")
        
        # Register available strategies
        self.strategies = {
            'MARKETABLE_LIMIT': MarketableLimitStrategy(),
            'PEG_MIDPOINT': PeggedMidpointStrategy(),
            'AGGRESSIVE_PEG': AggressivePegStrategy(),
            'ADAPTIVE': AdaptiveAlgoStrategy(),
            'SPLIT': SplitOrderStrategy()
        }
    
    def get_current_session(self) -> MarketSession:
        """Determine current market session"""
        now = datetime.now(self.et_tz)
        hour = now.hour
        minute = now.minute
        
        if hour >= 4 and (hour < 9 or (hour == 9 and minute < 30)):
            return MarketSession.PREMARKET
        elif (hour == 9 and minute >= 30) or (hour >= 10 and hour < 16):
            return MarketSession.REGULAR
        elif hour >= 16 and hour < 20:
            return MarketSession.AFTERHOURS
        else:
            return MarketSession.CLOSED
    
    def select_strategy(self, execution_plan: Dict) -> ExecutionStrategy:
        """
        Select best strategy based on:
        - Current session
        - Order characteristics
        - Market conditions
        """
        
        session = self.get_current_session()
        urgency = execution_plan.get('urgency', 'NORMAL')
        quantity = execution_plan.get('quantity', 0)
        hint = execution_plan.get('order_type_hint', '')
        
        # Check if market is closed
        if session == MarketSession.CLOSED:
            raise ValueError("Market is closed - cannot execute")
        
        # Regular hours - use sophisticated algos
        if session == MarketSession.REGULAR:
            if hint == 'EOD_ACCELERATION':
                return self.strategies['ADAPTIVE']
            elif quantity > 1000:
                return self.strategies['SPLIT']
            else:
                return self.strategies['MARKETABLE_LIMIT']
        
        # Extended hours - limited options
        else:  # PREMARKET or AFTERHOURS
            if urgency in ['URGENT', 'AGGRESSIVE']:
                return self.strategies['AGGRESSIVE_PEG']
            elif urgency == 'PATIENT':
                return self.strategies['PEG_MIDPOINT']
            elif quantity > 100:
                return self.strategies['SPLIT']
            else:
                return self.strategies['MARKETABLE_LIMIT']
    
    def create_execution_order(self, execution_plan: Dict) -> Dict:
        """
        Main entry point - creates execution order with all parameters
        """
        
        # Get current session
        session = self.get_current_session()
        
        # Select strategy
        strategy = self.select_strategy(execution_plan)
        
        # Get market context (would come from market data service)
        context = execution_plan.get('market_context', {})
        
        # Create order parameters
        order_params = strategy.create_order_params(
            symbol=execution_plan['symbol'],
            side=execution_plan['side'],
            quantity=execution_plan['quantity'],
            urgency=execution_plan.get('urgency', 'NORMAL'),
            context=context
        )
        
        # Build execution order message
        return {
            'parent_order_id': execution_plan.get('parent_order_id'),
            'child_order_id': f"child-{datetime.now().timestamp()}",
            'timestamp_utc': datetime.utcnow().isoformat(),
            'symbol': execution_plan['symbol'],
            'side': execution_plan['side'],
            'quantity': execution_plan['quantity'],
            'session': session.value,
            'strategy': strategy.__class__.__name__,
            'order_params': order_params
        }


def test_session_routing():
    """Test the session-aware routing"""
    
    print("\n" + "="*60)
    print("🧪 TESTING SESSION-AWARE EXECUTION STRATEGIES")
    print("="*60)
    
    router = SessionAwareRouter()
    
    # Check current session
    session = router.get_current_session()
    print(f"\n📅 Current Session: {session.value}")
    
    # Test different execution plans
    test_plans = [
        {
            'name': 'Urgent Buy',
            'symbol': 'SPY',
            'side': 'BUY',
            'quantity': 10,
            'urgency': 'URGENT'
        },
        {
            'name': 'Patient Sell',
            'symbol': 'AAPL',
            'side': 'SELL',
            'quantity': 100,
            'urgency': 'PATIENT'
        },
        {
            'name': 'Large Order',
            'symbol': 'TSLA',
            'side': 'BUY',
            'quantity': 500,
            'urgency': 'NORMAL'
        },
        {
            'name': 'EOD Acceleration',
            'symbol': 'NVDA',
            'side': 'BUY',
            'quantity': 50,
            'urgency': 'AGGRESSIVE',
            'order_type_hint': 'EOD_ACCELERATION'
        }
    ]
    
    for plan in test_plans:
        print(f"\n📋 Test: {plan['name']}")
        print(f"   Order: {plan['symbol']} {plan['side']} x{plan['quantity']}")
        
        try:
            # Add mock market context
            plan['market_context'] = {
                'bid': 100.00,
                'ask': 100.10,
                'last': 100.05,
                'liquidity_score': 75
            }
            
            # Create execution order
            exec_order = router.create_execution_order(plan)
            
            print(f"   Session: {exec_order['session']}")
            print(f"   Strategy: {exec_order['strategy']}")
            print(f"   Order Type: {exec_order['order_params']['type']}")
            
            if 'limit_price' in exec_order['order_params']:
                print(f"   Limit Price: ${exec_order['order_params']['limit_price']}")
            
        except ValueError as e:
            print(f"   ❌ Error: {e}")
    
    print("\n✅ Strategy routing test complete!")


if __name__ == "__main__":
    test_session_routing()